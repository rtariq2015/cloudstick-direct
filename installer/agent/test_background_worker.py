"""Disposable worker state tests; no system services or installation."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from background_worker import BackgroundPreflight
from operation_store import OperationStore, OperationBlocked
from coordinator import Coordinator


class WorkerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.store = OperationStore(Path(self.temp.name) / "ops")
        self.op = self.store.create("INSTALL", "CORE")
        self.worker = BackgroundPreflight(self.store)

    def submit(self):
        self.worker.submit(self.op, "unused.deb", b"manifest", b"sig",
                           "fixture", "0.5.0~dev1", "a"*40)

    def test_duplicate_request_blocked(self):
        self.submit()
        with self.assertRaises(OperationBlocked):
            self.submit()

    def test_oversized_request_blocked(self):
        with self.assertRaises(OperationBlocked):
            self.worker.submit(self.op, "unused", b"x"*65536, b"sig", "key", "v", "c")

    def test_completed_preflight_not_installation(self):
        self.submit()
        with patch("background_worker.preflight", return_value={
            "status": "AUTHENTICATED_PREFLIGHT_COMPLETE",
            "installation_authorized": False, "installation_performed": False,
            "host": {"fresh_prepare_eligible": True},
        }):
            result = self.worker.run(self.op)
        self.assertEqual(result["state"], "PREFLIGHT_COMPLETE")
        self.assertFalse(result["installation_performed"])
        self.assertEqual(self.store.get(self.op)["state"], "QUEUED")
        with self.assertRaises(OperationBlocked):
            self.worker.run(self.op)

    def test_failure_persisted(self):
        self.submit()
        with patch("background_worker.preflight", side_effect=ValueError("private fixture")):
            self.assertEqual(self.worker.run(self.op)["state"], "PREFLIGHT_FAILED")
        self.assertEqual(BackgroundPreflight(OperationStore(self.store.directory))
                         .status(self.op)["state"], "PREFLIGHT_FAILED")

    def test_interruption_requires_review(self):
        self.submit()
        with patch("background_worker.preflight", side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                self.worker.run(self.op)
        self.assertEqual(self.worker.reconcile(self.op)["state"], "REVIEW_REQUIRED")
        with self.assertRaises(OperationBlocked):
            self.worker.run(self.op)

    def test_active_worker_excludes_reconcile(self):
        self.submit()
        with Coordinator(self.store, []).execution_lock():
            with self.assertRaises(OperationBlocked):
                self.worker.reconcile(self.op)

    def test_invalid_result_rejected(self):
        self.submit()
        with patch("background_worker.preflight", return_value={"installation_authorized": True}):
            self.assertEqual(self.worker.run(self.op)["state"], "PREFLIGHT_FAILED")

    def test_root_rejected(self):
        self.submit()
        with patch("background_worker.os.geteuid", return_value=0):
            with self.assertRaises(OperationBlocked):
                self.worker.run(self.op)


if __name__ == "__main__":
    unittest.main(verbosity=2)
