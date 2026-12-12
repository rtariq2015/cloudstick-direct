#!/usr/bin/env python3
"""Administrator operation validation.

No privileged execution is enabled by this module.
"""

import argparse
import os
import stat
from pathlib import Path

TRUSTED_ROOT = Path("/usr/lib/cloudstick-installer")

ALLOWED_OPERATIONS = frozenset({
    "install-dependencies",
    "configure-usb-boot",
    "prepare-device",
    "commission-device",
    "install-tailscale",
    "activate-funnel",
    "authenticate-filen",
    "activate-filen",
    "install-local",
    "install-core",
    "configure-filen",
    "boot-desktop",
    "boot-headless",
})


class AdministratorBlocked(RuntimeError):
    pass


def validate_operation(operation):
    if (
        not isinstance(operation, str)
        or operation not in ALLOWED_OPERATIONS
    ):
        raise AdministratorBlocked(
            "Unsupported administrator operation"
        )

    return operation


def validate_metadata(mode, uid, directory=False):
    if uid != 0:
        raise AdministratorBlocked(
            "Administrator component must be root-owned"
        )

    if mode & 0o022:
        raise AdministratorBlocked(
            "Administrator component is writable by others"
        )

    expected = (
        stat.S_ISDIR if directory
        else stat.S_ISREG
    )

    if not expected(mode):
        raise AdministratorBlocked(
            "Unexpected administrator component type"
        )


def verify_trusted_helper():
    helper = TRUSTED_ROOT / "setup" / "admin_helper.py"

    paths = (
        Path("/"),
        Path("/usr"),
        Path("/usr/lib"),
        TRUSTED_ROOT,
        TRUSTED_ROOT / "setup",
        helper,
    )

    for path in paths:
        try:
            info = path.lstat()
        except OSError as error:
            raise AdministratorBlocked(
                "Trusted administrator helper unavailable"
            ) from error

        validate_metadata(
            info.st_mode,
            info.st_uid,
            directory=(path != helper),
        )

    return helper


def build_request(operation):
    operation = validate_operation(operation)

    return {
        "operation": operation,
        "administrator_required": True,
        "execution_enabled": False,
    }


def self_test():
    for operation in sorted(ALLOWED_OPERATIONS):
        build_request(operation)
        print("PASS: Recognized " + operation)

    for operation in (
        "bash",
        "sudo",
        "rm",
        "../prepare-device",
        "prepare-device; bash",
        "",
        None,
    ):
        try:
            build_request(operation)
        except AdministratorBlocked:
            continue

        raise RuntimeError("Unsafe operation accepted")

    print("PASS: Arbitrary operations rejected")

    validate_metadata(stat.S_IFREG | 0o755, 0)
    validate_metadata(
        stat.S_IFDIR | 0o755, 0, directory=True
    )

    print("PASS: Protected ownership accepted")

    for mode, uid in (
        (stat.S_IFREG | 0o777, 0),
        (stat.S_IFREG | 0o755, 1000),
        (stat.S_IFREG | 0o775, 0),
        (stat.S_IFLNK | 0o777, 0),
    ):
        try:
            validate_metadata(mode, uid)
        except AdministratorBlocked:
            continue

        raise RuntimeError("Unsafe metadata accepted")

    print("PASS: Unsafe ownership and permissions rejected")

    result = build_request("prepare-device")

    if result["execution_enabled"]:
        raise RuntimeError("Unexpected privileged execution")

    print("PASS: Preview does not execute privileged operations")
    print("SUCCESS: Administrator boundary tests passed")


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "action",
        choices=("self-test",),
    )

    parser.parse_args()
    self_test()


if __name__ == "__main__":
    main()
