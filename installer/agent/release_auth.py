#!/usr/bin/env python3
"""Authenticated release verification.

Trust must be provisioned independently.
Verification never authorizes installation.
"""

import base64
import json
import re
import struct
import subprocess
import tempfile

from pathlib import Path

from package_integrity import (
    validate_expected,
    verify_package,
)


NAMESPACE = "cloudstick-release"
PRINCIPAL = "cloudstick-release"
SSH_KEYGEN = "/usr/bin/ssh-keygen"

FIELDS = frozenset({
    "schema",
    "product",
    "version",
    "architecture",
    "filename",
    "source_commit",
    "sha256",
    "size",
})


class ReleaseRejected(RuntimeError):
    pass


def canonical(document):
    return (
        json.dumps(
            document,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=True,
            allow_nan=False,
        ) + "\n"
    ).encode("ascii")


def unique_fields(pairs):
    result = {}

    for name, value in pairs:
        if name in result:
            raise ReleaseRejected(
                "Duplicate manifest field"
            )

        result[name] = value

    return result


def validate_manifest(raw):
    """The signed, Pi and legacy paths remain restricted to all packages."""
    return _validate_manifest(raw, "all")


def validate_desktop_manifest(raw):
    return _validate_manifest(raw, "amd64")


def _validate_manifest(raw, architecture):
    if (
        type(raw) is not bytes
        or not 1 <= len(raw) <= 8192
    ):
        raise ReleaseRejected(
            "Invalid manifest size"
        )

    try:
        data = json.loads(
            raw,
            object_pairs_hook=unique_fields,
        )

        if (
            not isinstance(data, dict)
            or set(data) != FIELDS
            or type(data["schema"]) is not int
            or data["schema"] != 1
            or data["product"]
            != "cloudstick-installer"
            or data["architecture"] != architecture
        ):
            raise ValueError()

        if (
            not isinstance(data["version"], str)
            or not re.fullmatch(
                r"[0-9][A-Za-z0-9.+~:-]{0,63}",
                data["version"],
            )
        ):
            raise ValueError()

        expected_filename = (
            "cloudstick-installer_"
            + data["version"]
            + "_" + architecture + ".deb"
        )

        if (
            data["filename"] != expected_filename
            or "/" in data["filename"]
        ):
            raise ValueError()

        if (
            not isinstance(
                data["source_commit"], str
            )
            or not re.fullmatch(
                r"[a-f0-9]{40}",
                data["source_commit"],
            )
        ):
            raise ValueError()

        validate_expected(
            data["sha256"],
            data["size"],
        )

        if canonical(data) != raw:
            raise ValueError()

        return data

    except (
        ValueError,
        TypeError,
        UnicodeError,
        RecursionError,
    ):
        raise ReleaseRejected(
            "Invalid release manifest"
        ) from None


def validate_public_key(public_key):
    if (
        type(public_key) is not str
        or len(public_key) > 256
        or not re.fullmatch(
            r"ssh-ed25519 [A-Za-z0-9+/]+={0,2}",
            public_key,
        )
    ):
        raise ReleaseRejected(
            "Invalid trusted public key"
        )

    encoded = public_key.split(" ")[1]

    try:
        raw = base64.b64decode(
            encoded,
            validate=True,
        )
    except ValueError:
        raise ReleaseRejected(
            "Invalid trusted public key"
        ) from None

    expected_prefix = (
        struct.pack(">I", 11)
        + b"ssh-ed25519"
        + struct.pack(">I", 32)
    )

    if (
        len(raw) != len(expected_prefix) + 32
        or not raw.startswith(expected_prefix)
        or base64.b64encode(raw).decode()
        != encoded
    ):
        raise ReleaseRejected(
            "Invalid Ed25519 key"
        )

    return public_key


def verify_manifest(
    raw,
    signature,
    trusted_public_key,
):
    data = validate_manifest(raw)

    key = validate_public_key(
        trusted_public_key
    )

    if (
        type(signature) is not bytes
        or not 1 <= len(signature) <= 16384
        or not signature.startswith(
            b"-----BEGIN SSH SIGNATURE-----"
        )
    ):
        raise ReleaseRejected(
            "Invalid release signature"
        )

    with tempfile.TemporaryDirectory(
        prefix="cloudstick-signature-"
    ) as td:

        directory = Path(td)

        signers = directory / "allowed_signers"
        signed = directory / "manifest.sig"

        signers.write_text(
            PRINCIPAL
            + ' namespaces="'
            + NAMESPACE
            + '" '
            + key
            + "\n",
            encoding="ascii",
        )

        signed.write_bytes(signature)

        signers.chmod(0o600)
        signed.chmod(0o600)

        try:
            result = subprocess.run(
                [
                    SSH_KEYGEN,
                    "-Y", "verify",
                    "-f", str(signers),
                    "-I", PRINCIPAL,
                    "-n", NAMESPACE,
                    "-s", str(signed),
                ],
                input=raw,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=15,
                check=False,
                env={
                    "PATH": "/usr/bin:/bin",
                    "LANG": "C",
                },
            )

        except (
            OSError,
            subprocess.TimeoutExpired,
        ):
            raise ReleaseRejected(
                "Signature verification unavailable"
            ) from None

        if result.returncode != 0:
            raise ReleaseRejected(
                "Release signature rejected"
            )

    return data


def verify_release(
    package,
    raw,
    signature,
    trusted_public_key,
    expected_version,
    expected_commit,
):
    data = verify_manifest(
        raw,
        signature,
        trusted_public_key,
    )

    if (
        data["version"] != expected_version
        or data["source_commit"] != expected_commit
    ):
        raise ReleaseRejected(
            "Release identity does not match policy"
        )

    if Path(package).name != data["filename"]:
        raise ReleaseRejected(
            "Release filename mismatch"
        )

    result = verify_package(
        package,
        data["sha256"],
        data["size"],
    )

    return {
        **result,
        "status": "AUTHENTICATED_PACKAGE_VERIFIED",
        "publisher_authenticated": True,
        "version": data["version"],
        "source_commit": data["source_commit"],
        "installation_authorized": False,
        "package_executed": False,
    }


def stage_authenticated_release(
    staging,
    package,
    raw,
    signature,
    trusted_public_key,
    expected_version,
    expected_commit,
):
    verified = verify_release(
        package,
        raw,
        signature,
        trusted_public_key,
        expected_version,
        expected_commit,
    )

    result = staging.stage(
        package,
        verified["sha256"],
        verified["size"],
    )

    staging.verify_staged(
        verified["sha256"],
        verified["size"],
    )

    return {
        **result,
        "publisher_authenticated": True,
        "version": verified["version"],
        "source_commit": verified["source_commit"],
        "installation_authorized": False,
        "package_executed": False,
    }
