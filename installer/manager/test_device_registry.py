import base64
import sqlite3
import struct
import tempfile
import unittest

from pathlib import Path
from unittest.mock import patch

import device_registry as registry
import ssh_connection as ssh


def synthetic_key(value=1):
    raw = (
        struct.pack(">I", 11)
        + b"ssh-ed25519"
        + struct.pack(">I", 32)
        + bytes([value]) * 32
    )

    return (
        "ssh-ed25519 "
        + base64.b64encode(raw).decode("ascii")
    )


class TestDeviceRegistry(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

        self.directory = (
            Path(self.temp.name) / "registry"
        )

        self.registry = registry.Registry(
            self.directory
        )

        self.device = ssh.Device(
            "cloudstick-test.local"
        )

        self.key = synthetic_key()

        self.fp = registry.fingerprint(self.key)

    def enroll(self):
        return self.registry.enroll(
            "CloudStick-Test",
            self.device,
            self.key,
            self.fp,
        )

    def test_registration(self):
        result = self.enroll()
        self.assertEqual(
            result["fingerprint"], self.fp
        )

    def test_persistent_registration(self):
        self.enroll()

        reopened = registry.Registry(
            self.directory
        )

        self.assertEqual(
            reopened.names(),
            ["CloudStick-Test"],
        )

    def test_wrong_fingerprint(self):
        with self.assertRaises(
            registry.EnrollmentBlocked
        ):
            self.registry.enroll(
                "CloudStick-Test",
                self.device,
                self.key,
                registry.fingerprint(
                    synthetic_key(2)
                ),
            )

        self.assertEqual(
            self.registry.names(), []
        )

    def test_duplicate_registration(self):
        self.enroll()

        with self.assertRaises(
            registry.EnrollmentBlocked
        ):
            self.enroll()

    def test_same_key_different_device(self):
        self.enroll()

        with self.assertRaises(
            registry.EnrollmentBlocked
        ):
            self.registry.enroll(
                "Another-Device",
                ssh.Device("another.local"),
                self.key,
                self.fp,
            )

    def test_invalid_public_key(self):
        for key in (
            "invalid",
            "ssh-rsa AAAA",
            "ssh-ed25519 AAAA",
            self.key + "\nextra",
        ):
            with self.subTest(key=key):
                with self.assertRaises(
                    registry.EnrollmentBlocked
                ):
                    registry.validate_public_key(
                        key
                    )

    def test_unknown_device(self):
        with self.assertRaises(
            registry.EnrollmentBlocked
        ):
            self.registry.get("Unknown")

    def test_database_private_permissions(self):
        self.assertEqual(
            self.registry.path.stat().st_mode
            & 0o777,
            0o600,
        )

    def test_corrupted_identity_rejected(self):
        self.enroll()

        with sqlite3.connect(
            self.registry.path
        ) as db:
            db.execute(
                "UPDATE devices SET fingerprint=?",
                ("invalid",),
            )

        with self.assertRaises(
            registry.EnrollmentBlocked
        ):
            self.registry.get("CloudStick-Test")

    def test_pinned_ssh_inspection(self):
        self.enroll()

        def inspect(device, known_hosts):
            self.assertEqual(
                device.host,
                self.device.host,
            )

            self.assertEqual(
                known_hosts.read_text(),
                "cloudstick-enrolled "
                + self.key + "\n",
            )

            arguments = ssh.ssh_arguments(
                device,
                known_hosts=known_hosts,
            )

            self.assertIn(
                "GlobalKnownHostsFile=/dev/null",
                arguments,
            )

            self.assertIn(
                "StrictHostKeyChecking=yes",
                arguments,
            )

            self.assertIn(
                "HostKeyAlgorithms=ssh-ed25519",
                arguments,
            )

            return {
                "connected": True,
                "status": "CONNECTED",
            }

        with patch.object(
            registry,
            "inspect_device",
            side_effect=inspect,
        ):
            result = self.registry.inspect(
                "CloudStick-Test"
            )

        self.assertTrue(result["connected"])

    def test_invalid_trust_path(self):
        with self.assertRaises(
            ssh.ConnectionBlocked
        ):
            ssh.ssh_arguments(
                self.device,
                known_hosts="/tmp/unsafe",
            )


    def test_registry_permissions_rechecked(self):
        self.enroll()

        self.registry.path.chmod(0o644)

        with self.assertRaises(
            registry.EnrollmentBlocked
        ):
            self.registry.names()

    def test_registry_replacement_symlink_rejected(self):
        self.enroll()

        original = self.registry.path
        saved = original.with_name("saved.sqlite3")

        original.rename(saved)
        original.symlink_to(saved)

        with self.assertRaises(
            registry.EnrollmentBlocked
        ):
            self.registry.names()

    def test_registry_directory_permissions_rechecked(self):
        self.enroll()

        self.directory.chmod(0o755)

        with self.assertRaises(
            registry.EnrollmentBlocked
        ):
            self.registry.names()


if __name__ == "__main__":
    unittest.main(verbosity=2)
