"""Exercise unattended polling and fail-closed recovery without the USB stack."""

import contextlib
import tempfile
import unittest
from pathlib import Path

from protection import Backup, Deferred, run
from test_protection import Fixture, valid


class Worker(unittest.TestCase):
    def test_poll_and_retry_without_eject(self):
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp) / "queue"
            state.mkdir(mode=0o700)
            source = Path(tmp) / "usb"
            source.mkdir()
            item = source / "one"
            item.write_bytes(b"initial")
            remote = Fixture()
            remote.fail = "offline"

            class Schedule:
                seconds = 0

                def is_set(self):
                    return self.seconds >= 210

                def wait(self, delay):
                    self.seconds += delay
                    if self.seconds == 90:
                        remote.fail = None
                        item.write_bytes(b"new data")

            stop = Schedule()
            with contextlib.closing(Backup(state, remote.binding, reserve=0, clock=lambda: stop.seconds, quiet=60)) as q:
                run(q, source, valid, remote, stop)
                self.assertEqual(q.counts(), {"verified_versions": 2, "pending_versions": 0})
                self.assertEqual(set(remote.store.values()), {b"initial", b"new data"})
            with self.assertRaises(Deferred):
                Backup(state, "different-account")

    def test_restart_requires_fresh_observations(self):
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp) / "queue"
            state.mkdir(mode=0o700)
            source = Path(tmp) / "usb"
            source.mkdir()
            (source / "file").write_bytes(b"waiting")
            for now in (0, 120):
                with contextlib.closing(Backup(state, "same", reserve=0, clock=lambda now=now: now, quiet=60)) as q:
                    self.assertEqual(q.scan(source, valid)["waiting"], 1)
                    self.assertFalse(q.counts()["pending_versions"])

    def test_slow_failures_allow_new_files_and_recovery(self):
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp) / "queue"
            state.mkdir(mode=0o700)
            source = Path(tmp) / "usb"
            source.mkdir()
            for name in ("one", "two"):
                (source / name).write_bytes(name.encode())
            attempts = []
            scans = []

            class Schedule:
                seconds = 0

                def is_set(self):
                    return len(attempts) >= 6 or self.seconds >= 2400

                def wait(self, delay):
                    self.seconds += delay

            stop = Schedule()

            class Slow(Fixture):
                def upload(self, folder, key, size, **options):
                    attempts.append((stop.seconds, next(folder.iterdir()).name))
                    stop.seconds += 301
                    if len(attempts) == 1:
                        (source / "new").write_bytes(b"added during outage")
                    raise ConnectionError

            class Observed(Backup):
                def scan(self, *args):
                    result = super().scan(*args)
                    scans.append((stop.seconds, result["waiting"], result["queued"]))

            remote = Slow()
            with contextlib.closing(Observed(state, remote.binding, 0, lambda: stop.seconds, quiet=60)) as q:
                run(q, source, valid, remote, stop)
                self.assertEqual(q.counts()["pending_versions"], 3, (attempts, scans))
                self.assertEqual([t for t, _ in attempts], [60, 361, 662, 963, 1264, 1565])
                self.assertEqual(scans[3:5], [(361, 1, 0), (662, 0, 1)])
                self.assertEqual(attempts[2][1], "new")
                self.assertFalse(remote.store)
                (source / "new").unlink()
                stop.seconds += 300
                online = Fixture()
                for _ in range(3):
                    self.assertEqual(q.send_one(online), "verified")
                self.assertEqual(set(online.store.values()), {b"one", b"two", b"added during outage"})

    def test_fast_backlog_yields_without_poll_delay(self):
        from protection import MAX_SENDS_PER_SCAN

        class Backlog:
            def __init__(self):
                self.sends = 0
                self.scans = []

            def scan(self, source, validate):
                self.scans.append(self.sends)

            def clock(self):
                return 0

            def send_one(self, remote):
                self.sends += 1
                return "verified"

            def is_set(self):
                return self.sends >= MAX_SENDS_PER_SCAN + 1

            def wait(self, delay):
                raise AssertionError("unexpected delay with work ready")

        work = Backlog()
        run(work, None, None, None, work)
        self.assertEqual(work.scans, [0, MAX_SENDS_PER_SCAN])

    def test_fast_failure_keeps_backoff(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "source"
            source.mkdir()
            (source / "one").write_bytes(b"one")
            state = Path(tmp) / "queue"
            state.mkdir(mode=0o700)
            times = []

            class Failure(Fixture):
                seconds = 0

                def upload(self, folder, key, size, **options):
                    times.append(self.seconds)
                    raise ConnectionError

                def is_set(self):
                    return self.seconds >= 620 or len(times) >= 8

                def wait(self, delay):
                    self.seconds += delay

            remote = Failure()
            with contextlib.closing(Backup(state, remote.binding, 0, lambda: remote.seconds, quiet=60)) as q:
                run(q, source, valid, remote, remote)
            self.assertEqual(times, [60, 90, 150, 270, 510])

    def test_overdue_retry_amid_continuous_arrivals(self):
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp) / "queue"
            state.mkdir(mode=0o700)
            source = Path(tmp) / "usb"
            source.mkdir()
            for i in range(12):
                (source / f"seed-{i}").write_bytes(str(i).encode())
            history = []

            class Busy(Fixture):
                seconds = 0

                def is_set(self):
                    return len(history) >= 24 or self.seconds >= 600

                def wait(self, delay):
                    self.seconds += delay

                def upload(self, folder, key, size, **options):
                    name = next(folder.iterdir()).name
                    history.append((self.seconds, name))
                    self.seconds += 10
                    for i in range(2):
                        (source / f"fresh-{len(history)}-{i}").write_bytes(b"new")
                    if len(history) == 1:
                        self.original = (source / name).read_bytes()
                        (source / name).unlink()
                        raise ConnectionError
                    super().upload(folder, key, size, **options)

            remote = Busy()
            with contextlib.closing(Backup(state, remote.binding, 0, lambda: remote.seconds, quiet=60)) as q:
                run(q, source, valid, remote, remote)
                self.assertGreater(q.counts()["pending_versions"], 0)
                self.assertTrue(any(name.startswith("fresh-") for _, name in history))
                first, name = history[0]
                retries = [t for t, item in history[1:] if item == name]
                self.assertEqual(len(retries), 1, history)
                due = first + 10 + 30
                self.assertGreaterEqual(retries[0], due)
                self.assertLessEqual(retries[0], due + 3 * 10)
                self.assertIn(remote.original, remote.store.values())

    def test_oldest_due_retry_survives_repeated_failures(self):
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp) / "queue"
            state.mkdir(mode=0o700)
            source = Path(tmp) / "usb"
            source.mkdir()
            for i in range(12):
                (source / str(i)).write_bytes(str(i).encode())
            attempts = []
            now = 0

            class Offline(Fixture):
                def upload(self, folder, key, size, **options):
                    attempts.append(next(folder.iterdir()).name)
                    raise ConnectionError

            remote = Offline()
            with contextlib.closing(Backup(state, remote.binding, 0, lambda: now, quiet=60)) as q:
                q.scan(source, valid)
                now = 60
                q.scan(source, valid)
                for _ in range(3):
                    self.assertEqual(q.send_one(remote), "retry")
                    now += 1
                now = 90
                for _ in range(9):
                    self.assertEqual(q.send_one(remote), "retry")
                    now += 301
                # Earlier retries stay ahead of a failed retry becoming due again.
                self.assertEqual(attempts[3::4], attempts[:3])
                self.assertEqual(len(set(attempts)), 9)
