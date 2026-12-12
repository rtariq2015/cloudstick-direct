import json
import subprocess
import unittest
from unittest.mock import patch

import ssh_connection as ssh


class TestSSHConnection(unittest.TestCase):

    def setUp(self):
        self.device = ssh.Device(
            "cloudstick-test.local"
        )

    def result(self, code, stdout="", stderr=""):
        return subprocess.CompletedProcess(
            ["ssh"], code, stdout, stderr
        )

    def test_hostname(self):
        self.assertEqual(
            self.device.host,
            "cloudstick-test.local",
        )

    def test_ipv4(self):
        device = ssh.Device("192.168.1.100")
        self.assertEqual(
            device.host, "192.168.1.100"
        )

    def test_injection_rejected(self):
        for host in (
            "-oProxyCommand=bad",
            "host;command",
            "host\ncommand",
            "user@host",
            "../host",
            "host name",
            "host..local",
        ):
            with self.subTest(host=host):
                with self.assertRaises(
                    ssh.ConnectionBlocked
                ):
                    ssh.Device(host)

    def test_invalid_username(self):
        with self.assertRaises(
            ssh.ConnectionBlocked
        ):
            ssh.Device(
                "test.local",
                "pi;command",
            )

    def test_invalid_ports(self):
        for port in (0, -1, 65536, True, "22"):
            with self.subTest(port=port):
                with self.assertRaises(
                    ssh.ConnectionBlocked
                ):
                    ssh.Device(
                        "test.local", port=port
                    )

    def test_strict_host_identity(self):
        args = ssh.ssh_arguments(self.device)

        self.assertIn(
            "StrictHostKeyChecking=yes", args
        )
        self.assertIn("BatchMode=yes", args)
        self.assertIn(
            "PasswordAuthentication=no", args
        )
        self.assertIn(
            "ClearAllForwardings=yes", args
        )
        self.assertNotIn(
            "StrictHostKeyChecking=no", args
        )

    def test_connected_pi(self):
        identity = {
            "hostname": "cloudstick-test",
            "architecture": "aarch64",
            "model": "Raspberry Pi Zero 2 W",
        }

        with patch.object(
            ssh.subprocess,
            "run",
            return_value=self.result(
                0, json.dumps(identity)
            ),
        ) as run:
            report = ssh.inspect_device(
                self.device
            )

        self.assertTrue(report["connected"])
        self.assertTrue(
            report["identity"][
                "supported_hardware"
            ]
        )
        self.assertFalse(
            report["changes_performed"]
        )
        self.assertFalse(
            run.call_args.kwargs["shell"]
        )

    def test_wrong_hardware(self):
        data = {
            "hostname": "test-pc",
            "architecture": "x86_64",
            "model": "Desktop computer",
        }

        self.assertFalse(
            ssh.validate_identity(data)[
                "supported_hardware"
            ]
        )

    def test_invalid_response(self):
        with patch.object(
            ssh.subprocess,
            "run",
            return_value=self.result(
                0, "invalid JSON"
            ),
        ):
            report = ssh.inspect_device(
                self.device
            )

        self.assertFalse(report["connected"])
        self.assertEqual(
            report["status"],
            "INVALID_REMOTE_RESPONSE",
        )

    def test_connection_timeout(self):
        with patch.object(
            ssh.subprocess,
            "run",
            side_effect=subprocess.TimeoutExpired(
                "ssh", 25
            ),
        ):
            report = ssh.inspect_device(
                self.device
            )

        self.assertEqual(
            report["status"],
            "CONNECTION_TIMEOUT",
        )

    def test_authentication_error(self):
        with patch.object(
            ssh.subprocess,
            "run",
            return_value=self.result(
                255,
                stderr="Permission denied",
            ),
        ):
            report = ssh.inspect_device(
                self.device
            )

        self.assertEqual(
            report["status"],
            "AUTHENTICATION_REQUIRED",
        )

    def test_changed_host_key(self):
        with patch.object(
            ssh.subprocess,
            "run",
            return_value=self.result(
                255,
                stderr=(
                    "Host key verification failed."
                ),
            ),
        ):
            report = ssh.inspect_device(
                self.device
            )

        self.assertEqual(
            report["status"],
            "HOST_IDENTITY_REJECTED",
        )

    def test_reconnection_success(self):
        with (
            patch.object(
                ssh,
                "inspect_device",
                side_effect=[
                    {
                        "connected": False,
                        "status":
                            "CONNECTION_TIMEOUT",
                    },
                    {
                        "connected": True,
                        "status": "CONNECTED",
                    },
                ],
            ),
            patch.object(ssh.time, "sleep"),
        ):
            report = ssh.reconnect(
                self.device
            )

        self.assertTrue(report["connected"])
        self.assertEqual(report["attempts"], 2)

    def test_retry_limit(self):
        with (
            patch.object(
                ssh,
                "inspect_device",
                side_effect=lambda _: {
                    "connected": False,
                    "status":
                        "CONNECTION_UNAVAILABLE",
                },
            ) as inspect,
            patch.object(ssh.time, "sleep"),
        ):
            report = ssh.reconnect(
                self.device
            )

        self.assertEqual(inspect.call_count, 3)
        self.assertEqual(report["attempts"], 3)

    def test_no_retry_on_identity_failure(self):
        with patch.object(
            ssh,
            "inspect_device",
            return_value={
                "connected": False,
                "status":
                    "HOST_IDENTITY_REJECTED",
            },
        ) as inspect:
            report = ssh.reconnect(
                self.device
            )

        inspect.assert_called_once()
        self.assertEqual(report["attempts"], 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
