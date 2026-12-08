import fcntl
import json
from pathlib import Path
import runpy
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]

guard = runpy.run_path(str(
    ROOT / "installer/payload/opt/cloudstick/desktop_mode.py"
))["service_start_allowed"]


class DesktopGuard(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.marker = self.root / "var/lib/cloudstick-desktop/paused"
        self.permit = self.root / "run/cloudstick-desktop-return"
        self.marker.parent.mkdir(parents=True)
        self.permit.parent.mkdir(parents=True)

    def pause(self):
        self.marker.write_text(json.dumps({"device": 1}))

    def test_normal_start_allowed(self):
        self.assertTrue(guard(self.root))

    def test_paused_start_denied(self):
        self.pause()
        self.assertFalse(guard(self.root))

    def test_unlocked_permit_denied(self):
        self.pause()
        self.permit.write_text(self.marker.read_text())
        self.assertFalse(guard(self.root))

    def test_invalid_permit_denied(self):
        self.pause()
        self.permit.write_text("invalid")
        self.assertFalse(guard(self.root))

    def test_symlink_permit_denied(self):
        self.pause()
        self.permit.symlink_to(self.marker)
        self.assertFalse(guard(self.root))

    def test_locked_matching_permit_allowed(self):
        self.pause()
        self.permit.write_text(self.marker.read_text())
        with self.permit.open("rb") as stream:
            fcntl.flock(stream, fcntl.LOCK_EX)
            self.assertTrue(guard(self.root))
        self.assertFalse(guard(self.root))

    def test_locked_mismatched_permit_denied(self):
        self.pause()
        self.permit.write_text(json.dumps({"device": 2}))
        with self.permit.open("rb") as stream:
            fcntl.flock(stream, fcntl.LOCK_EX)
            self.assertFalse(guard(self.root))


if __name__ == "__main__":
    unittest.main()
