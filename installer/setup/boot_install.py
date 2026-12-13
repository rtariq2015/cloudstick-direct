#!/usr/bin/env python3
"""Protected Raspberry Pi boot configuration candidate."""

import difflib
import os
import runpy
import stat
import subprocess
import sys
from pathlib import Path

from boot_writer import (
    read_regular,
    write_configuration,
)

from boot_readiness import assess_boot_configuration
from engine import inspect_host
from executor import check_authorization

TRUSTED_ROOT = Path("/usr/lib/cloudstick-installer")
BOOT = Path("/boot/firmware")

ENVIRONMENT = {
    "PATH": "/usr/sbin:/usr/bin:/sbin:/bin",
    "HOME": "/root",
    "LANG": "C.UTF-8",
}


class BootInstallBlocked(RuntimeError):
    pass


def verify_boot_mount():
    for path in (
        Path("/"),
        Path("/boot"),
        BOOT,
    ):
        info = path.lstat()

        if (
            not stat.S_ISDIR(info.st_mode)
            or info.st_uid != 0
            or info.st_mode & 0o022
        ):
            raise BootInstallBlocked(
                "Unsafe boot directory permissions"
            )

    result = subprocess.run(
        [
            "/usr/bin/findmnt",
            "--noheadings",
            "--raw",
            "--mountpoint",
            str(BOOT),
            "--output",
            "FSTYPE,OPTIONS",
        ],
        capture_output=True,
        text=True,
        check=True,
        timeout=10,
        env=ENVIRONMENT,
    )

    fields = result.stdout.strip().split()

    if len(fields) != 2:
        raise BootInstallBlocked(
            "Boot mount could not be verified"
        )

    filesystem, options = fields

    if filesystem != "vfat":
        raise BootInstallBlocked(
            "Expected Raspberry Pi FAT boot partition"
        )

    if "rw" not in options.split(","):
        raise BootInstallBlocked(
            "Boot partition is not writable"
        )


def configuration_proposal(original):
    result = assess_boot_configuration(
        original.decode("utf-8"),
        False,
    )

    if result["state"] != "CONFIGURATION_REQUIRED":
        raise BootInstallBlocked(
            "Boot modification not permitted: "
            + result["state"]
        )

    return result["proposed"]


def require_unused_gadget():
    if Path("/sys/module/g_mass_storage").exists():
        raise BootInstallBlocked(
            "Existing USB gadget protected"
        )


def configure_boot():
    if os.geteuid() != 0:
        raise BootInstallBlocked(
            "Administrator authorization required"
        )

    if not sys.flags.isolated:
        raise BootInstallBlocked(
            "Isolated Python execution required"
        )

    if Path(__file__).resolve().parent != (
        TRUSTED_ROOT / "setup"
    ):
        raise BootInstallBlocked(
            "Trusted installation directory required"
        )

    check_authorization(inspect_host(), True)

    provision = runpy.run_path(
        str(TRUSTED_ROOT / "provision.py")
    )

    provision["physical_console"]()
    provision["detached"](allow_no_udc=True)

    require_unused_gadget()
    verify_boot_mount()

    target = BOOT / "config.txt"
    backup = BOOT / "config.txt.cloudstick-original"

    if os.path.lexists(backup):
        raise BootInstallBlocked(
            "Existing boot backup protected"
        )

    original, metadata = read_regular(target)

    proposed = configuration_proposal(original)

    print("Proposed boot configuration changes:")

    for line in difflib.unified_diff(
        original.decode("utf-8").splitlines(),
        proposed.splitlines(),
        fromfile="Original config.txt",
        tofile="Proposed config.txt",
        lineterm="",
    ):
        print(line)

    print()
    print("Original boot configuration will be preserved.")
    print("A manual reboot will be required.")

    consent = input(
        "Type CONFIGURE-CLOUDSTICK-BOOT: "
    ).strip()

    if consent != "CONFIGURE-CLOUDSTICK-BOOT":
        raise BootInstallBlocked(
            "Boot modification not authorized"
        )

    check_authorization(inspect_host(), True)

    provision["physical_console"]()
    provision["detached"](allow_no_udc=True)

    require_unused_gadget()
    verify_boot_mount()

    current, current_info = read_regular(target)

    if (
        current != original
        or current_info.st_ino != metadata.st_ino
        or current_info.st_dev != metadata.st_dev
    ):
        raise BootInstallBlocked(
            "Boot configuration changed"
        )

    result = write_configuration(
        BOOT,
        expected_original=original,
    )

    print("PASS: Boot configuration updated")
    print("Original SHA256:", result["original_sha256"])
    print("Updated SHA256:", result["updated_sha256"])
    print("Original backup:", backup)
    print("REBOOT REQUIRED")
    print("No automatic reboot performed")
