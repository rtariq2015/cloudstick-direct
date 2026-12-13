import shlex
import tkinter as tk
import unittest
from unittest.mock import patch

from wizard import Wizard


class TestCloudGUI(unittest.TestCase):

    def setUp(self):
        self.root = tk.Tk()
        self.app = Wizard(self.root)

    def tearDown(self):
        self.root.destroy()

    def operations(self):
        return [
            shlex.split(command)[5]
            for _, command
            in self.app.cloud_setup_commands()
        ]

    def test_local_only(self):
        self.app.remote.set(False)
        self.app.filen.set(False)

        self.assertEqual(
            self.app.cloud_setup_commands(), []
        )

    def test_tailscale_only(self):
        self.app.remote.set(True)
        self.app.filen.set(False)

        self.assertEqual(
            self.operations(),
            [],
        )

    def test_filen_only(self):
        self.app.remote.set(False)
        self.app.filen.set(True)

        self.assertEqual(
            self.operations(),
            [
                "configure-filen",
                "authenticate-filen",
                "activate-filen",
            ],
        )

    def test_both_services(self):
        self.app.remote.set(True)
        self.app.filen.set(True)

        self.assertEqual(
            self.operations(),
            [
                "configure-filen",
                "authenticate-filen",
                "activate-filen",
            ],
        )

    def test_selected_destination_preserved(self):
        self.app.remote.set(False)
        self.app.filen.set(True)

        expected = self.app.config().destination

        command = (
            self.app.cloud_setup_commands()[0][1]
        )

        self.assertEqual(
            shlex.split(command)[-1],
            expected,
        )

    def test_cloud_window_rendering(self):
        self.app.remote.set(True)
        self.app.filen.set(True)

        with patch("wizard.messagebox.askyesno", return_value=True):
            self.app.show_cloud_setup()
        self.root.update()

        windows = [
            child
            for child in self.root.winfo_children()
            if isinstance(child, tk.Toplevel)
        ]

        self.assertTrue(windows)


if __name__ == "__main__":
    unittest.main(verbosity=2)
