"""No outside network, browser launch, account or desktop settings."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import graphical
import wizard


class GraphicalTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "state.json"
        self.launch = Mock()

    def send(self, action, value="", lab=True, revision=None):
        if revision is None:
            revision = wizard.read(self.path)["revision"]
        return graphical.transition({"action": action, "value": value, "revision": revision},
                                    lab, self.path, self.launch)

    def wifi(self):
        self.send("begin")
        self.send("name", "Travel Pi")

    def test_demo_terms(self):
        self.wifi()
        self.send("network", "guest")
        self.assertEqual(wizard.read(self.path)["step"], "portal")
        with self.assertRaises(ValueError):
            self.send("plan", "both")
        self.send("accept")
        self.send("plan", "both")
        self.send("finish")
        state = wizard.read(self.path)
        self.assertTrue(state["finished"])
        self.assertEqual(state["plan"], "both")
        self.assertEqual(self.send("close"), "close")
        self.launch.assert_not_called()

    def test_demo_never_launches_external(self):
        self.wifi()
        for action in ("open", "check"):
            with self.assertRaises(ValueError):
                self.send(action)
        with self.assertRaises(ValueError):
            self.send("network", "desktop")
        self.launch.assert_not_called()

    def test_desktop_refuses_demo(self):
        self.wifi()
        with self.assertRaises(ValueError):
            self.send("network", "guest", False)
        self.send("offline", lab=False)
        self.send("defer", lab=False)
        self.send("finish", lab=False)
        self.assertEqual(wizard.read(self.path)["network"], "offline")

    def test_portal_recheck(self):
        self.wifi()
        with patch.object(graphical.desktop_wifi, "connectivity", side_effect=["portal", "unknown", "full"]):
            for _ in range(2):
                self.send("check", lab=False)
                self.assertEqual(wizard.read(self.path)["step"], "wifi")
            self.launch.assert_called_once()
            self.send("check", lab=False)
        self.assertEqual(wizard.read(self.path)["network"], "desktop")
        self.assertFalse(wizard.read(self.path)["accepted"])

    def test_stale_launch(self):
        self.wifi()
        with self.assertRaises(ValueError):
            self.send("open", lab=False, revision=0)
        self.launch.assert_not_called()

    def test_render_every_step(self):
        for step in wizard.STEPS:
            state = dict(wizard.initial(), step=step)
            page = graphical.render(state, "/session", True)
            self.assertNotIn("<script", page)
            self.assertIn('method="post"', page)
            self.assertIn("CloudStick", page)
