#!/usr/bin/env python3
"""Read-only USB boot readiness assessment."""

import json
import re
import unittest
from pathlib import Path

from boot_config import configure_text


def assess_boot_configuration(
    original,
    controller_available,
):
    if not isinstance(original, str):
        raise ValueError("Invalid boot configuration")

    if type(controller_available) is not bool:
        raise ValueError("Invalid controller status")

    if "\x00" in original:
        return {
            "state": "REVIEW_REQUIRED",
            "ready": False,
        }

    if re.search(
        r"^\s*include\s+",
        original,
        re.MULTILINE,
    ):
        return {
            "state": "REVIEW_REQUIRED",
            "ready": False,
        }

    section = "all"
    overlays = []

    for line in original.splitlines():
        line = line.strip()

        if not line or line.startswith("#"):
            continue

        if line.startswith("[") and line.endswith("]"):
            section = line[1:-1].lower()
            continue

        if re.match(
            r"^dtoverlay\s*=\s*dwc2(?:,|\s*$)",
            line,
        ):
            overlays.append((section, line))

    if not overlays:
        proposal = configure_text(original)

        return {
            "state": "CONFIGURATION_REQUIRED",
            "ready": False,
            "proposed": proposal["proposed"],
        }

    if len(overlays) != 1:
        return {
            "state": "REVIEW_REQUIRED",
            "ready": False,
        }

    section, overlay = overlays[0]

    if section != "all" or overlay not in (
        "dtoverlay=dwc2",
        "dtoverlay=dwc2,dr_mode=peripheral",
    ):
        return {
            "state": "REVIEW_REQUIRED",
            "ready": False,
        }

    if not controller_available:
        return {
            "state": "CONTROLLER_NOT_READY",
            "ready": False,
        }

    return {
        "state": "READY",
        "ready": True,
    }


def inspect_boot_readiness():
    path = Path("/boot/firmware/config.txt")

    try:
        original = path.read_text()
    except OSError:
        return {
            "state": "CONFIGURATION_UNAVAILABLE",
            "ready": False,
        }

    controllers = list(
        Path("/sys/class/udc").glob("*/state")
    )

    result = assess_boot_configuration(
        original,
        bool(controllers),
    )

    # Do not expose full boot configuration in
    # routine diagnostic output.
    result.pop("proposed", None)

    return result


class TestBootReadiness(unittest.TestCase):

    def test_missing_configuration(self):
        result = assess_boot_configuration(
            "arm_64bit=1\n", False
        )

        self.assertEqual(
            result["state"],
            "CONFIGURATION_REQUIRED",
        )

        self.assertFalse(result["ready"])

    def test_controller_unavailable(self):
        result = assess_boot_configuration(
            "[all]\ndtoverlay=dwc2\n",
            False,
        )

        self.assertEqual(
            result["state"],
            "CONTROLLER_NOT_READY",
        )

    def test_ready_controller(self):
        result = assess_boot_configuration(
            "[all]\ndtoverlay=dwc2\n",
            True,
        )

        self.assertTrue(result["ready"])

    def test_host_mode_rejected(self):
        result = assess_boot_configuration(
            "dtoverlay=dwc2,dr_mode=host\n",
            True,
        )

        self.assertFalse(result["ready"])

    def test_conditional_overlay_rejected(self):
        result = assess_boot_configuration(
            "[pi4]\ndtoverlay=dwc2\n",
            True,
        )

        self.assertFalse(result["ready"])

    def test_duplicate_overlay_rejected(self):
        result = assess_boot_configuration(
            "dtoverlay=dwc2\n"
            "dtoverlay=dwc2\n",
            True,
        )

        self.assertFalse(result["ready"])

    def test_included_configuration_rejected(self):
        result = assess_boot_configuration(
            "include custom.txt\n",
            True,
        )

        self.assertFalse(result["ready"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
