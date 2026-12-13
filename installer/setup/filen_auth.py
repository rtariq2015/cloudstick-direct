#!/usr/bin/env python3
"""Native Filen authentication integration candidate."""

import argparse
import os
import stat
import tempfile
from pathlib import Path

from filen_service import BINARY, PROFILE, AUTH


class AuthenticationBlocked(RuntimeError):
    pass


def authentication_command():
    return [
        BINARY,
        "--skip-update",
        "--no-log-file",
        "--config-dir",
        PROFILE + "/config",
        "export-auth-config",
        AUTH,
    ]


def verification_command():
    return [
        BINARY,
        "--skip-update",
        "--no-log-file",
        "--no-input",
        "--config-dir",
        PROFILE + "/config",
        "--auth-config-path",
        AUTH,
        "whoami",
    ]


def authentication_environment():
    # Never inherit credentials from the calling
    # terminal or graphical application.
    return {
        "PATH": "/usr/bin:/bin",
        "LANG": "C.UTF-8",
        "HOME": PROFILE + "/home",
        "XDG_CONFIG_HOME": PROFILE + "/config",
        "XDG_CACHE_HOME": PROFILE + "/cache",
        "XDG_DATA_HOME": PROFILE + "/data",
    }


def verify_auth_file(path, expected_uid):
    fd = os.open(
        path,
        os.O_RDONLY
        | os.O_NOFOLLOW
        | os.O_NONBLOCK,
    )

    try:
        info = os.fstat(fd)

        if not stat.S_ISREG(info.st_mode):
            raise AuthenticationBlocked(
                "Invalid authentication file type"
            )

        if info.st_uid != expected_uid:
            raise AuthenticationBlocked(
                "Unexpected authentication file owner"
            )

        if stat.S_IMODE(info.st_mode) != 0o600:
            raise AuthenticationBlocked(
                "Unsafe authentication file permissions"
            )

        if info.st_nlink != 1:
            raise AuthenticationBlocked(
                "Unexpected authentication file links"
            )

        if info.st_size == 0:
            raise AuthenticationBlocked(
                "Empty authentication configuration"
            )

    finally:
        os.close(fd)

    return True


def self_test():
    command = authentication_command()

    assert "export-auth-config" in command
    assert AUTH in command
    assert "--yes" not in command

    print("PASS: Native authentication command")

    for option in (
        "--email",
        "--password",
        "--two-factor-code",
    ):
        assert option not in command

    print("PASS: No credentials passed as arguments")

    env = authentication_environment()

    assert not any(
        name.startswith("FILEN")
        for name in env
    )

    print("PASS: No inherited credential variables")

    command = verification_command()

    assert "--no-input" in command
    assert "--auth-config-path" in command
    assert "whoami" in command

    print("PASS: Noninteractive identity verification command")

    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        path = root / "synthetic-auth"

        path.write_bytes(
            b"synthetic-test-data-not-real-credentials"
        )
        path.chmod(0o600)

        assert verify_auth_file(
            path, os.geteuid()
        )

        print("PASS: Private authentication file accepted")

        path.chmod(0o644)

        try:
            verify_auth_file(
                path, os.geteuid()
            )
        except AuthenticationBlocked:
            print("PASS: Publicly readable file rejected")
        else:
            raise RuntimeError(
                "Unsafe authentication file accepted"
            )

        path.chmod(0o600)

        try:
            verify_auth_file(
                path, os.geteuid() + 1
            )
        except AuthenticationBlocked:
            print("PASS: Incorrect ownership rejected")
        else:
            raise RuntimeError(
                "Incorrect ownership accepted"
            )

        link = root / "unsafe-link"
        link.symlink_to(path)

        try:
            verify_auth_file(
                link, os.geteuid()
            )
        except OSError:
            print("PASS: Symbolic link rejected")
        else:
            raise RuntimeError("Unsafe link accepted")

        path.write_bytes(b"")

        try:
            verify_auth_file(
                path, os.geteuid()
            )
        except AuthenticationBlocked:
            print("PASS: Empty authentication file rejected")
        else:
            raise RuntimeError(
                "Empty authentication file accepted"
            )

    print("SUCCESS: Filen authentication integration tests")
    print("No account accessed or credentials collected")


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "action", choices=("self-test",)
    )

    parser.parse_args()
    self_test()


if __name__ == "__main__":
    main()
