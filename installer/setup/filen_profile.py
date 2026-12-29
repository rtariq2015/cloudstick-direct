#!/usr/bin/env python3
"""Create private persistent Filen profile directories."""

import argparse
import os
import stat
import tempfile
from pathlib import Path

DIRECTORIES = (
    "config",
    "usb-backup",
    "usb-backup/home",
    "usb-backup/config",
    "usb-backup/cache",
    "usb-backup/data",
)


class ProfileBlocked(RuntimeError):
    pass


def check_private_directory(path):
    info = path.lstat()

    if not stat.S_ISDIR(info.st_mode):
        raise ProfileBlocked("Not a regular directory")

    if info.st_uid != os.geteuid():
        raise ProfileBlocked("Unexpected directory owner")

    if stat.S_IMODE(info.st_mode) != 0o700:
        raise ProfileBlocked("Unsafe directory permissions")


def create_profile(root, allow_pi_home=False):
    root = Path(root)

    if allow_pi_home:
        if root != Path("/home/pi/cloudstick-filen"):
            raise ProfileBlocked(
                "Unexpected production profile"
            )

        info = root.parent.lstat()

        if (
            not stat.S_ISDIR(info.st_mode)
            or info.st_uid != os.geteuid()
            or os.geteuid() != 1000
            or info.st_mode & 0o022
        ):
            raise ProfileBlocked("Unsafe Pi home directory")
    else:
        check_private_directory(root.parent)

    # Refuse an existing profile rather than replacing
    # authentication data or synchronization history.
    if os.path.lexists(root):
        raise ProfileBlocked("Existing profile protected")

    root.mkdir(mode=0o700)
    root.chmod(0o700)

    check_private_directory(root)

    for name in DIRECTORIES:
        path = root / name

        check_private_directory(path.parent)

        path.mkdir(mode=0o700)
        path.chmod(0o700)

        check_private_directory(path)

    for name in reversed(DIRECTORIES):
        fd = os.open(
            root / name,
            os.O_RDONLY
            | os.O_DIRECTORY
            | os.O_NOFOLLOW,
        )

        try:
            os.fsync(fd)
        finally:
            os.close(fd)

    for path in (root, root.parent):
        fd = os.open(
            path,
            os.O_RDONLY
            | os.O_DIRECTORY
            | os.O_NOFOLLOW,
        )

        try:
            os.fsync(fd)
        finally:
            os.close(fd)

    return {
        "root": root,
        "auth": root / "config"
                / "filen-cli-auth-config.txt",
        "profile": root / "usb-backup",
    }


def self_test():
    with tempfile.TemporaryDirectory() as td:
        parent = Path(td)

        root = parent / "cloudstick-filen"

        result = create_profile(root)

        for name in DIRECTORIES:
            check_private_directory(root / name)

        print("PASS: All six profile directories created")
        print("PASS: Private directory permissions")

        assert not result["auth"].exists()

        print("PASS: No credentials generated")

        database = (
            result["profile"]
            / "config"
            / "synthetic-test.db"
        )

        database.write_bytes(
            b"synthetic synchronization history"
        )

        try:
            create_profile(root)
        except ProfileBlocked:
            print("PASS: Existing profile protected")
        else:
            raise RuntimeError(
                "Existing profile accepted"
            )

        assert database.read_bytes() == (
            b"synthetic synchronization history"
        )

        print("PASS: Existing synchronization history preserved")

        link = parent / "unsafe-link"
        link.symlink_to(root)

        try:
            create_profile(link)
        except ProfileBlocked:
            print("PASS: Symbolic link rejected")
        else:
            raise RuntimeError("Unsafe link accepted")

        unsafe = parent / "unsafe-parent"
        unsafe.mkdir(mode=0o755)
        unsafe.chmod(0o755)

        try:
            create_profile(unsafe / "profile")
        except ProfileBlocked:
            print("PASS: Unsafe parent rejected")
        else:
            raise RuntimeError(
                "Unsafe parent accepted"
            )

    print("SUCCESS: Persistent Filen profile tests")
    print("Only disposable directories were modified")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "action", choices=("self-test",)
    )
    parser.parse_args()
    self_test()


if __name__ == "__main__":
    main()
