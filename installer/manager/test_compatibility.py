import json
import subprocess
import unittest

from unittest.mock import patch

import compatibility as compat
from ssh_connection import Device


def fixture():
    return {
        "model": "Raspberry Pi Zero 2 W",
        "architecture": "aarch64",
        "os_id": "debian",
        "os_version": "13",
        "kernel": "6.18.60",
        "available_storage": 40 * 1024**3,
        "available_memory": 250 * 1024**2,
        "pi_account_matches": True,
        "systemd_running": True,
        "usb_controller_available": False,
        "installation_paths": ["ABSENT"] * 10,
    }


class TestCompatibility(unittest.TestCase):

    def test_compatible_device(self):
        result = compat.assess(fixture())

        self.assertEqual(
            result["status"],
            "PRELIMINARY_COMPATIBLE",
        )
        self.assertFalse(
            result["installation_authorized"]
        )

    def test_wrong_hardware(self):
        data = fixture()
        data["model"] = "Desktop computer"

        result = compat.assess(data)

        self.assertFalse(
            result["checks"][
                "supported_hardware"
            ]
        )

    def test_wrong_os(self):
        data = fixture()
        data["os_version"] = "12"

        result = compat.assess(data)

        self.assertFalse(
            result["checks"][
                "supported_os_version"
            ]
        )

    def test_wrong_architecture(self):
        data = fixture()
        data["architecture"] = "armv7l"

        self.assertFalse(
            compat.assess(data)["checks"][
                "supported_architecture"
            ]
        )

    def test_insufficient_storage(self):
        data = fixture()
        data["available_storage"] = 1024

        self.assertFalse(
            compat.assess(data)["checks"][
                "sufficient_storage"
            ]
        )

    def test_existing_installation(self):
        data = fixture()
        data["installation_paths"][0] = (
            "PRESENT"
        )

        result = compat.assess(data)

        self.assertEqual(
            result["status"],
            "EXISTING_INSTALLATION_REVIEW",
        )

    def test_unknown_inventory(self):
        data = fixture()
        data["installation_paths"][2] = (
            "UNKNOWN"
        )

        result = compat.assess(data)

        self.assertEqual(
            result["status"],
            "INVENTORY_REVIEW_REQUIRED",
        )

    def test_invalid_account(self):
        data = fixture()
        data["pi_account_matches"] = False

        self.assertFalse(
            compat.assess(data)["checks"][
                "pi_account_matches"
            ]
        )

    def test_missing_systemd(self):
        data = fixture()
        data["systemd_running"] = False

        self.assertFalse(
            compat.assess(data)["checks"][
                "systemd_running"
            ]
        )

    def test_missing_field(self):
        data = fixture()
        del data["model"]

        with self.assertRaises(ValueError):
            compat.assess(data)

    def test_invalid_resource(self):
        data = fixture()
        data["available_memory"] = -1

        with self.assertRaises(ValueError):
            compat.assess(data)

    def test_invalid_boolean(self):
        data = fixture()
        data["systemd_running"] = "yes"

        with self.assertRaises(ValueError):
            compat.assess(data)

    def test_trust_required(self):
        with patch.object(
            compat.subprocess, "run"
        ) as run:
            with self.assertRaises(ValueError):
                compat.inspect_remote(
                    Device("test.local"),
                    None,
                )

            run.assert_not_called()

    def test_remote_assessment(self):
        response = subprocess.CompletedProcess(
            ["ssh"],
            0,
            json.dumps(fixture()),
            "",
        )

        with patch.object(
            compat.subprocess,
            "run",
            return_value=response,
        ) as run:
            result = compat.inspect_remote(
                Device("test.local"),
                "/tmp/cloudstick-trust-test/"
                "known_hosts",
            )

        self.assertEqual(
            result["status"],
            "PRELIMINARY_COMPATIBLE",
        )

        self.assertFalse(
            run.call_args.kwargs["shell"]
        )

        self.assertFalse(
            result["changes_performed"]
        )

    def test_remote_timeout(self):
        with patch.object(
            compat.subprocess,
            "run",
            side_effect=subprocess.TimeoutExpired(
                "ssh", 30
            ),
        ):
            result = compat.inspect_remote(
                Device("test.local"),
                "/tmp/cloudstick-trust-test/"
                "known_hosts",
            )

        self.assertEqual(
            result["status"],
            "CONNECTION_TIMEOUT",
        )

    def test_probe_source_compiles(self):
        compile(
            compat.PROBE,
            "remote-probe",
            "exec",
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
