"""Real Debian package integration exercise; no remote or privileged actions."""
import hashlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from installation_plan import InstallationPlan, PlanStore
from product_release import CORE
from operation_store import OperationStore
from installer_preflight import preflight
from release_auth import canonical, NAMESPACE, ReleaseRejected
from diagnostics import ComponentFailure

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "manager"))
from package_receiver import receive

# Discovery exercises the original pinned core. For the release helper use
# CLOUDSTICK_TEST_INSTALLER or supply its path when running this file directly.
PACKAGE = Path(os.environ.get("CLOUDSTICK_TEST_INSTALLER", ROOT.parent / "tests/fixtures" / CORE["filename"]))


def fixture(package):
    if package.name == CORE["filename"]:
        manifest = CORE.copy()
    else:
        version = json.loads((ROOT / "product.json").read_text())["debian_version"]
        name = f"cloudstick-installer_{version}_all.deb"
        inventory = (ROOT.parent / "release/SHA256SUMS").read_text().splitlines()
        hashes = [entry.split()[0] for entry in inventory if entry.endswith("  " + name)]
        if package.name != name or len(hashes) != 1:
            raise ValueError("Expected the checksummed release helper or original core")
        # The synthetic test signature makes no release provenance claim.
        manifest = dict(schema=1, product="cloudstick-installer", version=version,
                        architecture="all", filename=name, source_commit="0" * 40,
                        sha256=hashes[0], size=package.stat().st_size)
    content = package.read_bytes()
    if len(content) != manifest["size"] or hashlib.sha256(content).hexdigest() != manifest["sha256"]:
        raise ValueError("Installer fixture differs from the pinned package")
    return manifest, content


class Integration(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.data, content = fixture(PACKAGE)
        sha = self.data["sha256"]
        receive(self.root / "incoming", io.BytesIO(content), sha, len(content))
        self.received = self.root / "incoming" / (sha + ".deb")
        self.store = OperationStore(self.root / "operations")
        self.op = self.store.create("INSTALL", "CORE")
        self.plan = InstallationPlan(sha, shared_folder="QA-Test")
        PlanStore(self.store).bind(self.op, self.plan)
        key = self.root / "key"
        subprocess.run(["/usr/bin/ssh-keygen", "-q", "-t", "ed25519",
                        "-N", "", "-f", str(key)], check=True, timeout=15)
        self.key = " ".join(key.with_suffix(".pub").read_text().split()[:2])
        self.raw = canonical(self.data)
        self.sig = subprocess.run(
            ["/usr/bin/ssh-keygen", "-Y", "sign", "-f", str(key),
             "-n", NAMESPACE], input=self.raw, capture_output=True,
            check=True, timeout=15,
        ).stdout

    def call(self, **changes):
        args = dict(store=self.store, operation_id=self.op,
                    received=self.received, raw=self.raw, signature=self.sig,
                    trusted_public_key=self.key, expected_version=self.data["version"],
                    expected_commit=self.data["source_commit"])
        args.update(changes)
        return preflight(**args)

    def test_real_original_planner(self):
        result = self.call()
        self.assertEqual(result["status"], "AUTHENTICATED_PREFLIGHT_COMPLETE")
        self.assertEqual(result["host"]["planned_shared_folder"], "QA-Test")
        self.assertFalse(result["installation_authorized"])
        self.assertFalse(result["installation_performed"])
        self.assertFalse(result["host"]["fresh_prepare_eligible"])
        self.assertEqual(self.store.get(self.op)["state"], "QUEUED")

    def test_wrong_commit_blocked(self):
        with self.assertRaises(ReleaseRejected):
            self.call(expected_commit="a" * 40)

    def test_modified_signature_blocked(self):
        with self.assertRaises(ReleaseRejected):
            self.call(signature=b"invalid")

    def test_modified_received_package_blocked(self):
        self.received.chmod(0o600)
        with self.received.open("r+b") as handle:
            handle.write(b"X")
        with self.assertRaises(ComponentFailure):
            self.call()

    def test_wrong_plan_checksum_blocked(self):
        another = OperationStore(self.root / "another")
        op = another.create("INSTALL", "CORE")
        PlanStore(another).bind(op, InstallationPlan("a" * 64))
        with self.assertRaises(ReleaseRejected):
            self.call(store=another, operation_id=op)

    def test_root_blocked(self):
        with patch("installer_preflight.os.geteuid", return_value=0):
            with self.assertRaises(ReleaseRejected):
                self.call()


    def test_real_approved_handoff_blocks_laptop(self):
        import secrets
        import time
        from install_approval import ApprovalLedger, NAMESPACE as OWNER_NAMESPACE
        from install_handoff import InstallHandoff

        key = self.root / "owner-key"
        subprocess.run(["/usr/bin/ssh-keygen", "-q", "-t", "ed25519",
                        "-N", "", "-f", str(key)], check=True, timeout=15)
        owner = " ".join(key.with_suffix(".pub").read_text().split()[:2])
        now = int(time.time())
        fingerprint = "SHA256:" + "B" * 43
        approval = canonical({
            "schema": 1, "action": "INSTALL", "operation_id": self.op,
            "device_fingerprint": fingerprint, "plan_digest": self.plan.digest(),
            "release_sha256": self.plan.release_sha256, "nonce": secrets.token_hex(16),
            "issued": now - 1, "expires": now + 300,
        })
        signature = subprocess.run(
            ["/usr/bin/ssh-keygen", "-Y", "sign", "-f", str(key),
             "-n", OWNER_NAMESPACE], input=approval, capture_output=True,
            check=True, timeout=15,
        ).stdout
        ApprovalLedger(self.store).accept(
            self.op, approval, signature, owner, self.key, fingerprint)
        result = InstallHandoff(self.store).claim(
            self.op, approval, signature, owner, self.key, fingerprint,
            self.received, self.raw, self.sig, self.data["version"], self.data["source_commit"])
        self.assertEqual(result["status"], "HOST_NOT_READY")
        self.assertFalse(result["handoff_claimed"])
        self.assertFalse(result["installation_authorized"])
        self.assertEqual(self.store.get(self.op)["state"], "QUEUED")


    def test_detached_real_preflight_after_launcher_exit(self):
        import time
        from background_worker import BackgroundPreflight
        worker = BackgroundPreflight(self.store)
        worker.submit(self.op, self.received, self.raw, self.sig,
                      self.key, self.data["version"], self.data["source_commit"])
        # A separate launcher exits immediately after spawning the worker.
        code = (
            "import sys;sys.path.insert(0,sys.argv[1]);"
            "from operation_store import OperationStore;"
            "from background_worker import BackgroundPreflight;"
            "BackgroundPreflight(OperationStore(sys.argv[2])).launch(sys.argv[3])"
        )
        subprocess.run(
            [sys.executable, "-I", "-B", "-c", code,
             str(ROOT / "agent"), str(self.store.directory), self.op],
            check=True, timeout=15,
        )
        deadline = time.monotonic() + 45
        while time.monotonic() < deadline:
            status = worker.status(self.op)
            if status["state"] not in {"QUEUED", "RUNNING"}:
                break
            time.sleep(0.1)
        self.assertEqual(status["state"], "PREFLIGHT_COMPLETE")
        self.assertFalse(status["host_ready"])
        self.assertFalse(status["installation_performed"])
        self.assertEqual(self.store.get(self.op)["state"], "QUEUED")


if __name__ == "__main__":
    args = sys.argv[1:]
    if args and args[0].endswith(".deb"):
        PACKAGE = Path(args[0])
        args = args[1:]
    unittest.main(argv=[sys.argv[0], *args], verbosity=2)
