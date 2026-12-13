import tempfile
import unittest
from pathlib import Path

from recovery import save_checkpoint, load_checkpoint

from privileged_helper import (
    require_completed_local_installation,
    InstallationBlocked,
)


class TestPostInstall(unittest.TestCase):

    def test_completed_commission_accepted(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)

            save_checkpoint(
                root, "commission", "COMPLETED"
            )

            result = require_completed_local_installation(
                root, load_checkpoint
            )

            self.assertEqual(
                result["state"], "COMPLETED"
            )

    def test_fresh_installation_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            with self.assertRaises(InstallationBlocked):
                require_completed_local_installation(
                    Path(td), load_checkpoint
                )

    def test_incomplete_installation_rejected(self):
        for stage, state in (
            ("dependencies", "COMPLETED"),
            ("tailscale", "COMPLETED"),
            ("prepare", "COMPLETED"),
            ("commission", "IN_PROGRESS"),
            ("commission", "FAILED"),
            ("commission", "REVIEW_REQUIRED"),
        ):
            with self.subTest(stage=stage, state=state):
                with tempfile.TemporaryDirectory() as td:
                    root = Path(td)

                    save_checkpoint(root, stage, state)

                    with self.assertRaises(
                        InstallationBlocked
                    ):
                        require_completed_local_installation(
                            root, load_checkpoint
                        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
