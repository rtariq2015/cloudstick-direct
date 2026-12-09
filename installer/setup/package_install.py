#!/usr/bin/env python3
"""Local-console dependency installation candidate."""

import argparse
import os
import runpy
import subprocess
import sys
from pathlib import Path

from engine import inspect_host
from dependencies import inspect_dependencies
from executor import (
    check_authorization,
    dependency_commands,
    InstallationBlocked,
)

BASE = Path(__file__).resolve().parents[1]


def authorized_commands(host, plan, approved):
    check_authorization(host, approved)

    return dependency_commands(
        plan["debian_packages"]
    )


def install_packages():
    host = inspect_host()

    # Reject unsupported or previously installed devices
    # before requesting authorization.
    check_authorization(host, True)

    if os.geteuid() != 0:
        raise InstallationBlocked(
            "Administrator privileges required"
        )

    provision = runpy.run_path(
        str(BASE / "provision.py")
    )

    # Retain original local-console restrictions.
    provision["physical_console"]()
    provision["detached"](allow_no_udc=True)

    plan = inspect_dependencies()

    commands = authorized_commands(
        host, plan, True
    )

    if not commands:
        print("No missing dependencies")
        return

    print("Requested packages:")
    for package in plan["debian_packages"]:
        print(" - " + package)

    consent = input(
        "Type INSTALL-CLOUDSTICK-DEPENDENCIES: "
    ).strip()

    if consent != "INSTALL-CLOUDSTICK-DEPENDENCIES":
        raise InstallationBlocked(
            "Installation not authorized"
        )

    # Recheck the real target after confirmation.
    fresh_host = inspect_host()
    fresh_plan = inspect_dependencies()

    fresh_commands = authorized_commands(
        fresh_host, fresh_plan, True
    )

    if fresh_commands != commands:
        raise InstallationBlocked(
            "Dependency plan changed; review required"
        )

    provision["physical_console"]()
    provision["detached"](allow_no_udc=True)

    env = {
        "PATH": "/usr/sbin:/usr/bin:/sbin:/bin",
        "HOME": "/root",
        "LANG": "C.UTF-8",
    }

    for command in commands:
        subprocess.run(
            command,
            check=True,
            env=env,
            timeout=1800,
        )

    result = inspect_dependencies()

    if result["debian_packages"]:
        raise InstallationBlocked(
            "Some Debian dependencies remain unavailable"
        )

    if result["tailscale_setup_required"]:
        print(
            "Tailscale remains pending separate setup"
        )

    print("PASS: Dependencies installed and verified")


def self_test():
    from workflow import synthetic_host

    host = synthetic_host()

    plan = {
        "tailscale_setup_required": False,
        "debian_packages": ["mtools"],
    }

    commands = authorized_commands(
        host, plan, True
    )

    if commands[-1][-1] != "mtools":
        raise RuntimeError("Incorrect package selection")

    print("PASS: Approved package plan")

    try:
        authorized_commands(host, plan, False)
    except InstallationBlocked:
        print("PASS: Unauthorized operation rejected")
    else:
        raise RuntimeError("Authorization bypass")

    pending = dict(plan)
    pending["tailscale_setup_required"] = True

    commands = authorized_commands(
        host, pending, True
    )

    if commands[-1][-1] != "mtools":
        raise RuntimeError(
            "Ordinary dependency installation blocked"
        )

    if any("tailscale" in c for c in commands):
        raise RuntimeError(
            "Unexpected Tailscale installation"
        )

    print("PASS: Debian dependencies independent of Tailscale")

    actual_host = inspect_host()

    if not actual_host["checks"]["Supported Raspberry Pi"]:
        try:
            authorized_commands(
                actual_host, plan, True
            )
        except InstallationBlocked:
            print("PASS: Actual laptop installation blocked")
        else:
            raise RuntimeError("Unsupported target accepted")

    print("SUCCESS: Package installation planning tests")
    print("No installation commands were executed")


def main():
    parser = argparse.ArgumentParser()

    # Keep real execution inaccessible until the
    # privileged packaging and recovery review is complete.
    parser.add_argument(
        "action", choices=("self-test",)
    )

    parser.parse_args()
    self_test()


if __name__ == "__main__":
    main()
