"""Offline comparison only. The destination is a simulated receiver in RAM."""
import contextlib
import io
import os
import tempfile
import unittest
from pathlib import Path

from protection import BLOCK, FLAGS, Backup, Deferred, observe, stream
from test_protection import Fixture, valid


def sample(folder, name, expected=None, sink=None):
    fd = os.open(folder, FLAGS | os.O_DIRECTORY)
    try:
        info = os.stat(name, dir_fd=fd, follow_symlinks=False)
        if expected is None:
            return observe(fd, name, info)
        if observe(fd, name, info) != expected:
            raise Deferred("original version unavailable")
        if observe(fd, name, info, sink) != expected:
            raise Deferred("changed during transfer")
        sink.seek(0)
        if stream(sink, info.st_size) != expected:
            raise Deferred("bad readback")
        return expected
    finally:
        os.close(fd)


class Interrupted(io.BytesIO):
    def write(self, chunk):
        super().write(chunk)
        raise ConnectionError


class Comparison(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.source = self.root / "source"
        self.source.mkdir()
        self.item = self.source / "example"
        self.data = b"a" * (BLOCK + 10)
        self.item.write_bytes(self.data)
        self.digest = sample(self.source, self.item.name)

    def transfer(self, sink):
        return sample(self.source, self.item.name, self.digest, sink)

    def test_direct_retry_unchanged(self):
        with self.assertRaises(ConnectionError):
            self.transfer(Interrupted())
        self.assertEqual(self.transfer(io.BytesIO()), self.digest)

    def test_mutation_during_stream(self):
        item = self.item

        class Change(io.BytesIO):
            def write(self, chunk):
                item.write_bytes(b"b" * (BLOCK + 10))
                return super().write(chunk)

        with self.assertRaises(Deferred):
            self.transfer(Change())

    def outage(self, delete):
        state = self.root / "private"
        state.mkdir(mode=0o700)
        clock = 0
        remote = Fixture()
        remote.fail = "offline"
        with contextlib.closing(Backup(state, remote.binding, 0, lambda: clock, quiet=60)) as queue:
            queue.scan(self.source, valid)
            clock = 60
            self.assertEqual(queue.scan(self.source, valid)["queued"], 1)
            self.assertEqual(queue.send_one(remote), "retry")
        with self.assertRaises(ConnectionError):
            self.transfer(Interrupted())
        if delete:
            self.item.unlink()
        else:
            self.item.write_bytes(b"b" * len(self.data))
        with self.assertRaises(FileNotFoundError if delete else Deferred):
            self.transfer(io.BytesIO())
        remote.fail = None
        with contextlib.closing(Backup(state, remote.binding, 0)) as queue:
            self.assertEqual(queue.send_one(remote), "verified")
            self.assertEqual(list(remote.store.values()), [self.data])
            self.assertFalse(list(state.glob("copy-*")))

    def test_deleted_while_offline(self):
        self.outage(True)

    def test_overwritten_while_offline(self):
        self.outage(False)
