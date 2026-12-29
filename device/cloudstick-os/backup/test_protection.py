"""No network, credentials or live paths. Synthetic transport exercises Filen arguments."""

import contextlib
import hashlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import protection as engine
from filen_transport import Filen


class Fixture(Filen):
    def __init__(self):
        self.binding = "offline"
        self.destination = "/Trial"
        self.store = {}
        self.directories = set()
        self.writes = []
        self.listing_override = None
        self.fail = None

    def _identity(self):
        raise AssertionError("network forbidden")

    def mkdir(self, path):
        for part in (*reversed(Path(path).parents), Path(path)):
            if str(part) in self.store:
                raise NotADirectoryError
            self.directories.add(str(part))

    def listing(self, parent):
        if self.listing_override is not None:
            return self.listing_override
        rows = [{"name": Path(p).name, "type": kind}
                for paths, kind in [(self.directories, "directory"), (self.store, "file")]
                for p in paths if p != parent and str(Path(p).parent) == parent]
        return json.dumps(rows).encode()

    @contextlib.contextmanager
    def _client(self, *args, reading=False, budget=300):
        if self.fail == "offline":
            raise OSError
        if reading:
            if args[:2] == ("--json", "ls"):
                data = self.listing(args[2])
            elif args[0] == "cat":
                if args[1] not in self.store:
                    raise FileNotFoundError
                data = self.fail if self.fail is not None else self.store[args[1]]
            else:
                raise AssertionError
            with io.BytesIO(data) as reader:
                yield reader
            return
        if args[0] == "mkdir":
            self.mkdir(args[-1])
        else:
            if args[0] == "cp":
                data = self.store[args[1]]
            elif args[:2] == ("--quiet", "upload"):
                data = Path(args[2]).read_bytes()
            else:
                raise AssertionError
            target = args[-1]
            if target.endswith("/") or target in self.directories:
                target = target.rstrip("/") + "/" + Path(args[-2]).name
            self.writes.append(target)
            if target in self.directories:
                raise IsADirectoryError
            self.store[target] = data
        yield None


def valid(fd):
    os.fstat(fd)


class Trial(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.state = root / "state"
        self.source = root / "usb"
        self.state.mkdir(mode=0o700)
        self.source.mkdir()
        self.file = self.source / "test file"
        self.file.write_bytes(b"one")
        self.time = 0
        self.remote = Fixture()
        self.open()
        self.addCleanup(lambda: self.q.close())

    def open(self):
        self.q = engine.Backup(self.state, "offline", reserve=0, clock=lambda: self.time, quiet=60)

    def scan(self, seconds=0, **kwargs):
        self.time += seconds
        return self.q.scan(self.source, valid, **kwargs)

    def queue(self):
        self.scan()
        self.assertEqual(self.scan(59)["waiting"], 1)
        self.assertEqual(self.scan(1)["queued"], 1)

    def publish(self, content):
        self.file.write_bytes(content)
        self.scan()
        self.scan(300)
        self.assertEqual(self.q.send_one(self.remote), "verified")

    def test_folder_layout(self):
        self.file.unlink()
        for folder in ("Work/December", "Home"):
            parent = self.source / folder
            parent.mkdir(parents=True)
            (parent / "Report.txt").write_bytes(folder.encode())
        self.scan()
        self.scan(60)
        for _ in range(2):
            self.assertEqual(self.q.send_one(self.remote), "verified")
        self.assertEqual(self.remote.store, {
            "/Trial/Current/Work/December/Report.txt": b"Work/December",
            "/Trial/Current/Home/Report.txt": b"Home"})

    def test_old_retry_never_rolls_back_current(self):
        self.queue()
        self.remote.fail = "offline"
        self.assertEqual(self.q.send_one(self.remote), "retry")
        self.remote.fail = None
        self.publish(b"new version")
        self.assertEqual(self.q.send_one(self.remote), "verified")
        self.assertEqual(self.remote.store["/Trial/Current/test file"], b"new version")
        self.assertEqual(self.remote.store["/Trial/History/" + hashlib.sha256(b"one").hexdigest()
                                           + "/test file"], b"one")

    def test_archive_mismatch_preserves_previous(self):
        self.publish(b"one")
        self.file.write_bytes(b"replacement")
        self.scan()
        self.scan(60)
        self.remote.fail = b"bad"
        self.assertEqual(self.q.send_one(self.remote), "retry")
        self.assertEqual(self.remote.store["/Trial/Current/test file"], b"one")
        self.assertEqual(self.q.counts()["pending_versions"], 1)

    def test_revert_after_restart(self):
        self.publish(b"one")
        self.q.close()
        self.open()
        self.publish(b"version two")
        self.publish(b"one")
        self.assertEqual(self.remote.store["/Trial/Current/test file"], b"one")
        for content in (b"one", b"version two"):
            self.assertEqual(self.remote.store["/Trial/History/" + hashlib.sha256(content).hexdigest()
                                               + "/test file"], content)

    def test_directory_replaced_by_file(self):
        self.file.unlink()
        folder = self.source / "Reports"
        folder.mkdir()
        self.file = folder / "Reports"
        self.publish(b"old")
        self.file.unlink()
        folder.rmdir()
        folder.write_bytes(b"new")
        self.scan()
        self.scan(60)
        for _ in range(2):
            self.assertEqual(self.q.send_one(self.remote), "retry")
            self.assertEqual(self.remote.store, {"/Trial/Current/Reports/Reports": b"old"})
            self.assertEqual(self.remote.writes, ["/Trial/Current/Reports/Reports"])
            self.assertEqual([p.read_bytes() for p in self.state.glob("copy-*")], [b"new"])
            self.q.close()
            self.open()

    def test_history_directory_conflict(self):
        self.publish(b"one")
        stages = []
        self.q.reporter = lambda stage, *_: stages.append(stage)
        target = "/Trial/History/" + hashlib.sha256(b"one").hexdigest() + "/test file"
        self.remote.mkdir(target)
        self.remote.store[target + "/test file"] = b"saved"
        before = self.remote.store.copy()
        self.file.write_bytes(b"changed")
        self.scan()
        self.scan(60)
        self.assertEqual(self.q.send_one(self.remote), "retry")
        self.assertEqual(stages[-1], "conflict")
        self.assertEqual(self.remote.store, before)
        self.assertEqual(len(self.remote.writes), 1)
        self.assertEqual(self.q.counts()["pending_versions"], 1)

    def test_ambiguous_listing_defers(self):
        self.queue()
        for data in (b"broken", b'{}', b'[null]', b'[{"name":"test file","type":"unknown"}]',
                     b'[{"name":"test file","type":"file"},{"name":"test file","type":"file"}]',
                     b'[{"name":"TEST FILE","type":"directory"}]', b" " * 1048576 + b"[]"):
            self.remote.listing_override = data
            self.assertEqual(self.q.send_one(self.remote), "retry")
            self.assertFalse(self.remote.writes)
            self.time += 301
        self.remote.listing_override = None
        self.assertEqual(self.q.send_one(self.remote), "verified")

    def test_slow_copy(self):
        self.scan()
        for n in range(4):
            self.file.write_bytes(bytes(n + 4))
            self.assertEqual(self.scan(30)["waiting"], 1)
        self.assertEqual(self.scan(60)["queued"], 1)

    def test_same_metadata(self):
        self.queue()
        stamp = self.file.stat().st_mtime_ns
        self.file.write_bytes(b"two")
        os.utime(self.file, ns=(stamp, stamp))
        self.assertEqual(self.scan(300)["waiting"], 1)
        self.assertEqual(self.scan(60)["queued"], 1)
        self.assertEqual(self.q.counts()["pending_versions"], 2)
        for _ in range(2):
            self.assertEqual(self.q.send_one(self.remote), "verified")
        self.assertEqual(set(self.remote.store.values()), {b"one", b"two"})

    def test_change_while_copying(self):
        self.scan()
        real = engine.stream

        def mutate(src, size, out=None):
            value = real(src, size, out)
            if out is not None:
                self.file.write_bytes(b"rewritten")
            return value

        with patch.object(engine, "stream", mutate):
            self.assertEqual(self.scan(60)["deferred"], 1)
        self.assertFalse(list(self.state.glob("copy-*")))
        self.assertEqual(self.q.send_one(self.remote), "idle")

    def test_download_and_backoff(self):
        self.queue()
        for data in (b"", b"on", b"bad", b"one!", "offline"):
            self.remote.fail = data
            self.assertEqual(self.q.send_one(self.remote), "retry")
            self.assertEqual(self.q.send_one(self.remote), "idle")
            self.assertEqual(self.q.counts()["verified_versions"], 0)
            self.time += 300
        self.remote.fail = None
        self.assertEqual(self.q.send_one(self.remote), "verified")
        self.assertFalse(list(self.state.glob("copy-*")))

    def test_restart_and_disconnect(self):
        self.queue()
        self.file.unlink()
        self.q.close()
        self.open()
        self.assertEqual(self.q.send_one(self.remote), "verified")
        self.assertEqual(list(self.remote.store.values()), [b"one"])

    def test_reject_corrupted_staging(self):
        self.queue()
        next(self.state.glob("copy-*")).write_bytes(b"bad")
        self.assertEqual(self.q.send_one(self.remote), "damaged")
        self.assertFalse(self.remote.store)

    def test_nested_empty_duplicate_names(self):
        sub = self.source / "folder"
        sub.mkdir()
        (sub / self.file.name).write_bytes(b"one")
        (sub / "empty").touch()
        self.scan()
        self.assertEqual(self.scan(60)["queued"], 3)
        for _ in range(3):
            self.assertEqual(self.q.send_one(self.remote), "verified")
        self.assertEqual(len(self.remote.store), 3)
        self.assertEqual(self.scan(300)["known"], 3)
        self.assertEqual(self.q.send_one(self.remote), "idle")

    def test_links_and_temp(self):
        (self.source / "bad").symlink_to(self.state)
        (self.source / "x.part").touch()
        (self.source / ".hidden").touch()
        os.mkfifo(self.source / "pipe")
        self.assertEqual(self.scan()["skipped"], 4)

    def test_low_space(self):
        self.q.reserve = 2**63
        self.scan()
        self.assertEqual(self.scan(60)["full"], 1)
        self.assertEqual(self.q.send_one(self.remote), "idle")

    def test_mount_change(self):
        self.scan()
        self.time += 60
        with self.assertRaises(engine.Deferred):
            self.q.scan(self.source, unittest.mock.Mock(spec=valid, side_effect=[None, engine.Deferred, engine.Deferred]))
        self.assertEqual(self.q.send_one(self.remote), "idle")

    def test_shutdown(self):
        self.queue()
        with patch.object(engine, "FENCE", self.file):
            with self.assertRaises(engine.Deferred):
                self.scan()
            with self.assertRaises(engine.Deferred):
                self.q.send_one(self.remote)

    def test_identity_and_lock(self):
        with self.assertRaises(BlockingIOError):
            engine.Backup(self.state, "offline")
        self.queue()
        self.remote.binding = "another"
        with self.assertRaises(engine.Deferred):
            self.q.send_one(self.remote)

    def test_trusted_hash_required(self):
        trusted = {"test file": hashlib.sha256(b"complete").hexdigest()}
        self.scan(expected=trusted)
        self.assertEqual(self.scan(600, expected=trusted)["deferred"], 1)
        self.file.write_bytes(b"complete")
        self.scan(expected=trusted)
        self.assertEqual(self.scan(60, expected=trusted)["queued"], 1)
