"""Retry a lost Current acknowledgement with a real, reopened SQLite queue."""

import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from protection import Backup
from test_protection import Fixture, valid


class CurrentRecovery(unittest.TestCase):
    key = "/Trial/Current/file"

    def setUp(self):
        tmp = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.state = tmp / "state"
        self.source = tmp / "source"
        self.state.mkdir(mode=0o700)
        self.source.mkdir()
        self.remote = Fixture()
        self.now = 0
        self.open()

    def open(self):
        self.q = Backup(self.state, self.remote.binding, 0, lambda: self.now, quiet=60)

    def tearDown(self):
        self.q.close()

    def reopen(self):
        self.q.close()
        self.open()

    def send(self):
        return self.q.send_one(self.remote)

    def stage(self, data, name="file"):
        (self.source / name).write_bytes(data)
        self.q.scan(self.source, valid)
        self.now += 61
        self.assertEqual(self.q.scan(self.source, valid)["queued"], 1)

    def history(self, data):
        return "/Trial/History/" + hashlib.sha256(data).hexdigest() + "/file"

    def records(self):
        return self.q.db.execute("SELECT path FROM current_writes").fetchall()

    def interrupt(self, *, first=False, delivered=True):
        if not first:
            self.stage(b"one")
            self.assertEqual(self.send(), "verified")
        self.stage(b"second")
        original = self.remote._client

        def disconnect(*args, **kwargs):
            if args[:2] == ("--quiet", "upload"):
                self.assertEqual(self.records(), [("file",)])
                if delivered:
                    with original(*args, **kwargs):
                        pass
                raise TimeoutError
            return original(*args, **kwargs)

        with patch.object(self.remote, "_client", disconnect):
            self.assertEqual(self.send(), "retry")
        self.reopen()
        self.assertEqual(self.records(), [("file",)])

    def assert_complete(self, data):
        self.assertEqual(self.records(), [])
        self.assertEqual(self.q.counts()["pending_versions"], 0)
        self.assertEqual(self.remote.store[self.key], data)
        self.assertEqual(self.q.db.execute("SELECT digest,size FROM published WHERE path='file'").fetchone(),
                         (hashlib.sha256(data).hexdigest(), len(data)))
        self.assertEqual(self.q.db.execute("PRAGMA integrity_check").fetchone(), ("ok",))

    def test_lost_confirmation_then_edit_with_history_first(self):
        self.interrupt()
        (self.source / "file").write_bytes(b"third")
        self.q.scan(self.source, valid)
        self.assertEqual(self.send(), "verified")
        self.reopen()
        self.stage(b"third")
        self.assertEqual(self.send(), "verified")
        self.assert_complete(b"third")
        self.assertEqual(self.remote.store[self.history(b"one")], b"one")
        self.assertEqual(self.remote.store[self.history(b"second")], b"second")

    def test_newest_job_runs_first(self):
        self.interrupt()
        self.stage(b"third")
        self.assertEqual(self.send(), "verified")
        self.assertEqual(self.remote.store[self.key], b"third")
        self.assertEqual(self.send(), "verified")
        self.assert_complete(b"third")
        self.assertEqual(self.remote.store[self.history(b"second")], b"second")

    def test_first_write_lost_confirmation_or_not_delivered(self):
        self.interrupt(first=True)
        self.stage(b"third")
        self.assertEqual([self.send(), self.send()], ["verified", "verified"])
        self.assert_complete(b"third")
        self.assertEqual(self.remote.store[self.history(b"second")], b"second")

    def test_absent_first_write(self):
        self.interrupt(first=True, delivered=False)
        self.assertNotIn(self.key, self.remote.store)
        self.assertEqual(self.send(), "verified")
        self.assert_complete(b"second")

    def test_timeout_before_remote_replacement(self):
        self.interrupt(delivered=False)
        self.assertEqual(self.remote.store[self.key], b"one")
        self.stage(b"third")
        self.assertEqual([self.send(), self.send()], ["verified", "verified"])
        self.assert_complete(b"third")
        self.assertEqual(self.remote.store[self.history(b"one")], b"one")
        self.assertEqual(self.remote.store[self.history(b"second")], b"second")

    def test_unrelated_same_length_file_blocks_only_its_path(self):
        self.interrupt()
        self.remote.store[self.key] = b"others"
        self.stage(b"third")
        self.assertEqual(self.send(), "retry")
        self.stage(b"another", "independent")
        self.assertEqual(self.send(), "verified")
        self.assertEqual(self.remote.store["/Trial/Current/independent"], b"another")
        self.reopen()
        self.assertEqual(self.send(), "retry")
        self.assertEqual(self.remote.store[self.key], b"others")
        self.assertEqual(self.records(), [("file",)])
        self.assertEqual(self.q.counts()["pending_versions"], 2)

    def test_missing_current_after_replacement(self):
        self.interrupt()
        del self.remote.store[self.key]
        self.assertEqual(self.send(), "retry")
        self.assertNotIn(self.key, self.remote.store)
        self.assertEqual(self.records(), [("file",)])

    def test_history_must_still_match_before_advancing(self):
        self.interrupt()
        self.remote.store[self.history(b"one")] = b"two"
        self.stage(b"third")
        before = self.remote.store.copy()
        self.assertEqual(self.send(), "retry")
        self.assertEqual(self.remote.store, before)
        self.assertEqual(self.records(), [("file",)])
        self.assertEqual(self.q.db.execute("SELECT digest FROM published").fetchone(),
                         (hashlib.sha256(b"one").hexdigest(),))

    def test_existing_queue_without_write_record_cannot_claim_current(self):
        self.interrupt()
        with self.q.db:
            self.q.db.execute("DROP TABLE current_writes")
        self.reopen()
        self.assertEqual(self.records(), [])
        self.stage(b"third")
        before = self.remote.store.copy()
        self.assertEqual(self.send(), "retry")
        self.assertEqual(self.remote.store, before)

    def test_retry_without_new_edit_does_not_upload_twice(self):
        self.interrupt()
        writes = self.remote.writes.copy()
        self.assertEqual(self.send(), "verified")
        self.assertEqual(self.remote.writes, writes)
        self.assert_complete(b"second")
