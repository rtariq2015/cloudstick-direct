import tempfile
import unittest

from pathlib import Path

from operation_store import (
    OperationStore,
    OperationBlocked,
)

from coordinator import (
    Coordinator,
    ComponentHandler,
)

from installation_plan import (
    InstallationPlan,
    PlanStore,
    PlannedInstaller,
)


SHA = "a" * 64


class TestInstallationPlan(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

        self.store = OperationStore(
            Path(self.temp.name) / "state"
        )

        self.plans = PlanStore(self.store)

    def create(self):
        return self.store.create(
            "INSTALL", "CORE"
        )

    def test_local_only_plan(self):
        plan = InstallationPlan(SHA)

        self.assertEqual(
            plan.components(),
            (
                "DEPENDENCIES",
                "BOOT",
                "USB",
                "WEBSITE",
            ),
        )

    def test_optional_cloud_components(self):
        plan = InstallationPlan(
            SHA,
            enable_filen=True,
            enable_tailscale=True,
            filen_destination="/Test-Backup",
        )

        self.assertEqual(
            plan.components(),
            (
                "DEPENDENCIES",
                "BOOT",
                "TAILSCALE",
                "USB",
                "WEBSITE",
                "FILEN",
            ),
        )

    def test_invalid_release_checksum(self):
        with self.assertRaises(
            OperationBlocked
        ):
            InstallationPlan("invalid")

    def test_invalid_usb_folder(self):
        for folder in (
            "../QA", "CON", "NUL", "QA;bad"
        ):
            with self.subTest(folder=folder):
                with self.assertRaises(
                    OperationBlocked
                ):
                    InstallationPlan(
                        SHA,
                        shared_folder=folder,
                    )

    def test_invalid_cloud_destination(self):
        with self.assertRaises(
            OperationBlocked
        ):
            InstallationPlan(
                SHA,
                enable_filen=True,
                filen_destination="/../Test",
            )

    def test_disabled_cloud_destination(self):
        with self.assertRaises(
            OperationBlocked
        ):
            InstallationPlan(
                SHA,
                filen_destination="/Backup",
            )

    def test_invalid_optional_flag(self):
        with self.assertRaises(
            OperationBlocked
        ):
            InstallationPlan(
                SHA,
                enable_filen="yes",
            )

    def test_serialization(self):
        plan = InstallationPlan(SHA)

        self.assertEqual(
            InstallationPlan.deserialize(
                plan.serialize()
            ),
            plan,
        )

    def test_persistent_plan(self):
        operation = self.create()
        plan = InstallationPlan(SHA)

        self.plans.bind(operation, plan)

        reopened = PlanStore(
            OperationStore(
                self.store.directory
            )
        )

        self.assertEqual(
            reopened.load(operation),
            plan,
        )

    def test_plan_cannot_be_replaced(self):
        operation = self.create()

        self.plans.bind(
            operation,
            InstallationPlan(SHA),
        )

        with self.assertRaises(
            OperationBlocked
        ):
            self.plans.bind(
                operation,
                InstallationPlan(
                    SHA,
                    shared_folder="OTHER",
                ),
            )

    def test_modified_plan_detected(self):
        operation = self.create()

        self.plans.bind(
            operation,
            InstallationPlan(SHA),
        )

        with self.store.transaction() as db:
            db.execute(
                """
                UPDATE installation_plans
                SET plan=?
                WHERE operation_id=?
                """,
                (
                    InstallationPlan(
                        SHA,
                        shared_folder="OTHER",
                    ).serialize(),
                    operation,
                ),
            )

        with self.assertRaises(
            OperationBlocked
        ):
            self.plans.load(operation)

    def test_wrong_operation_rejected(self):
        operation = self.store.create(
            "UPDATE", "WEBSITE"
        )

        with self.assertRaises(
            OperationBlocked
        ):
            self.plans.bind(
                operation,
                InstallationPlan(SHA),
            )

    def test_execution_uses_saved_plan(self):
        operation = self.create()
        plan = InstallationPlan(SHA)

        self.plans.bind(operation, plan)

        executed = []

        handlers = [
            ComponentHandler(
                name,
                lambda name=name:
                    executed.append(name),
                lambda: True,
            )
            for name in plan.components()
        ]

        installer = PlannedInstaller(
            Coordinator(
                self.store,
                handlers,
            )
        )

        result = installer.run(operation)

        self.assertEqual(
            tuple(executed),
            plan.components(),
        )

        self.assertEqual(
            result["state"],
            "COMPLETED",
        )

    def test_execution_without_plan_blocked(self):
        operation = self.create()

        installer = PlannedInstaller(
            Coordinator(self.store, [])
        )

        with self.assertRaises(
            OperationBlocked
        ):
            installer.run(operation)

    def test_missing_handler_blocks_execution(self):
        operation = self.create()

        self.plans.bind(
            operation,
            InstallationPlan(SHA),
        )

        installer = PlannedInstaller(
            Coordinator(self.store, [])
        )

        with self.assertRaises(
            OperationBlocked
        ):
            installer.run(operation)

        self.assertEqual(
            self.store.get(operation)["state"],
            "QUEUED",
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
