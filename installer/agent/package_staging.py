#!/usr/bin/env python3
"""Protected package staging.

Copies incoming artifacts into private storage.
Never executes or authorizes installation.
"""

import fcntl
import os
import stat
import tempfile

from pathlib import Path
from contextlib import contextmanager

from diagnostics import ComponentFailure

from package_integrity import (
    CHUNK_SIZE,
    validate_expected,
    verify_package,
)


class PackageStaging:

    def __init__(self, directory):
        self.directory = Path(directory)

        self.directory.mkdir(
            mode=0o700,
            exist_ok=True,
        )

        self.check_directory()

    def check_directory(self):
        info = self.directory.lstat()

        if (
            not stat.S_ISDIR(info.st_mode)
            or info.st_uid != os.geteuid()
            or stat.S_IMODE(info.st_mode)
            != 0o700
        ):
            raise ComponentFailure(
                "INTEGRITY_FAILURE"
            )

    def sync_directory(self):
        fd = os.open(
            self.directory,
            os.O_RDONLY
            | os.O_DIRECTORY
            | os.O_NOFOLLOW,
        )

        try:
            os.fsync(fd)
        finally:
            os.close(fd)

    @contextmanager
    def lock(self):
        self.check_directory()

        fd = os.open(
            self.directory / "staging.lock",
            os.O_RDWR
            | os.O_CREAT
            | os.O_NOFOLLOW
            | os.O_NONBLOCK
            | os.O_CLOEXEC,
            0o600,
        )

        try:
            info = os.fstat(fd)

            if (
                not stat.S_ISREG(info.st_mode)
                or info.st_uid != os.geteuid()
                or stat.S_IMODE(info.st_mode)
                != 0o600
                or info.st_nlink != 1
            ):
                raise ComponentFailure(
                    "INTEGRITY_FAILURE"
                )

            try:
                fcntl.flock(
                    fd,
                    fcntl.LOCK_EX
                    | fcntl.LOCK_NB,
                )
            except BlockingIOError:
                raise ComponentFailure(
                    "STAGING_BUSY"
                ) from None

            yield

        finally:
            os.close(fd)

    def package_path(self, sha256, size):
        validate_expected(sha256, size)

        return (
            self.directory
            / (sha256 + ".deb")
        )

    def stage(
        self,
        source,
        expected_sha256,
        expected_size,
    ):
        destination = self.package_path(
            expected_sha256,
            expected_size,
        )

        with self.lock():

            if os.path.lexists(destination):
                verify_package(
                    destination,
                    expected_sha256,
                    expected_size,
                )

                return {
                    "status": "PACKAGE_REUSED",
                    "path": str(destination),
                    "installation_authorized": False,
                }

            source = Path(source)

            try:
                source_fd = os.open(
                    source,
                    os.O_RDONLY
                    | os.O_NOFOLLOW
                    | os.O_NONBLOCK
                    | os.O_CLOEXEC,
                )

            except FileNotFoundError:
                raise ComponentFailure(
                    "DOWNLOAD_INCOMPLETE"
                ) from None

            except OSError:
                raise ComponentFailure(
                    "INTEGRITY_FAILURE"
                ) from None

            temporary = None

            try:
                before = os.fstat(source_fd)

                if (
                    not stat.S_ISREG(
                        before.st_mode
                    )
                    or before.st_nlink != 1
                ):
                    raise ComponentFailure(
                        "INTEGRITY_FAILURE"
                    )

                if before.st_size < expected_size:
                    raise ComponentFailure(
                        "DOWNLOAD_INCOMPLETE"
                    )

                if before.st_size != expected_size:
                    raise ComponentFailure(
                        "INTEGRITY_FAILURE"
                    )

                fd, filename = tempfile.mkstemp(
                    prefix=".incoming-",
                    dir=self.directory,
                )

                temporary = Path(filename)

                with os.fdopen(fd, "wb") as output:

                    total = 0

                    while True:
                        block = os.read(
                            source_fd,
                            CHUNK_SIZE,
                        )

                        if not block:
                            break

                        total += len(block)

                        if total > expected_size:
                            raise ComponentFailure(
                                "INTEGRITY_FAILURE"
                            )

                        output.write(block)

                    output.flush()
                    os.fsync(output.fileno())

                after = os.fstat(source_fd)

                if (
                    before.st_size != after.st_size
                    or before.st_mtime_ns
                    != after.st_mtime_ns
                    or before.st_ctime_ns
                    != after.st_ctime_ns
                ):
                    raise ComponentFailure(
                        "INTEGRITY_FAILURE"
                    )

                verify_package(
                    temporary,
                    expected_sha256,
                    expected_size,
                )

                temporary.chmod(0o400)

                with temporary.open("rb") as output:
                    os.fsync(output.fileno())

                self.check_directory()

                if os.path.lexists(destination):
                    raise ComponentFailure(
                        "INTEGRITY_FAILURE"
                    )

                os.replace(
                    temporary,
                    destination,
                )

                temporary = None

                self.sync_directory()

                verify_package(
                    destination,
                    expected_sha256,
                    expected_size,
                )

                return {
                    "status": "PACKAGE_STAGED",
                    "path": str(destination),
                    "installation_authorized": False,
                }

            finally:
                os.close(source_fd)

                if temporary is not None:
                    temporary.unlink(
                        missing_ok=True
                    )

    def verify_staged(
        self,
        expected_sha256,
        expected_size,
    ):
        with self.lock():
            destination = self.package_path(
                expected_sha256,
                expected_size,
            )

            return verify_package(
                destination,
                expected_sha256,
                expected_size,
            )
