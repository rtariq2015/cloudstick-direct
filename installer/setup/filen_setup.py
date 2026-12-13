#!/usr/bin/env python3
"""Integrated Filen installation staging.

Tests use disposable directories.
Production activation is not enabled.
"""

import argparse
import os
import tempfile
from pathlib import Path

from filen_download import download_verified
from filen_deploy import deploy_binary
from filen_install import verify_binary
from filen_profile import create_profile
from filen_service import (
    render_service,
    validate_destination,
)
from filen_auth import (
    authentication_command,
    verification_command,
)


def stage_filen(root, destination):
    root = Path(root)

    destination = validate_destination(destination)

    # Require a private, empty staging directory.
    from filen_profile import check_private_directory

    check_private_directory(root)

    if any(root.iterdir()):
        raise RuntimeError(
            "Existing staging contents protected"
        )

    download = root / "download"
    binary_dir = root / "binary"
    profile_root = root / "cloudstick-filen"

    download.mkdir(mode=0o700)
    binary_dir.mkdir(mode=0o700)

    source = download_verified(download)

    print("PASS: Official Filen downloaded")

    binary = deploy_binary(
        source,
        binary_dir,
    )

    verify_binary(binary)

    print("PASS: Verified executable deployed")

    profile = create_profile(profile_root)

    print("PASS: Persistent profile created")

    service = render_service(destination)

    service_path = root / "cloudstick-filen-usb.service"

    fd = os.open(
        service_path,
        os.O_WRONLY
        | os.O_CREAT
        | os.O_EXCL
        | os.O_NOFOLLOW,
        0o600,
    )

    with os.fdopen(fd, "w") as handle:
        handle.write(service)
        handle.flush()
        os.fsync(handle.fileno())

    print("PASS: Backup service configuration created")

    source.unlink()

    download.rmdir()

    print("PASS: Redundant download removed")

    return {
        "binary": binary,
        "profile": profile,
        "service": service_path,
        "destination": destination,
        "authentication_command":
            authentication_command(),
        "verification_command":
            verification_command(),
        "authenticated": False,
        "service_activated": False,
    }


def integration_test():
    with tempfile.TemporaryDirectory(
        prefix="cloudstick-filen-setup-"
    ) as td:

        root = Path(td)

        result = stage_filen(
            root,
            "/CloudStick-Test-Backup",
        )

        verify_binary(result["binary"])

        assert result["binary"].is_file()

        assert result["profile"]["root"].is_dir()

        assert not result["profile"]["auth"].exists()

        assert result["service"].is_file()

        service = result["service"].read_text()

        assert (
            "/mnt/cloudstick_ro:localBackup:"
            "/CloudStick-Test-Backup"
        ) in service

        assert not result["authenticated"]
        assert not result["service_activated"]

        print("PASS: Integrated installation files verified")

        try:
            stage_filen(
                root,
                "/CloudStick-Test-Backup",
            )
        except RuntimeError as error:
            if str(error) != (
                "Existing staging contents protected"
            ):
                raise
            print("PASS: Repeated installation blocked")
        else:
            raise RuntimeError(
                "Existing installation accepted"
            )

        verify_binary(result["binary"])

        print("PASS: Existing executable preserved")
        print("PASS: No credentials created")
        print("PASS: No services activated")

    print("PASS: Temporary installation cleaned up")
    print("SUCCESS: Integrated Filen staging test")


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "action",
        choices=("integration-test",),
    )

    parser.parse_args()

    integration_test()


if __name__ == "__main__":
    main()
