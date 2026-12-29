"""Synthetic first-boot flow only."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import wizard


class SetupTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.file = Path(folder.name) / "state"

    def send(self, action, value="", rev=None):
        n = wizard.read(self.file)["revision"] if rev is None else rev
        return wizard.change({"action":action, "value":value, "revision":n}, self.file)

    def test_invalid_fields(self):
        for action, value in ((None, ""), ("begin", 1)):
            with self.assertRaises(ValueError):
                self.send(action, value)

    def wifi(self):
        self.send("begin")
        self.send("name", "Travel Pi")

    def test_resume(self):
        self.wifi()
        self.send("network","guest")
        self.assertEqual(wizard.read(self.file)["step"], "portal")
        self.assertEqual(self.file.stat().st_mode & 0o777,0o600)
        with self.assertRaises(ValueError):
            self.send("accept")
        self.assertFalse(wizard.read(self.file)["accepted"])
        self.send("accept", "demo-terms")
        self.send("defer")
        self.send("finish")
        self.assertTrue(wizard.read(self.file)["finished"])
        self.assertEqual(wizard.read(self.file)["name"],"Travel Pi")

    def test_stale_tab(self):
        self.wifi()
        with self.assertRaises(ValueError):
            self.send("network","studio",0)

    def test_no_skip(self):
        with self.assertRaises(ValueError):
            self.send("finish")

    def test_back_revokes(self):
        self.wifi()
        self.send("network","guest")
        self.send("accept","demo-terms")
        self.assertFalse(self.send("back")["accepted"])
        self.assertEqual(self.send("network","offline")["network"],"offline")

    def test_saved_network(self):
        self.wifi()
        self.assertEqual(self.send("network","studio")["step"],"services")

    def test_input(self):
        self.send("begin")
        for name in ("", "../demo", "x"*31, "<b>"):
            with self.subTest(name=name),self.assertRaises(ValueError):
                self.send("name",name)

    def test_corrupt_record_preserved(self):
        self.file.write_text("invalid")
        with self.assertRaises(ValueError):
            wizard.read(self.file)
        self.assertEqual(self.file.read_text(),"invalid")

    def test_interrupted_save(self):
        self.send("begin")
        with patch.object(wizard.os,"replace", side_effect=OSError),self.assertRaises(OSError):
            self.send("name","Test Pi")
        self.assertEqual(wizard.read(self.file)["step"],"name")

    def test_plan_roundtrip(self):
        self.wifi()
        self.send("network", "studio")
        for choice in ("backup", "both", "private", "later"):
            self.send("plan", choice)
            self.send("finish")
            self.assertEqual(wizard.read(self.file)["plan"], choice)
            self.assertFalse(self.send("edit")["finished"])

    def test_clear_plan_on_network_change(self):
        self.wifi()
        self.send("network", "studio")
        self.send("plan", "both")
        self.send("back")
        self.assertEqual(self.send("back")["plan"], "later")
        self.send("network", "offline")
        with self.assertRaises(ValueError):
            self.send("plan", "backup")

    def test_legacy_state(self):
        import json
        original = wizard.initial()
        del original["plan"]
        self.file.write_text(json.dumps(original))
        self.assertEqual(wizard.read(self.file)["plan"], "later")

    def test_reject_unknown_plan(self):
        self.wifi()
        self.send("network", "studio")
        before = self.file.read_bytes()
        with self.assertRaises(ValueError):
            self.send("plan", "verified")
        self.assertEqual(before, self.file.read_bytes())
