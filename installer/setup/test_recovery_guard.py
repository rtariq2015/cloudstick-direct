import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import privileged_helper as helper


class TestRecoveryGuard(unittest.TestCase):

    def test_fresh_state_allowed(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "state"

            with patch.object(
                helper, "RECOVERY_PATHS", (path,)
            ):
                helper.check_recovery_state()

    def test_existing_state_blocked(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "state"
            path.mkdir()

            with patch.object(
                helper, "RECOVERY_PATHS", (path,)
            ):
                with self.assertRaises(
                    helper.InstallationBlocked
                ):
                    helper.check_recovery_state()

    def test_broken_symlink_blocked(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "state"
            path.symlink_to(Path(td) / "missing")

            with patch.object(
                helper, "RECOVERY_PATHS", (path,)
            ):
                with self.assertRaises(
                    helper.InstallationBlocked
                ):
                    helper.check_recovery_state()

    def test_legacy_recovery_state_blocked(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            current = root / "current"
            legacy = root / "legacy"
            legacy.mkdir()

            with patch.object(
                helper,
                "RECOVERY_PATHS",
                (current, legacy),
            ):
                with self.assertRaises(
                    helper.InstallationBlocked
                ):
                    helper.check_recovery_state()


if __name__ == "__main__":
    unittest.main(verbosity=2)
