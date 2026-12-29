"""Offline tests for the fresh installation gate."""
import subprocess
import unittest
from unittest.mock import Mock, patch

import sd_firstboot as first
import sd_network as network
import test_sd_firstboot as fixtures


class NetworkTests(unittest.TestCase):
    @patch("sd_network.http.client.HTTPSConnection")
    def test_portals_and_errors(self, https):
        conn = https.return_value
        response = conn.getresponse.return_value
        for status, data, expected in (
                (302, b"", False), (200, b"<html>", False),
                (200, b"-----BEGIN PGP SIGNED MESSAGE-----\n", True)):
            response.status = status
            response.read.return_value = data
            self.assertEqual(network.reachable(), expected)
        conn.request.side_effect = OSError
        self.assertFalse(network.reachable())
        self.assertEqual(conn.close.call_count, 4)

    @patch("sd_network.subprocess.run", side_effect=subprocess.TimeoutExpired("probe", 10))
    def test_dns_timeout(self, run):
        self.assertFalse(network.online())

    def test_wait_and_timeout(self):
        elapsed = 0

        def advance(seconds):
            nonlocal elapsed
            elapsed += seconds

        probe = Mock(side_effect=[False, False, True])
        self.assertTrue(network.wait_online(probe, advance, lambda: elapsed))
        self.assertEqual(elapsed, 40)
        self.assertFalse(network.wait_online(lambda: False, advance, lambda: elapsed))
        self.assertEqual(elapsed, 1840)

    def test_preclaim(self):
        self.assertIn(b"Type=exec", first.UNIT)
        self.assertNotIn(b"network-online.target", first.UNIT)
        for outcome in ("timeout", "changed", "online"):
            fixture = fixtures.NativePreclaimTests()
            self.addCleanup(fixture.doCleanups)
            case, plan = fixture.prepared()
            claim = case.path / "root" / first.STATE / "FIRSTBOOT_CLAIMED.json"

            def gate(claim=claim, outcome=outcome, case=case):
                self.assertFalse(claim.exists())
                if outcome == "changed":
                    (case.path / "root/piusb.img").touch()
                return outcome != "timeout"

            with patch.object(first, "FRESH_RELEASE", plan["release"]), \
                    patch.object(network, "wait_online", side_effect=gate) as wait:
                result, effects = fixture.invoke(case)
            wait.assert_called_once()
            self.assertEqual(claim.exists(), outcome == "online")
            self.assertEqual(effects["package_ready"].called, outcome == "online")
            if outcome != "online":
                self.assertIsInstance(result, fixtures.SDRejected)

    @patch("sd_network.online", return_value=True)
    @patch("sd_network.subprocess.run")
    def test_pending_agreement_blocks_even_with_mirror_access(self, run, probe):
        run.return_value.returncode = 0
        run.return_value.stdout = b"portal\n"
        self.assertFalse(network.ready())
        probe.assert_not_called()
        run.return_value.stdout = b"unknown\n"
        self.assertTrue(network.ready())
