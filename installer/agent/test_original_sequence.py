"""Real original sequence construction; never invokes installation callbacks."""
import tempfile
import unittest
from pathlib import Path

from operation_store import OperationStore
from installation_plan import InstallationPlan, PlanStore
from original_sequence import preview_original_sequence


class SequenceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.store = OperationStore(Path(self.temp.name) / "operations")
        self.op = self.store.create("INSTALL", "CORE")

    def preview(self, **kwargs):
        plan = InstallationPlan("a" * 64, **kwargs)
        PlanStore(self.store).bind(self.op, plan)
        result = preview_original_sequence(self.store, self.op)
        self.assertEqual(result["plan_digest"], plan.digest())
        self.assertFalse(result["installation_authorized"])
        self.assertFalse(result["installation_performed"])
        self.assertEqual(self.store.get(self.op)["state"], "QUEUED")
        return result

    def test_real_original_stages(self):
        result = self.preview(shared_folder="QA-Test")
        self.assertEqual(result["shared_folder"], "QA-Test")
        self.assertEqual(result["original_core_stages"],
                         ["dependencies", "tailscale", "prepare", "commission"])
        self.assertTrue(result["physical_console_required"])
        self.assertTrue(result["boot_configuration_required_before_core"])

    def test_client_not_confused_with_account_activation(self):
        result = self.preview(enable_tailscale=False)
        self.assertTrue(result["tailscale_client_required_by_existing_core"])
        self.assertFalse(result["tailscale_account_selection_applied"])
        self.assertFalse(result["public_exposure_authorized"])

    def test_optional_filen_not_silently_applied(self):
        result = self.preview(enable_filen=True, filen_destination="/QA-Backup")
        self.assertTrue(result["filen_requested"])
        self.assertEqual(result["filen_destination"], "/QA-Backup")
        self.assertFalse(result["filen_in_core_sequence"])

    def test_headless_not_silently_applied(self):
        result = self.preview(operating_mode="headless")
        self.assertEqual(result["operating_mode_requested"], "headless")
        self.assertFalse(result["operating_mode_applied"])

    def test_failed_operation_blocked(self):
        PlanStore(self.store).bind(self.op, InstallationPlan("a" * 64))
        self.store.transition(self.op, "FAILED")
        with self.assertRaises(ValueError):
            preview_original_sequence(self.store, self.op)


    def test_saved_config_maps_to_fixed_local_commands(self):
        result = self.preview(shared_folder="QA-Test", enable_tailscale=True,
                              enable_filen=True, filen_destination="/QA-Backup",
                              operating_mode="headless")
        self.assertEqual(result["local_console_core_command"][-5:],
                         ["install-local", "--shared-folder", "QA-Test",
                          "--tailscale-mode", "connect"])
        commands = result["local_console_filen_commands"]
        self.assertEqual(commands[0][-3:],
                         ["configure-filen", "--shared-folder", "/QA-Backup"])
        self.assertEqual([x[-1] for x in commands[1:]],
                         ["authenticate-filen", "activate-filen"])
        self.assertTrue(result["mode_change_requires_separate_review"])
        self.assertFalse(result["public_exposure_authorized"])

    def test_disabled_cloud_options(self):
        result = self.preview()
        self.assertEqual(result["local_console_core_command"][-1], "local")
        self.assertEqual(result["local_console_filen_commands"], [])
        self.assertFalse(result["mode_change_requires_separate_review"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
