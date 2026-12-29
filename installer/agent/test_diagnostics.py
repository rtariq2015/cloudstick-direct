import tempfile
import unittest

from pathlib import Path
from unittest.mock import Mock, patch

from diagnostics import (
    DIAGNOSES,
    ComponentFailure,
    classify,
    explain,
    diagnostic_event,
)

from operation_store import (
    OperationStore,
    OperationBlocked,
)

from coordinator import (
    Coordinator,
    ComponentHandler,
)


class TestDiagnostics(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

        self.store = OperationStore(
            Path(self.temp.name) / "state"
        )

    def operation(self):
        return self.store.create(
            "INSTALL", "CORE"
        )

    def run_failure(self, error):
        operation = self.operation()

        coordinator = Coordinator(
            self.store,
            [
                ComponentHandler(
                    "FILEN",
                    Mock(side_effect=error),
                    Mock(),
                ),
            ],
        )

        result = coordinator.run(
            operation, ["FILEN"]
        )

        return (
            result,
            self.store.history(operation),
        )

    def test_all_known_diagnostics(self):
        for code in DIAGNOSES:
            with self.subTest(code=code):
                diagnosis = classify(
                    ComponentFailure(code)
                )
                self.assertEqual(
                    diagnosis.code, code
                )

    def test_unknown_failure(self):
        diagnosis = classify(
            RuntimeError("Unknown error")
        )

        self.assertEqual(
            diagnosis.code,
            "UNKNOWN_FAILURE",
        )

        self.assertFalse(
            diagnosis.recovery_candidate
        )

    def test_no_error_text_guessing(self):
        diagnosis = classify(
            RuntimeError(
                "NETWORK_UNAVAILABLE"
            )
        )

        self.assertEqual(
            diagnosis.code,
            "UNKNOWN_FAILURE",
        )

    def test_invalid_code_rejected(self):
        with self.assertRaises(ValueError):
            ComponentFailure(
                "password=synthetic-secret"
            )

    def test_network_recovery_candidate(self):
        self.assertTrue(
            explain(
                "NETWORK_UNAVAILABLE"
            ).recovery_candidate
        )

    def test_unsafe_repairs_require_review(self):
        for code in (
            "USB_UNSAFE",
            "FILESYSTEM_ERROR",
            "STORAGE_INSUFFICIENT",
            "INTEGRITY_FAILURE",
            "AUTHENTICATION_REQUIRED",
            "PERMISSION_DENIED",
            "WORKER_INTERRUPTED",
        ):
            with self.subTest(code=code):
                self.assertFalse(
                    explain(code).recovery_candidate
                )

    def test_known_failure_persisted(self):
        result, events = self.run_failure(
            ComponentFailure(
                "AUTHENTICATION_REQUIRED"
            )
        )

        self.assertEqual(
            result["state"],
            "RECOVERY_REQUIRED",
        )

        self.assertIn(
            "DIAGNOSTIC_AUTHENTICATION_REQUIRED",
            [e["code"] for e in events],
        )

    def test_unknown_failure_persisted(self):
        result, events = self.run_failure(
            RuntimeError(
                "password=synthetic-secret"
            )
        )

        self.assertIn(
            "DIAGNOSTIC_UNKNOWN_FAILURE",
            [e["code"] for e in events],
        )

        self.assertNotIn(
            "synthetic-secret", str(events)
        )

    def test_verification_failure_classified(self):
        operation = self.operation()

        coordinator = Coordinator(
            self.store,
            [
                ComponentHandler(
                    "USB",
                    Mock(),
                    lambda: False,
                ),
            ],
        )

        coordinator.run(operation, ["USB"])

        self.assertIn(
            "DIAGNOSTIC_VERIFICATION_FAILED",
            [
                e["code"]
                for e in self.store.history(
                    operation
                )
            ],
        )

    def test_atomic_failure_record(self):
        operation = self.operation()

        self.store.transition(
            operation, "RUNNING"
        )

        before = self.store.history(operation)
        original = self.store.event

        def failing_event(
            db, op, component, code
        ):
            if code.startswith("DIAGNOSTIC_"):
                raise RuntimeError(
                    "Synthetic database failure"
                )

            return original(
                db, op, component, code
            )

        with patch.object(
            self.store,
            "event",
            side_effect=failing_event,
        ):
            with self.assertRaises(RuntimeError):
                self.store.fail_stage(
                    operation,
                    "USB",
                    "VERIFICATION_FAILED",
                )

        self.assertEqual(
            self.store.history(operation),
            before,
        )

        self.assertEqual(
            self.store.get(operation)["state"],
            "RUNNING",
        )

    def test_failure_requires_running_state(self):
        operation = self.operation()

        with self.assertRaises(
            OperationBlocked
        ):
            self.store.fail_stage(
                operation,
                "USB",
                "USB_UNSAFE",
            )

    def test_diagnosis_does_not_execute_repair(self):
        result, events = self.run_failure(
            ComponentFailure(
                "NETWORK_UNAVAILABLE"
            )
        )

        self.assertEqual(
            result["retries"], 0
        )

        self.assertEqual(
            result["state"],
            "RECOVERY_REQUIRED",
        )

    def test_diagnostic_survives_reopen(self):
        result, _ = self.run_failure(
            ComponentFailure("USB_UNSAFE")
        )

        reopened = OperationStore(
            self.store.directory
        )

        events = reopened.history(
            result["id"]
        )

        self.assertIn(
            diagnostic_event("USB_UNSAFE"),
            [e["code"] for e in events],
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
