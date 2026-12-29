#!/usr/bin/env python3
"""Unprivileged incoming package receiver.

No installation, service control, or privileged
execution is provided by this receiver.
"""

import hashlib
import hmac
import json
import os
import re
import stat
import sys
import tempfile
import fcntl

from pathlib import Path


CHUNK_SIZE = 256 * 1024
MAX_SIZE = 512 * 1024**2


class TransferRejected(RuntimeError):
    pass


def validate_request(checksum, size):
    if (
        type(checksum) is not str
        or not re.fullmatch(
            r"[a-f0-9]{64}", checksum
        )
        or type(size) is not int
        or not 1 <= size <= MAX_SIZE
    ):
        raise TransferRejected(
            "INVALID_TRANSFER_REQUEST"
        )


def private_directory(directory):
    directory.mkdir(
        mode=0o700,
        exist_ok=True,
    )

    info = directory.lstat()

    if (
        not stat.S_ISDIR(info.st_mode)
        or info.st_uid != os.geteuid()
        or stat.S_IMODE(info.st_mode)
        != 0o700
    ):
        raise TransferRejected(
            "UNSAFE_RECEIVER_DIRECTORY"
        )


def verify_existing(path, checksum, size):
    fd = os.open(
        path,
        os.O_RDONLY
        | os.O_NOFOLLOW
        | os.O_NONBLOCK
        | os.O_CLOEXEC,
    )

    try:
        before = os.fstat(fd)

        if (
            not stat.S_ISREG(before.st_mode)
            or before.st_uid != os.geteuid()
            or before.st_nlink != 1
            or before.st_mode & 0o222
            or before.st_size != size
        ):
            raise TransferRejected(
                "EXISTING_PACKAGE_INVALID"
            )

        digest = hashlib.sha256()
        total = 0

        while True:
            block = os.read(fd, CHUNK_SIZE)

            if not block:
                break

            total += len(block)

            if total > size:
                raise TransferRejected(
                    "EXISTING_PACKAGE_INVALID"
                )

            digest.update(block)

        after = os.fstat(fd)
        current = path.lstat()

        def identity(info):
            return (
                info.st_dev,
                info.st_ino,
                info.st_size,
                info.st_mtime_ns,
                info.st_ctime_ns,
            )

        if (
            identity(before) != identity(after)
            or identity(after) != identity(current)
            or total != size
            or not hmac.compare_digest(
                digest.hexdigest(), checksum
            )
        ):
            raise TransferRejected(
                "EXISTING_PACKAGE_INVALID"
            )

    finally:
        os.close(fd)


def receive(directory, stream, checksum, size):
    validate_request(checksum, size)

    directory = Path(directory)

    private_directory(directory)

    destination = directory / (
        checksum + ".deb"
    )

    lock = os.open(
        directory / "transfer.lock",
        os.O_RDWR
        | os.O_CREAT
        | os.O_NOFOLLOW
        | os.O_NONBLOCK
        | os.O_CLOEXEC,
        0o600,
    )

    temporary = None

    try:
        info = os.fstat(lock)

        if (
            not stat.S_ISREG(info.st_mode)
            or info.st_uid != os.geteuid()
            or info.st_nlink != 1
            or stat.S_IMODE(info.st_mode)
            != 0o600
        ):
            raise TransferRejected(
                "UNSAFE_TRANSFER_LOCK"
            )

        try:
            fcntl.flock(
                lock,
                fcntl.LOCK_EX
                | fcntl.LOCK_NB,
            )

        except BlockingIOError:
            raise TransferRejected(
                "TRANSFER_BUSY"
            ) from None

        reused = os.path.lexists(
            destination
        )

        if reused:
            verify_existing(
                destination,
                checksum,
                size,
            )

        else:
            fd, name = tempfile.mkstemp(
                prefix=".incoming-",
                dir=directory,
            )

            temporary = Path(name)

        digest = hashlib.sha256()
        total = 0

        output = (
            None if reused
            else os.fdopen(fd, "wb")
        )

        try:
            while total < size:
                block = stream.read(
                    min(
                        CHUNK_SIZE,
                        size - total,
                    )
                )

                if not block:
                    raise TransferRejected(
                        "TRANSFER_INCOMPLETE"
                    )

                total += len(block)
                digest.update(block)

                if output is not None:
                    output.write(block)

            if stream.read(1):
                raise TransferRejected(
                    "TRANSFER_OVERSIZED"
                )

            if not hmac.compare_digest(
                digest.hexdigest(),
                checksum,
            ):
                raise TransferRejected(
                    "TRANSFER_CHECKSUM_MISMATCH"
                )

            if output is not None:
                output.flush()

                os.fchmod(
                    output.fileno(),
                    0o400,
                )

                os.fsync(
                    output.fileno()
                )

        finally:
            if output is not None:
                output.close()

        if not reused:
            private_directory(directory)

            # Publish without overwriting an
            # existing destination.

            os.link(
                temporary,
                destination,
                follow_symlinks=False,
            )

            temporary.unlink()
            temporary = None

            dir_fd = os.open(
                directory,
                os.O_RDONLY
                | os.O_DIRECTORY
                | os.O_NOFOLLOW,
            )

            try:
                os.fsync(dir_fd)
            finally:
                os.close(dir_fd)

        verify_existing(
            destination,
            checksum,
            size,
        )

        return {
            "status": (
                "PACKAGE_REUSED"
                if reused
                else "PACKAGE_RECEIVED"
            ),
            "sha256": checksum,
            "size": size,
            "publisher_authenticated": False,
            "installation_authorized": False,
            "package_executed": False,
        }

    finally:
        if temporary is not None:
            temporary.unlink(
                missing_ok=True
            )

        os.close(lock)


def main():
    if (
        len(sys.argv) != 3
        or os.geteuid() == 0
    ):
        raise SystemExit(2)

    try:
        checksum = sys.argv[1]
        size = int(sys.argv[2])

        validate_request(checksum, size)

        directory = (
            Path.home()
            / ".cloudstick-incoming"
        )

        report = receive(
            directory,
            sys.stdin.buffer,
            checksum,
            size,
        )

    except (
        TransferRejected,
        OSError,
        ValueError,
    ):
        # Do not expose private filesystem
        # information in remote errors.

        print(json.dumps({
            "status": "TRANSFER_REJECTED"
        }))

        raise SystemExit(1)

    print(json.dumps(report))


if __name__ == "__main__":
    main()
