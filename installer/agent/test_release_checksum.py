"""Disposable checksum fixtures; no keys, network or package execution."""

import hashlib
import stat
import tempfile
import unittest
from pathlib import Path

from package_staging import PackageStaging
from release_auth import canonical
from release_checksum import verify_checksum_release


def fixture(directory):
    package = Path(directory) / "cloudstick-installer_1.0_all.deb"
    package.write_bytes(b"synthetic non executable artifact")
    package.chmod(0o600)
    release = {"schema": 1, "product": "cloudstick-installer", "version": "1.0",
               "architecture": "all", "filename": package.name, "source_commit": "a" * 40,
               "sha256": hashlib.sha256(package.read_bytes()).hexdigest(),
               "size": package.stat().st_size}
    return package, canonical(release), release


class ChecksumTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.package, self.raw, self.release = fixture(self.temp.name)

    def test_receipt_never_authenticates_or_executes(self):
        result = verify_checksum_release(self.package, self.raw)
        self.assertEqual(result["release"], self.release)
        self.assertEqual(result["manifest_sha256"], hashlib.sha256(self.raw).hexdigest())
        self.assertEqual(result["status"], "CHECKSUM_PACKAGE_VERIFIED")
        self.assertTrue(result["checksum_verified"])
        self.assertNotIn("authenticated_release", result)
        for field in ("publisher_authenticated", "installation_authorized", "installation_performed",
                      "package_executed"):
            self.assertIs(result[field], False)

    def test_staging_and_reuse_reverify_0400(self):
        staging = PackageStaging(Path(self.temp.name) / "stage")
        for _ in range(2):
            result = verify_checksum_release(self.package, self.raw, staging)
            self.assertEqual(result["status"], "CHECKSUM_PACKAGE_STAGED")
            self.assertEqual(result["artifact"]["mode"], "0400")
            target = Path(result["artifact"]["path"])
            self.assertEqual(stat.S_IMODE(target.stat().st_mode), 0o400)
        target.chmod(0o600)
        with self.assertRaises(ValueError):
            verify_checksum_release(self.package, self.raw, staging)

    def test_package_tamper_is_not_new_expected_digest(self):
        self.package.write_bytes(b"X" * self.release["size"])
        with self.assertRaises(RuntimeError):
            verify_checksum_release(self.package, self.raw)

    def test_filename_mismatch(self):
        other = self.package.with_name("other.deb")
        self.package.rename(other)
        with self.assertRaises(ValueError):
            verify_checksum_release(other, self.raw)

    def test_symlink_rejected(self):
        other = Path(self.temp.name) / "other"
        self.package.rename(other)
        self.package.symlink_to(other)
        with self.assertRaises(RuntimeError):
            verify_checksum_release(self.package, self.raw)

    def test_noncanonical_manifest_rejected(self):
        with self.assertRaises(RuntimeError):
            verify_checksum_release(self.package, self.raw + b" ")

    def test_wrong_size_rejected(self):
        with self.assertRaises(RuntimeError):
            verify_checksum_release(self.package, canonical({**self.release, "size": 1}))


if __name__ == "__main__":
    unittest.main()
