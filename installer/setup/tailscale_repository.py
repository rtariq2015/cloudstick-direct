#!/usr/bin/env python3
"""Verified Tailscale repository staging for Debian 13."""

import argparse
import hashlib
import subprocess
import tempfile
from pathlib import Path

BASE_URL = "https://pkgs.tailscale.com/stable/debian/"

FINGERPRINT = (
    "2596A99EAAB33821893C0A79458CA832957F5868"
)

FILES = {
    "trixie.noarmor.gpg": (
        2288,
        "3e03dacf222698c60b8e2f990b809ca1"
        "b3e104de127767864284e6c228f1fb39",
    ),
    "trixie.tailscale-keyring.list": (
        158,
        "5a1b21b30892bf22fb5d7c4f52fefe9b"
        "65efda2100e82abba2e0849da2a2264b",
    ),
}

EXPECTED_SOURCE = (
    "deb [signed-by="
    "/usr/share/keyrings/tailscale-archive-keyring.gpg] "
    "https://pkgs.tailscale.com/stable/debian "
    "trixie main"
)


def verify_content(data, size, digest):
    if len(data) != size:
        raise RuntimeError("Unexpected repository file size")

    if hashlib.sha256(data).hexdigest() != digest:
        raise RuntimeError("Repository checksum mismatch")


def verify_source(data):
    lines = [
        line.strip()
        for line in data.decode("utf-8").splitlines()
        if line.strip()
        and not line.strip().startswith("#")
    ]

    if lines != [EXPECTED_SOURCE]:
        raise RuntimeError("Unexpected repository configuration")


def stage_repository(root):
    import os
    import stat

    root = Path(root)
    info = root.lstat()

    if (
        not stat.S_ISDIR(info.st_mode)
        or info.st_uid != os.geteuid()
        or stat.S_IMODE(info.st_mode) != 0o700
    ):
        raise RuntimeError(
            "Private staging directory required"
        )

    if any(root.iterdir()):
        raise RuntimeError(
            "Existing staging contents protected"
        )

    for name, (size, digest) in FILES.items():

        target = root / name

        subprocess.run(
            [
                "/usr/bin/curl",
                "--disable",
                "--fail",
                "--location",
                "--silent",
                "--show-error",
                "--proto", "=https",
                "--proto-redir", "=https",
                "--max-time", "60",
                "--max-filesize", str(size),
                "--output", str(target),
                BASE_URL + name,
            ],
            check=True,
            timeout=70,
        )

        verify_content(
            target.read_bytes(),
            size,
            digest,
        )

        print("PASS: Verified " + name)

    verify_source(
        (
            root / "trixie.tailscale-keyring.list"
        ).read_bytes()
    )

    print("PASS: Exact signed repository configuration")

    gnupg = root / "gnupg"
    gnupg.mkdir(mode=0o700)

    result = subprocess.run(
        [
            "/usr/bin/gpg",
            "--no-options",
            "--homedir", str(gnupg),
            "--batch",
            "--with-colons",
            "--show-keys",
            "--fingerprint",
            str(root / "trixie.noarmor.gpg"),
        ],
        capture_output=True,
        text=True,
        check=True,
        timeout=20,
    )

    fingerprints = [
        line.split(":")[9]
        for line in result.stdout.splitlines()
        if line.startswith("fpr:")
    ]

    primary_keys = [
        line for line in result.stdout.splitlines()
        if line.startswith("pub:")
    ]

    if (
        len(primary_keys) != 1
        or not fingerprints
        or fingerprints[0] != FINGERPRINT
    ):
        raise RuntimeError(
            "Unexpected signing-key fingerprint"
        )

    print("PASS: Expected signing-key fingerprint")

    return {
        "keyring": root / "trixie.noarmor.gpg",
        "source": root / "trixie.tailscale-keyring.list",
    }


def integration_test():
    with tempfile.TemporaryDirectory(
        prefix="cloudstick-tailscale-"
    ) as td:
        root = Path(td)
        result = stage_repository(root)

        for path in result.values():
            if not path.is_file():
                raise RuntimeError(
                    "Staged repository file missing"
                )

        try:
            stage_repository(root)
        except RuntimeError as error:
            if str(error) != (
                "Existing staging contents protected"
            ):
                raise

            print("PASS: Existing staging files protected")
        else:
            raise RuntimeError(
                "Existing staging contents accepted"
            )

        print("PASS: Reusable repository staging verified")

    print("PASS: Temporary files cleaned up")
    print("SUCCESS: Tailscale staging integration")
    print("No system repository or network changes")


def self_test():
    data = b"synthetic repository test"
    digest = hashlib.sha256(data).hexdigest()

    verify_content(data, len(data), digest)

    print("PASS: Valid checksum accepted")

    for invalid in (
        b"",
        b"X" * len(data),
    ):
        try:
            verify_content(invalid, len(data), digest)
        except RuntimeError:
            continue
        raise RuntimeError("Invalid content accepted")

    print("PASS: Modified repository content rejected")

    verify_source(
        (EXPECTED_SOURCE + "\n").encode()
    )

    for invalid in (
        EXPECTED_SOURCE.replace("trixie", "noble"),
        EXPECTED_SOURCE.replace(
            "https://", "http://"
        ),
        EXPECTED_SOURCE.replace(
            "signed-by=", "trusted=yes #"
        ),
        EXPECTED_SOURCE + "\ndeb http://invalid.test main",
    ):
        try:
            verify_source(invalid.encode())
        except RuntimeError:
            continue
        raise RuntimeError("Unsafe repository accepted")

    print("PASS: Unsafe repository configurations rejected")
    print("SUCCESS: Repository validation tests")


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
