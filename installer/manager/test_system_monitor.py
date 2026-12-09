import json
import subprocess
import sys
import unittest

from unittest.mock import patch

import system_monitor as monitor
from ssh_connection import Device


def fixture():
    return {
        "cpu_percent": 18.5,
        "temperature_c": 43.0,
        "memory_total": 500 * 1024**2,
        "memory_available": 250 * 1024**2,
        "storage_total": 40 * 1024**3,
        "storage_available": 30 * 1024**3,
        "uptime_seconds": 3600,
        "boot_target": "multi-user.target",
        "services": {
            unit: "active"
            for unit in monitor.UNITS
        },
    }


class TestSystemMonitor(unittest.TestCase):

    def test_valid_report(self):
        result = monitor.validate_report(
            fixture()
        )

        self.assertEqual(
            result["status"],
            "MONITORING_COMPLETE",
        )

        self.assertFalse(
            result["changes_performed"]
        )

    def test_memory_percentage(self):
        result = monitor.validate_report(
            fixture()
        )

        self.assertEqual(
            result["memory_used_percent"], 50
        )

    def test_storage_percentage(self):
        result = monitor.validate_report(
            fixture()
        )

        self.assertEqual(
            result["storage_used_percent"], 25
        )

    def test_temperature_unavailable(self):
        data = fixture()
        data["temperature_c"] = None

        result = monitor.validate_report(data)

        self.assertIsNone(
            result["temperature_c"]
        )

    def test_invalid_cpu_measurements(self):
        for value in (
            -1, 101, True, float("nan")
        ):
            with self.subTest(value=value):
                data = fixture()
                data["cpu_percent"] = value

                with self.assertRaises(ValueError):
                    monitor.validate_report(data)

    def test_invalid_memory(self):
        data = fixture()
        data["memory_available"] = (
            data["memory_total"] + 1
        )

        with self.assertRaises(ValueError):
            monitor.validate_report(data)

    def test_invalid_storage(self):
        data = fixture()
        data["storage_total"] = 0

        with self.assertRaises(ValueError):
            monitor.validate_report(data)

    def test_failed_service_reported(self):
        data = fixture()

        data["services"][
            "cloudstick-gadget.service"
        ] = "failed"

        result = monitor.validate_report(data)

        self.assertEqual(
            result["services"][
                "cloudstick-gadget.service"
            ],
            "failed",
        )

    def test_unknown_service_not_healthy(self):
        data = fixture()

        data["services"][
            "cloudstick.service"
        ] = "unknown"

        result = monitor.validate_report(data)

        self.assertEqual(
            result["services"][
                "cloudstick.service"
            ],
            "unknown",
        )

    def test_unexpected_service_rejected(self):
        data = fixture()

        data["services"]["other.service"] = (
            "active"
        )

        with self.assertRaises(ValueError):
            monitor.validate_report(data)

    def test_invalid_boot_target(self):
        data = fixture()
        data["boot_target"] = "invalid"

        with self.assertRaises(ValueError):
            monitor.validate_report(data)

    def test_trusted_connection_required(self):
        with self.assertRaises(ValueError):
            monitor.inspect_remote(
                Device("test.local"),
                None,
            )

    def test_remote_transport(self):
        completed = subprocess.CompletedProcess(
            ["ssh"],
            0,
            json.dumps(fixture()),
            "",
        )

        with patch.object(
            monitor.subprocess,
            "run",
            return_value=completed,
        ) as run:

            result = monitor.inspect_remote(
                Device("test.local"),
                "/tmp/cloudstick-trust-test/"
                "known_hosts",
            )

        self.assertEqual(
            result["status"],
            "MONITORING_COMPLETE",
        )

        self.assertFalse(
            run.call_args.kwargs["shell"]
        )

    def test_timeout(self):
        with patch.object(
            monitor.subprocess,
            "run",
            side_effect=subprocess.TimeoutExpired(
                "ssh", 35
            ),
        ):
            result = monitor.inspect_remote(
                Device("test.local"),
                "/tmp/cloudstick-trust-test/"
                "known_hosts",
            )

        self.assertEqual(
            result["status"],
            "CONNECTION_TIMEOUT",
        )

    def test_actual_local_read_only_probe(self):
        result = subprocess.run(
            [
                sys.executable,
                "-I", "-B", "-c",
                monitor.PROBE,
            ],
            capture_output=True,
            text=True,
            timeout=25,
            check=True,
        )

        report = monitor.validate_report(
            json.loads(result.stdout)
        )

        self.assertEqual(
            report["status"],
            "MONITORING_COMPLETE",
        )

        self.assertFalse(
            report["changes_performed"]
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
