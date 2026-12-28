"""Graphical cloud preferences and restricted command integration."""
import shlex
import tkinter as tk
import unittest
from unittest.mock import patch
import wizard
import privileged_helper
from console_launcher import validate_command

PREFIX = "sudo /usr/bin/python3 -I -B /usr/lib/cloudstick-installer/setup/privileged_helper.py "


class CloudConfigurationTests(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.addCleanup(self.root.destroy)
        self.app = wizard.Wizard(self.root)
        self.app.folder.set("QA")

    def test_private_connection_does_not_include_funnel(self):
        self.app.remote.set(True)
        self.app.filen.set(False)
        self.assertEqual(self.app.cloud_setup_commands(), [])

    def test_public_funnel_separate_selection(self):
        self.app.remote.set(True)
        self.app.filen.set(False)
        commands = self.app.cloud_setup_commands(public_website=True)
        self.assertEqual(len(commands),1)
        self.assertEqual(validate_command(commands[0][1])[-1],"activate-funnel")

    def test_public_without_tailscale_rejected(self):
        self.app.remote.set(False)
        with self.assertRaises(ValueError):
            self.app.cloud_setup_commands(public_website=True)

    def test_filen_independent(self):
        self.app.remote.set(False)
        self.app.filen.set(True)
        self.app.destination.set("/QA-Backup")
        commands=self.app.cloud_setup_commands()
        self.assertEqual([shlex.split(c)[5] for _,c in commands],
                         ["configure-filen","authenticate-filen","activate-filen"])
        self.assertEqual(validate_command(commands[0][1])[-1],"/QA-Backup")

    def test_explicit_mode_commands(self):
        for mode in ("local","connect"):
            command=PREFIX+"install-local --shared-folder QA --tailscale-mode "+mode
            self.assertEqual(validate_command(command)[-2:],["--tailscale-mode",mode])

    def test_invalid_mode_commands(self):
        for suffix in ("--tailscale-mode public","--tailscale-mode local extra",
                       "--other local","--tailscale-mode 'connect; bash'"):
            with self.subTest(suffix=suffix):
                with self.assertRaises(Exception):
                    validate_command(PREFIX+"install-local --shared-folder QA "+suffix)

    def test_filen_rejects_tailscale_arguments(self):
        with self.assertRaises(Exception):
            validate_command(PREFIX+"configure-filen --shared-folder /QA --tailscale-mode local")

    def test_wizard_connect_selection_reaches_real_command(self):
        self.app.remote.set(True)
        checks = {name:True for name in (
            "Supported Raspberry Pi","Supported operating system",
            "Required Pi account","Maintenance account available",
            "Fresh installation","Sufficient storage","Systemd available")}
        with (
            patch.object(wizard,"inspect_host",return_value={"checks":checks}),
            patch.object(wizard,"inspect_boot_readiness",return_value={"state":"READY","ready":True}),
            patch.object(type(privileged_helper.HELPER),"is_file",return_value=True),
            patch.object(privileged_helper,"RECOVERY_PATHS",()),
            patch.object(wizard.messagebox,"showerror") as error,
        ):
            self.app.start_actual_installation()
            error.assert_not_called()
            self.assertEqual(validate_command(self.app.installation_command)[-2:],
                             ["--tailscale-mode","connect"])


if __name__=="__main__":
    unittest.main(verbosity=2)
