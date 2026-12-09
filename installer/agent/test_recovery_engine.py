import tempfile
import unittest

from pathlib import Path
from unittest.mock import Mock

from operation_store import (
    OperationStore,
    OperationBlocked,
)

from coordinator import Coordinator
from recovery_engine import (
    RecoveryEngine,
    RecoveryHandler,
)


class TestRecoveryEngine(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

        self.store = OperationStore(
            Path(self.temp.name) / "state"
        )

        self.coordinator = Coordinator(
            self.store, []
        )

        self.preflight = Mock(
            return_value=True
        )

        self.repair = Mock()

        self.verify = Mock(
            return_value=True
        )

    def failed_operation(
        self,
        reason="NETWORK_UNAVAILABLE",
    ):
        operation = self.store.create(
            "INSTALL", "CORE"
        )

        self.store.transition(
            operation, "RUNNING"
        )

        self.store.fail_stage(
            operation, "FILEN", reason
        )

        return operation

    def engine(self):
        return RecoveryEngine(
            self.coordinator,
            [
                RecoveryHandler(
                    "FILEN",
                    "NETWORK_UNAVAILABLE",
                    self.preflight,
                    self.repair,
                    self.verify,
                )
            ],
        )

    def test_successful_repair(self):
        operation = self.failed_operation()

        result = self.engine().recover(
            operation
        )

        self.assertEqual(
            result["status"],
            "REPAIR_VERIFIED",
        )

        self.assertEqual(
            result["retries"], 1
        )

        self.repair.assert_called_once()
        self.verify.assert_called_once()

    def test_failed_repair_stops(self):
        operation = self.failed_operation()
        self.verify.return_value = False

        result = self.engine().recover(
            operation
        )

        self.assertEqual(
            result["status"],
            "REPAIR_FAILED_REVIEW_REQUIRED",
        )

        self.repair.assert_called_once()

    def test_two_attempt_limit(self):
        operation = self.failed_operation()
        self.verify.return_value = False

        engine = self.engine()

        engine.recover(operation)
        engine.recover(operation)

        result = engine.recover(
            operation
        )

        self.assertEqual(
            result["status"],
            "RETRY_LIMIT_EXHAUSTED",
        )

        self.assertEqual(
            self.repair.call_count, 2
        )

    def test_preflight_failure_blocks_repair(self):
        operation = self.failed_operation()
        self.preflight.return_value = False

        result = self.engine().recover(
            operation
        )

        self.assertEqual(
            result["status"],
            "REPAIR_BLOCKED",
        )

        self.assertEqual(
            result["retries"], 0
        )

        self.repair.assert_not_called()

    def test_unknown_failure_manual_review(self):
        operation = self.failed_operation(
            "UNKNOWN_FAILURE"
        )

        result = self.engine().recover(
            operation
        )

        self.assertEqual(
            result["status"],
            "MANUAL_REVIEW_REQUIRED",
        )

        self.repair.assert_not_called()

    def test_authentication_not_auto_repaired(self):
        operation = self.failed_operation(
            "AUTHENTICATION_REQUIRED"
        )

        result = self.engine().recover(
            operation
        )

        self.assertEqual(
            result["status"],
            "MANUAL_REVIEW_REQUIRED",
        )

        self.repair.assert_not_called()

    def test_unsafe_repair_registration(self):
        with self.assertRaises(
            OperationBlocked
        ):
            RecoveryHandler(
                "USB",
                "FILESYSTEM_ERROR",
                self.preflight,
                self.repair,
                self.verify,
            )

    def test_success_not_repeated(self):
        operation = self.failed_operation()

        engine = self.engine()

        engine.recover(operation)

        result = engine.recover(
            operation
        )

        self.assertEqual(
            result["status"],
            "REPAIR_ALREADY_VERIFIED",
        )

        self.repair.assert_called_once()

    def test_repair_does_not_resume_installation(self):
        operation = self.failed_operation()

        result = self.engine().recover(
            operation
        )

        self.assertFalse(
            result["installation_resumed"]
        )

        self.assertEqual(
            result["operation_state"],
            "RECOVERY_REQUIRED",
        )

    def test_retry_limit_persistent(self):
        operation = self.failed_operation()
        self.verify.return_value = False

        self.engine().recover(operation)

        self.store = OperationStore(
            self.store.directory
        )

        self.coordinator = Coordinator(
            self.store, []
        )

        self.engine().recover(operation)

        result = self.engine().recover(
            operation
        )

        self.assertEqual(
            result["retries"], 2
        )

        self.assertEqual(
            result["status"],
            "RETRY_LIMIT_EXHAUSTED",
        )

    def test_sensitive_exception_excluded(self):
        operation = self.failed_operation()

        self.repair.side_effect = RuntimeError(
            "password=synthetic-secret"
        )

        self.engine().recover(operation)

        self.assertNotIn(
            "synthetic-secret",
            str(
                self.store.history(operation)
            ),
        )

    def test_worker_lock_protection(self):
        operation = self.failed_operation()

        with self.coordinator.execution_lock():
            with self.assertRaises(
                OperationBlocked
            ):
                self.engine().recover(
                    operation
                )

        self.repair.assert_not_called()

    def test_non_boolean_verification_rejected(self):
        operation = self.failed_operation()
        self.verify.return_value = "success"

        result = self.engine().recover(
            operation
        )

        self.assertEqual(
            result["status"],
            "REPAIR_FAILED_REVIEW_REQUIRED",
        )

    def test_recovery_events_persisted(self):
        operation = self.failed_operation()

        self.engine().recover(operation)

        codes = [
            event["code"]
            for event in self.store.history(
                operation
            )
        ]

        self.assertIn(
            "RETRY_RESERVED", codes
        )
        self.assertIn(
            "REPAIR_STARTED", codes
        )
        self.assertIn(
            "REPAIR_VERIFIED", codes
        )


    def test_interrupted_reservation_blocks_repair(self):
        operation = self.failed_operation()

        self.store.reserve_retry(operation)

        result = self.engine().recover(
            operation
        )

        self.assertEqual(
            result["status"],
            "INTERRUPTED_REPAIR_REVIEW_REQUIRED",
        )

        self.repair.assert_not_called()

        self.assertEqual(
            result["retries"], 1
        )

    def test_interrupted_repair_blocks_reexecution(self):
        operation = self.failed_operation()

        self.store.reserve_retry(operation)

        self.store.record_recovery(
            operation,
            "FILEN",
            "REPAIR_STARTED",
        )

        self.store = OperationStore(
            self.store.directory
        )

        self.coordinator = Coordinator(
            self.store, []
        )

        result = self.engine().recover(
            operation
        )

        self.assertEqual(
            result["status"],
            "INTERRUPTED_REPAIR_REVIEW_REQUIRED",
        )

        self.repair.assert_not_called()

    def test_abrupt_repair_interruption(self):
        operation = self.failed_operation()

        self.repair.side_effect = KeyboardInterrupt()

        with self.assertRaises(KeyboardInterrupt):
            self.engine().recover(operation)

        self.repair.reset_mock()
        self.repair.side_effect = None

        result = self.engine().recover(
            operation
        )

        self.assertEqual(
            result["status"],
            "INTERRUPTED_REPAIR_REVIEW_REQUIRED",
        )

        self.repair.assert_not_called()


if __name__ == "__main__":
    unittest.main(verbosity=2)
