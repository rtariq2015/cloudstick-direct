import json
import subprocess
import sys
import unittest

from unittest.mock import Mock, patch

import ssh_auth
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

    def run_probe(self, source):
        namespace = {}
        with patch("builtins.print"):
            exec(compile(source, "monitor-probe", "exec"), namespace)
        return namespace

    def batch(self, output):
        namespace = self.run_probe(monitor.PROBE.split("total_ram, available_ram = memory()")[0])
        command = namespace["command"] = Mock(return_value=output)
        result = namespace["service_states"](sorted(monitor.UNITS))
        command.assert_called_once_with([
            "/usr/bin/systemctl", "show", "--property=Id,Names,LoadState,ActiveState",
            *sorted(monitor.UNITS),
        ])
        return result

    def test_service_batch_matches_identity_and_preserves_states(self):
        states = ["active", "inactive", "failed", "activating", "deactivating",
                  "reloading", "masked", "not-installed"]
        expected = dict(zip(sorted(monitor.UNITS), states, strict=True))
        records = []
        for unit, state in reversed(expected.items()):
            load = {"masked": "masked", "not-installed": "not-found"}.get(state, "loaded")
            records.append(f"ActiveState={state if load == 'loaded' else 'inactive'}\n"
                           f"LoadState={load}\nId={unit}")
        self.assertEqual(self.batch("\n\n".join(records)), expected)

    def test_service_batch_alias_and_incomplete_output(self):
        result = self.batch("Id=sshd.service\nNames=ssh.service sshd.service\n"
                            "LoadState=loaded\nActiveState=maintenance\n\n"
                            "Id=tailscaled.service\nActiveState=active")
        self.assertEqual(result.pop("ssh.service"), "maintenance")
        self.assertEqual(set(result.values()), {"unknown"})

    def test_service_batch_ambiguous_or_missing(self):
        record = "Id=ssh.service\nLoadState=loaded\nActiveState=active"
        for output in ("", record + "\n\n" + record, record + "\nLoadState=masked",
                       record + "\nNames=other.service", record + "unexpected"):
            with self.subTest(output=output):
                self.assertEqual(set(self.batch(output).values()), {"unknown"})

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
            "cloudstick-direct-ui.service"
        ] = "unknown"

        result = monitor.validate_report(data)

        self.assertEqual(
            result["services"][
                "cloudstick-direct-ui.service"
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
            monitor,
            "run_bounded_probe",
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

        self.assertEqual(run.call_args.kwargs, {"timeout": 90, "output_limit": 16384})

    def test_timeout(self):
        with patch.object(
            monitor,
            "run_bounded_probe",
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

    def test_oversized_output_on_either_pipe_stops_both_owned_capture_paths(self):
        with patch.object(ssh_auth, "password_environment", return_value={"PATH": "/usr/bin:/bin"}):
            for run in (ssh_auth.run_bounded_probe, ssh_auth.PasswordSession().run):
                for stream in (1, 2):
                    with self.subTest(stream=stream, run=run):
                        command = [sys.executable, "-I", "-c",
                                   f"import os; os.write({stream}, b'x' * 257)"]
                        with self.assertRaises(ssh_auth.ProbeOutputLimit):
                            run(command, timeout=2, output_limit=256)

    def test_bounded_capture_drains_both_pipes(self):
        command = [sys.executable, "-I", "-c", "import os; os.write(1,b'a'*128); os.write(2,b'b'*128)"]
        result = ssh_auth.run_bounded_probe(command, timeout=2, output_limit=256)
        self.assertEqual(result.returncode, 0)
        self.assertEqual((result.stdout, result.stderr), ("a" * 128, "b" * 128))

    def test_password_report_uses_same_bound_and_oversize_is_sanitized(self):
        session = Mock()
        session.run.side_effect = ssh_auth.ProbeOutputLimit("raw content must not appear")
        report = monitor.inspect_remote(Device("test.local"), "/tmp/cloudstick-trust-test/known_hosts",
                                        password_session=session)
        self.assertEqual(report, {"status": "INVALID_REMOTE_RESPONSE"})
        self.assertEqual(session.run.call_args.kwargs, {"timeout": 90, "output_limit": 16384})

    def test_actual_local_read_only_probe(self):
        result = subprocess.run(
            [
                sys.executable,
                "-I", "-B", "-c",
                monitor.PROBE,
            ],
            capture_output=True,
            text=True,
            timeout=90,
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


    def test_unavailable_uptime(self):
        data = fixture()
        data["uptime_seconds"] = None

        result = monitor.validate_report(data)

        self.assertIsNone(
            result["uptime_seconds"]
        )

    def test_invalid_uptime_rejected(self):
        for value in (
            -1, True, "unknown", 2**63
        ):
            with self.subTest(value=value):
                data = fixture()
                data["uptime_seconds"] = value

                with self.assertRaises(ValueError):
                    monitor.validate_report(data)

    def test_probe_unavailable_uptime(self):
        from unittest.mock import Mock, patch

        # Run the probe with only the uptime file
        # made unavailable. Other measurements
        # remain read-only local Linux readings.

        from pathlib import Path
        original = Path.read_text


        def read_text(path, *args, **kwargs):
            if str(path) == "/proc/uptime":
                raise OSError(
                    "Synthetic unavailable uptime"
                )

            return original(
                path, *args, **kwargs
            )

        with patch.object(
            Path, "read_text", read_text
        ):
            namespace = self.run_probe(monitor.PROBE)

        self.assertIsNone(
            namespace["result"]["uptime_seconds"]
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
