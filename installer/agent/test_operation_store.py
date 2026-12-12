import tempfile
import unittest

from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

from operation_store import (
    OperationStore,
    OperationBlocked,
)


class TestOperationStore(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

        self.directory = (
            Path(self.temp.name) / "state"
        )

        self.store = OperationStore(
            self.directory
        )

    def create(self):
        return self.store.create(
            "INSTALL", "CORE"
        )

    def test_create_operation(self):
        operation = self.create()

        self.assertEqual(
            self.store.get(operation)["state"],
            "QUEUED",
        )

    def test_persistent_state(self):
        operation = self.create()

        self.store.transition(
            operation, "RUNNING"
        )

        reopened = OperationStore(
            self.directory
        )

        self.assertEqual(
            reopened.active()["id"],
            operation,
        )

        self.assertEqual(
            reopened.active()["state"],
            "RUNNING",
        )

    def test_duplicate_operation_blocked(self):
        self.create()

        with self.assertRaises(
            OperationBlocked
        ):
            self.store.create(
                "UPDATE", "WEBSITE"
            )

    def test_concurrent_creation(self):

        def attempt(_):
            try:
                return self.create()
            except OperationBlocked:
                return None

        with ThreadPoolExecutor(
            max_workers=4
        ) as pool:
            results = list(
                pool.map(attempt, range(4))
            )

        self.assertEqual(
            len([x for x in results if x]), 1
        )

    def test_complete_requires_verification(self):
        operation = self.create()

        self.store.transition(
            operation, "RUNNING"
        )

        with self.assertRaises(
            OperationBlocked
        ):
            self.store.transition(
                operation, "COMPLETED"
            )

    def test_successful_operation(self):
        operation = self.create()

        for state in (
            "RUNNING",
            "VERIFIED",
            "COMPLETED",
        ):
            self.store.transition(
                operation, state
            )

        self.assertIsNone(
            self.store.active()
        )

        self.assertEqual(
            self.store.get(operation)["state"],
            "COMPLETED",
        )

    def test_terminal_state_immutable(self):
        operation = self.create()

        self.store.transition(
            operation, "FAILED"
        )

        with self.assertRaises(
            OperationBlocked
        ):
            self.store.transition(
                operation, "RUNNING"
            )

    def test_retry_limit_survives_restart(self):
        operation = self.create()

        self.store.transition(
            operation, "RUNNING"
        )

        self.store.transition(
            operation, "RECOVERY_REQUIRED"
        )

        self.store.reserve_retry(operation)

        reopened = OperationStore(
            self.directory
        )

        reopened.reserve_retry(operation)

        with self.assertRaises(
            OperationBlocked
        ):
            reopened.reserve_retry(operation)

        self.assertEqual(
            reopened.get(operation)["retries"],
            2,
        )

    def test_recovery_cannot_blindly_resume(self):
        operation = self.create()

        self.store.transition(
            operation, "RUNNING"
        )

        self.store.transition(
            operation, "RECOVERY_REQUIRED"
        )

        with self.assertRaises(
            OperationBlocked
        ):
            self.store.transition(
                operation, "RUNNING"
            )

    def test_retry_requires_recovery(self):
        operation = self.create()

        with self.assertRaises(
            OperationBlocked
        ):
            self.store.reserve_retry(operation)

    def test_ordered_event_history(self):
        operation = self.create()

        self.store.transition(
            operation, "RUNNING"
        )

        self.store.record_stage(
            operation,
            "USB",
            "STAGE_STARTED",
        )

        self.store.record_stage(
            operation,
            "USB",
            "STAGE_VERIFIED",
        )

        events = self.store.history(
            operation
        )

        self.assertEqual(
            [event["code"] for event in events],
            [
                "OPERATION_CREATED",
                "OPERATION_STARTED",
                "STAGE_STARTED",
                "STAGE_VERIFIED",
            ],
        )

    def test_arbitrary_log_content_rejected(self):
        operation = self.create()

        self.store.transition(
            operation, "RUNNING"
        )

        with self.assertRaises(
            OperationBlocked
        ):
            self.store.record_stage(
                operation,
                "FILEN",
                "password=synthetic-secret",
            )

        content = str(
            self.store.history(operation)
        )

        self.assertNotIn(
            "synthetic-secret", content
        )

    def test_private_database(self):
        mode = (
            self.store.path.stat().st_mode
            & 0o777
        )

        self.assertEqual(mode, 0o600)

    def test_new_operation_after_completion(self):
        operation = self.create()

        for state in (
            "RUNNING",
            "VERIFIED",
            "COMPLETED",
        ):
            self.store.transition(
                operation, state
            )

        second = self.store.create(
            "UPDATE", "WEBSITE"
        )

        self.assertNotEqual(
            operation, second
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
