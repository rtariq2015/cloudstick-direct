#!/usr/bin/env python3
"""Controlled provisioning command construction.

Development candidate. Privileged execution is disabled.
"""

import argparse
import json
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]

sys.path.insert(0, str(BASE))

from provision import (
    shared_folder_value,
    origin_value,
    DEFAULT_ORIGIN,
)


class ProvisioningBlocked(RuntimeError):
    pass


def build_command(
    action,
    folder=None,
    origin=None,
    network_maintenance=False,
):
    if action not in ("plan", "prepare", "commission"):
        raise ProvisioningBlocked(
            "Unsupported provisioning operation"
        )

    if type(network_maintenance) is not bool:
        raise ProvisioningBlocked(
            "Invalid network maintenance setting"
        )

    command = [
        "/usr/bin/python3",
        "-I",
        "-B",
        str(BASE / "provision.py"),
        action,
    ]

    if action == "commission":
        if folder is not None or origin is not None:
            raise ProvisioningBlocked(
                "Prepared configuration cannot change "
                "during commissioning"
            )

        if network_maintenance:
            command.append("--network-maintenance")

    else:
        if network_maintenance:
            raise ProvisioningBlocked(
                "Network maintenance requires commissioning"
            )

        folder = shared_folder_value(
            folder if folder is not None else "qualification"
        )

        origin = origin_value(
            origin if origin is not None else DEFAULT_ORIGIN
        )

        command.extend([
            "--shared-folder", folder,
            "--origin", origin,
        ])

    return command


def self_test():
    command = build_command("plan", folder="QA")

    assert "--shared-folder" in command
    assert "QA" in command
    print("PASS: Read-only planning command")

    command = build_command("prepare", folder="QA")

    assert command[4] == "prepare"
    assert "QA" in command
    print("PASS: Real preparation command constructed")

    command = build_command("commission")

    assert command[4] == "commission"
    assert "--shared-folder" not in command
    print("PASS: Prepared configuration preserved")

    command = build_command(
        "commission", network_maintenance=True
    )

    assert "--network-maintenance" in command
    print("PASS: Explicit network maintenance option")

    invalid = [
        {"action": "bash"},
        {"action": "prepare", "folder": "../QA"},
        {"action": "prepare", "folder": "CON"},
        {"action": "prepare", "origin": "http://invalid"},
        {"action": "commission", "folder": "QA"},
        {"action": "commission", "origin": DEFAULT_ORIGIN},
        {"action": "plan", "network_maintenance": True},
    ]

    for settings in invalid:
        try:
            build_command(**settings)
        except RuntimeError:
            continue
        raise RuntimeError(
            "Unsafe provisioning request accepted"
        )

    print("PASS: All seven invalid requests rejected")
    print("SUCCESS: Provisioning bridge tests")
    print("No provisioning commands executed")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "action", choices=("self-test", "preview")
    )
    args = parser.parse_args()

    if args.action == "self-test":
        self_test()
    else:
        print(json.dumps({
            "prepare": build_command(
                "prepare", folder="QA"
            ),
            "commission": build_command("commission"),
            "execution_enabled": False,
        }, indent=2))


if __name__ == "__main__":
    main()
