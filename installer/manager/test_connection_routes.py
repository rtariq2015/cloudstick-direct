import base64
import struct
import tempfile
import unittest

from pathlib import Path

from device_registry import (
    Registry,
    EnrollmentBlocked,
    fingerprint,
)

from ssh_connection import Device

from connection_routes import (
    ConnectionRoutes,
    validate_tailscale_address,
)


def public_key():
    raw = (
        struct.pack(">I", 11)
        + b"ssh-ed25519"
        + struct.pack(">I", 32)
        + b"x" * 32
    )

    return (
        "ssh-ed25519 "
        + base64.b64encode(raw).decode()
    )


class TestConnectionRoutes(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

        self.directory = (
            Path(self.temp.name) / "registry"
        )

        self.registry = Registry(
            self.directory
        )

        self.key = public_key()

        self.registry.enroll(
            "CloudStick-Test",
            Device("cloudstick-test.local"),
            self.key,
            fingerprint(self.key),
        )

        self.routes = ConnectionRoutes(
            self.registry
        )

    def register(self):
        return self.routes.register_tailscale(
            "CloudStick-Test",
            "100.100.100.10",
        )

    def test_valid_private_address(self):
        self.assertEqual(
            validate_tailscale_address(
                "100.100.100.10"
            ),
            "100.100.100.10",
        )

    def test_valid_magicdns(self):
        self.assertEqual(
            validate_tailscale_address(
                "cloudstick.example.ts.net"
            ),
            "cloudstick.example.ts.net",
        )

    def test_unsafe_addresses_rejected(self):
        for address in (
            "8.8.8.8",
            "192.168.1.2",
            "127.0.0.1",
            "https://cloudstick.example.ts.net",
            "cloudstick.example.ts.net/path",
            "cloudstick;command",
            None,
        ):
            with self.subTest(address=address):
                with self.assertRaises(
                    EnrollmentBlocked
                ):
                    validate_tailscale_address(
                        address
                    )

    def test_route_persists(self):
        self.register()

        reopened = ConnectionRoutes(
            Registry(self.directory)
        )

        self.assertEqual(
            reopened.get_tailscale(
                "CloudStick-Test"
            ),
            "100.100.100.10",
        )

    def test_saved_route_not_marked_verified(self):
        result = self.register()

        self.assertEqual(
            result["status"],
            "ROUTE_SAVED_UNVERIFIED",
        )

    def test_local_first(self):
        self.register()

        candidates = self.routes.candidates(
            "CloudStick-Test"
        )

        self.assertEqual(
            [route for route, _ in candidates],
            ["local", "tailscale"],
        )

    def test_local_only(self):
        self.register()

        candidates = self.routes.candidates(
            "CloudStick-Test", "local"
        )

        self.assertEqual(
            len(candidates), 1
        )

        self.assertEqual(
            candidates[0][0], "local"
        )

    def test_tailscale_only(self):
        self.register()

        candidates = self.routes.candidates(
            "CloudStick-Test", "tailscale"
        )

        self.assertEqual(
            len(candidates), 1
        )

        self.assertEqual(
            candidates[0][1].host,
            "100.100.100.10",
        )

    def test_missing_tailscale_route(self):
        with self.assertRaises(
            EnrollmentBlocked
        ):
            self.routes.candidates(
                "CloudStick-Test",
                "tailscale",
            )

    def test_fallback_retains_identity(self):
        self.register()
        calls = []

        def probe(device, known_hosts):
            calls.append(device.host)

            self.assertEqual(
                known_hosts.read_text(),
                "cloudstick-enrolled "
                + self.key + "\n",
            )

            if len(calls) == 1:
                return {
                    "status":
                        "CONNECTION_UNAVAILABLE"
                }

            return {
                "status": "CONNECTED"
            }

        result = self.routes.inspect(
            "CloudStick-Test", probe
        )

        self.assertEqual(
            result["connection_route"],
            "tailscale",
        )

        self.assertEqual(
            len(calls), 2
        )

    def test_identity_failure_blocks_fallback(self):
        self.register()
        calls = []

        def probe(device, known_hosts):
            calls.append(device.host)

            return {
                "status":
                    "HOST_IDENTITY_REJECTED"
            }

        result = self.routes.inspect(
            "CloudStick-Test", probe
        )

        self.assertEqual(
            result["status"],
            "HOST_IDENTITY_REJECTED",
        )

        self.assertEqual(
            len(calls), 1
        )

    def test_authentication_blocks_fallback(self):
        self.register()
        calls = []

        def probe(device, known_hosts):
            calls.append(device.host)

            return {
                "status":
                    "AUTHENTICATION_REQUIRED"
            }

        self.routes.inspect(
            "CloudStick-Test", probe
        )

        self.assertEqual(
            len(calls), 1
        )

    def test_success_does_not_fallback(self):
        self.register()
        calls = []

        def probe(device, known_hosts):
            calls.append(device.host)
            return {"status": "CONNECTED"}

        result = self.routes.inspect(
            "CloudStick-Test", probe
        )

        self.assertEqual(
            result["connection_route"],
            "local",
        )

        self.assertEqual(
            len(calls), 1
        )

    def test_invalid_mode(self):
        with self.assertRaises(
            EnrollmentBlocked
        ):
            self.routes.candidates(
                "CloudStick-Test",
                "public",
            )

    def test_unknown_device(self):
        with self.assertRaises(
            EnrollmentBlocked
        ):
            self.routes.register_tailscale(
                "Unknown",
                "100.100.100.10",
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
