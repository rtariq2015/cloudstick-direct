#!/usr/bin/env python3
"""Streaming installation package verification.

Does not execute packages or authorize installation.
Expected checksum must come from a trusted source.
"""

import hashlib
import hmac
import os
import re
import stat

from pathlib import Path

from diagnostics import ComponentFailure


CHUNK_SIZE = 256 * 1024
MAX_PACKAGE_SIZE = 512 * 1024**2


def validate_expected(expected_sha256, expected_size):
    if (
        not isinstance(expected_sha256, str)
        or not re.fullmatch(
            r"[a-f0-9]{64}",
            expected_sha256,
        )
    ):
        raise ValueError("Invalid expected checksum")

    if (
        type(expected_size) is not int
        or not 1 <= expected_size <= MAX_PACKAGE_SIZE
    ):
        raise ValueError("Invalid expected package size")


def identity(info):
    return (
        info.st_dev,
        info.st_ino,
        info.st_size,
        info.st_mtime_ns,
        info.st_ctime_ns,
    )


def verify_package(path, expected_sha256, expected_size):
    validate_expected(
        expected_sha256,
        expected_size,
    )

    path = Path(path)

    try:
        fd = os.open(
            path,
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

    try:
        before = os.fstat(fd)

        if (
            not stat.S_ISREG(before.st_mode)
            or before.st_nlink != 1
            or before.st_uid != os.geteuid()
            or before.st_mode & 0o022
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

        digest = hashlib.sha256()
        total = 0

        while True:
            block = os.read(fd, CHUNK_SIZE)

            if not block:
                break

            total += len(block)

            if total > expected_size:
                raise ComponentFailure(
                    "INTEGRITY_FAILURE"
                )

            digest.update(block)

        after = os.fstat(fd)
        current = path.lstat()

        if (
            identity(before) != identity(after)
            or identity(after) != identity(current)
        ):
            raise ComponentFailure(
                "INTEGRITY_FAILURE"
            )

        if total != expected_size:
            raise ComponentFailure(
                "DOWNLOAD_INCOMPLETE"
            )

        actual = digest.hexdigest()

        if not hmac.compare_digest(
            actual, expected_sha256
        ):
            raise ComponentFailure(
                "INTEGRITY_FAILURE"
            )

        return {
            "status": "PACKAGE_VERIFIED",
            "size": total,
            "sha256": actual,
            "installation_authorized": False,
            "package_executed": False,
        }

    except OSError:
        raise ComponentFailure(
            "INTEGRITY_FAILURE"
        ) from None

    finally:
        os.close(fd)
