#!/usr/bin/env python3
"""Verified executable deployment into a protected directory."""

import argparse
import os
import stat
import tempfile
import shutil
import hashlib
from pathlib import Path

from filen_install import (
    verify_binary,
    EXPECTED_SIZE,
    EXPECTED_SHA256,
)


def deploy_binary(
    source,
    directory,
    expected_size=EXPECTED_SIZE,
    expected_hash=EXPECTED_SHA256,
):
    source = Path(source)
    directory = Path(directory)

    info = directory.lstat()

    if (
        not stat.S_ISDIR(info.st_mode)
        or info.st_uid != os.geteuid()
        or info.st_mode & 0o022
    ):
        raise RuntimeError(
            "Unsafe installation directory"
        )

    target = directory / "filen"

    if os.path.lexists(target):
        raise RuntimeError(
            "Existing Filen executable protected"
        )

    verify_binary(
        source,
        expected_size,
        expected_hash,
    )

    fd, temporary = tempfile.mkstemp(
        prefix=".filen-install-",
        dir=directory,
    )

    try:
        with os.fdopen(fd, "wb") as output:
            source_fd = os.open(
                source,
                os.O_RDONLY
                | os.O_NOFOLLOW
                | os.O_NONBLOCK,
            )

            with os.fdopen(source_fd, "rb") as input_file:
                source_info = os.fstat(
                    input_file.fileno()
                )

                if not stat.S_ISREG(
                    source_info.st_mode
                ):
                    raise RuntimeError(
                        "Invalid source file"
                    )

                remaining = expected_size

                while remaining:
                    chunk = input_file.read(
                        min(65536, remaining)
                    )

                    if not chunk:
                        raise RuntimeError(
                            "Incomplete executable"
                        )

                    output.write(chunk)
                    remaining -= len(chunk)

                if input_file.read(1):
                    raise RuntimeError(
                        "Unexpected executable size"
                    )

            output.flush()
            os.fsync(output.fileno())

        verify_binary(
            temporary,
            expected_size,
            expected_hash,
        )

        os.chmod(temporary, 0o755)

        os.link(
            temporary,
            target,
            follow_symlinks=False,
        )

        os.unlink(temporary)

        directory_fd = os.open(
            directory,
            os.O_RDONLY
            | os.O_DIRECTORY
            | os.O_NOFOLLOW,
        )

        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)

        verify_binary(
            target,
            expected_size,
            expected_hash,
        )

        return target

    finally:
        if os.path.lexists(temporary):
            os.unlink(temporary)


def self_test():
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)

        source = root / "source"
        data = b"synthetic-executable"
        source.write_bytes(data)

        digest = hashlib.sha256(data).hexdigest()

        destination = root / "installation"
        destination.mkdir(mode=0o700)

        target = deploy_binary(
            source,
            destination,
            len(data),
            digest,
        )

        assert target.read_bytes() == data

        print("PASS: Verified file installed")

        assert stat.S_IMODE(
            target.stat().st_mode
        ) == 0o755

        print("PASS: Executable permissions")

        try:
            deploy_binary(
                source,
                destination,
                len(data),
                digest,
            )
        except RuntimeError:
            print("PASS: Existing installation protected")
        else:
            raise RuntimeError(
                "Existing executable replaced"
            )

        assert target.read_bytes() == data

        other = root / "second-installation"
        other.mkdir(mode=0o700)

        source.write_bytes(b"X" * len(data))

        try:
            deploy_binary(
                source,
                other,
                len(data),
                digest,
            )
        except RuntimeError:
            print("PASS: Modified executable rejected")
        else:
            raise RuntimeError(
                "Invalid executable installed"
            )

        assert not list(other.iterdir())

        print("PASS: Failed verification leaves no executable")

        other.chmod(0o777)

        try:
            deploy_binary(
                source,
                other,
                len(data),
                digest,
            )
        except RuntimeError:
            print("PASS: Unsafe installation directory rejected")
        else:
            raise RuntimeError(
                "Unsafe directory accepted"
            )

    print("SUCCESS: Filen deployment tests")
    print("Only disposable test directories modified")


def integration_test():
    from filen_download import download_verified

    with tempfile.TemporaryDirectory(
        prefix="cloudstick-deploy-"
    ) as td:

        root = Path(td)

        download = root / "download"
        destination = root / "installation"

        download.mkdir(mode=0o700)
        destination.mkdir(mode=0o700)

        source = download_verified(download)

        target = deploy_binary(
            source,
            destination,
        )

        verify_binary(target)

        assert stat.S_IMODE(
            target.stat().st_mode
        ) == 0o755

        print("PASS: Actual official Filen binary deployed")
        print("PASS: Installed executable checksum verified")
        print("PASS: Executable permissions verified")

    print("PASS: Temporary installation cleaned up")
    print("SUCCESS: Real Filen deployment integration")
    print("No executable launched")


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "action",
        choices=("self-test", "integration-test"),
    )

    args = parser.parse_args()

    if args.action == "self-test":
        self_test()
    else:
        integration_test()


if __name__ == "__main__":
    main()
