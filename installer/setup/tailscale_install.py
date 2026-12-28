#!/usr/bin/env python3
"""Protected native Tailscale installation candidate."""

import argparse
import hashlib
import os
import runpy
import shutil
import subprocess
import tempfile
from pathlib import Path

from engine import inspect_host
from executor import check_authorization
from tailscale_package import retrieve_package

BASE = Path(__file__).resolve().parents[1]

TRUSTED_ROOT = Path(
    "/usr/lib/cloudstick-installer"
)

ENVIRONMENT = {
    "PATH": "/usr/sbin:/usr/bin:/sbin:/bin",
    "HOME": "/root",
    "LANG": "C.UTF-8",
}


class TailscaleInstallBlocked(RuntimeError):
    pass


def installation_command(result):
    package = Path(result["package"])

    if result["architecture"] != "arm64":
        raise TailscaleInstallBlocked(
            "Unsupported package architecture"
        )

    if not package.is_absolute():
        raise TailscaleInstallBlocked(
            "Absolute package path required"
        )

    if package.suffix != ".deb":
        raise TailscaleInstallBlocked(
            "Unexpected package format"
        )

    return [
        "/usr/bin/apt-get",
        "--no-install-recommends",
        "--no-remove",
        "--yes",
        "install",
        str(package),
    ]


def verify_package(result):
    package = Path(result["package"])

    with package.open("rb") as handle:
        digest = hashlib.file_digest(
            handle, "sha256"
        ).hexdigest()

    if digest != result["sha256"]:
        raise TailscaleInstallBlocked(
            "Downloaded package changed"
        )


def existing_installation():
    if shutil.which("tailscale"):
        return True

    for path in (
        "/var/lib/tailscale",
        "/etc/default/tailscaled",
        "/etc/tailscale",
    ):
        if os.path.lexists(path):
            return True

    result = subprocess.run(
        [
            "/usr/bin/dpkg-query",
            "-W",
            "-f=${Status}",
            "tailscale",
        ],
        capture_output=True,
        text=True,
        timeout=10,
    )

    return result.returncode == 0


def install_tailscale():
    if os.geteuid() != 0:
        raise TailscaleInstallBlocked(
            "Administrator privileges required"
        )

    if BASE != TRUSTED_ROOT:
        raise TailscaleInstallBlocked(
            "Trusted package location required"
        )

    host = inspect_host()
    check_authorization(host, True)

    provision = runpy.run_path(
        str(BASE / "provision.py")
    )

    provision["physical_console"]()
    provision["detached"](allow_no_udc=True)

    if existing_installation():
        raise TailscaleInstallBlocked(
            "Existing Tailscale installation protected"
        )

    consent = input(
        "Type INSTALL-NATIVE-TAILSCALE: "
    ).strip()

    if consent != "INSTALL-NATIVE-TAILSCALE":
        raise TailscaleInstallBlocked(
            "Installation not authorized"
        )

    with tempfile.TemporaryDirectory(
        prefix="cloudstick-ts-install-"
    ) as td:

        result = retrieve_package(td)

        verify_package(result)

        print(
            "Verified Tailscale version:",
            result["version"]
        )

        check_authorization(
            inspect_host(), True
        )

        provision["detached"](allow_no_udc=True)

        if existing_installation():
            raise TailscaleInstallBlocked(
                "Tailscale installation state changed"
            )

        verify_package(result)

        subprocess.run(
            installation_command(result),
            env=ENVIRONMENT,
            check=True,
            timeout=1800,
        )

    if not Path("/usr/bin/tailscale").is_file():
        raise TailscaleInstallBlocked(
            "Installed executable unavailable"
        )

    print("PASS: Tailscale package installed")
    print("Account authentication remains separate")


def self_test():
    data = b"synthetic-package-test"

    with tempfile.TemporaryDirectory() as td:
        path = Path(td) / "tailscale-test.deb"
        path.write_bytes(data)

        result = {
            "package": path,
            "architecture": "arm64",
            "sha256": hashlib.sha256(data).hexdigest(),
        }

        verify_package(result)

        print("PASS: Package integrity verified")

        command = installation_command(result)

        assert command[0] == "/usr/bin/apt-get"
        assert "--no-remove" in command
        assert str(path) == command[-1]

        print("PASS: Restricted installation command")

        invalid = dict(result)
        invalid["architecture"] = "amd64"

        try:
            installation_command(invalid)
        except TailscaleInstallBlocked:
            print("PASS: Wrong architecture rejected")
        else:
            raise RuntimeError("Architecture check failed")

        path.write_bytes(b"modified-package")

        try:
            verify_package(result)
        except TailscaleInstallBlocked:
            print("PASS: Modified package rejected")
        else:
            raise RuntimeError("Package integrity check failed")

    if os.geteuid() != 0:
        try:
            install_tailscale()
        except TailscaleInstallBlocked:
            print("PASS: Unprivileged installation blocked")
        else:
            raise RuntimeError("Unauthorized installation")

    print("SUCCESS: Tailscale installation candidate tests")
    print("No package installed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "action", choices=("self-test",)
    )

    parser.parse_args()
    self_test()
