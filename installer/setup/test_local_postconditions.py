"""Real disposable file verification and original checkpoint integration."""
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from local_install import run_checkpointed_sequence, LocalInstallBlocked
from local_postconditions import (
    PostconditionBlocked, verify_record, verify_dependencies,
)
from recovery import load_checkpoint


class LocalPostconditionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.marker = self.root / "var/lib/cloudstick-provision"
        self.marker.mkdir(parents=True, mode=0o700)
        self.marker.chmod(0o700)
        self.payload = self.root / "opt/example.py"
        self.payload.parent.mkdir()
        self.payload.write_bytes(b"synthetic payload")
        self.hashes = {"opt/example.py": hashlib.sha256(
            self.payload.read_bytes()).hexdigest()}
        self.image = self.root / "piusb.img"
        self.image.write_bytes(b"synthetic image")
        self.image.chmod(0o600)
        self.record = dict(state="PREPARED", shared_folder="QA",
                           installed_hashes=self.hashes)
        self.save()
        self.checkpoint = self.root / "checkpoint"
        self.checkpoint.mkdir(mode=0o700)

    def save(self):
        path = self.marker / "state.json"
        path.write_text(json.dumps(self.record))
        path.chmod(0o600)

    def verify(self):
        return verify_record(self.root, "PREPARED", "QA", self.hashes, 15)

    def test_real_fixture(self):
        self.assertEqual(self.verify()["state"], "PREPARED")

    def test_wrong_folder(self):
        self.record["shared_folder"] = "Other"
        self.save()
        with self.assertRaises(PostconditionBlocked):
            self.verify()

    def test_wrong_state(self):
        self.record["state"] = "PREPARING"
        self.save()
        with self.assertRaises(PostconditionBlocked):
            self.verify()

    def test_payload_modified(self):
        self.payload.write_bytes(b"changed")
        with self.assertRaises(PostconditionBlocked):
            self.verify()

    def test_wrong_inventory(self):
        self.record["installed_hashes"] = {}
        self.save()
        with self.assertRaises(PostconditionBlocked):
            self.verify()

    def test_wrong_image_size(self):
        self.image.write_bytes(b"short")
        with self.assertRaises(PostconditionBlocked):
            self.verify()

    def test_symlink_payload(self):
        target = self.payload.with_name("other")
        self.payload.rename(target)
        self.payload.symlink_to(target)
        with self.assertRaises(PostconditionBlocked):
            self.verify()

    def test_dependency_postcondition(self):
        with patch("local_postconditions.inspect_dependencies",
                   return_value={"debian_packages":["mtools"]}):
            with self.assertRaises(PostconditionBlocked):
                verify_dependencies()

    def test_failed_verification_stops_real_checkpoint_loop(self):
        steps = [Mock() for _ in range(4)]
        checks = dict(dependencies=Mock(), tailscale=Mock(),
                      prepare=Mock(side_effect=PostconditionBlocked("fixture")),
                      commission=Mock())
        with self.assertRaises(PostconditionBlocked):
            run_checkpointed_sequence(self.checkpoint, "QA", *steps,
                                      postconditions=checks)
        self.assertEqual(load_checkpoint(self.checkpoint)["state"], "FAILED")
        self.assertEqual(load_checkpoint(self.checkpoint)["stage"], "prepare")
        steps[3].assert_not_called()
        checks["commission"].assert_not_called()

    def test_successful_verification_order(self):
        calls = []
        names = ("dependencies", "tailscale", "prepare", "commission")
        def step(name):
            return lambda *args: calls.append(("execute", name))
        def check(name):
            return lambda: calls.append(("verify", name))
        run_checkpointed_sequence(self.checkpoint, "QA",
                                  *(step(name) for name in names),
                                  postconditions={name:check(name) for name in names})
        self.assertEqual(calls, [(action,name) for name in names
                                for action in ("execute","verify")])
        self.assertEqual(load_checkpoint(self.checkpoint)["state"], "COMPLETED")

    def test_incomplete_verifier_map_blocked(self):
        step = Mock()
        with self.assertRaises(LocalInstallBlocked):
            run_checkpointed_sequence(self.checkpoint, "QA", step, step,
                                      step, step, postconditions={})
        step.assert_not_called()


if __name__ == "__main__":
    unittest.main(verbosity=2)
