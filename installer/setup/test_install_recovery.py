import tempfile
import unittest
from pathlib import Path

from local_install import (
    run_checkpointed_sequence,
    LocalInstallBlocked,
)

from recovery import load_checkpoint


class TestInstallRecovery(unittest.TestCase):

    def test_successful_installation_recorded(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            calls = []

            run_checkpointed_sequence(
                root,
                "QA",
                lambda: calls.append("dependencies"),
                lambda: calls.append("tailscale"),
                lambda folder: calls.append("prepare"),
                lambda: calls.append("commission"),
            )

            self.assertEqual(len(calls), 4)

            record = load_checkpoint(root)

            self.assertEqual(
                record["stage"], "commission"
            )

            self.assertEqual(
                record["state"], "COMPLETED"
            )

    def test_failure_at_every_stage(self):
        stages = (
            "dependencies",
            "tailscale",
            "prepare",
            "commission",
        )

        for failure in range(4):
            with self.subTest(stage=stages[failure]):
                with tempfile.TemporaryDirectory() as td:
                    root = Path(td)
                    calls = []

                    def step(index):
                        calls.append(index)

                        record = load_checkpoint(root)

                        self.assertEqual(
                            record["stage"], stages[index]
                        )

                        self.assertEqual(
                            record["state"], "IN_PROGRESS"
                        )

                        if index == failure:
                            raise RuntimeError(
                                "Synthetic failure"
                            )

                    with self.assertRaises(RuntimeError):
                        run_checkpointed_sequence(
                            root,
                            "QA",
                            lambda: step(0),
                            lambda: step(1),
                            lambda folder: step(2),
                            lambda: step(3),
                        )

                    record = load_checkpoint(root)

                    self.assertEqual(
                        record["stage"], stages[failure]
                    )

                    self.assertEqual(
                        record["state"], "FAILED"
                    )

                    self.assertEqual(
                        calls, list(range(failure + 1))
                    )

    def test_repeated_installation_blocked(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            calls = []

            arguments = (
                root,
                "QA",
                lambda: calls.append(0),
                lambda: calls.append(1),
                lambda folder: calls.append(2),
                lambda: calls.append(3),
            )

            run_checkpointed_sequence(*arguments)

            with self.assertRaises(LocalInstallBlocked):
                run_checkpointed_sequence(*arguments)

            self.assertEqual(len(calls), 4)


if __name__ == "__main__":
    unittest.main(verbosity=2)
