#!/usr/bin/env python3
"""Authenticated ARM64 Tailscale package staging."""

import argparse
import hashlib
import os
import stat
import subprocess
import tempfile
from pathlib import Path

from tailscale_repository import stage_repository


def retrieve_package(root):
    root = Path(root).resolve()

    info = root.stat()

    if (
        not stat.S_ISDIR(info.st_mode)
        or info.st_uid != os.geteuid()
        or stat.S_IMODE(info.st_mode) != 0o700
        or any(root.iterdir())
    ):
        raise RuntimeError(
            "Private empty staging directory required"
        )

    for name in (
        "repository",
        "lists",
        "lists/partial",
        "archives",
        "archives/partial",
        "download",
        "empty",
    ):
        (root / name).mkdir(mode=0o700)

    repository = stage_repository(
        root / "repository"
    )

    (root / "status").touch()

    source = root / "sources.list"

    source.write_text(
        "deb [arch=arm64 signed-by="
        + str(repository["keyring"])
        + "] https://pkgs.tailscale.com/stable/debian "
        + "trixie main\n"
    )

    configuration = root / "apt.conf"

    configuration.write_text(
        'Dir::Etc::parts "' + str(root / "empty") + '";\n'
        'Dir::Etc::main "/dev/null";\n'
    )

    options = [
        "-o", f"Dir::Etc::sourcelist={source}",
        "-o", f"Dir::Etc::sourceparts={root / 'empty'}",
        "-o", f"Dir::State::lists={root / 'lists'}",
        "-o", f"Dir::State::status={root / 'status'}",
        "-o", f"Dir::Cache::archives={root / 'archives'}",
        "-o", "Dir::Cache::pkgcache=",
        "-o", "Dir::Cache::srcpkgcache=",
        "-o", "APT::Architecture=arm64",
        "-o", "APT::Architectures=arm64",
        "-o", "APT::Update::Error-Mode=any",
        "-o", "Acquire::AllowInsecureRepositories=false",
        "-o", "Acquire::AllowDowngradeToInsecureRepositories=false",
        "-o", "APT::Get::AllowUnauthenticated=false",
        "-o", "Acquire::Check-Valid-Until=true",
    ]

    environment = {
        "PATH": "/usr/sbin:/usr/bin:/sbin:/bin",
        "LANG": "C.UTF-8",
        "HOME": str(root),
        "APT_CONFIG": str(configuration),
    }

    subprocess.run(
        ["/usr/bin/apt-get", *options, "update"],
        env=environment,
        check=True,
        timeout=120,
    )

    subprocess.run(
        [
            "/usr/bin/apt-get",
            *options,
            "download",
            "tailscale:arm64",
        ],
        cwd=root / "download",
        env=environment,
        check=True,
        timeout=300,
    )

    packages = list(
        (root / "download").glob("*.deb")
    )

    if len(packages) != 1:
        raise RuntimeError(
            "Unexpected package inventory"
        )

    package = packages[0]

    if not stat.S_ISREG(package.lstat().st_mode):
        raise RuntimeError("Unexpected package file type")

    def field(name):
        return subprocess.run(
            [
                "/usr/bin/dpkg-deb",
                "-f",
                str(package),
                name,
            ],
            check=True,
            capture_output=True,
            text=True,
            timeout=20,
        ).stdout.strip()

    if field("Package") != "tailscale":
        raise RuntimeError("Unexpected package identity")

    if field("Architecture") != "arm64":
        raise RuntimeError("Unexpected package architecture")

    with package.open("rb") as handle:
        digest = hashlib.file_digest(
            handle, "sha256"
        ).hexdigest()

    return {
        "package": package,
        "version": field("Version"),
        "architecture": "arm64",
        "sha256": digest,
        "installed": False,
    }


def integration_test():
    if os.geteuid() == 0:
        raise RuntimeError(
            "Run this development test without sudo"
        )

    with tempfile.TemporaryDirectory(
        prefix="cloudstick-tailscale-package-"
    ) as td:

        result = retrieve_package(td)

        print("PASS: Signed repository authenticated")
        print("PASS: ARM64 package downloaded")
        print("PASS: Package metadata validated")

        print("Version:", result["version"])
        print("SHA256:", result["sha256"])

        assert result["package"].is_file()
        assert not result["installed"]

        try:
            retrieve_package(td)
        except RuntimeError as error:
            if str(error) != (
                "Private empty staging directory required"
            ):
                raise

            print("PASS: Existing staging protected")
        else:
            raise RuntimeError(
                "Existing staging accepted"
            )

    print("PASS: Temporary package cleaned up")
    print("SUCCESS: Integrated Tailscale package retrieval")
    print("No package installed or network settings modified")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "action", choices=("integration-test",)
    )
    parser.parse_args()
    integration_test()
