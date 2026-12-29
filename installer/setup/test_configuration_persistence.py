import json
import tempfile
import tkinter as tk
import unittest

from pathlib import Path
from unittest.mock import patch

import wizard


class TestConfigurationPersistence(unittest.TestCase):

    def test_round_trip(self):
        original = wizard.Configuration(
            device="CloudStick-03",
            folder="Reports",
            remote=True,
            filen=True,
            destination="/CloudStick-03-Backup",
        )

        restored = wizard.parse_configuration(
            json.loads(json.dumps(
                wizard.configuration_document(original)
            ))
        )

        self.assertEqual(original, restored)

    def test_credentials_rejected(self):
        document = wizard.configuration_document(
            wizard.Configuration()
        )

        document["configuration"]["password"] = (
            "synthetic-test"
        )

        with self.assertRaises(ValueError):
            wizard.parse_configuration(document)

    def test_invalid_cloud_types_rejected(self):
        document = wizard.configuration_document(
            wizard.Configuration()
        )

        document["configuration"]["remote"] = "true"

        with self.assertRaises(ValueError):
            wizard.parse_configuration(document)

    def test_invalid_version_rejected(self):
        document = wizard.configuration_document(
            wizard.Configuration()
        )

        document["version"] = 99

        with self.assertRaises(ValueError):
            wizard.parse_configuration(document)

    def test_actual_gui_save_and_load(self):
        root = tk.Tk()
        self.addCleanup(root.destroy)

        app = wizard.Wizard(root)

        app.folder.set("Reports")
        app.remote.set(True)

        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "setup.json"

            with (
                patch.object(
                    wizard.filedialog,
                    "asksaveasfilename",
                    return_value=str(path),
                ),
                patch.object(
                    wizard.messagebox, "showinfo"
                ),
                patch.object(
                    wizard.messagebox, "showerror"
                ) as error,
            ):
                app.save_configuration()
                error.assert_not_called()

            self.assertTrue(path.is_file())

            self.assertEqual(
                path.stat().st_mode & 0o777,
                0o600,
            )

            app.folder.set("QA")
            app.remote.set(False)

            with (
                patch.object(
                    wizard.filedialog,
                    "askopenfilename",
                    return_value=str(path),
                ),
                patch.object(
                    wizard.messagebox, "showinfo"
                ),
                patch.object(
                    wizard.messagebox, "showerror"
                ) as error,
            ):
                app.load_configuration()
                error.assert_not_called()

            self.assertEqual(
                app.folder.get(), "Reports"
            )

            self.assertTrue(app.remote.get())

    def test_existing_configuration_preserved(self):
        root = tk.Tk()
        self.addCleanup(root.destroy)

        app = wizard.Wizard(root)

        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "setup.json"
            path.write_text("existing configuration")

            with (
                patch.object(
                    wizard.filedialog,
                    "asksaveasfilename",
                    return_value=str(path),
                ),
                patch.object(
                    wizard.messagebox, "showerror"
                ) as error,
            ):
                app.save_configuration()
                error.assert_called_once()

            self.assertEqual(
                path.read_text(),
                "existing configuration",
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
