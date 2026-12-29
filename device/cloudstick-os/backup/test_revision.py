"""Synthetic queue loss, damaged storage, credential replacement and slow transfer."""
import contextlib
import hashlib
import io
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import filen_transport as adapter
from protection import Backup, Deferred
from test_protection import Fixture, valid


class Recovery(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.state = root / "queue"
        self.state.mkdir(mode=0o700)
        self.source = root / "source"
        self.source.mkdir()
        self.item = self.source / "file"
        self.item.write_bytes(b"abc")
        self.remote = Fixture()
        self.now = 0
        self.q = self.open()
        self.addCleanup(lambda: self.q and self.q.close())
        self.scan()
        self.scan(60)
        self.copy, = self.state.glob("copy-*")

    def open(self):
        return Backup(self.state, self.remote.binding, 0, lambda: self.now, quiet=60)

    def scan(self, wait=0):
        self.now += wait
        return self.q.scan(self.source, valid)

    def close(self):
        self.q.close()
        self.q = None

    def test_lost_index(self):
        self.close()
        self.item.unlink()
        index = self.state / "queue.db"
        index.unlink()
        with self.assertRaises(Deferred):
            self.open()
        self.assertFalse(index.exists())
        self.assertEqual(self.copy.read_bytes(), b"abc")
        index.touch()
        with self.assertRaises(Deferred):
            self.open()
        self.assertEqual(self.copy.read_bytes(), b"abc")

    def test_unindexed_copy(self):
        self.close()
        extra = self.state / "copy-orphan"
        extra.write_bytes(b"preserve")
        self.q = self.open()
        rows = []
        self.q.reporter = lambda stage, counts, stats: rows.append(counts)
        self.scan()
        self.q.progress("verified")
        self.assertEqual([row['unindexed'] for row in rows], [1, 1])
        self.assertEqual(self.q.recovery_status()["unindexed"], 1)
        self.assertEqual(extra.read_bytes(), b"preserve")

    def test_repair_after_restart(self):
        self.copy.write_bytes(b"bad")
        self.assertEqual(self.q.send_one(self.remote), "damaged")
        self.close()
        self.q = self.open()
        self.assertEqual(self.q.recovery_status()["damaged"], 1)
        self.assertEqual(self.scan(60)["waiting"], 1)
        self.assertEqual(self.scan(59)["waiting"], 1)
        self.assertEqual(self.scan(1)["queued"], 1)
        self.assertEqual(self.q.send_one(self.remote), "verified")
        self.assertEqual(list(self.remote.store.values()), [b"abc"])
        self.assertEqual(self.q.recovery_status()["damaged"], 0)

    def test_activity_keeps_fault_after_source_disappears(self):
        import json
        from worker import Progress

        self.copy.unlink()
        self.item.unlink()
        self.q.reporter = Progress(self.state)
        self.assertEqual(self.q.send_one(self.remote), "damaged")
        self.scan(300)
        self.q.progress("verified")
        data = json.loads((self.state / "activity.json").read_text())
        self.assertEqual((data['damaged'], data['repair_exhausted'], data['blocked']), (1, 0, 1))
        self.assertNotIn('file', data)

    def test_missing_payload_and_original(self):
        self.copy.unlink()
        self.item.unlink()
        self.assertEqual(self.q.send_one(self.remote), "damaged")
        self.scan(300)
        self.assertEqual(self.q.send_one(self.remote), "idle")
        self.item.write_bytes(b"xyz")
        self.scan()
        self.scan(60)
        self.assertEqual(self.q.send_one(self.remote), "verified")
        self.assertEqual(self.q.recovery_status()["damaged"], 1)
        self.assertEqual(self.q.counts()["pending_versions"], 1)
        self.item.write_bytes(b"abc")
        self.scan(301)
        self.scan(60)
        self.assertEqual(self.q.send_one(self.remote), "verified")
        self.assertEqual(self.q.recovery_status()["damaged"], 0)

    def test_limit_repair(self):
        self.copy.unlink()
        self.assertEqual(self.q.send_one(self.remote), "damaged")
        self.scan()
        self.scan(60)
        next(self.state.glob("copy-*")).unlink()
        self.assertEqual(self.q.send_one(self.remote), "damaged")
        self.scan()
        self.assertEqual(self.scan(60)["damaged"], 1)
        self.assertEqual(self.q.recovery_status()["repair_exhausted"], 1)
        self.assertEqual(self.q.send_one(self.remote), "idle")


def digest(name):
    return hashlib.sha256(name.encode()).hexdigest()


class Transport(unittest.TestCase):
    def test_credentials_replaced(self):
        # Exercise descriptor inheritance in real children with synthetic bytes only.
        with tempfile.TemporaryDirectory() as tmp:
            auth = Path(tmp) / "login"
            auth.touch(mode=0o600)
            auth.write_bytes(b"first")
            uploader = adapter.Filen.__new__(adapter.Filen)
            uploader.account = digest("first")
            real = subprocess.Popen
            invoked = []
            modules = {
                "filen_service": SimpleNamespace(AUTH=str(auth), BINARY="fixture", PROFILE=tmp),
                "filen_auth": SimpleNamespace(authentication_environment=dict),
                "filen_graphical": SimpleNamespace(digest=digest),
                "account_events": SimpleNamespace(unique_fields=dict),
            }
            script = """
import json, sys
with open(sys.argv[1], 'rb') as f:
    user = f.read().decode()
if sys.argv[2] == 'whoami':
    print(json.dumps({'email': user}))
elif user != 'first':
    sys.exit(1)
"""

            def start(args, **kwargs):
                path = args[args.index("--auth-config-path") + 1]
                self.assertEqual(path, "/proc/self/fd/" + str(kwargs["pass_fds"][0]))
                invoked.append(args[-1])
                if args[-1] == "transfer":
                    auth.write_bytes(b"second")
                    with self.assertRaises(OSError):
                        os.write(kwargs["pass_fds"][0], b"x")
                return real([sys.executable, "-I", "-B", "-c", script, path, args[-1]], **kwargs)

            with patch.dict(sys.modules, modules), patch.object(uploader, "_check_client"), \
                    patch.object(subprocess, "Popen", start):
                with uploader._client("transfer"):
                    pass
                with self.assertRaises(Deferred), uploader._client("transfer"):
                    self.fail("wrong account accepted")
            self.assertEqual(invoked, ["whoami", "transfer", "whoami"])

    def test_slow_and_stalled(self):
        seconds = 0
        source = adapter.Progress(io.BytesIO(b"x" * 4096), lambda: seconds)
        budget = adapter.transfer_budget(2**32 - 1)
        for seconds in range(1, 4097):
            self.assertLess(seconds, budget)
            self.assertFalse(source.stalled())
            source.read(1)
        seconds += 300
        self.assertTrue(source.stalled())
        with self.assertRaises(Deferred):
            adapter.transfer_budget(2**32)

    def test_budget_both_directions(self):
        budgets = []

        @contextlib.contextmanager
        def capture(*args, reading=False, budget=300):
            budgets.append(budget)
            yield io.BytesIO(b"[]") if reading else None

        client = adapter.Filen.__new__(adapter.Filen)
        client.destination = "/Trial"
        size = 2**32 - 1
        with patch.object(client, "_client", capture), tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "file").touch()
            client.upload(Path(tmp), "a" * 64, size)
            with client.download("a" * 64, "file", size):
                pass
        self.assertEqual(budgets, [300, 60, 65836, 65836])
