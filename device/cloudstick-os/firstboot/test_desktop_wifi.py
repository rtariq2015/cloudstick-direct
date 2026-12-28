import unittest
from unittest.mock import Mock, patch

from desktop_wifi import browser, connectivity


class DesktopTests(unittest.TestCase):
    def test_disconnected(self):
        read = Mock(return_value="ethernet:connected\nwifi:disconnected")
        self.assertEqual(connectivity(read), "disconnected")
        self.assertEqual(read.call_count, 1)

    def test_states(self):
        for state in ("portal", "full", "limited", "unknown", "none"):
            read = Mock(side_effect=["wifi:connected", state])
            self.assertEqual(connectivity(read), "unknown" if state == "none" else state)

    def test_missing_network_manager(self):
        self.assertEqual(connectivity(Mock(side_effect=FileNotFoundError)), "unknown")

    @patch("desktop_wifi.subprocess.Popen")
    def test_fixed_destination(self, popen):
        browser()
        popen.assert_called_once_with(["/usr/bin/netsurf-gtk", "http://neverssl.com/"],
                                      start_new_session=True)

    def test_package_access(self):
        for state, accessible, expected in (("full", False, "limited"),
                                            ("unknown", True, "full"),
                                            ("portal", True, "portal")):
            read = Mock(side_effect=["wifi:connected", state])
            probe = Mock(return_value=accessible)
            self.assertEqual(connectivity(read, probe), expected)
            self.assertEqual(probe.called, state != "portal")
