#!/usr/bin/env python3
"""USB boot configuration file-writing candidate."""

import hashlib
import os
import stat
import tempfile
import unittest
from pathlib import Path

from boot_config import configure_text


class BootWriteBlocked(RuntimeError):
    pass


def read_regular(path):
    fd = os.open(
        path,
        os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
    )

    with os.fdopen(fd, "rb") as handle:
        info = os.fstat(handle.fileno())

        if not stat.S_ISREG(info.st_mode):
            raise BootWriteBlocked("Unexpected file type")

        if info.st_uid != os.geteuid():
            raise BootWriteBlocked("Unexpected file owner")

        if info.st_mode & 0o022:
            raise BootWriteBlocked("Unsafe file permissions")

        if info.st_nlink != 1:
            raise BootWriteBlocked("Unexpected file links")

        data = handle.read(1048577)

        if len(data) > 1048576:
            raise BootWriteBlocked("Configuration too large")

    return data, info


def sync_directory(directory):
    fd = os.open(
        directory,
        os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
    )

    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def update_fixture(directory):
    directory = Path(directory)

    # This implementation is restricted to disposable
    # test storage. Production boot writing is not enabled.
    if directory.resolve().parent != Path("/tmp"):
        raise BootWriteBlocked("Test directory required")

    if not directory.name.startswith("cloudstick-boot-test-"):
        raise BootWriteBlocked("Unexpected test directory")

    info = directory.lstat()

    if (
        not stat.S_ISDIR(info.st_mode)
        or info.st_uid != os.geteuid()
        or stat.S_IMODE(info.st_mode) != 0o700
    ):
        raise BootWriteBlocked("Unsafe test directory")

    return write_configuration(directory)


def write_configuration(directory, expected_original=None):
    directory = Path(directory)

    target = directory / "config.txt"
    backup = directory / "config.txt.cloudstick-original"

    original, metadata = read_regular(target)

    if (
        expected_original is not None
        and original != expected_original
    ):
        raise BootWriteBlocked(
            "Configuration changed after authorization"
        )


    proposed = configure_text(
        original.decode("utf-8")
    )["proposed"].encode("utf-8")

    if os.path.lexists(backup):
        raise BootWriteBlocked("Existing backup protected")

    fd = os.open(
        backup,
        os.O_WRONLY | os.O_CREAT |
        os.O_EXCL | os.O_NOFOLLOW,
        0o600,
    )

    with os.fdopen(fd, "wb") as handle:
        handle.write(original)
        handle.flush()
        os.fsync(handle.fileno())

    sync_directory(directory)

    fd, temporary = tempfile.mkstemp(
        prefix=".boot-config-",
        dir=directory,
    )

    try:
        with os.fdopen(fd, "wb") as handle:
            os.fchmod(
                handle.fileno(),
                stat.S_IMODE(metadata.st_mode),
            )
            handle.write(proposed)
            handle.flush()
            os.fsync(handle.fileno())

        current, current_info = read_regular(target)

        if (
            current != original
            or current_info.st_ino != metadata.st_ino
            or current_info.st_dev != metadata.st_dev
        ):
            raise BootWriteBlocked(
                "Configuration changed during preparation"
            )

        os.replace(temporary, target)
        sync_directory(directory)

        if read_regular(target)[0] != proposed:
            raise BootWriteBlocked("Configuration verification failed")

        if read_regular(backup)[0] != original:
            raise BootWriteBlocked("Backup verification failed")

        return {
            "original_sha256":
                hashlib.sha256(original).hexdigest(),
            "updated_sha256":
                hashlib.sha256(proposed).hexdigest(),
            "backup_created": True,
            "reboot_required": True,
        }

    finally:
        if os.path.lexists(temporary):
            os.unlink(temporary)


class TestBootWriter(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(
            prefix="cloudstick-boot-test-",
            dir="/tmp",
        )

        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.target = self.root / "config.txt"
        self.original = b"arm_64bit=1\n"

        self.target.write_bytes(self.original)
        self.target.chmod(0o644)

    def test_configuration_written(self):
        result = update_fixture(self.root)

        self.assertTrue(result["backup_created"])
        self.assertTrue(result["reboot_required"])

        self.assertTrue(
            self.target.read_bytes().endswith(
                b"[all]\ndtoverlay=dwc2\n"
            )
        )

    def test_original_backup_preserved(self):
        update_fixture(self.root)

        backup = (
            self.root / "config.txt.cloudstick-original"
        )

        self.assertEqual(
            backup.read_bytes(), self.original
        )

    def test_existing_backup_blocks_update(self):
        backup = (
            self.root / "config.txt.cloudstick-original"
        )

        backup.write_bytes(b"existing backup")

        with self.assertRaises(BootWriteBlocked):
            update_fixture(self.root)

        self.assertEqual(
            self.target.read_bytes(), self.original
        )

    def test_symbolic_link_rejected(self):
        self.target.unlink()
        self.target.symlink_to("/etc/passwd")

        with self.assertRaises(OSError):
            update_fixture(self.root)

    def test_existing_overlay_not_overwritten(self):
        original = b"dtoverlay=dwc2,dr_mode=host\n"
        self.target.write_bytes(original)

        with self.assertRaises(RuntimeError):
            update_fixture(self.root)

        self.assertEqual(
            self.target.read_bytes(), original
        )

    def test_production_path_blocked(self):
        with self.assertRaises(BootWriteBlocked):
            update_fixture("/boot/firmware")


if __name__ == "__main__":
    unittest.main(verbosity=2)
