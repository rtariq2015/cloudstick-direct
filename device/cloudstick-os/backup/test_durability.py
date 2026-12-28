"""Private queue durability and restart checks with synthetic files only."""
import contextlib
import multiprocessing
import os
import sqlite3
import tempfile
import unittest
from pathlib import Path

from protection import Backup, Deferred
from test_protection import Fixture, valid


def enqueue_and_exit(directory):
    now = 0
    q = Backup(directory / "queue", "offline", 0, lambda: now, quiet=60)
    q.scan(directory / "input", valid)
    now = 61
    if q.scan(directory / "input", valid)["queued"] == 1:
        # No context manager, SQLite close or Python exit handlers.
        os._exit(42)
    os._exit(1)


class QueueDurability(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.state = self.root / "queue"
        self.state.mkdir(mode=0o700)

    def test_directory_sync_enabled_on_every_open(self):
        for _ in range(2):
            with contextlib.closing(Backup(self.state, "offline")) as q:
                self.assertEqual(q.db.execute("PRAGMA synchronous").fetchone(), (3,))
                self.assertEqual(q.db.execute("PRAGMA journal_mode").fetchone(), ("delete",))

    def test_unexpected_mode_is_not_converted(self):
        index = self.state / "queue.db"
        with contextlib.closing(Backup(self.state, "offline")):
            pass
        with contextlib.closing(sqlite3.connect(index)) as db:
            self.assertEqual(db.execute("PRAGMA journal_mode=WAL").fetchone(), ("wal",))
        with self.assertRaisesRegex(Deferred, "rollback journal"):
            Backup(self.state, "offline")
        with contextlib.closing(sqlite3.connect(index)) as db:
            self.assertEqual(db.execute("PRAGMA journal_mode").fetchone(), ("wal",))
            self.assertEqual(db.execute("SELECT id FROM destination").fetchall(), [("offline",)])

    def test_restart_after_abrupt_worker_exit_without_original(self):
        src = self.root / "input"
        src.mkdir()
        item = src / "document"
        item.write_bytes(b"version one")
        child = multiprocessing.get_context("spawn").Process(
            target=enqueue_and_exit, args=(self.root,))
        child.start()
        child.join(20)
        if child.is_alive():
            child.kill()
            child.join()
            self.fail("worker did not exit")
        self.assertEqual(child.exitcode, 42)
        item.unlink()
        cloud = Fixture()
        with contextlib.closing(Backup(self.state, cloud.binding)) as q:
            self.assertEqual(q.counts()["pending_versions"], 1)
            self.assertEqual(q.send_one(cloud), "verified")
            self.assertEqual(q.send_one(cloud), "idle")
            self.assertEqual(list(cloud.store.values()), [b"version one"])
