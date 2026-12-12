"""Actual OpenSSH owner signatures and disposable SQLite receipt tests."""
import secrets
import subprocess
import tempfile
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from install_approval import ApprovalLedger, ApprovalRejected, NAMESPACE
from installation_plan import InstallationPlan, PlanStore
from operation_store import OperationStore
from release_auth import canonical, ReleaseRejected


class ApprovalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        cls.root = Path(cls.temp.name)
        for name in ("owner", "publisher"):
            subprocess.run(["/usr/bin/ssh-keygen", "-q", "-t", "ed25519",
                            "-N", "", "-f", str(cls.root / name)],
                           check=True, timeout=15)
        cls.owner = " ".join((cls.root / "owner.pub").read_text().split()[:2])
        cls.publisher = " ".join((cls.root / "publisher.pub").read_text().split()[:2])

    def setUp(self):
        self.case = tempfile.TemporaryDirectory()
        self.addCleanup(self.case.cleanup)
        self.store = OperationStore(Path(self.case.name) / "ops")
        self.op = self.store.create("INSTALL", "CORE")
        self.plan = InstallationPlan("a" * 64, shared_folder="QA-Test",
                                     enable_filen=True, filen_destination="/QA-Backup")
        PlanStore(self.store).bind(self.op, self.plan)
        self.ledger = ApprovalLedger(self.store)
        now = int(time.time())
        self.data = dict(schema=1, action="INSTALL", operation_id=self.op,
                         device_fingerprint="SHA256:" + "B" * 43,
                         plan_digest=self.plan.digest(), release_sha256="a" * 64,
                         nonce=secrets.token_hex(16), issued=now - 1, expires=now + 300)

    def sign(self, raw, key="owner", namespace=NAMESPACE):
        return subprocess.run(
            ["/usr/bin/ssh-keygen", "-Y", "sign", "-f", str(self.root / key),
             "-n", namespace], input=raw, capture_output=True,
            check=True, timeout=15,
        ).stdout

    def accept(self, **changes):
        raw = canonical(self.data)
        args = dict(operation_id=self.op, raw=raw, signature=self.sign(raw),
                    owner_key=self.owner, publisher_key=self.publisher,
                    expected_device_fingerprint="SHA256:" + "B" * 43)
        args.update(changes)
        return self.ledger.accept(**args)

    def test_valid_receipt_does_not_execute(self):
        result = self.accept()
        self.assertEqual(result["status"], "SIGNED_APPROVAL_RECORDED")
        self.assertFalse(result["installation_authorized"])
        self.assertFalse(result["installation_performed"])
        self.assertEqual(self.store.get(self.op)["state"], "QUEUED")

    def test_replay_after_reopen(self):
        self.accept()
        self.ledger = ApprovalLedger(OperationStore(self.store.directory))
        with self.assertRaises(ApprovalRejected):
            self.accept()

    def test_wrong_device(self):
        with self.assertRaises(ApprovalRejected):
            self.accept(expected_device_fingerprint="SHA256:" + "C" * 43)

    def test_wrong_plan(self):
        self.data["plan_digest"] = "b" * 64
        with self.assertRaises(ApprovalRejected):
            self.accept()

    def test_wrong_release(self):
        self.data["release_sha256"] = "b" * 64
        with self.assertRaises(ApprovalRejected):
            self.accept()

    def test_wrong_operation(self):
        self.data["operation_id"] = "b" * 32
        with self.assertRaises(ApprovalRejected):
            self.accept()

    def test_expired(self):
        self.data["issued"] -= 400
        self.data["expires"] -= 400
        with self.assertRaises(ApprovalRejected):
            self.accept()

    def test_future_approval(self):
        self.data["issued"] += 100
        with self.assertRaises(ApprovalRejected):
            self.accept()

    def test_excessive_lifetime(self):
        self.data["expires"] += 1000
        with self.assertRaises(ApprovalRejected):
            self.accept()

    def test_publisher_cannot_sign_owner_approval(self):
        with self.assertRaises(ApprovalRejected):
            self.accept(signature=self.sign(canonical(self.data), key="publisher"))

    def test_same_key_roles_rejected(self):
        with self.assertRaises(ApprovalRejected):
            self.accept(publisher_key=self.owner)

    def test_wrong_signature_namespace(self):
        with self.assertRaises(ApprovalRejected):
            self.accept(signature=self.sign(canonical(self.data), namespace="cloudstick-release"))

    def test_modified_signature(self):
        with self.assertRaises(ApprovalRejected):
            self.accept(signature=b"invalid")

    def test_wrong_operation_state(self):
        self.store.transition(self.op, "FAILED")
        with self.assertRaises(ApprovalRejected):
            self.accept()

    def test_concurrent_replay(self):
        raw = canonical(self.data)
        signature = self.sign(raw)
        def attempt(_):
            try:
                self.ledger.accept(self.op, raw, signature, self.owner,
                                   self.publisher, self.data["device_fingerprint"])
                return True
            except ApprovalRejected:
                return False
        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sorted(pool.map(attempt, range(2))), [False, True])


    def handoff_args(self):
        raw = canonical(self.data)
        return dict(
            operation_id=self.op, approval_raw=raw,
            approval_signature=self.sign(raw), owner_key=self.owner,
            publisher_key=self.publisher,
            device_fingerprint=self.data["device_fingerprint"],
            received="unused.deb", release_raw=b"fixture",
            release_signature=b"fixture", expected_version="0.5.0~dev1",
            expected_commit="a" * 40,
        )

    def preflight_fixture(self, ready=True):
        return dict(status="AUTHENTICATED_PREFLIGHT_COMPLETE",
                    plan_digest=self.plan.digest(),
                    release_sha256=self.plan.release_sha256,
                    installation_authorized=False, installation_performed=False,
                    host={"fresh_prepare_eligible": ready})

    def test_handoff_requires_receipt(self):
        from install_handoff import InstallHandoff
        from unittest.mock import patch
        with patch("install_handoff.preflight") as probe:
            with self.assertRaises(ApprovalRejected):
                InstallHandoff(self.store).claim(**self.handoff_args())
            probe.assert_not_called()

    def test_handoff_revalidates_signature(self):
        from install_handoff import InstallHandoff
        self.accept()
        args = self.handoff_args()
        args["approval_signature"] = b"invalid"
        with self.assertRaises(ApprovalRejected):
            InstallHandoff(self.store).claim(**args)

    def test_handoff_blocks_unready_host(self):
        from install_handoff import InstallHandoff
        from unittest.mock import patch
        self.accept()
        handoff = InstallHandoff(self.store)
        with patch("install_handoff.preflight", return_value=self.preflight_fixture(False)):
            result = handoff.claim(**self.handoff_args())
        self.assertEqual(result["status"], "HOST_NOT_READY")
        self.assertFalse(result["handoff_claimed"])
        with self.store.transaction() as db:
            self.assertEqual(db.execute("SELECT count(*) FROM install_handoffs").fetchone()[0], 0)

    def test_handoff_replay_after_restart(self):
        from install_handoff import InstallHandoff
        from unittest.mock import patch
        self.accept()
        args = self.handoff_args()
        with patch("install_handoff.preflight", return_value=self.preflight_fixture()):
            result = InstallHandoff(self.store).claim(**args)
            self.assertTrue(result["handoff_claimed"])
            self.assertFalse(result["installation_authorized"])
            self.assertEqual(self.store.get(self.op)["state"], "QUEUED")
            with self.assertRaises(ApprovalRejected):
                InstallHandoff(OperationStore(self.store.directory)).claim(**args)

    def test_handoff_mismatched_preflight(self):
        from install_handoff import InstallHandoff
        from unittest.mock import patch
        self.accept()
        report = self.preflight_fixture()
        report["plan_digest"] = "b" * 64
        with patch("install_handoff.preflight", return_value=report):
            with self.assertRaises(ApprovalRejected):
                InstallHandoff(self.store).claim(**self.handoff_args())

    def test_handoff_expiry_during_preflight(self):
        from install_handoff import InstallHandoff
        from unittest.mock import patch
        self.accept()
        args = self.handoff_args()
        now = int(time.time())
        with patch("install_handoff.time.time", side_effect=[now, self.data["expires"]]):
            with patch("install_handoff.preflight", return_value=self.preflight_fixture()):
                with self.assertRaises(ApprovalRejected):
                    InstallHandoff(self.store).claim(**args)

    def test_handoff_concurrent_claim(self):
        from install_handoff import InstallHandoff
        from unittest.mock import patch
        self.accept()
        handoff = InstallHandoff(self.store)
        args = self.handoff_args()
        def attempt(_):
            try:
                return handoff.claim(**args)["handoff_claimed"]
            except ApprovalRejected:
                return False
        with patch("install_handoff.preflight", return_value=self.preflight_fixture()):
            with ThreadPoolExecutor(max_workers=2) as pool:
                self.assertEqual(sorted(pool.map(attempt, range(2))), [False, True])


if __name__ == "__main__":
    unittest.main(verbosity=2)
