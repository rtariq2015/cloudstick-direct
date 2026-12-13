"""Injected topology + disposable filesystem adversarial tests. No media probes."""
import copy
import errno
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import sd_target as sd


def metadata():
    laptop = {"name": "/dev/laptop", "type": "disk", "pkname": None, "maj:min": "8:0"}
    laptop["children"] = [{"name": "/dev/laptop1", "type": "part", "pkname": "/dev/laptop", "maj:min": "8:1"}]
    parts, mounts, found = [], [], []
    for number, fs, where in ((1, "vfat", "/fixture/boot"), (2, "ext4", "/fixture/root")):
        name, dev = f"/dev/card{number}", f"8:{16+number}"
        parts.append({"name": name, "type": "part", "pkname": "/dev/card", "maj:min": dev,
                      "ro": False, "fstype": fs, "uuid": f"uuid{number}", "partuuid": f"part{number}",
                      "partn": number, "mountpoints": [where], "size": 1024**3 * number,
                      "start": 2048 if number == 1 else 2099200})
        mounts.append({"id": 100+number, "parent": 1, "dev": dev, "fsroot": "/", "target": where,
                       "source": name, "fstype": fs, "options": ["rw", "relatime"]})
        found.append({"id": 100+number, "parent": 1, "maj:min": dev, "fsroot": "/", "target": where,
                      "source": name, "fstype": fs, "options": "rw,relatime"})
    card = {"name": "/dev/card", "type": "disk", "pkname": None, "maj:min": "8:16", "rm": True,
            "ro": False, "tran": "usb", "serial": "SYNTHETIC_CARD", "wwn": None,
            "size": 32*1024**3, "log-sec": 512,
            "children": parts}
    return {"blockdevices": [laptop, card], "filesystems": found,
            "mountinfo": [{"id": 1, "parent": 0, "dev": "8:1", "target": "/", "fsroot": "/",
                           "source": "/dev/laptop1", "fstype": "ext4", "options": ["rw"]}, *mounts]}


class TopologyTests(unittest.TestCase):
    def test_binding_tracks_exact_identity(self):
        data = metadata()
        target, = sd.targets(data)
        self.assertEqual(sd.validate_target(target, data), target)
        for key in ("serial", "size", "name"):
            changed = copy.deepcopy(data)
            changed["blockdevices"][1][key] = "changed"
            with self.subTest(key=key), self.assertRaises((sd.SDRejected, ValueError)):
                sd.validate_target(target, changed)

    def test_laptop_root_and_all_backing_ancestors_excluded(self):
        data = metadata()
        data["mountinfo"][0]["dev"] = "8:18"
        self.assertEqual(sd.targets(data), [])
        # Laptop root can be a stacked dm node backed by the candidate card.
        data["blockdevices"][1]["children"][1]["children"] = [
            {"name": "/dev/dm-0", "type": "crypt", "pkname": None, "maj:min": "253:0"}]
        data["mountinfo"][0]["dev"] = "253:0"
        self.assertEqual(sd.targets(data), [])

    def test_unknown_root_backing_fails_closed(self):
        data = metadata()
        data["mountinfo"][0]["dev"] = "0:99"
        with self.assertRaises(sd.SDRejected):
            sd.targets(data)

    def test_partition_swap_alias_and_replacement_rejected(self):
        for mutate in (
            lambda d: d["blockdevices"][1]["children"].reverse(),
            lambda d: d["mountinfo"][1].update(dev="8:18"),
            lambda d: d["mountinfo"][1].update(id=999),
            lambda d: d["filesystems"][0].update(source="/dev/foreign"),
            lambda d: d["blockdevices"][1]["children"][0].update(partuuid="replacement"),
            lambda d: d["mountinfo"].append({**d["mountinfo"][1], "target": "/alias"}),
            lambda d: d["mountinfo"].append({**d["mountinfo"][1], "dev": "0:1", "target": "/fixture/root/escape"}),
        ):
            data = metadata()
            target, = sd.targets(data)
            mutate(data)
            # Tree ordering alone is irrelevant; identities remain sorted.
            if data["blockdevices"][1]["children"][0]["partn"] == 2:
                self.assertEqual(sd.validate_target(target, data), target)
            else:
                with self.assertRaises(sd.SDRejected):
                    sd.validate_target(target, data)

    def test_mountinfo_decodes_spaces(self):
        rows = sd.mountinfo_rows("2 1 8:17 / /media/test\\040card rw - vfat /dev/card1 rw\n")
        self.assertEqual(rows[0]["target"], "/media/test card")

    def test_production_capabilities_require_target_root_ownership_for_readonly_caller(self):
        data = metadata()
        target, = sd.targets(data)
        with patch.object(sd, "Tree") as capability:
            sd.open_target(target, lambda: data)
        self.assertEqual(len(capability.call_args_list), 2)
        self.assertTrue(all(call.kwargs["owner"] == 0 for call in capability.call_args_list))


class TreeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="cloudstick-sd-")
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name)
        self.calls = 0

        def check():
            self.calls += 1
        self.tree = sd.Tree(str(self.path), check)
        self.addCleanup(self.tree.close)

    def test_real_exclusive_write_and_readback(self):
        self.tree.new("etc/generated", b"actual fixture bytes\n")
        self.assertEqual((self.path/"etc/generated").read_bytes(), b"actual fixture bytes\n")
        with self.assertRaises(FileExistsError):
            self.tree.new("etc/generated", b"overwrite")
        self.assertGreater(self.calls, 0)

    def test_created_product_parents_keep_declared_modes_under_private_umask(self):
        previous = os.umask(0o077)
        try:
            self.tree.new("usr/lib/cloudstick-installer/setup/helper.py", b"fixed source", 0o644)
        finally:
            os.umask(previous)
        self.assertEqual((self.path/"usr/lib/cloudstick-installer").stat().st_mode & 0o777, 0o755)
        self.assertEqual((self.path/"usr/lib/cloudstick-installer/setup/helper.py").stat().st_mode & 0o777, 0o644)

    def test_symlink_parent_and_hardlink_file_rejected(self):
        (self.path/"outside").mkdir()
        (self.path/"link").symlink_to("outside", target_is_directory=True)
        with self.assertRaises(OSError):
            self.tree.new("link/file", b"escape")
        self.assertFalse((self.path/"outside/file").exists())
        self.tree.new("file", b"original")
        os.link(self.path/"file", self.path/"alias")
        with self.assertRaises(sd.SDRejected):
            self.tree.read("file")

    def test_unsafe_ownership_mode_and_traversal(self):
        self.tree.mkdir("writable")
        (self.path/"writable").chmod(0o777)
        for name in ("writable/file", "../escape", "/absolute", "double//component"):
            with self.subTest(name=name), self.assertRaises(sd.SDRejected):
                self.tree.new(name, b"forbidden")

    def test_mount_recheck_blocks_effect(self):
        self.tree.recheck = lambda: sd.require(False, "changed target")
        with self.assertRaises(sd.SDRejected):
            self.tree.new("blocked", b"no effect")
        self.assertFalse((self.path/"blocked").exists())

    def test_os_metadata_symlink_confined(self):
        self.tree.new("usr/lib/os-release", b"ID=debian\n")
        self.tree.mkdir("etc")
        (self.path/"etc/os-release").symlink_to("../usr/lib/os-release")
        self.assertEqual(self.tree.os_release(), b"ID=debian\n")
        (self.path/"etc/os-release").unlink()
        (self.path/"etc/os-release").symlink_to("/etc/passwd")
        with self.assertRaises(sd.SDRejected):
            self.tree.os_release()

    def test_exclusive_backup_real_replace_and_readback(self):
        self.tree.new("config.txt", b"original\n", 0o644)
        self.tree.replace_backed("config.txt", b"new\n", __import__('hashlib').sha256(b"original\n").hexdigest(), "config.txt.backup")
        self.assertEqual((self.path/"config.txt.backup").read_bytes(), b"original\n")
        self.assertEqual((self.path/"config.txt").read_bytes(), b"new\n")
        with self.assertRaises(FileExistsError):
            self.tree.replace_backed("config.txt", b"again", __import__('hashlib').sha256(b"new\n").hexdigest(), "config.txt.backup")

    def test_changed_original_before_effect(self):
        self.tree.new("config.txt", b"changed")
        with self.assertRaises(sd.SDRejected):
            self.tree.replace_backed("config.txt", b"bad", "0"*64, "backup")
        self.assertFalse((self.path/"backup").exists())

    def test_diskfull_and_interrupt_keep_truthful_new_partial(self):
        for error in (OSError(errno.ENOSPC, "fixture disk full"), KeyboardInterrupt()):
            name = type(error).__name__
            with patch.object(sd.os, "fsync", side_effect=error), self.assertRaises(type(error)):
                self.tree.new(name, b"owned new partial")
            self.assertEqual((self.path/name).read_bytes(), b"owned new partial")
            with self.assertRaises(FileExistsError):
                self.tree.new(name, b"must not replay")


if __name__ == "__main__":
    unittest.main()
