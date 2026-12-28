import runpy
import tempfile
import unittest
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]

provision = runpy.run_path(
    str(BASE / "provision.py")
)

collisions = provision["collisions"]


class TestRecoveryCollision(unittest.TestCase):

    def test_original_conflict_reproduced(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)

            state = (
                root / "var/lib/cloudstick-installer-state"
            )

            state.mkdir(parents=True)

            self.assertIn(
                "var/lib/cloudstick-installer-state",
                collisions(root, {}),
            )

    def test_new_recovery_path_does_not_conflict(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)

            state = (
                root / "var/lib/cs-direct-installer-state"
            )

            state.mkdir(parents=True)

            self.assertEqual(
                collisions(root, {}),
                [],
            )

    def test_existing_installation_still_detected(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)

            state = (
                root / "var/lib/cs-direct-installer-state"
            )

            state.mkdir(parents=True)

            existing = (
                root / "var/lib/cloudstick-storage"
            )

            existing.mkdir()

            self.assertIn(
                "var/lib/cloudstick-storage",
                collisions(root, {}),
            )

    def test_existing_usb_image_still_detected(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)

            (root / "piusb.img").touch()

            self.assertIn(
                "piusb.img",
                collisions(root, {}),
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
