#!/usr/bin/env python3
"""Package transfer over registered SSH.

Uses fixed receiver code and pinned host identity.
Does not authenticate publishers or install packages.
"""

import hashlib
import hmac
import json
import os
import shlex
import stat
import subprocess

from pathlib import Path

from ssh_connection import (
    ssh_arguments,
    classify_error,
)

from package_receiver import (
    CHUNK_SIZE,
    validate_request,
    TransferRejected,
)


RECEIVER = Path(__file__).with_name(
    "package_receiver.py"
)


def receiver_command(checksum, size):
    validate_request(checksum, size)

    source = RECEIVER.read_text()

    if len(source) > 32768:
        raise TransferRejected(
            "RECEIVER_TOO_LARGE"
        )

    return (
        "/usr/bin/python3 -I -B -c "
        + shlex.quote(source)
        + " "
        + shlex.quote(checksum)
        + " "
        + str(size)
    )


def validate_response(data, checksum, size):
    if (
        not isinstance(data, dict)
        or set(data) != {
            "status",
            "sha256",
            "size",
            "publisher_authenticated",
            "installation_authorized",
            "package_executed",
        }
        or data["status"] not in {
            "PACKAGE_RECEIVED",
            "PACKAGE_REUSED",
        }
        or data["sha256"] != checksum
        or type(data["size"]) is not int
        or data["size"] != size
        or data["publisher_authenticated"]
        is not False
        or data["installation_authorized"]
        is not False
        or data["package_executed"]
        is not False
    ):
        raise TransferRejected(
            "INVALID_TRANSFER_RESPONSE"
        )

    return data


def transfer_package(
    device,
    known_hosts,
    package,
    checksum,
    size,
):
    validate_request(checksum, size)

    if known_hosts is None:
        raise TransferRejected(
            "REGISTERED_IDENTITY_REQUIRED"
        )

    fd = os.open(
        package,
        os.O_RDONLY
        | os.O_NOFOLLOW
        | os.O_NONBLOCK
        | os.O_CLOEXEC,
    )

    with os.fdopen(fd, "rb") as source:
        before = os.fstat(
            source.fileno()
        )

        if (
            not stat.S_ISREG(before.st_mode)
            or before.st_uid != os.geteuid()
            or before.st_nlink != 1
            or before.st_mode & 0o022
            or before.st_size != size
        ):
            raise TransferRejected(
                "UNSAFE_LOCAL_PACKAGE"
            )

        digest = hashlib.sha256()
        total = 0

        while True:
            block = source.read(
                CHUNK_SIZE
            )

            if not block:
                break

            total += len(block)

            if total > size:
                raise TransferRejected(
                    "LOCAL_PACKAGE_CHANGED"
                )

            digest.update(block)

        if (
            total != size
            or not hmac.compare_digest(
                digest.hexdigest(),
                checksum,
            )
        ):
            raise TransferRejected(
                "LOCAL_CHECKSUM_MISMATCH"
            )

        source.seek(0)

        arguments = ssh_arguments(
            device,
            known_hosts=known_hosts,
        )

        try:
            result = subprocess.run(
                arguments + [
                    receiver_command(
                        checksum,
                        size,
                    )
                ],
                stdin=source,
                capture_output=True,
                timeout=900,
                check=False,
                shell=False,
            )

        except subprocess.TimeoutExpired:
            return {
                "status": "CONNECTION_TIMEOUT",
                "installation_authorized": False,
            }

        after = os.fstat(
            source.fileno()
        )

        if (
            before.st_size != after.st_size
            or before.st_mtime_ns
            != after.st_mtime_ns
            or before.st_ctime_ns
            != after.st_ctime_ns
        ):
            raise TransferRejected(
                "LOCAL_PACKAGE_CHANGED"
            )

    if result.returncode == 255:
        return {
            "status": classify_error(
                result.stderr.decode(
                    "utf-8",
                    errors="replace",
                )
            ),
            "installation_authorized": False,
        }

    if result.returncode != 0:
        raise TransferRejected(
            "REMOTE_TRANSFER_REJECTED"
        )

    if len(result.stdout) > 8192:
        raise TransferRejected(
            "OVERSIZED_TRANSFER_RESPONSE"
        )

    try:
        data = json.loads(
            result.stdout
        )

    except (
        ValueError,
        UnicodeError,
    ):
        raise TransferRejected(
            "INVALID_TRANSFER_RESPONSE"
        ) from None

    return validate_response(
        data, checksum, size
    )


def transfer_registered(
    routes,
    name,
    package,
    checksum,
    size,
    mode,
):
    # Require an explicit route for this write
    # operation. Do not silently retry a failed
    # upload through another route.

    if mode not in {
        "local", "tailscale"
    }:
        raise TransferRejected(
            "EXPLICIT_ROUTE_REQUIRED"
        )

    candidates = routes.candidates(
        name, mode
    )

    route, endpoint = candidates[0]

    def upload(device, known_hosts):
        return transfer_package(
            device,
            known_hosts,
            package,
            checksum,
            size,
        )

    result = (
        routes.registry
        .inspect_with_endpoint(
            name,
            upload,
            endpoint=endpoint,
        )
    )

    return {
        **result,
        "connection_route": route,
    }
