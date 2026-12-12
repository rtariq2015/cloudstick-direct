"""Pure metadata and intercepted transport. Never enumerates or opens media."""
import copy
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "setup"))
from test_sd_target import metadata
import sd_target
from sd_media import eject_selected


class MediaTests(unittest.TestCase):
    def setUp(self):
        self.data = metadata()
        self.target, = sd_target.targets(self.data)
        self.calls = []
        self.runner = self.unmount

    def unmount(self, argv, **kwargs):
        self.calls.append((argv, kwargs))
        name = argv[3]
        part = next(p for p in self.data["blockdevices"][1]["children"] if p["name"] == name)
        self.data["mountinfo"] = [m for m in self.data["mountinfo"] if m["dev"] != part["maj:min"]]
        self.data["filesystems"] = [m for m in self.data["filesystems"] if m["maj:min"] != part["maj:min"]]
        part["mountpoints"] = [None]
        return Mock(returncode=0, stderr=b"")

    def eject(self, **kwargs):
        return eject_selected(self.target, approved=True, write_complete=True,
                              collect=lambda: copy.deepcopy(self.data), run=self.runner, **kwargs)

    def test_exact_unmounts_verified_before_safe_result_no_poweroff(self):
        self.assertEqual(self.eject(), dict(status="ejected", unmounted=2, powered_off=False))
        self.assertEqual([c[0] for c in self.calls], [
            ("/usr/bin/udisksctl", "unmount", "--block-device", "/dev/card2", "--no-user-interaction"),
            ("/usr/bin/udisksctl", "unmount", "--block-device", "/dev/card1", "--no-user-interaction")])
        for _, kwargs in self.calls:
            self.assertNotIn("shell", kwargs)
            self.assertEqual(kwargs["stdin"], subprocess.DEVNULL)

    def test_approval_and_verified_completion_required_before_collection(self):
        for approved, complete in ((False, True), (True, False), (1, True)):
            collect, run = Mock(), Mock()
            self.assertEqual(eject_selected(self.target, approved=approved, write_complete=complete,
                                           collect=collect, run=run)["status"], "blocked")
            collect.assert_not_called()
            run.assert_not_called()

    def test_changed_rootdisk_unknown_alias_mount_partition_or_identity_never_unmount(self):
        original = copy.deepcopy(self.data)
        for mutate in (
            lambda d: d["mountinfo"][0].update(dev="8:18"),
            lambda d: d["mountinfo"][0].update(dev="0:99"),
            lambda d: d["mountinfo"].append({**d["mountinfo"][1], "target": "/synthetic/alias"}),
            lambda d: d["mountinfo"].append({**d["mountinfo"][1], "dev": "0:1", "target": "/fixture/root/nested"}),
            lambda d: d["blockdevices"][1].update(serial="changed"),
            lambda d: d["blockdevices"][1].update(rm=False),
            lambda d: d["blockdevices"][1]["children"][0].update(partuuid="changed"),
            lambda d: d["filesystems"][0].update(target="/synthetic/rebound"),
        ):
            self.data = copy.deepcopy(original)
            mutate(self.data)
            with self.subTest(data=self.data):
                self.assertEqual(self.eject()["status"], "failed")
                self.assertEqual(self.calls, [])

    def test_zero_exit_without_actual_unmount_is_not_safe(self):
        self.runner = Mock(return_value=Mock(returncode=0, stderr=b""))
        self.assertEqual(self.eject()["status"], "failed")
        self.assertEqual(self.runner.call_count, 1)

    def test_partial_failure_stops_no_retry_and_accurate_states(self):
        original = copy.deepcopy(self.data)
        for error, status in ((b"device busy", "busy"), (b"NotAuthorized", "auth-required"), (b"other", "failed")):
            self.data = copy.deepcopy(original)
            self.calls = []
            def runner(argv, error=error, **kwargs):
                if not self.calls:
                    return self.unmount(argv, **kwargs)
                self.calls.append((argv, kwargs))
                return Mock(returncode=1, stderr=error)
            self.runner = runner
            self.assertEqual(self.eject(), dict(status=status, unmounted=1))
            self.assertEqual(len(self.calls), 2)

    def test_timeout_missing_command_and_remount_stop_without_retry(self):
        for error, status in ((FileNotFoundError(), "unavailable"),
                              (subprocess.TimeoutExpired("synthetic", 30), "failed")):
            self.runner = Mock(side_effect=error)
            self.assertEqual(self.eject()["status"], status)
            self.assertEqual(self.runner.call_count, 1)
        def remount(argv, **kwargs):
            result = self.unmount(argv, **kwargs)
            self.data["mountinfo"].append(copy.deepcopy(self.target["binding"]["root"]["mount"]))
            return result
        self.runner = remount
        self.assertEqual(self.eject()["status"], "failed")
        self.assertEqual(len(self.calls), 1)


if __name__ == "__main__":
    unittest.main()
