import unittest
from unittest.mock import patch
import tkinter as tk
import wizard
import boot_mode
from console_launcher import validate_command


class ModeTests(unittest.TestCase):
    def test_default_preserves(self):
        self.assertEqual(wizard.Configuration().operating_mode,"preserve")

    def test_all_modes_round_trip(self):
        for mode in ("preserve","desktop","headless"):
            c=wizard.Configuration(operating_mode=mode)
            self.assertEqual(wizard.parse_configuration(wizard.configuration_document(c)),c)

    def test_legacy_configuration_preserves(self):
        d=wizard.configuration_document(wizard.Configuration())
        d["version"]=1
        del d["configuration"]["operating_mode"]
        self.assertEqual(wizard.parse_configuration(d).operating_mode,"preserve")

    def test_invalid_mode_rejected(self):
        with self.assertRaises(ValueError):
            wizard.validate(wizard.Configuration(operating_mode="reboot"))

    def test_headless_target(self):
        with patch("boot_mode.systemctl",return_value="graphical.target") as ctl:
            self.assertEqual(boot_mode.assess("headless"),
                             ("graphical.target","multi-user.target"))
            ctl.assert_called_once_with("get-default")

    def test_existing_desktop_target(self):
        with patch("boot_mode.systemctl",side_effect=["multi-user.target","loaded"]):
            self.assertEqual(boot_mode.assess("desktop"),
                             ("multi-user.target","graphical.target"))

    def test_missing_desktop_blocked(self):
        with patch("boot_mode.systemctl",side_effect=["multi-user.target","not-found"]):
            with self.assertRaises(boot_mode.ModeBlocked):
                boot_mode.assess("desktop")

    def test_unknown_target_blocked(self):
        with patch("boot_mode.systemctl",return_value="rescue.target"):
            with self.assertRaises(boot_mode.ModeBlocked):
                boot_mode.assess("headless")

    def test_unprivileged_configuration_blocked(self):
        with patch("boot_mode.os.geteuid",return_value=1000), \
             patch("boot_mode.systemctl") as ctl:
            with self.assertRaises(boot_mode.ModeBlocked):
                boot_mode.configure("headless")
            ctl.assert_not_called()

    def test_gui_commands_are_separate(self):
        root=tk.Tk()
        self.addCleanup(root.destroy)
        app=wizard.Wizard(root)
        self.assertIsNone(app.boot_mode_command())
        for mode in ("desktop","headless"):
            app.operating_mode.set(mode)
            self.assertEqual(app.config().operating_mode,mode)
            self.assertEqual(validate_command(app.boot_mode_command())[-1],"boot-"+mode)
            with self.assertRaises(Exception):
                validate_command(app.boot_mode_command()+" extra")


if __name__=="__main__":
    unittest.main(verbosity=2)
