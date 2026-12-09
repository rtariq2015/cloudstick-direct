#!/usr/bin/env python3
"""Download and verify the pinned native Filen executable."""

import argparse
import subprocess
import tempfile
from pathlib import Path

from filen_install import (
    URL,
    EXPECTED_SIZE,
    VERSION,
    verify_binary,
)


def download_verified(directory):
    directory = Path(directory)

    target = directory / "filen"

    if target.exists() or target.is_symlink():
        raise RuntimeError(
            "Destination already exists"
        )

    command = [
        "/usr/bin/curl",
        "--disable",
        "--fail",
        "--location",
        "--show-error",
        "--silent",
        "--proto", "=https",
        "--proto-redir", "=https",
        "--connect-timeout", "20",
        "--max-time", "300",
        "--max-filesize", str(EXPECTED_SIZE),
        "--output", str(target),
        URL,
    ]

    try:
        subprocess.run(
            command,
            check=True,
            timeout=320,
        )

        verify_binary(target)
        target.chmod(0o600)

        return target

    except BaseException:
        target.unlink(missing_ok=True)
        raise


def integration_test():
    with tempfile.TemporaryDirectory(
        prefix="cloudstick-filen-"
    ) as td:

        print("Downloading Filen " + VERSION)

        path = download_verified(td)

        print("PASS: Official executable downloaded")
        print("PASS: File size verified")
        print("PASS: SHA256 verified")

        try:
            download_verified(td)
        except RuntimeError:
            print("PASS: Existing file protected")
        else:
            raise RuntimeError(
                "Existing destination overwritten"
            )

        verify_binary(path)

        print("PASS: Original executable preserved")

    print("PASS: Temporary download cleaned up")
    print("SUCCESS: Real Filen download integration")
    print("No executable installed or launched")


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
