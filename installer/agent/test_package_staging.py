import hashlib
import os
import tempfile
import unittest

from pathlib import Path

from diagnostics import ComponentFailure
from package_staging import PackageStaging


class TestPackageStaging(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

        self.root = Path(self.temp.name)

        self.source = self.root / "incoming.deb"

        self.data = b"Synthetic installer" * 100

        self.source.write_bytes(self.data)

        self.sha = hashlib.sha256(
            self.data
        ).hexdigest()

        self.staging = PackageStaging(
            self.root / "staging"
        )

    def stage(self):
        return self.staging.stage(
            self.source,
            self.sha,
            len(self.data),
        )

    def destination(self):
        return self.staging.package_path(
            self.sha,
            len(self.data),
        )

    def test_verified_copy(self):
        result = self.stage()

        self.assertEqual(
            result["status"],
            "PACKAGE_STAGED",
        )

        self.assertEqual(
            self.destination().read_bytes(),
            self.data,
        )

        self.assertFalse(
            result["installation_authorized"]
        )

    def test_private_directory(self):
        self.assertEqual(
            self.staging.directory.stat().st_mode
            & 0o777,
            0o700,
        )

    def test_read_only_package(self):
        self.stage()

        self.assertEqual(
            self.destination().stat().st_mode
            & 0o777,
            0o400,
        )

    def test_existing_package_reused(self):
        self.stage()

        inode = self.destination().stat().st_ino

        result = self.stage()

        self.assertEqual(
            result["status"],
            "PACKAGE_REUSED",
        )

        self.assertEqual(
            self.destination().stat().st_ino,
            inode,
        )

    def test_incoming_changes_isolated(self):
        self.stage()

        self.source.write_bytes(b"changed")

        result = self.staging.verify_staged(
            self.sha,
            len(self.data),
        )

        self.assertEqual(
            result["status"],
            "PACKAGE_VERIFIED",
        )

    def test_incomplete_transfer(self):
        self.source.write_bytes(b"incomplete")

        with self.assertRaises(
            ComponentFailure
        ) as error:
            self.stage()

        self.assertEqual(
            error.exception.code,
            "DOWNLOAD_INCOMPLETE",
        )

        self.assertFalse(
            self.destination().exists()
        )

    def test_corrupted_transfer(self):
        self.source.write_bytes(
            b"x" * len(self.data)
        )

        with self.assertRaises(
            ComponentFailure
        ):
            self.stage()

        self.assertFalse(
            self.destination().exists()
        )

        self.assertEqual(
            list(
                self.staging.directory.glob(
                    ".incoming-*"
                )
            ),
            [],
        )

    def test_source_symlink_rejected(self):
        self.source.unlink()

        target = self.root / "target.deb"
        target.write_bytes(self.data)

        self.source.symlink_to(target)

        with self.assertRaises(
            ComponentFailure
        ):
            self.stage()

    def test_existing_corruption_not_overwritten(self):
        self.stage()

        destination = self.destination()

        destination.chmod(0o600)
        destination.write_bytes(
            b"x" * len(self.data)
        )

        before = destination.read_bytes()

        with self.assertRaises(
            ComponentFailure
        ):
            self.stage()

        self.assertEqual(
            destination.read_bytes(),
            before,
        )

    def test_concurrent_staging_blocked(self):
        with self.staging.lock():
            with self.assertRaises(
                ComponentFailure
            ) as error:
                self.stage()

            self.assertEqual(
                error.exception.code,
                "STAGING_BUSY",
            )

    def test_reopen_and_verify(self):
        self.stage()

        reopened = PackageStaging(
            self.staging.directory
        )

        result = reopened.verify_staged(
            self.sha,
            len(self.data),
        )

        self.assertEqual(
            result["status"],
            "PACKAGE_VERIFIED",
        )

    def test_missing_source(self):
        self.source.unlink()

        with self.assertRaises(
            ComponentFailure
        ):
            self.stage()

    def test_unsafe_directory(self):
        self.staging.directory.chmod(0o755)

        with self.assertRaises(
            ComponentFailure
        ):
            self.stage()

    def test_fifo_source_rejected(self):
        self.source.unlink()
        os.mkfifo(self.source, 0o600)

        with self.assertRaises(
            ComponentFailure
        ):
            self.stage()


if __name__ == "__main__":
    unittest.main(verbosity=2)
