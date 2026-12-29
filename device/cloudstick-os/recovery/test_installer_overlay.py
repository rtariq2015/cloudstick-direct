"""Offline checks for the reviewed fresh-install overlay."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import installer_overlay as overlay


class InstallerOverlay(unittest.TestCase):
    def test_rejects_wrong_kit_or_partial_bundle(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with self.assertRaisesRegex(ValueError, "manifest"):
                overlay.inputs(root, b"{}")
            # The second gate is independent of the base inventory.

            with patch.object(overlay, "BASE", overlay.digest(b"{}")), self.assertRaisesRegex(ValueError, "reviewed"):
                overlay.inputs(root, b"{}")

    def test_no_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "installer/guardian-r3"
            target.mkdir(parents=True)
            saved = target / "manifest.json"
            saved.write_bytes(b"untouched")

            (target.parent / "manifest.json").touch()
            # Isolate destination handling from the historical pinned build.
            with (patch.object(overlay.subprocess, "run"),
                  patch.object(overlay, "inputs", return_value={"manifest.json": (b"other", 0o644)}),
                  self.assertRaises(FileExistsError) as error):
                overlay.build(root)
            self.assertEqual(Path(error.exception.filename), target)
            self.assertEqual(saved.read_bytes(), b"untouched")
