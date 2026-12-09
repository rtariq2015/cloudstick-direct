"""Real Debian package integration exercise; no remote or privileged actions."""
import hashlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from installation_plan import InstallationPlan, PlanStore
from operation_store import OperationStore
from installer_preflight import preflight
from release_auth import canonical, NAMESPACE, ReleaseRejected
from diagnostics import ComponentFailure

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "manager"))
from package_receiver import receive

PACKAGE = Path(sys.argv.pop(1)).resolve()
COMMIT = "7efe6bc1d834b7b113e8525fa308a156b9594c92"


class Integration(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        content = PACKAGE.read_bytes()
        sha = hashlib.sha256(content).hexdigest()
        self.data = {
            "schema": 1, "product": "cloudstick-installer",
            "version": "0.5.0~dev1", "architecture": "all",
            "filename": PACKAGE.name, "source_commit": COMMIT,
            "sha256": sha, "size": len(content),
        }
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
                    trusted_public_key=self.key, expected_version="0.5.0~dev1",
                    expected_commit=COMMIT)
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


if __name__ == "__main__":
    unittest.main(verbosity=2)
