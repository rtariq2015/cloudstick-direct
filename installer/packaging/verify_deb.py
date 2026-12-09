#!/usr/bin/env python3
"""Verify a development Debian package without installing it."""

import argparse
import hashlib
import importlib
import json
import os
import stat
import subprocess
import sys
import tempfile

from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def command(*arguments):
    return subprocess.run(
        arguments,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=120,
        check=True,
    ).stdout.strip()


def digest(path):
    with path.open("rb") as handle:
        return hashlib.file_digest(
            handle, "sha256"
        ).hexdigest()


def verify(package):
    package = Path(package).resolve()

    require(
        package.is_file(),
        "Package unavailable",
    )

    require(
        command(
            "dpkg-deb", "-f",
            str(package), "Package"
        ) == "cloudstick-installer",
        "Unexpected package identity",
    )

    require(
        command(
            "dpkg-deb", "-f",
            str(package), "Version"
        ) == "0.5.0~dev1",
        "Unexpected package version",
    )

    require(
        command(
            "dpkg-deb", "-f",
            str(package), "Architecture"
        ) == "all",
        "Unexpected architecture",
    )

    require(
        command("dpkg-deb", "-f", str(package), "Depends")
        == "python3, openssh-client",
        "Unexpected core package dependencies",
    )
    require(
        command("dpkg-deb", "-f", str(package), "Recommends")
        == "python3-tk",
        "Unexpected graphical package recommendation",
    )

    with tempfile.TemporaryDirectory(
        prefix="cloudstick-package-check-"
    ) as directory:

        extracted = Path(directory) / "extracted"
        control = Path(directory) / "control"

        command(
            "dpkg-deb", "-x",
            str(package), str(extracted)
        )

        command(
            "dpkg-deb", "-e",
            str(package), str(control)
        )

        app = (
            extracted
            / "usr/lib/cloudstick-installer"
        )

        for name in (
            "preinst",
            "postinst",
            "prerm",
            "postrm",
            "triggers",
        ):
            require(
                not (control / name).exists(),
                "Unexpected automatic execution: "
                + name,
            )

        for path in extracted.rglob("*"):
            info = path.lstat()

            require(
                stat.S_ISREG(info.st_mode)
                or stat.S_ISDIR(info.st_mode),
                "Unexpected packaged file type",
            )

            require(
                not info.st_mode & 0o022,
                "Unsafe package permissions",
            )

            if path.is_dir():
                require(
                    stat.S_IMODE(info.st_mode)
                    == 0o755,
                    "Unexpected directory permissions",
                )

        manifest_path = app / "manifest.json"

        require(
            digest(manifest_path)
            == digest(
                ROOT / "installer/manifest.json"
            ),
            "Packaged manifest differs from source",
        )

        manifest = json.loads(
            manifest_path.read_text()
        )

        for name, record in manifest.items():
            target = app / "payload" / name

            require(
                digest(target) == record["sha256"],
                "Payload checksum mismatch: " + name,
            )

            require(
                stat.S_IMODE(target.stat().st_mode)
                == record["mode"],
                "Payload permission mismatch: " + name,
            )

        for name in (
            "install.py",
            "provision.py",
        ):
            require(
                digest(app / name)
                == digest(ROOT / "installer" / name),
                "Installer engine mismatch",
            )

        print(
            f"PASS: {len(manifest)} original payload "
            "files verified"
        )

        setup_files = sorted(
            (ROOT / "installer/setup").glob("*.py")
        )

        for source in setup_files:
            require(
                digest(app / "setup" / source.name)
                == digest(source),
                "Setup module mismatch",
            )

        print(
            f"PASS: {len(setup_files)} setup modules verified"
        )

        for component in ("manager", "agent"):

            source_files = sorted(
                source
                for source in (
                    ROOT / "installer" / component
                ).glob("*.py")
                if not source.name.startswith("test_")
            )

            expected = {
                source.name for source in source_files
            }

            actual = {
                source.name for source in (
                    app / component
                ).iterdir()
            }

            require(
                actual == expected,
                "Component inventory mismatch: "
                + component,
            )

            for source in source_files:
                target = app / component / source.name

                require(
                    digest(target) == digest(source),
                    "Component checksum mismatch",
                )

                compile(
                    target.read_bytes(),
                    str(target),
                    "exec",
                )

            # Import packaged modules in a separate,
            # isolated Python process. No operations
            # or service handlers are invoked.

            module_names = [
                source.stem
                for source in source_files
            ]

            code = (
                "import importlib,sys;"
                "sys.path.insert(0,sys.argv[1]);"
                "[importlib.import_module(name)"
                " for name in sys.argv[2:]]"
            )

            command(
                sys.executable,
                "-I", "-B", "-c", code,
                str(app / component),
                *module_names,
            )

            print(
                f"PASS: {len(source_files)} "
                f"{component} modules verified"
            )

        unit = "cloudstick-preflight@.service"
        require(
            digest(app / "systemd-reference" / unit)
            == digest(ROOT / "installer/packaging/systemd" / unit),
            "Systemd reference mismatch",
        )
        for directory in ("etc/systemd/system", "lib/systemd/system",
                          "usr/lib/systemd/system"):
            require(not (extracted / directory).exists(),
                    "Unexpected active systemd installation path")

        launcher = (
            extracted / "usr/bin/cloudstick-setup"
        )

        require(
            stat.S_IMODE(launcher.stat().st_mode)
            == 0o755,
            "Launcher is not executable",
        )

        # Execute the packaged read-only verifier.

        result = command(
            sys.executable,
            "-I", "-B",
            str(app / "install.py"),
            "verify",
        )

        require(
            result.startswith("PASS:"),
            "Packaged payload verification failed",
        )

        # Run the configuration self-test directly
        # from the extracted package.

        result = command(
            sys.executable,
            "-I", "-B",
            str(app / "setup/launcher.py"),
            "--self-test",
        )

        require(
            "PASS: Preview model self-test"
            in result,
            "Packaged configuration test failed",
        )

        print(
            "PASS: Extracted package self-tests"
        )

        print(
            "PASS: No automatic installation hooks"
        )

    print("Package size:", package.stat().st_size)
    print("Package SHA256:", digest(package))
    print("SUCCESS: Integrated package verified")
    print("No package installed")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("package")
    args = parser.parse_args()

    verify(args.package)


if __name__ == "__main__":
    main()
