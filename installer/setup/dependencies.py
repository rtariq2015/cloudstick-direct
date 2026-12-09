#!/usr/bin/env python3
"""CloudStick dependency inspection and installation planning."""

import argparse
import json
import subprocess

from engine import inspect_host

COMMAND_PACKAGES = {
    "python3": "python3",
    "mkfs.fat": "dosfstools",
    "fsck.fat": "dosfstools",
    "mmd": "mtools",
    "mdir": "mtools",
    "modinfo": "kmod",
    "modprobe": "kmod",
    "mount": "mount",
    "umount": "mount",
    "losetup": "mount",
    "findmnt": "util-linux",
    "flock": "util-linux",
    "systemctl": "systemd",
    "systemd-tmpfiles": "systemd",
    "systemd-analyze": "systemd",
    "nmcli": "network-manager",
    "curl": "curl",
    "tailscale": "tailscale",
    "zstd": "zstd",
    "useradd": "passwd",
    "ps": "procps",
}

REQUIRED_PACKAGES = tuple(sorted(
    set(COMMAND_PACKAGES.values()) |
    {
        "openssh-client",
        "python3-requests",
        "rsync",
        "ca-certificates",
        "gpg",
    }
))


def package_installed(name):
    result = subprocess.run(
        [
            "/usr/bin/dpkg-query",
            "-W",
            "-f=${Status}",
            name,
        ],
        capture_output=True,
        text=True,
        timeout=10,
    )

    return (
        result.returncode == 0
        and result.stdout.strip() == "install ok installed"
    )


def build_plan(missing_commands, installed):
    unknown = sorted(
        set(missing_commands) - set(COMMAND_PACKAGES)
    )

    if unknown:
        raise ValueError(
            "Unknown required commands: " + ", ".join(unknown)
        )

    missing = sorted(
        set(REQUIRED_PACKAGES) - set(installed)
    )

    command_packages = {
        COMMAND_PACKAGES[command]
        for command in missing_commands
    }

    packages = sorted(
        set(missing) | command_packages
    )

    return {
        "required_packages": list(REQUIRED_PACKAGES),
        "missing_packages": packages,
        "debian_packages": [
            p for p in packages if p != "tailscale"
        ],
        "tailscale_setup_required": "tailscale" in packages,
        "missing_commands": sorted(set(missing_commands)),
        "changes_performed": False,
    }


def inspect_dependencies():
    host = inspect_host()

    installed = [
        package for package in REQUIRED_PACKAGES
        if package_installed(package)
    ]

    plan = build_plan(
        host["missing_commands"],
        installed,
    )

    plan["supported_hardware"] = host["checks"][
        "Supported Raspberry Pi"
    ]

    plan["supported_os"] = host["checks"][
        "Supported operating system"
    ]

    plan["execution_enabled"] = False

    return plan


def self_test():
    installed = set(REQUIRED_PACKAGES)

    result = build_plan(
        ["mmd", "mdir"],
        installed - {"mtools"},
    )

    if result["missing_packages"] != ["mtools"]:
        raise RuntimeError("Package deduplication failed")

    print("PASS: Two missing commands map to one package")

    result = build_plan(
        ["tailscale"],
        installed - {"tailscale"},
    )

    if not result["tailscale_setup_required"]:
        raise RuntimeError("Tailscale separation failed")

    if "tailscale" in result["debian_packages"]:
        raise RuntimeError("Tailscale incorrectly grouped")

    print("PASS: Tailscale setup separated")

    result = build_plan([], installed)

    if result["missing_packages"]:
        raise RuntimeError("Unexpected missing packages")

    print("PASS: Complete dependency set accepted")

    try:
        build_plan(["unknown-command"], installed)
    except ValueError:
        print("PASS: Unknown commands rejected")
    else:
        raise RuntimeError("Unknown command accepted")

    result = build_plan([], installed - {"rsync"})

    if result["missing_packages"] != ["rsync"]:
        raise RuntimeError("Package-only detection failed")

    print("PASS: Missing supporting packages detected")
    print("SUCCESS: Dependency manager tests passed")


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "action",
        choices=("plan", "self-test"),
    )

    args = parser.parse_args()

    if args.action == "self-test":
        self_test()
    else:
        print(json.dumps(
            inspect_dependencies(),
            indent=2,
        ))


if __name__ == "__main__":
    main()
