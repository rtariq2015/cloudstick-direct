"""Synthetic tests of sender completion, retry supersession and space pressure."""
import contextlib
import hashlib
import importlib.util
import io
import os
import stat
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import protection
from copy_ready import copy_ready
from test_protection import Fixture, valid


class After37(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.source = self.root / "usb"
        self.source.mkdir()
        self.state = self.root / "queue"
        self.state.mkdir(mode=0o700)
        self.now = 0
        self.remote = Fixture()
        self.item = self.source / "report"

    def open(self):
        return contextlib.closing(protection.Backup(self.state, self.remote.binding, 100, lambda: self.now))

    def scan(self, q, time):
        self.now = time
        return q.scan(self.source, valid)

    def stage(self, q, t=0):
        for delta in (0, 120):
            self.assertEqual(self.scan(q, t + delta)["waiting"], 1)
        return self.scan(q, t + 300)

    def test_activation_matches_defaults(self):
        setup = Path(importlib.util.find_spec("filen_activate").origin).read_text()
        self.assertIn(f'Minimum quiet period: {protection.QUIET} seconds ({protection.QUIET // 60} minutes)', setup)
        self.assertIn(f'Scan target: {protection.POLL} seconds', setup)

    def test_sender_hides_file_until_verified(self):
        src = self.root / "report"
        src.write_bytes(b"a" * 300000)
        real = hashlib.sha256()
        with self.open() as q:
            def pause(data):
                # The second block has not been written yet.
                if len(data) < 256 * 1024:
                    part, = self.source.iterdir()
                    self.assertTrue(0 < part.stat().st_size < src.stat().st_size)
                    for now in (0, 300, 3600):
                        self.assertEqual(self.scan(q, now)["skipped"], 1)
                        self.assertEqual(q.send_one(self.remote), "idle")
                real.update(data)
            adapter = SimpleNamespace(update=pause, digest=real.digest)
            with patch("copy_ready.hashlib", file_digest=hashlib.file_digest) as hashes:
                hashes.sha256.return_value = adapter
                copy_ready(src, self.source)
            self.assertEqual(self.now, 3600)
            self.assertEqual(self.stage(q, 3700)["queued"], 1)
            self.assertEqual(q.send_one(self.remote), "verified")
            self.assertEqual(self.remote.store, {"/Trial/Current/report": src.read_bytes()})

    def test_sender_change_preserves_existing_files(self):
        src = self.root / "report"
        src.write_bytes(b"one")
        with self.assertRaises(OSError), patch("copy_ready.os.fsync", side_effect=lambda fd: src.write_bytes(b"changed")):
            copy_ready(src, self.source)
        self.assertEqual(list(self.source.iterdir()), [])
        self.item.write_bytes(b"keep")
        with self.assertRaises(FileExistsError):
            copy_ready(src, self.source)
        self.assertEqual(self.item.read_bytes(), b"keep")

    def test_retry_after_changed_bytes_does_not_replace_current(self):
        self.item.write_bytes(b"old")
        with self.open() as q:
            self.stage(q)
            self.assertEqual(q.send_one(self.remote), "verified")
            self.item.write_bytes(b"mid")
            self.stage(q, 400)
            self.remote.fail = "offline"
            self.assertEqual(q.send_one(self.remote), "retry")
            stamp = self.item.stat().st_mtime_ns
            self.item.write_bytes(b"end")
            os.utime(self.item, ns=(stamp, stamp))
            self.assertEqual(self.scan(q, 730)["waiting"], 1)
        self.remote.fail = None
        with self.open() as q:
            self.assertEqual(q.send_one(self.remote), "verified")
            self.assertEqual(self.remote.store["/Trial/Current/report"], b"old")
            self.assertEqual(self.remote.store["/Trial/History/" + hashlib.sha256(b"mid").hexdigest() + "/report"], b"mid")
            self.stage(q, 800)
            self.assertEqual(q.send_one(self.remote), "verified")
            self.assertEqual(self.remote.store["/Trial/Current/report"], b"end")
            self.assertCountEqual(self.remote.store.values(), [b"old", b"mid", b"end"])

    def orphan(self):
        self.item.write_bytes(b"payload")
        with self.open() as q:
            self.stage(q)
            with q.db:
                q.db.execute("DELETE FROM jobs")
                q.db.execute("DELETE FROM latest")
        return next(self.state.glob("copy-*"))

    def test_reuse_after_interruption_without_extra_copy(self):
        blob = self.orphan()
        inode = blob.stat().st_ino
        with self.open() as q, patch("protection.shutil.disk_usage", return_value=SimpleNamespace(free=101)):
            self.assertEqual(q.unindexed, 1)
            self.assertEqual(self.stage(q)["queued"], 1)
            self.assertEqual(q.unindexed, 0)
            self.assertEqual(blob.stat().st_ino, inode)
            self.assertEqual(q.send_one(self.remote), "verified")
            self.assertFalse(blob.exists())

    def test_corrupt_or_unknown_never_adopted_or_deleted(self):
        blob = self.orphan()
        blob.write_bytes(b"corrupt")
        unknown = self.state / "copy-unknown"
        unknown.write_bytes(b"payload")
        with self.open() as q, patch("protection.shutil.disk_usage", return_value=SimpleNamespace(free=101)):
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(self.stage(q)["full"], 1)
            self.assertIn("retained entries=2, waiting for space=1", out.getvalue())
            self.assertNotIn("report", out.getvalue())
            self.assertEqual(q.send_one(self.remote), "idle")
            self.assertEqual(blob.read_bytes(), b"corrupt")
            self.assertEqual(unknown.read_bytes(), b"payload")

    def test_below_reserve_never_adopts(self):
        blob = self.orphan()
        with self.open() as q, patch("protection.shutil.disk_usage", return_value=SimpleNamespace(free=99)):
            self.assertEqual(self.stage(q)["full"], 1)
            self.assertEqual(q.send_one(self.remote), "idle")
            self.assertTrue(blob.exists())

    def test_sender_rejects_undeclared_input(self):
        src = self.root / "report"
        real = os.fdopen

        @contextlib.contextmanager
        def longer(fd, mode):
            with real(fd, mode) as handle:
                if mode == "rb":
                    data = io.BytesIO(handle.read() + b"extra")
                    yield SimpleNamespace(fileno=handle.fileno, read=data.read)
                else:
                    yield handle

        for declared in (b"", b"abc"):
            src.write_bytes(declared)
            with patch("copy_ready.os.fdopen", longer), self.assertRaisesRegex(OSError, "extra bytes"):
                copy_ready(src, self.source)
            self.assertEqual(list(self.source.iterdir()), [])

    def test_sender_accepts_real_empty_file(self):
        src = self.root / "report"
        src.touch()
        copy_ready(src, self.source)
        self.assertEqual(self.item.read_bytes(), b"")

    def test_sender_directory_sync_error_after_rename(self):

        src = self.root / "report"
        src.write_bytes(b"complete")
        other = self.source / "existing"
        other.write_bytes(b"keep")
        real = os.fsync

        def fail_directory(fd):
            if stat.S_ISDIR(os.fstat(fd).st_mode):
                raise OSError("directory sync failed")
            real(fd)

        with patch("copy_ready.os.fsync", fail_directory), self.assertRaisesRegex(OSError, "sync unconfirmed"):
            copy_ready(src, self.source)
        self.assertEqual(self.item.read_bytes(), b"complete")
        self.assertEqual(other.read_bytes(), b"keep")
        self.assertCountEqual(self.source.iterdir(), [self.item, other])

    def test_superseded_retry_returns_after_restart(self):
        current = "/Trial/Current/report"
        history = "/Trial/History/"
        self.item.write_bytes(b"old")
        with self.open() as q:
            self.stage(q)
            self.assertEqual(q.send_one(self.remote), "verified")
            self.item.write_bytes(b"mid")
            self.stage(q, 400)
            self.remote.fail = "offline"
            self.assertEqual(q.send_one(self.remote), "retry")
            self.item.write_bytes(b"new")
            self.assertEqual(self.scan(q, 730)["waiting"], 1)
        self.remote.fail = None
        with self.open() as q:
            self.assertEqual(q.send_one(self.remote), "verified")
            mid = history + hashlib.sha256(b"mid").hexdigest() + "/report"
            self.assertEqual(self.remote.store, {current: b"old", mid: b"mid"})
            self.item.write_bytes(b"mid")
            for t in (800, 920, 1030):
                self.assertEqual(self.scan(q, t)["waiting"], 1)
                self.assertEqual(q.send_one(self.remote), "idle")
            self.assertEqual(self.scan(q, 1100)["queued"], 1)
            self.assertEqual(q.send_one(self.remote), "verified")
            old = history + hashlib.sha256(b"old").hexdigest() + "/report"
            self.assertEqual(self.remote.store, {current: b"mid", old: b"old", mid: b"mid"})
            self.assertEqual(q.counts()["pending_versions"], 0)
