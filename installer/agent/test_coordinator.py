import tempfile
import unittest

from pathlib import Path
from unittest.mock import Mock

from operation_store import (
    OperationStore,
    OperationBlocked,
)

from coordinator import (
    Coordinator,
    ComponentHandler,
)


class TestCoordinator(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

        self.store = OperationStore(
            Path(self.temp.name) / "state"
        )

        self.calls = []

        def handler(component):
            return ComponentHandler(
                component,
                lambda: self.calls.append(
                    component + ":execute"
                ),
                lambda: (
                    self.calls.append(
                        component + ":verify"
                    ) is None
                ),
            )

        self.handlers = [
            handler("DEPENDENCIES"),
            handler("USB"),
            handler("WEBSITE"),
        ]

        self.coordinator = Coordinator(
            self.store,
            self.handlers,
        )

    def create(self):
        return self.store.create(
            "INSTALL", "CORE"
        )

    def test_execution_order(self):
        operation = self.create()

        result = self.coordinator.run(
            operation,
            [
                "DEPENDENCIES",
                "USB",
                "WEBSITE",
            ],
        )

        self.assertEqual(
            result["state"],
            "COMPLETED",
        )

        self.assertEqual(
            self.calls,
            [
                "DEPENDENCIES:execute",
                "DEPENDENCIES:verify",
                "USB:execute",
                "USB:verify",
                "WEBSITE:execute",
                "WEBSITE:verify",
            ],
        )

    def test_failed_component_stops_sequence(self):
        operation = self.create()

        fail = Mock(
            side_effect=RuntimeError(
                "synthetic failure"
            )
        )

        later = Mock()

        coordinator = Coordinator(
            self.store,
            [
                self.handlers[0],
                ComponentHandler(
                    "USB", fail, Mock()
                ),
                ComponentHandler(
                    "WEBSITE", later, Mock()
                ),
            ],
        )

        result = coordinator.run(
            operation,
            [
                "DEPENDENCIES",
                "USB",
                "WEBSITE",
            ],
        )

        self.assertEqual(
            result["state"],
            "RECOVERY_REQUIRED",
        )

        later.assert_not_called()

        failures = [
            e for e in self.store.history(
                operation
            )
            if e["code"] == "STAGE_FAILED"
        ]

        self.assertEqual(
            failures[0]["component"],
            "USB",
        )

    def test_failed_verification_stops(self):
        operation = self.create()

        coordinator = Coordinator(
            self.store,
            [
                ComponentHandler(
                    "USB",
                    Mock(),
                    lambda: False,
                )
            ],
        )

        result = coordinator.run(
            operation, ["USB"]
        )

        self.assertEqual(
            result["state"],
            "RECOVERY_REQUIRED",
        )

    def test_non_boolean_verification_rejected(self):
        operation = self.create()

        coordinator = Coordinator(
            self.store,
            [
                ComponentHandler(
                    "USB",
                    Mock(),
                    lambda: "success",
                )
            ],
        )

        result = coordinator.run(
            operation, ["USB"]
        )

        self.assertEqual(
            result["state"],
            "RECOVERY_REQUIRED",
        )

    def test_unknown_component_blocked(self):
        operation = self.create()

        with self.assertRaises(
            OperationBlocked
        ):
            self.coordinator.run(
                operation, ["FILEN"]
            )

        self.assertEqual(
            self.store.get(operation)["state"],
            "QUEUED",
        )

    def test_duplicate_stage_blocked(self):
        operation = self.create()

        with self.assertRaises(
            OperationBlocked
        ):
            self.coordinator.run(
                operation, ["USB", "USB"]
            )

    def test_duplicate_handler_blocked(self):
        with self.assertRaises(
            OperationBlocked
        ):
            Coordinator(
                self.store,
                [self.handlers[0]] * 2,
            )

    def test_worker_exclusion(self):
        operation = self.create()

        with self.coordinator.execution_lock():
            with self.assertRaises(
                OperationBlocked
            ):
                self.coordinator.run(
                    operation, ["USB"]
                )

        self.assertEqual(self.calls, [])

    def test_interrupted_worker_recovery(self):
        operation = self.create()

        self.store.transition(
            operation, "RUNNING"
        )

        reopened = OperationStore(
            self.store.directory
        )

        coordinator = Coordinator(
            reopened, self.handlers
        )

        result = (
            coordinator
            .recover_interrupted_worker()
        )

        self.assertEqual(
            result["state"],
            "RECOVERY_REQUIRED",
        )

        self.assertEqual(self.calls, [])

    def test_no_automatic_reexecution(self):
        operation = self.create()

        self.store.transition(
            operation, "RUNNING"
        )

        self.coordinator.recover_interrupted_worker()

        with self.assertRaises(
            OperationBlocked
        ):
            self.coordinator.run(
                operation, ["USB"]
            )

        self.assertEqual(self.calls, [])

    def test_completed_operation_not_repeated(self):
        operation = self.create()

        self.coordinator.run(
            operation, ["USB"]
        )

        with self.assertRaises(
            OperationBlocked
        ):
            self.coordinator.run(
                operation, ["USB"]
            )

        self.assertEqual(
            self.calls,
            ["USB:execute", "USB:verify"],
        )

    def test_exception_details_not_logged(self):
        operation = self.create()

        coordinator = Coordinator(
            self.store,
            [
                ComponentHandler(
                    "FILEN",
                    Mock(
                        side_effect=RuntimeError(
                            "password=synthetic-secret"
                        )
                    ),
                    Mock(),
                )
            ],
        )

        coordinator.run(
            operation, ["FILEN"]
        )

        self.assertNotIn(
            "synthetic-secret",
            str(
                self.store.history(operation)
            ),
        )

    def test_symlink_lock_rejected(self):
        operation = self.create()

        target = (
            Path(self.temp.name) / "protected"
        )

        target.write_text("unchanged")

        lock = (
            self.store.directory
            / "execution.lock"
        )

        lock.symlink_to(target)

        with self.assertRaises(OSError):
            self.coordinator.run(
                operation, ["USB"]
            )

        self.assertEqual(
            target.read_text(), "unchanged"
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
