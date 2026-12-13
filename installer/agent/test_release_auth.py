#!/usr/bin/env python3
"""Actual Ed25519 verification with disposable keys."""

import hashlib
import json
import os
import subprocess
import tempfile
import unittest

from pathlib import Path

from diagnostics import ComponentFailure
from package_staging import PackageStaging

from release_auth import (
    NAMESPACE,
    ReleaseRejected,
    canonical,
    validate_manifest,
    verify_release,
    stage_authenticated_release,
)


class TestReleaseAuthentication(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)

        cls.directory = Path(cls.temp.name)

        for name in ("trusted", "untrusted"):
            subprocess.run(
                [
                    "/usr/bin/ssh-keygen",
                    "-q",
                    "-t", "ed25519",
                    "-N", "",
                    "-f", str(cls.directory / name),
                ],
                check=True,
                timeout=15,
                capture_output=True,
            )

        cls.public_key = " ".join(
            (cls.directory / "trusted.pub")
            .read_text().split()[:2]
        )

        cls.other_key = " ".join(
            (cls.directory / "untrusted.pub")
            .read_text().split()[:2]
        )

    def setUp(self):
        self.temp_case = tempfile.TemporaryDirectory()

        self.addCleanup(
            self.temp_case.cleanup
        )

        self.folder = Path(
            self.temp_case.name
        )

        self.package = self.folder / (
            "cloudstick-installer_"
            "0.5.0~dev1_all.deb"
        )

        self.package.write_bytes(
            b"Synthetic package content"
        )

        self.package.chmod(0o600)

        self.data = {
            "schema": 1,
            "product": "cloudstick-installer",
            "version": "0.5.0~dev1",
            "architecture": "all",
            "filename": self.package.name,
            "source_commit": "a" * 40,
            "sha256": hashlib.sha256(
                self.package.read_bytes()
            ).hexdigest(),
            "size": self.package.stat().st_size,
        }

        self.raw = canonical(self.data)
        self.signature = self.sign(self.raw)

    def sign(
        self,
        raw,
        key="trusted",
        namespace=NAMESPACE,
    ):
        result = subprocess.run(
            [
                "/usr/bin/ssh-keygen",
                "-Y", "sign",
                "-f", str(self.directory / key),
                "-n", namespace,
            ],
            input=raw,
            capture_output=True,
            timeout=15,
            check=True,
        )

        return result.stdout

    def verify(self, **changes):
        values = {
            "package": self.package,
            "raw": self.raw,
            "signature": self.signature,
            "trusted_public_key": self.public_key,
            "expected_version": "0.5.0~dev1",
            "expected_commit": "a" * 40,
        }

        values.update(changes)

        return verify_release(**values)

    def test_authentic_package(self):
        result = self.verify()

        self.assertTrue(
            result["publisher_authenticated"]
        )

        self.assertFalse(
            result["installation_authorized"]
        )

        self.assertFalse(
            result["package_executed"]
        )

    def test_wrong_trusted_key(self):
        with self.assertRaises(ReleaseRejected):
            self.verify(
                trusted_public_key=self.other_key
            )

    def test_untrusted_signature(self):
        with self.assertRaises(ReleaseRejected):
            self.verify(
                signature=self.sign(
                    self.raw,
                    key="untrusted",
                )
            )

    def test_wrong_namespace(self):
        with self.assertRaises(ReleaseRejected):
            self.verify(
                signature=self.sign(
                    self.raw,
                    namespace="other-project",
                )
            )

    def test_modified_manifest(self):
        self.data["source_commit"] = "b" * 40

        with self.assertRaises(ReleaseRejected):
            self.verify(
                raw=canonical(self.data)
            )

    def test_modified_package(self):
        old = self.package.read_bytes()

        self.package.write_bytes(
            b"X" + old[1:]
        )

        with self.assertRaises(ComponentFailure):
            self.verify()

    def test_wrong_release_version(self):
        with self.assertRaises(ReleaseRejected):
            self.verify(
                expected_version="0.4.0"
            )

    def test_wrong_source_commit(self):
        with self.assertRaises(ReleaseRejected):
            self.verify(
                expected_commit="b" * 40
            )

    def test_unsafe_public_key(self):
        with self.assertRaises(ReleaseRejected):
            self.verify(
                trusted_public_key=(
                    self.public_key
                    + "\nother-signer"
                )
            )

    def test_invalid_signature(self):
        with self.assertRaises(ReleaseRejected):
            self.verify(
                signature=b"not a signature"
            )

    def test_duplicate_manifest_field(self):
        raw = self.raw.replace(
            b'"schema":1',
            b'"schema":1,"schema":1',
        )

        with self.assertRaises(ReleaseRejected):
            validate_manifest(raw)

    def test_noncanonical_manifest(self):
        with self.assertRaises(ReleaseRejected):
            validate_manifest(
                self.raw + b" "
            )

    def test_invalid_filename(self):
        self.data["filename"] = "../bad.deb"

        with self.assertRaises(ReleaseRejected):
            validate_manifest(
                canonical(self.data)
            )

    def test_invalid_package_size(self):
        self.data["size"] = True

        with self.assertRaises(ReleaseRejected):
            validate_manifest(
                canonical(self.data)
            )

    def test_invalid_architecture(self):
        self.data["architecture"] = "amd64"

        with self.assertRaises(ReleaseRejected):
            validate_manifest(
                canonical(self.data)
            )

    def test_authenticated_staging(self):
        staging = PackageStaging(
            self.folder / "staged"
        )

        result = stage_authenticated_release(
            staging,
            self.package,
            self.raw,
            self.signature,
            self.public_key,
            "0.5.0~dev1",
            "a" * 40,
        )

        self.assertTrue(
            result["publisher_authenticated"]
        )

        self.assertFalse(
            result["installation_authorized"]
        )

        self.assertEqual(
            Path(result["path"]).read_bytes(),
            self.package.read_bytes(),
        )

    def test_untrusted_staging_blocked(self):
        staging = PackageStaging(
            self.folder / "staged"
        )

        with self.assertRaises(ReleaseRejected):
            stage_authenticated_release(
                staging,
                self.package,
                self.raw,
                self.signature,
                self.other_key,
                "0.5.0~dev1",
                "a" * 40,
            )

        self.assertEqual(
            list(staging.directory.glob("*.deb")),
            [],
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
