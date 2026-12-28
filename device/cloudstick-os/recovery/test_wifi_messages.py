"""Run the generated Guardian with synthetic scan and NetworkManager replies."""
import contextlib
import io
import json
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from build import BASE, build, build_wifi
from test_recovery import load


class WifiMessages(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.guardian = load("guardian", build(), root)
        self.controller = load("controller", build_wifi(), root)
        self.selector = load("selector", BASE.with_name("wifi_selection.py").read_text(), root)
        self.decision = load("decision", BASE.with_name("wifi_decision.py").read_text(), root)
        self.controller.LOCK = root / "lock"
        self.controller.STATE = root / "state"
        self.controller.switch = lambda *a, **kw: self.fail("Unexpected Wi-Fi activation")
        self.controller.online = lambda budget: False
        self.selector.run = self.reply
        self.controller.run = self.command
        self.scan = ":Example:73"
        self.profiles = "original:wifi"
        self.current = "original"
        self.controller.load = lambda: {
            "boot": Path("/proc/sys/kernel/random/boot_id").read_text().strip(),
            "connection": "original", "failures": 2, "last_observation": time.monotonic() - 60,
            "observation_reason": "internet_failure",
        }

    def reply(self, *args):
        field = args[3] if args[2] == "-f" else args[2]
        return {
            "UUID,DEVICE": self.current + ":wlan0",
            "UUID,TYPE": "original:wifi",
            "IN-USE,SSID,SIGNAL": self.scan,
            "802-11-wireless.ssid": "Example",
            "connection.autoconnect": "yes",
        }[field]

    def command(self, *args, **kwargs):
        if args[0] == "/usr/bin/python3":
            stream = io.StringIO()
            with contextlib.redirect_stdout(stream):
                self.selector.main()
            decision, best = self.decision.decide(json.loads(stream.getvalue()), False)
            return 0, json.dumps({"decision": decision, "alternative_network": best})
        if "UUID,TYPE" in args:
            return (1, "") if self.profiles is None else (0, self.profiles)
        return 0, self.reply(*args)

    def report(self):
        stream = io.StringIO()
        with patch.object(sys, "argv", ["controller", "--apply"]), contextlib.redirect_stdout(stream):
            self.controller.main()
        message = stream.getvalue().strip()
        for private in ("Example", "original", "secondary"):
            self.assertNotIn(private, message)
        self.assertNotIn("last_attempt", json.loads(self.controller.STATE.read_text()))
        return message

    def test_cached_scan_same_profile(self):
        self.assertIn("WIFI_SAME_PROFILE: The scan suggested the same saved network", self.report())

    def test_lookup_unavailable(self):
        self.profiles = None
        self.assertIn("WIFI_PROFILE_UNRESOLVED:", self.report())

    def test_ambiguous_saved_profiles(self):
        self.profiles = "original:wifi\nsecondary:wifi"
        self.assertIn("WIFI_PROFILE_UNRESOLVED:", self.report())

    def test_no_alternative(self):
        self.scan = "*:Example:73"
        self.assertIn("NO_ELIGIBLE_ALTERNATIVE: No other eligible saved network", self.report())

    def test_network_changed_before_activation(self):
        self.profiles = "secondary:wifi"
        with patch.object(self.controller, "active_uuid", side_effect=["original", "secondary"]):
            self.assertIn("WIFI_RECHECK:", self.report())

    def test_online_again(self):
        self.controller.online = lambda budget: True
        self.assertIn("KEEP_CURRENT_CONNECTION", self.report())

    def test_guardian_reports_reason(self):
        message = self.report()
        reports = []

        def run(*args, **kwargs):
            if "/opt/cloudstick-guardian/wifi_controller.py" in args:
                return 0, message
            return 1, ""

        with patch.object(self.guardian, "run", run), patch.object(self.guardian, "report", reports.append), \
                patch.object(self.guardian.Path, "read_text", side_effect=FileNotFoundError):
            self.guardian.main()
        self.assertIn("Wi-Fi controller: " + message, reports)
