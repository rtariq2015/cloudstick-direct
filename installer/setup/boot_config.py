#!/usr/bin/env python3
"""Conservative Raspberry Pi USB boot configuration planner."""

import argparse
import re


class BootConfigurationBlocked(RuntimeError):
    pass


def configure_text(original):
    if not isinstance(original, str):
        raise BootConfigurationBlocked(
            "Invalid boot configuration"
        )

    if "\x00" in original:
        raise BootConfigurationBlocked(
            "Invalid boot configuration content"
        )

    active = []

    for line in original.splitlines():
        if re.match(
            r"^\s*dtoverlay\s*=\s*dwc2(?:,|\s*$)",
            line
        ):
            active.append(line.strip())

    if active:
        raise BootConfigurationBlocked(
            "Existing dwc2 configuration requires review"
        )

    if re.search(
        r"^\s*include\s+",
        original,
        re.MULTILINE
    ):
        raise BootConfigurationBlocked(
            "Included boot configuration requires review"
        )

    result = original

    if result and not result.endswith("\n"):
        result += "\n"

    result += (
        "\n# CloudStick Direct USB gadget\n"
        "[all]\n"
        "dtoverlay=dwc2\n"
    )

    return {
        "original": original,
        "proposed": result,
        "changed": True,
        "reboot_required": True,
        "installation_performed": False,
    }


def self_test():
    original = (
        "# Raspberry Pi boot configuration\n"
        "arm_64bit=1\n"
        "[pi4]\n"
        "max_framebuffers=2\n"
    )

    result = configure_text(original)

    assert result["proposed"].startswith(original)
    print("PASS: Original configuration preserved")

    assert result["proposed"].endswith(
        "[all]\ndtoverlay=dwc2\n"
    )
    print("PASS: USB overlay added under global section")

    assert result["reboot_required"]
    print("PASS: Reboot requirement detected")

    result = configure_text("arm_64bit=1")
    assert result["proposed"].startswith(
        "arm_64bit=1\n"
    )
    print("PASS: Missing final newline handled")

    result = configure_text(
        "# dtoverlay=dwc2\n"
    )
    assert result["changed"]
    print("PASS: Commented overlay handled")

    for original in (
        "dtoverlay=dwc2\n",
        "dtoverlay=dwc2,dr_mode=host\n",
        "[pi4]\ndtoverlay=dwc2\n",
        "include custom.txt\n",
        "invalid\x00content",
    ):
        try:
            configure_text(original)
        except BootConfigurationBlocked:
            print("PASS: Ambiguous configuration blocked")
        else:
            raise RuntimeError(
                "Unsafe configuration accepted"
            )

    print("SUCCESS: USB boot configuration tests")
    print("No boot files were modified")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "action", choices=("self-test",)
    )
    parser.parse_args()
    self_test()


if __name__ == "__main__":
    main()
