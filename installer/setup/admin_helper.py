#!/usr/bin/env python3
"""Restricted CloudStick installation helper.

Only read-only provisioning is enabled in this version.
"""

import argparse
import os
import subprocess
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent

sys.path.insert(0, str(BASE))

from provision_bridge import build_command

from admin import AdministratorBlocked


def execute_read_only_plan(folder):
    if os.geteuid() == 0:
        raise AdministratorBlocked(
            "Read-only planning does not require root"
        )

    command = build_command(
        "plan",
        folder=folder,
    )

    environment = {
        "PATH": "/usr/sbin:/usr/bin:/sbin:/bin",
        "LANG": "C.UTF-8",
    }

    result = subprocess.run(
        command,
        env=environment,
        check=True,
        capture_output=True,
        text=True,
        timeout=60,
    )

    return result.stdout


def self_test():
    result = execute_read_only_plan("QA")

    if '"planned_shared_folder": "QA"' not in result:
        raise RuntimeError(
            "Configuration was not passed to provisioner"
        )

    print("PASS: Real provisioning engine executed")

    if "Read-only plan" not in result:
        raise RuntimeError(
            "Read-only confirmation missing"
        )

    print("PASS: Read-only operation confirmed")

    for folder in (
        "../QA",
        "CON",
        "QA\nInjected",
    ):
        try:
            execute_read_only_plan(folder)
        except RuntimeError:
            continue
        raise RuntimeError(
            "Invalid request accepted"
        )

    print("PASS: Invalid configuration rejected")
    print("SUCCESS: Actual provisioning helper integration")
    print("No privileged operations performed")


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "operation",
        choices=("self-test", "plan"),
    )

    parser.add_argument(
        "--shared-folder",
        default="QA",
    )

    args = parser.parse_args()

    if args.operation == "self-test":
        self_test()
    else:
        print(
            execute_read_only_plan(
                args.shared_folder
            ),
            end="",
        )


if __name__ == "__main__":
    main()
