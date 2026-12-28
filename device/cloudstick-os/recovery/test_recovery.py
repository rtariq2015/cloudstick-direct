"""Offline service and Wi-Fi decisions, including the emitted candidates."""
import importlib.util
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from build import build, build_wifi


def load(name, source, folder):
    path = folder / (name + ".py")
    path.write_text(source)
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Recovery(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as tmp:
            cls.g = load("guardian", build(), Path(tmp))
            cls.w = load("wifi_controller", build_wifi(), Path(tmp))

    def setUp(self):
        self.state = {"failures": 2}
        self.saved = Mock()
        self.run = Mock(return_value=(0, "30 (disconnected)\nyes"))

    def tick(self, now, apply=True):
        return self.w.disconnected(self.state, now, apply, None, self.run, self.saved)

    def test_limit(self):
        for t in (0, 10, 44, 45, 60, 344, 345, 360, 1200):
            self.tick(t)
        scans = [c.args for c in self.run.call_args_list if "rescan" in c.args]
        self.assertEqual(scans, [("/usr/bin/nmcli", "device", "wifi", "rescan", "ifname", "wlan0")] * 2)
        self.assertEqual(self.state["failures"], 0)

    def test_observation(self):
        self.tick(100, False)
        self.run.assert_not_called()
        self.saved.assert_not_called()

    def test_uncertain_or_disabled(self):
        for status in ("30 (disconnected)\nno", "20 (unavailable)\nyes", "100 (connected)\nyes", ""):
            self.run.return_value = (0, status)
            self.tick(100)
            self.tick(200)
        self.saved.assert_not_called()
        self.assertFalse(any("rescan" in c.args for c in self.run.call_args_list))

    def test_failed_scan_counts(self):
        self.tick(100)
        self.run.side_effect = [(0, "30 (disconnected)\nyes"), (1, "")]
        self.assertEqual(self.tick(150), "WIFI_SCAN_UNAVAILABLE")
        self.assertEqual(self.state["scans"], 1)

    def test_save_failure_prevents_scan(self):
        self.tick(100)
        self.saved.side_effect = OSError
        with self.assertRaises(OSError):
            self.tick(150)
        self.assertFalse(any("rescan" in c.args for c in self.run.call_args_list))

    def test_independent_checks(self):
        messages = []
        with patch.dict(os.environ, {"GUARDIAN_RECOVERY": "0"}), \
                patch.object(self.g, "run", return_value=(1, "")), \
                patch.object(self.g, "report", messages.append), \
                patch.object(self.g.Path, "read_text", side_effect=FileNotFoundError):
            self.g.main()
        self.assertIn("Local CloudStick website unavailable", messages)
        self.assertIn("TAILSCALE_OFFLINE: Service unavailable", messages)
        self.assertIn("Filen service: status unavailable", messages)

    def test_missing_storage(self):
        report = Mock()
        self.g.check_local(Mock(return_value=(0, "503")), report, self.g.TARGET)
        self.assertIn("responding", report.call_args.args[0])

    def test_service_health(self):
        for values, expected in (("failed\nResult=start-limit-hit", "restart limit"),
                                 ("failed\nResult=signal\nNRestarts=3", "3 automatic restart requests"),
                                 ("active\nSubState=running\nNRestarts=2", "2 automatic"),
                                 ("activating\nSubState=auto-restart", "retry pending"),
                                 ("inactive", "inactive")):
            report = Mock()
            run = Mock(return_value=(0, "LoadState=loaded\nActiveState=" + values))
            self.g.check_units(run, report)
            self.assertEqual(report.call_count, 3)
            self.assertTrue(all(expected in call.args[0] for call in report.call_args_list))
            self.assertTrue(all(call.args[1] == "show" for call in run.call_args_list))
