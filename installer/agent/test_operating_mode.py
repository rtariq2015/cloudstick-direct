import json
import tempfile
import unittest

from pathlib import Path

from operating_mode import (
    validate_mode,
    assess_environment,
)

from operation_store import (
    OperationStore,
    OperationBlocked,
)

from installation_plan import (
    InstallationPlan,
    PlanStore,
)


SHA = "a" * 64
RAM = 250 * 1024**2


class TestOperatingMode(unittest.TestCase):

    def assess(
        self,
        mode,
        target="graphical.target",
        desktop=True,
    ):
        return assess_environment(
            mode,
            target,
            desktop,
            RAM,
        )

    def test_default_preserves_environment(self):
        plan = InstallationPlan(SHA)

        self.assertEqual(
            plan.operating_mode,
            "preserve",
        )

    def test_all_modes_accepted(self):
        for mode in (
            "preserve",
            "desktop",
            "headless",
        ):
            self.assertEqual(
                validate_mode(mode), mode
            )

    def test_invalid_mode_rejected(self):
        for mode in (
            "unknown",
            True,
            None,
            "desktop; reboot",
        ):
            with self.subTest(mode=mode):
                with self.assertRaises(
                    OperationBlocked
                ):
                    InstallationPlan(
                        SHA,
                        operating_mode=mode,
                    )

    def test_preserve_desktop(self):
        result = self.assess("preserve")

        self.assertEqual(
            result["status"],
            "PRESERVE_EXISTING",
        )

        self.assertIsNone(
            result["proposed_target"]
        )

    def test_preserve_headless(self):
        result = self.assess(
            "preserve",
            "multi-user.target",
            False,
        )

        self.assertEqual(
            result["status"],
            "PRESERVE_EXISTING",
        )

    def test_desktop_to_headless(self):
        result = self.assess("headless")

        self.assertEqual(
            result["proposed_target"],
            "multi-user.target",
        )

        self.assertTrue(
            result[
                "administrator_approval_required"
            ]
        )

    def test_headless_to_existing_desktop(self):
        result = self.assess(
            "desktop",
            "multi-user.target",
            True,
        )

        self.assertEqual(
            result["proposed_target"],
            "graphical.target",
        )

    def test_desktop_missing(self):
        result = self.assess(
            "desktop",
            "multi-user.target",
            False,
        )

        self.assertTrue(
            result[
                "desktop_installation_required"
            ]
        )

        self.assertIsNone(
            result["proposed_target"]
        )

    def test_already_headless(self):
        result = self.assess(
            "headless",
            "multi-user.target",
            False,
        )

        self.assertEqual(
            result["status"],
            "REQUESTED_BOOT_MODE_CONFIGURED",
        )

    def test_already_desktop(self):
        result = self.assess("desktop")

        self.assertEqual(
            result["status"],
            "REQUESTED_BOOT_MODE_CONFIGURED",
        )

    def test_unknown_target_requires_review(self):
        result = self.assess(
            "desktop",
            "rescue.target",
        )

        self.assertEqual(
            result["status"],
            "ENVIRONMENT_REVIEW_REQUIRED",
        )

    def test_invalid_memory_rejected(self):
        with self.assertRaises(
            OperationBlocked
        ):
            assess_environment(
                "desktop",
                "graphical.target",
                True,
                -1,
            )

    def test_no_system_changes_authorized(self):
        result = self.assess("headless")

        self.assertFalse(
            result["changes_performed"]
        )

        self.assertFalse(
            result["execution_authorized"]
        )

    def test_same_core_features_in_both_modes(self):
        desktop = InstallationPlan(
            SHA,
            operating_mode="desktop",
        )

        headless = InstallationPlan(
            SHA,
            operating_mode="headless",
        )

        self.assertEqual(
            desktop.components(),
            headless.components(),
        )

    def test_mode_changes_plan_identity(self):
        desktop = InstallationPlan(
            SHA,
            operating_mode="desktop",
        )

        headless = InstallationPlan(
            SHA,
            operating_mode="headless",
        )

        self.assertNotEqual(
            desktop.digest(),
            headless.digest(),
        )

    def test_mode_survives_restart(self):
        with tempfile.TemporaryDirectory() as td:
            directory = Path(td) / "state"

            store = OperationStore(directory)

            operation = store.create(
                "INSTALL", "CORE"
            )

            PlanStore(store).bind(
                operation,
                InstallationPlan(
                    SHA,
                    operating_mode="headless",
                ),
            )

            reopened = PlanStore(
                OperationStore(directory)
            )

            self.assertEqual(
                reopened.load(
                    operation
                ).operating_mode,
                "headless",
            )

    def test_old_schema_requires_review(self):
        data = json.loads(
            InstallationPlan(SHA).serialize()
        )

        data["schema_version"] = 1

        del data["configuration"][
            "operating_mode"
        ]

        with self.assertRaises(
            OperationBlocked
        ):
            InstallationPlan.deserialize(
                json.dumps(data)
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
