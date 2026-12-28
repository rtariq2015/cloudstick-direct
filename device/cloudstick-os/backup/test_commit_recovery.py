"""Crash boundaries on a private Linux queue with a simulated remote store."""
import contextlib
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from protection import Backup
from test_protection import Fixture, valid


class CommitRecovery(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.source = self.root / "input"
        self.state = self.root / "state"
        self.source.mkdir()
        self.state.mkdir(mode=0o700)
        self.cloud = Fixture()
        self.item = self.source / "report"
        self.now = 0

    def queue(self):
        return contextlib.closing(Backup(self.state, "offline", 0, lambda: self.now, quiet=60))

    def stage(self, q, data):
        self.item.write_bytes(data)
        q.scan(self.source, valid)
        self.now += 301
        self.assertEqual(q.scan(self.source, valid)["queued"], 1)

    def crash(self, boundary):
        # A separate process owns the only open connection. Save the synthetic
        # remote state separately so replay sees the writes that already landed.
        snapshot = self.root / "remote"

        def stop(*_args, **_kwargs):
            snapshot.write_text(json.dumps({k: v.hex() for k, v in self.cloud.store.items()}))
            os._exit(42)

        def trace(sql):
            if sql.startswith(boundary):
                stop()

        pid = os.fork()
        if pid == 0:
            try:
                with self.queue() as q:
                    q.db.set_trace_callback(trace)
                    if boundary.startswith("INSERT"):
                        self.stage(q, b"new")
                    elif boundary == "after archive":
                        # The old publication record now survives until final
                        # commit. Interrupt at the same boundary before upload.
                        with patch.object(self.cloud, "upload", side_effect=stop):
                            q.send_one(self.cloud)
                    elif boundary == "unlink":
                        with patch.object(Path, "unlink", lambda path: stop()):
                            q.send_one(self.cloud)
                    else:
                        q.send_one(self.cloud)
            finally:
                os._exit(1)
        self.assertEqual(os.waitpid(pid, 0)[1], 42 << 8)
        self.cloud.store = {k: bytes.fromhex(v) for k, v in json.loads(snapshot.read_text()).items()}

    def test_partial_enqueue_is_not_published(self):
        with self.queue():
            pass
        self.crash("INSERT OR REPLACE INTO latest")
        with self.queue() as q:
            self.assertEqual(q.unindexed, 1)
            self.assertEqual(q.send_one(self.cloud), "idle")
            self.stage(q, b"new")
            self.assertEqual(q.send_one(self.cloud), "verified")
            self.assertFalse(list(self.state.glob("copy-*")))

    def test_archive_replay_preserves_old_and_new(self):
        with self.queue() as q:
            self.stage(q, b"old")
            self.assertEqual(q.send_one(self.cloud), "verified")
            self.stage(q, b"new")
        self.crash("after archive")
        self.assertCountEqual(self.cloud.store.values(), [b"old", b"old"])
        with self.queue() as q:
            self.assertEqual(q.db.execute("SELECT path FROM published").fetchall(), [("report",)])
            self.assertEqual(q.send_one(self.cloud), "verified")
            self.assertEqual(self.cloud.store["/Trial/Current/report"], b"new")
            self.assertCountEqual(self.cloud.store.values(), [b"old", b"new"])

    def test_completion_before_commit(self):
        with self.queue() as q:
            self.stage(q, b"new")
        self.crash("UPDATE jobs SET blob=NULL")
        self.item.unlink()
        with self.queue() as q:
            self.assertEqual(q.db.execute("SELECT * FROM published").fetchall(), [])
            self.assertEqual(q.send_one(self.cloud), "verified")
            self.assertEqual(self.cloud.store, {"/Trial/Current/report": b"new"})

    def test_after_commit_before_unlink(self):
        with self.queue() as q:
            self.stage(q, b"new")
        self.crash("unlink")
        for _ in range(2):
            with self.queue() as q:
                self.assertEqual(q.counts()["verified_versions"], 1)
                self.assertEqual(q.send_one(self.cloud), "idle")
                self.assertEqual(q.unindexed, 0)
                self.assertFalse(list(self.state.glob("copy-*")))

    def test_leftover_transfer_link_across_reopen(self):
        with self.queue() as q:
            self.stage(q, b"new")
            leftover = self.state / "send-interrupted"
            leftover.mkdir(mode=0o700)
            os.link(next(self.state.glob("copy-*")), leftover / "report")
        with self.queue() as q:
            self.assertEqual(q.send_one(self.cloud), "verified")
        with self.queue() as q:
            self.assertEqual(q.recovery_status()["unindexed"], 1)
            self.assertEqual((leftover / "report").read_bytes(), b"new")
            self.assertEqual(q.send_one(self.cloud), "idle")
