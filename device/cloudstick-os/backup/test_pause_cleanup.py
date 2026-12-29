"""Paused host copies and interruption-safe staging on a private Linux queue."""
import contextlib
import hashlib
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from protection import Backup
from test_protection import Fixture, valid


class PauseCleanup(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.src = root / "usb"
        self.state = root / "queue"
        self.src.mkdir()
        self.state.mkdir(mode=0o700)
        self.now = 0
        self.remote = Fixture()
        self.item = self.src / "report"
        self.item.write_bytes(b"half")

    def open(self):
        return contextlib.closing(Backup(self.state, self.remote.binding, 0, lambda: self.now))

    def sample(self, q, second, result="waiting", expected=None):
        self.now = second
        self.assertEqual(q.scan(self.src, valid, expected)[result], 1)

    def stage(self, q):
        self.sample(q, 0)
        self.sample(q, 120)
        self.sample(q, 300, "queued")
        return next(self.state.glob("copy-*"))

    def test_growth_resets_wait_and_does_not_archive_partial(self):
        with self.open() as q:
            for t in range(0, 270, 30):
                self.sample(q, t)
                self.assertEqual(q.send_one(self.remote), "idle")
            self.item.write_bytes(b"whole")
            for t in range(270, 570, 30):
                self.sample(q, t)
            self.sample(q, 570, "queued")
            self.assertEqual(q.send_one(self.remote), "verified")
            self.assertEqual(self.remote.store, {"/Trial/Current/report": b"whole"})

    def test_preallocated_same_size_same_timestamp(self):
        with self.open() as q:
            self.sample(q, 0)
            self.sample(q, 90)
            stamp = self.item.stat().st_mtime_ns
            self.item.write_bytes(b"done")
            os.utime(self.item, ns=(stamp, stamp))
            self.sample(q, 150)
            self.sample(q, 300)
            self.sample(q, 420)
            self.sample(q, 450)
            self.sample(q, 480, "queued")
            self.assertEqual(q.send_one(self.remote), "verified")
            self.assertEqual(list(self.remote.store.values()), [b"done"])

    def test_long_gap_requires_intermediate_read(self):
        with self.open() as q:
            self.sample(q, 0)
            self.sample(q, 600)
            self.sample(q, 601)
            self.sample(q, 660, "queued")

    def test_host_digest_can_block_indefinitely(self):
        with self.open() as q:
            digest = {"report": hashlib.sha256(b"complete").hexdigest()}
            for t in (0, 120, 600, 3600):
                self.sample(q, t, "deferred", digest)
            self.assertEqual(q.send_one(self.remote), "idle")

    def test_longer_than_window_still_preserves_both_versions(self):
        with self.open() as q:
            self.stage(q)
            self.assertEqual(q.send_one(self.remote), "verified")
            self.item.write_bytes(b"whole")
            self.sample(q, 660)
            self.sample(q, 810)
            self.sample(q, 960, "queued")
            self.assertEqual(q.send_one(self.remote), "verified")
            history = "/Trial/History/" + hashlib.sha256(b"half").hexdigest() + "/report"
            self.assertEqual(self.remote.store, {history: b"half", "/Trial/Current/report": b"whole"})

    def test_no_named_partial_on_process_exit(self):
        pid = os.fork()
        if pid == 0:
            try:
                with self.open() as q, patch("protection.os.fsync", side_effect=lambda _: os._exit(42)):
                    self.stage(q)
            finally:
                os._exit(1)
        self.assertEqual(os.waitpid(pid, 0)[1], 42 << 8)
        self.assertFalse(list(self.state.glob("copy-*")))
        with self.open() as q:
            self.assertEqual(q.send_one(self.remote), "idle")

    def test_repeated_nested_link_cleanup_does_not_duplicate_payload(self):
        self.item.unlink()
        self.item = self.src / "a/b/report"
        self.item.parent.mkdir(parents=True)
        self.item.write_bytes(b"x" * (1024 * 1024))
        with self.open() as q:
            blob = self.stage(q)
        allocated = blob.stat().st_blocks
        for _ in range(3):
            link = self.state / ("send-" + blob.name) / "a/b/report"
            link.parent.mkdir(parents=True)
            os.link(blob, link)
            self.assertEqual(blob.stat().st_nlink, 2)
            with self.open() as q:
                self.assertEqual(q.unindexed, 0)
                self.assertFalse(link.exists())
                self.assertEqual(blob.stat().st_nlink, 1)
                self.assertEqual(blob.stat().st_blocks, allocated)
                self.assertEqual(q.counts()["pending_versions"], 1)
        with self.open() as q:
            self.assertEqual(q.send_one(self.remote), "verified")
            self.assertFalse(blob.exists())
            self.assertFalse(list(self.state.glob("send-*")))

    def test_unknown_file_blocks_cleanup(self):
        with self.open() as q:
            blob = self.stage(q)
        folder = self.state / ("send-" + blob.name)
        folder.mkdir()
        other = folder / "report"
        other.write_bytes(b"keep")
        with self.open() as q:
            self.assertEqual(q.send_one(self.remote), "retry")
            self.assertEqual(other.read_bytes(), b"keep")
            self.assertEqual(blob.read_bytes(), b"half")
            self.assertEqual(self.remote.store, {})

    def test_symlink_does_not_redirect_cleanup(self):
        with self.open() as q:
            blob = self.stage(q)
        other = self.src / "report"
        other.unlink()
        os.link(blob, other)
        (self.state / ("send-" + blob.name)).symlink_to(self.src)
        with self.open() as q:
            self.assertEqual(q.send_one(self.remote), "retry")
            self.assertEqual(other.read_bytes(), b"half")
            self.assertEqual(blob.stat().st_nlink, 2)

    def test_invalid_scratch_path_preserves_sibling_link(self):
        with self.open() as q:
            blob = self.stage(q)
            transfer = self.state / ("send-" + blob.name)
            transfer.mkdir()
            sibling = self.state / "keep"
            sibling.mkdir()
            link = sibling / "report"
            os.link(blob, link)
            with q.db:
                q.db.execute("UPDATE scratch SET path=? WHERE blob=?", ("../keep/report", blob.name))
        with self.open() as q:
            self.assertTrue(transfer.is_dir())
            self.assertTrue(sibling.is_dir())
            self.assertTrue(link.samefile(blob))
            self.assertEqual(link.read_bytes(), b"half")
            self.assertEqual(q.counts()["pending_versions"], 1)
