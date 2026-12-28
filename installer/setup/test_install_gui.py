import tkinter as tk
import unittest
from unittest.mock import patch

import wizard
import privileged_helper


class TestInstallGUI(unittest.TestCase):

    def setUp(self):
        self.root = tk.Tk()
        self.app = wizard.Wizard(self.root)
        self.app.folder.set("QA")

    def tearDown(self):
        self.root.destroy()

    def valid_host(self):
        return {
            "checks": {
                "Supported Raspberry Pi": True,
                "Supported operating system": True,
                "Required Pi account": True,
                "Maintenance account available": True,
                "Fresh installation": True,
                "Sufficient storage": True,
                "Systemd available": True,
            }
        }

    def test_unsupported_hardware_blocked(self):
        host = self.valid_host()

        host["checks"]["Supported Raspberry Pi"] = False

        with (
            patch.object(
                wizard, "inspect_host",
                return_value=host,
            ),
            patch.object(
                wizard.messagebox, "showerror"
            ) as error,
        ):
            self.app.start_actual_installation()

            error.assert_called_once()

            self.assertFalse(
                hasattr(
                    self.app, "installation_command"
                )
            )

    def test_ready_boot_generates_install_command(self):
        with (
            patch.object(
                wizard, "inspect_host",
                return_value=self.valid_host(),
            ),
            patch.object(
                wizard, "inspect_boot_readiness",
                return_value={
                    "state": "READY",
                    "ready": True,
                },
            ),
            patch.object(
                type(privileged_helper.HELPER),
                "is_file",
                return_value=True,
            ),
            patch.object(
                privileged_helper,
                "RECOVERY_PATHS",
                (),
            ),
            patch.object(
                wizard.messagebox, "showerror"
            ) as error,
        ):
            self.app.start_actual_installation()

            error.assert_not_called()

            self.assertTrue(
                self.app.installation_command.endswith(
                    "install-local --shared-folder QA --tailscale-mode local"
                )
            )

    def test_missing_boot_generates_boot_command(self):
        with (
            patch.object(
                wizard, "inspect_host",
                return_value=self.valid_host(),
            ),
            patch.object(
                wizard, "inspect_boot_readiness",
                return_value={
                    "state": "CONFIGURATION_REQUIRED",
                    "ready": False,
                },
            ),
            patch.object(
                type(privileged_helper.HELPER),
                "is_file",
                return_value=True,
            ),
            patch.object(
                privileged_helper,
                "RECOVERY_PATHS",
                (),
            ),
            patch.object(
                wizard.messagebox, "showerror"
            ) as error,
        ):
            self.app.start_actual_installation()

            error.assert_not_called()

            self.assertTrue(
                self.app.installation_command.endswith(
                    "configure-usb-boot"
                )
            )

    def test_recovery_state_blocks_installation(self):
        with (
            patch.object(
                wizard, "inspect_host",
                return_value=self.valid_host(),
            ),
            patch.object(
                type(privileged_helper.HELPER),
                "is_file",
                return_value=True,
            ),
            patch.object(
                privileged_helper.os.path,
                "lexists",
                return_value=True,
            ),
            patch.object(
                wizard.messagebox, "showerror"
            ) as error,
        ):
            self.app.start_actual_installation()

            error.assert_called_once()

            self.assertFalse(
                hasattr(
                    self.app, "installation_command"
                )
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
