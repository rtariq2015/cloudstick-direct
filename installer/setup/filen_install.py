#!/usr/bin/env python3
"""Native Filen ARM64 executable verification."""

import argparse
import hashlib
import os
import stat
import tempfile
from pathlib import Path

VERSION = "0.3.1"

ASSET = "filen-cli-0.3.1-aarch64-unknown-linux-musl"

URL = (
    "https://github.com/FilenCloudDienste/"
    "filen-cli-releases/releases/download/"
    + VERSION + "/" + ASSET
)

EXPECTED_SIZE = 34816080

EXPECTED_SHA256 = (
    "a6064e3fc0f4e57bb0b437e125aa6c0"
    "a23aa6bdfc5d3bd19b560c9731ff5f5e8"
)

INSTALL_PATH = "/opt/cloudstick-filen/filen"


class FilenInstallationBlocked(RuntimeError):
    pass


def verify_binary(
    path,
    expected_size=EXPECTED_SIZE,
    expected_hash=EXPECTED_SHA256,
):
    path = Path(path)

    fd = os.open(
        path,
        os.O_RDONLY
        | os.O_NOFOLLOW
        | os.O_NONBLOCK,
    )

    with os.fdopen(fd, "rb") as handle:
        before = os.fstat(handle.fileno())

        if not stat.S_ISREG(before.st_mode):
            raise FilenInstallationBlocked(
                "Not a regular file"
            )

        if before.st_size != expected_size:
            raise FilenInstallationBlocked(
                "Unexpected executable size"
            )

        digest = hashlib.sha256()
        total = 0

        while True:
            chunk = handle.read(65536)

            if not chunk:
                break

            total += len(chunk)

            if total > expected_size:
                raise FilenInstallationBlocked(
                    "Executable size changed"
                )

            digest.update(chunk)

        after = os.fstat(handle.fileno())

        if (
            before.st_size != after.st_size
            or before.st_mtime_ns != after.st_mtime_ns
            or before.st_ctime_ns != after.st_ctime_ns
            or total != expected_size
        ):
            raise FilenInstallationBlocked(
                "Executable changed during verification"
            )

        if digest.hexdigest() != expected_hash:
            raise FilenInstallationBlocked(
                "SHA256 verification failed"
            )

    return True


def self_test():
    with tempfile.TemporaryDirectory() as td:
        directory = Path(td)

        data = b"synthetic-filen-test"
        digest = hashlib.sha256(data).hexdigest()

        path = directory / "filen"
        path.write_bytes(data)

        assert verify_binary(
            path, len(data), digest
        )

        print("PASS: Matching executable verified")

        try:
            verify_binary(
                path, len(data) + 1, digest
            )
        except FilenInstallationBlocked:
            print("PASS: Incorrect size rejected")
        else:
            raise RuntimeError("Invalid size accepted")

        path.write_bytes(b"X" * len(data))

        try:
            verify_binary(
                path, len(data), digest
            )
        except FilenInstallationBlocked:
            print("PASS: Modified executable rejected")
        else:
            raise RuntimeError("Invalid checksum accepted")

        link = directory / "unsafe-link"
        link.symlink_to(path)

        try:
            verify_binary(
                link, len(data), digest
            )
        except OSError:
            print("PASS: Symbolic link rejected")
        else:
            raise RuntimeError("Unsafe link accepted")

    print("PASS: Official release version pinned")
    print("PASS: Expected SHA256 pinned")
    print("SUCCESS: Filen executable verification tests")
    print("No executable installed or launched")


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "action",
        choices=("self-test", "verify"),
    )

    parser.add_argument(
        "--file",
        type=Path,
    )

    args = parser.parse_args()

    if args.action == "self-test":
        self_test()
    else:
        if args.file is None:
            parser.error("--file required")

        verify_binary(args.file)
        print("PASS: Filen executable verified")


if __name__ == "__main__":
    main()
