import hashlib
import os
import tempfile
import unittest

from pathlib import Path
from unittest.mock import patch

import package_integrity as integrity
from diagnostics import ComponentFailure


class TestPackageIntegrity(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

        self.path = (
            Path(self.temp.name) / "package.deb"
        )

        self.data = b"Synthetic package data" * 100

        self.path.write_bytes(self.data)
        self.path.chmod(0o600)

        self.sha = hashlib.sha256(
            self.data
        ).hexdigest()

    def verify(self):
        return integrity.verify_package(
            self.path,
            self.sha,
            len(self.data),
        )

    def assert_failure(self, code):
        with self.assertRaises(
            ComponentFailure
        ) as error:
            self.verify()

        self.assertEqual(
            error.exception.code, code
        )

    def test_valid_package(self):
        result = self.verify()

        self.assertEqual(
            result["status"],
            "PACKAGE_VERIFIED",
        )

        self.assertFalse(
            result["installation_authorized"]
        )

        self.assertFalse(
            result["package_executed"]
        )

    def test_missing_package(self):
        self.path.unlink()
        self.assert_failure(
            "DOWNLOAD_INCOMPLETE"
        )

    def test_interrupted_transfer(self):
        self.path.write_bytes(
            self.data[:100]
        )

        self.assert_failure(
            "DOWNLOAD_INCOMPLETE"
        )

    def test_oversized_package(self):
        self.path.write_bytes(
            self.data + b"extra"
        )

        self.assert_failure(
            "INTEGRITY_FAILURE"
        )

    def test_corrupted_package(self):
        self.path.write_bytes(
            b"x" * len(self.data)
        )

        self.assert_failure(
            "INTEGRITY_FAILURE"
        )

    def test_symlink_rejected(self):
        target = self.path.with_name(
            "original.deb"
        )

        self.path.rename(target)
        self.path.symlink_to(target)

        self.assert_failure(
            "INTEGRITY_FAILURE"
        )

    def test_hardlink_rejected(self):
        os.link(
            self.path,
            self.path.with_name("alias.deb"),
        )

        self.assert_failure(
            "INTEGRITY_FAILURE"
        )

    def test_writable_package_rejected(self):
        self.path.chmod(0o666)

        self.assert_failure(
            "INTEGRITY_FAILURE"
        )

    def test_fifo_rejected(self):
        self.path.unlink()
        os.mkfifo(self.path, 0o600)

        self.assert_failure(
            "INTEGRITY_FAILURE"
        )

    def test_invalid_checksum(self):
        with self.assertRaises(ValueError):
            integrity.verify_package(
                self.path,
                "invalid",
                len(self.data),
            )

    def test_invalid_expected_size(self):
        for size in (
            0,
            -1,
            True,
            integrity.MAX_PACKAGE_SIZE + 1,
        ):
            with self.subTest(size=size):
                with self.assertRaises(
                    ValueError
                ):
                    integrity.verify_package(
                        self.path,
                        self.sha,
                        size,
                    )

    def test_streaming_verification(self):
        with patch.object(
            integrity,
            "CHUNK_SIZE",
            32,
        ):
            result = self.verify()

        self.assertEqual(
            result["sha256"], self.sha
        )

    def test_modified_during_verification(self):
        original_read = os.read
        changed = False

        def modify_after_read(fd, size):
            nonlocal changed

            block = original_read(fd, size)

            if block and not changed:
                changed = True

                self.path.write_bytes(
                    b"z" * len(self.data)
                )

            return block

        with patch.object(
            integrity.os,
            "read",
            side_effect=modify_after_read,
        ):
            self.assert_failure(
                "INTEGRITY_FAILURE"
            )

    def test_replaced_during_verification(self):
        original_read = os.read
        replaced = False

        def replace_after_read(fd, size):
            nonlocal replaced

            block = original_read(fd, size)

            if block and not replaced:
                replaced = True

                replacement = self.path.with_name(
                    "replacement.deb"
                )

                replacement.write_bytes(
                    self.data
                )

                replacement.chmod(0o600)

                os.replace(
                    replacement, self.path
                )

            return block

        with patch.object(
            integrity.os,
            "read",
            side_effect=replace_after_read,
        ):
            self.assert_failure(
                "INTEGRITY_FAILURE"
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
