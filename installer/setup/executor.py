#!/usr/bin/env python3
"""Protected dependency execution candidate.

Only simulated execution is available at this stage.
"""

import argparse
from dependencies import REQUIRED_PACKAGES


class InstallationBlocked(RuntimeError):
    pass


def check_authorization(host, approved):
    checks = host["checks"]

    required = (
        "Supported Raspberry Pi",
        "Supported operating system",
        "Required Pi account",
        "Maintenance account available",
        "Fresh installation",
        "Sufficient storage",
        "Systemd available",
    )

    for name in required:
        if checks.get(name) is not True:
            raise InstallationBlocked(
                "Installation blocked: " + name
            )

    if approved is not True:
        raise InstallationBlocked(
            "Owner authorization required"
        )


def dependency_commands(packages):
    allowed = set(REQUIRED_PACKAGES) - {"tailscale"}

    if any(p not in allowed for p in packages):
        raise InstallationBlocked(
            "Unapproved package requested"
        )

    packages = sorted(set(packages))

    if not packages:
        return []

    return [
        ["/usr/bin/apt-get", "update"],
        [
            "/usr/bin/apt-get",
            "install",
            "--no-install-recommends",
            "--no-remove",
            "--yes",
            *packages,
        ],
    ]


def simulate_install(host, packages, approved):
    check_authorization(host, approved)

    commands = dependency_commands(packages)

    return {
        "mode": "SIMULATION",
        "commands": commands,
        "executed": False,
        "installation_performed": False,
    }


def self_test():
    host = {
        "checks": {
            "Supported Raspberry Pi": True,
            "Supported operating system": True,
            "Required Pi account": True,
            "Maintenance account available": True,
            "Fresh installation": True,
            "Sufficient storage": True,
            "Systemd available": True,
        }
    }

    result = simulate_install(
        host, ["mtools", "mtools"], True
    )

    if result["commands"][-1].count("mtools") != 1:
        raise RuntimeError("Duplicate package detected")

    print("PASS: Package command construction")

    for name in host["checks"]:
        candidate = {
            "checks": dict(host["checks"])
        }
        candidate["checks"][name] = False

        try:
            simulate_install(
                candidate, ["mtools"], True
            )
        except InstallationBlocked:
            print("PASS: Blocks " + name)
        else:
            raise RuntimeError(
                "Unsafe installation permitted"
            )

    try:
        simulate_install(host, ["mtools"], False)
    except InstallationBlocked:
        print("PASS: Owner authorization required")
    else:
        raise RuntimeError("Authorization bypass")

    for package in (
        "unknown-package",
        "tailscale",
        "--allow-unauthenticated",
        "mtools; echo unsafe",
    ):
        try:
            dependency_commands([package])
        except InstallationBlocked:
            print("PASS: Unapproved package rejected")
        else:
            raise RuntimeError("Unsafe package accepted")

    if dependency_commands([]):
        raise RuntimeError("Unexpected commands")

    print("PASS: Empty installation plan")

    if result["executed"]:
        raise RuntimeError("Simulation executed commands")

    print("PASS: No actual commands executed")
    print("SUCCESS: Protected executor tests passed")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "action", choices=("self-test",)
    )
    parser.parse_args()
    self_test()


if __name__ == "__main__":
    main()
