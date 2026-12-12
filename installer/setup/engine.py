#!/usr/bin/env python3
"""Read-only CloudStick installation planning engine."""

import argparse
import contextlib
import io
import json
import runpy
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
GIB = 1024 ** 3


def assess(status):
    boot = status["boot"]

    checks = {
        "Supported Raspberry Pi": status["supported_hardware"],
        "Supported operating system": status["supported_os"],
        "Required Pi account": status["pi_account_matches"],
        "Maintenance account available":
            status["maintenance_account_absent"],
        "Fresh installation":
            not status["existing_installation_paths"],
        "Required software":
            not status["missing_commands"],
        "Sufficient storage": status["space_eligible"],
        "USB boot configuration":
            boot["readable"] and bool(boot["dwc2_lines"]),
        "Systemd available": status["systemd_running"],
    }

    return {
        "hardware": status["hardware"],
        "checks": checks,
        "available_gib":
            round(status["available_bytes"] / GIB, 2),
        "required_gib":
            round(status["required_bytes"] / GIB, 2),
        "missing_commands": status["missing_commands"],
        "eligible_for_prepare": all(checks.values()),
        "installation_performed": False,
    }


def inspect_host():
    provision = runpy.run_path(
        str(BASE / "provision.py")
    )

    with contextlib.redirect_stdout(io.StringIO()):
        manifest = provision["verify_payload"]()

    status = provision["check_host"](manifest)
    result = assess(status)

    if result["eligible_for_prepare"] != bool(
        provision["ready_for_prepare"](status)
    ):
        raise RuntimeError("Preflight result disagreement")

    return result


def self_test():
    fixture = {
        "hardware": "Synthetic Raspberry Pi Zero 2 W",
        "supported_hardware": True,
        "supported_os": True,
        "pi_account_matches": True,
        "maintenance_account_absent": True,
        "existing_installation_paths": [],
        "missing_commands": [],
        "space_eligible": True,
        "available_bytes": 40 * GIB,
        "required_bytes": 27 * GIB,
        "boot": {
            "readable": True,
            "dwc2_lines": ["dtoverlay=dwc2"],
        },
        "systemd_running": True,
    }

    if not assess(fixture)["eligible_for_prepare"]:
        raise RuntimeError("Valid fixture rejected")

    failures = {
        "supported_hardware": False,
        "supported_os": False,
        "pi_account_matches": False,
        "maintenance_account_absent": False,
        "existing_installation_paths": ["piusb.img"],
        "missing_commands": ["mkfs.fat"],
        "space_eligible": False,
        "systemd_running": False,
        "boot": {
            "readable": False,
            "dwc2_lines": [],
        },
    }

    for key, value in failures.items():
        candidate = dict(fixture)
        candidate[key] = value

        if assess(candidate)["eligible_for_prepare"]:
            raise RuntimeError(f"Unsafe fixture accepted: {key}")

        print(f"PASS: Rejects {key} failure")

    print("PASS: All nine preflight rejection tests")
    print("PASS: Valid synthetic configuration")
    print("PASS: Read-only engine self-test")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "action", choices=("plan", "self-test")
    )
    args = parser.parse_args()

    if args.action == "self-test":
        self_test()
    else:
        print(json.dumps(inspect_host(), indent=2))


if __name__ == "__main__":
    main()
