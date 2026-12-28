import runpy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

PROVISION = (
    Path(__file__).resolve().parents[1]
    / "provision.py"
)

MODULE = runpy.run_path(str(PROVISION))
GLOBALS = MODULE["boot_status"].__globals__


class TestProvisionBoot(unittest.TestCase):

    def assess(self, original):
        with tempfile.TemporaryDirectory() as td:
            fixture = Path(td) / "config.txt"
            fixture.write_text(original)

            with patch.dict(
                GLOBALS, {"Path": lambda _: fixture}
            ):
                return MODULE["boot_status"]()

    def test_valid_global_overlay(self):
        result = self.assess(
            "[all]\ndtoverlay=dwc2\n"
        )
        self.assertTrue(result["readable"])
        self.assertTrue(result["dwc2_lines"])

    def test_explicit_peripheral_mode(self):
        result = self.assess(
            "[all]\ndtoverlay=dwc2,dr_mode=peripheral\n"
        )
        self.assertTrue(result["dwc2_lines"])

    def test_host_mode_blocked(self):
        result = self.assess(
            "dtoverlay=dwc2,dr_mode=host\n"
        )
        self.assertFalse(result["dwc2_lines"])

    def test_duplicate_overlay_blocked(self):
        result = self.assess(
            "dtoverlay=dwc2\n"
            "dtoverlay=dwc2\n"
        )
        self.assertFalse(result["dwc2_lines"])

    def test_conditional_overlay_blocked(self):
        result = self.assess(
            "[pi4]\ndtoverlay=dwc2\n"
        )
        self.assertFalse(result["dwc2_lines"])

    def test_included_configuration_blocked(self):
        result = self.assess(
            "include custom.txt\n"
            "dtoverlay=dwc2\n"
        )
        self.assertFalse(result["dwc2_lines"])

    def test_missing_overlay_blocked(self):
        result = self.assess(
            "arm_64bit=1\n"
        )
        self.assertFalse(result["dwc2_lines"])

    def test_commented_overlay_blocked(self):
        result = self.assess(
            "# dtoverlay=dwc2\n"
        )
        self.assertFalse(result["dwc2_lines"])

    def test_invalid_content_blocked(self):
        result = self.assess(
            "dtoverlay=dwc2\n\x00"
        )
        self.assertFalse(result["dwc2_lines"])

    def test_missing_boot_file(self):
        with tempfile.TemporaryDirectory() as td:
            fixture = Path(td) / "missing.txt"

            with patch.dict(
                GLOBALS, {"Path": lambda _: fixture}
            ):
                result = MODULE["boot_status"]()

        self.assertFalse(result["readable"])
        self.assertFalse(result["dwc2_lines"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
