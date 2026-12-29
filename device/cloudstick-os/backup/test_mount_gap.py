"""Offline USB refresh races. Never use a real mount or cloud account."""
import os
import shutil
import struct
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import source
from protection import Backup, Deferred, MountGap, open_view
from test_protection import Fixture, valid


class MountIdentity(unittest.TestCase):
    def test_unique_id_tracks_mount_lifetime(self):
        with tempfile.TemporaryDirectory() as tmp:
            fd = os.open(tmp, os.O_RDONLY | os.O_DIRECTORY)
            try:
                first = source.mount_identity(fd)
                self.assertEqual(first, source.mount_identity(fd))
                self.assertGreater(first, 0)
            finally:
                os.close(fd)

    def test_reused_legacy_number_is_insufficient(self):
        def old_kernel(fd, name, flags, mask, data):
            struct.pack_into("=I140xQ", data, 0, 0x1000, 31)
            return 0
        for implementation in [None, old_kernel, Mock(return_value=-1)]:
            with patch.object(source, "_statx", implementation), self.assertRaises(Deferred):
                source.mount_identity(7)

    def test_same_legacy_slot_different_fresh_mount(self):
        ids = iter([2**34 + 31, 2**34 + 32])

        def kernel(fd, name, flags, mask, data):
            self.assertEqual((fd, name, flags, mask), (7, b"", 0x1000, 0x4000))
            struct.pack_into("=I140xQ", data, 0, 0x4000, next(ids))
            return 0
        with patch.object(source, "_statx", kernel):
            self.assertNotEqual(source.mount_identity(7), source.mount_identity(7))


class RefreshTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.usb = self.root / "usb"
        self.usb.mkdir()

    @patch("protection.time.sleep")
    def test_gap_closes_old_handle_and_keeps_settling(self, sleep):
        state = self.root / "queue"
        state.mkdir(mode=0o700)
        remote = Fixture()
        now = 0
        q = Backup(state, remote.binding, reserve=0, clock=lambda: now, quiet=60)
        self.addCleanup(q.close)
        (self.usb / "file").write_bytes(b"stable")
        self.assertEqual(q.scan(self.usb, valid)["waiting"], 1)
        now = 30
        handles = []

        def check(fd):
            if not handles:
                handles.append(fd)
                raise MountGap()
            valid(fd)

        def refresh(delay):
            with self.assertRaises(OSError):
                os.fstat(handles[0])
            self.usb.rename(self.root / "old")
            self.usb.mkdir()
            shutil.copy2(self.root / "old/file", self.usb / "file")

        sleep.side_effect = refresh
        self.assertEqual(q.scan(self.usb, check)["waiting"], 1)
        sleep.assert_called_once_with(1)
        self.assertEqual(q.counts()["pending_versions"], 0)
        now = 60
        self.assertEqual(q.scan(self.usb, valid)["queued"], 1)
        self.assertEqual(q.send_one(remote), "verified")
        self.assertEqual(list(remote.store.values()), [b"stable"])

    @patch("protection.time.sleep")
    def test_still_absent(self, sleep):
        with patch.object(Path, "read_text", return_value=""), self.assertRaises(MountGap):
            open_view(self.usb, source.validate)
        sleep.assert_called_once_with(1)

    @patch("protection.time.sleep")
    def test_unsafe_mount_is_rejected_immediately(self, sleep):
        with patch.object(source, "SOURCE", self.usb), patch.object(
            Path, "read_text", return_value=f"1 2 3 / {self.usb} rw - vfat /dev/loop1 rw"
        ), self.assertRaisesRegex(Deferred, "writable"):
            open_view(self.usb, source.validate)
        sleep.assert_not_called()

    @patch("protection.time.sleep")
    def test_shutdown_during_gap(self, sleep):
        validate = Mock(side_effect=MountGap())
        fence = self.root / "shutdown"
        sleep.side_effect = lambda _: fence.touch()
        with patch("protection.FENCE", fence), self.assertRaisesRegex(Deferred, "shutdown"):
            open_view(self.usb, validate)
        validate.assert_called_once()
