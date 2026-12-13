"""Service-dispatch behavior and actual systemd unit syntax checks."""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import systemd_worker
from background_worker import BackgroundPreflight
from coordinator import Coordinator
from operation_store import OperationStore, OperationBlocked

ROOT = Path(__file__).resolve().parents[1]
UNIT = ROOT / "packaging/systemd/cloudstick-preflight@.service"


class WorkerServiceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.store = OperationStore(Path(self.temp.name) / "ops")
        self.op = self.store.create("INSTALL", "CORE")
        self.worker = BackgroundPreflight(self.store)
        self.worker.submit(self.op, "unused.deb", b"manifest", b"signature",
                           "fixture", "0.5.0~dev1", "a"*40)

    def ready(self):
        return {"status": "AUTHENTICATED_PREFLIGHT_COMPLETE",
                "installation_authorized": False, "installation_performed": False,
                "host": {"fresh_prepare_eligible": False}}

    def test_queued_dispatch_and_completed_reentry(self):
        with patch("background_worker.preflight", return_value=self.ready()) as probe:
            self.assertEqual(systemd_worker.dispatch(self.worker, self.op)["state"],
                             "PREFLIGHT_COMPLETE")
            self.assertEqual(systemd_worker.dispatch(self.worker, self.op)["state"],
                             "PREFLIGHT_COMPLETE")
            self.assertEqual(probe.call_count, 1)
        self.assertEqual(self.store.get(self.op)["state"], "QUEUED")

    def test_interrupted_dispatch_not_repeated(self):
        with patch("background_worker.preflight", side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                self.worker.run(self.op)
        reopened = BackgroundPreflight(OperationStore(self.store.directory))
        with patch("background_worker.preflight") as probe:
            self.assertEqual(systemd_worker.dispatch(reopened, self.op)["state"],
                             "REVIEW_REQUIRED")
            self.assertEqual(systemd_worker.dispatch(reopened, self.op)["state"],
                             "REVIEW_REQUIRED")
            probe.assert_not_called()

    def test_live_worker_not_reconciled(self):
        with patch("background_worker.preflight", side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                self.worker.run(self.op)
        with Coordinator(self.store, []).execution_lock():
            with self.assertRaises(OperationBlocked):
                systemd_worker.dispatch(self.worker, self.op)
        self.assertEqual(self.worker.status(self.op)["state"], "RUNNING")

    def test_failed_dispatch_not_repeated(self):
        with patch("background_worker.preflight", side_effect=ValueError("fixture")) as probe:
            for _ in range(2):
                self.assertEqual(systemd_worker.dispatch(self.worker, self.op)["state"],
                                 "PREFLIGHT_FAILED")
            self.assertEqual(probe.call_count, 1)

    def test_invalid_instance(self):
        with self.assertRaises(OperationBlocked):
            systemd_worker.dispatch(self.worker, "../bad")

    def test_development_cli_cannot_launch_service(self):
        result = subprocess.run(
            ["/usr/bin/python3", "-I", "-B", str(Path(systemd_worker.__file__)), self.op],
            capture_output=True, timeout=15,
        )
        self.assertEqual(result.returncode, 2)

    def test_unit_syntax_and_restrictions(self):
        text = UNIT.read_text()
        for line in (
            "User=pi", "Group=pi", "Restart=no", "KillMode=control-group",
            "NoNewPrivileges=yes", "ProtectSystem=strict", "ProtectHome=read-only",
            "ReadWritePaths=/var/lib/cs-direct-agent/operations",
            "CapabilityBoundingSet=", "StandardInput=null", "TimeoutStartSec=600",
        ):
            self.assertIn(line + "\n", text)
        self.assertNotIn("[Install]", text)
        self.assertNotIn("ExecStartPre=", text)
        self.assertNotIn("ExecStop=", text)
        # Verify syntax against real systemd-analyze, with the fixed packaged
        # Python path replaced only by its existing source counterpart.
        fixture = Path(self.temp.name) / "cloudstick-preflight@.service"
        fixture.write_text(text)
        result = subprocess.run(
            ["/usr/bin/systemd-analyze", "verify", str(fixture)],
            capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)
