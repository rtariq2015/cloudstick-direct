"""Synthetic worker boundaries. Never contact a device or real socket."""
import contextlib
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import Mock

from protection import Backup, Deferred, run
from test_protection import Fixture, valid


class Pause(unittest.TestCase):
    def check(self, pending=0, failed=False, **stats):
        stop = threading.Event()
        backup = Mock()
        backup.clock.return_value = 0
        result = dict.fromkeys(('waiting', 'deferred', 'skipped', 'full', 'damaged'), 0)
        backup.scan.return_value = dict(result, **stats)
        if failed:
            backup.scan.side_effect = Deferred('test')
        backup.counts.return_value = {'pending_versions': pending}
        backup.send_one.side_effect = lambda _: stop.set()
        run(backup, None, None, None, stop)
        return backup.update_pause.call_count

    def test_clean_boundary(self):
        self.assertEqual(self.check(), 1)

    def test_work_or_errors_prevent_pause(self):
        for key in ('waiting', 'deferred', 'skipped', 'full', 'damaged', 'pending', 'failed'):
            self.assertEqual(self.check(**{key: 1}), 0)

    def test_wait_for_verified_retry_with_real_queue(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / 'source'
            state = Path(tmp) / 'state'
            state.mkdir(mode=0o700)
            source.mkdir()
            content = b'synthetic transfer'
            (source / 'example').write_bytes(content)
            remote = Fixture()
            remote.fail = 'offline'
            accepted = []

            class Schedule:
                now = 0

                def is_set(self):
                    return bool(accepted) or self.now > 300

                def wait(self, delay):
                    self.now += delay
                    if self.now >= 120:
                        remote.fail = None

            stop = Schedule()
            with contextlib.closing(Backup(state, remote.binding, reserve=0, clock=lambda: stop.now, quiet=60)) as queue:
                queue.update_pause = lambda _: accepted.append((stop.now, queue.counts(), list(remote.store.values())))
                run(queue, source, valid, remote, stop)
            self.assertEqual(len(accepted), 1)
            when, counts, stored = accepted[0]
            self.assertGreaterEqual(when, 120)
            self.assertEqual(counts, {'pending_versions': 0, 'verified_versions': 1})
            self.assertEqual(stored, [content])

    def test_separate_checkpoint_only_after_clean_scan(self):
        for failed in ('waiting', 'deferred', 'skipped', 'full', 'damaged', None):
            stop = threading.Event()
            backup = Mock()
            backup.clock.return_value = 0
            stats = dict.fromkeys(('waiting', 'deferred', 'skipped', 'full', 'damaged'), 0)
            if failed:
                stats[failed] = 1
            backup.scan.return_value = stats
            backup.counts.return_value = {'pending_versions': 1}
            backup.send_one.side_effect = lambda _, current=stop: current.set()
            run(backup, None, None, None, stop)
            self.assertEqual(backup.restart_pause.call_count, int(not failed))
            backup.update_pause.assert_not_called()

    def test_recheck_after_change_and_continue_large_queue(self):
        from unittest.mock import patch

        import protection
        with tempfile.TemporaryDirectory() as tmp:
            source, state = Path(tmp) / 'usb', Path(tmp) / 'queue'
            source.mkdir()
            state.mkdir(mode=0o700)
            for i in range(3):
                (source / str(i)).write_bytes(b'data')
            clock = 0
            with contextlib.closing(Backup(state, 'test', reserve=0, quiet=60, clock=lambda: clock)) as queue:
                queue.scan(source, valid)
                clock = 61
                self.assertEqual(queue.scan(source, valid)['queued'], 3)
                with patch.object(protection.time, 'monotonic', side_effect=lambda: 36 if queue._restart_verified else 0):
                    self.assertFalse(queue.restart_ready())
                with patch.object(queue, '_checkpoint_file', wraps=queue._checkpoint_file) as observe:
                    self.assertTrue(queue.restart_ready())
                    self.assertEqual(observe.call_count, 2)
                blob = next(state.glob('copy-*'))
                blob.write_bytes(b'edit')
                self.assertFalse(queue.restart_ready())

    def test_slow_file_in_worker_loop(self):
        for mode in ('progress', 'rescan', 'abandoned', 'cap'):
            with self.subTest(mode=mode):
                self.check_slow_file_loop(mode)

    def check_slow_file_loop(self, mode):
        # Keep the real scan, retry, hard-link, and digest paths. Only the
        # clock, restart caller and remote storage are simulated.
        from unittest.mock import patch

        import protection
        original = protection.hashlib.sha256
        with tempfile.TemporaryDirectory() as tmp:
            now = 0
            offsets, sends, ready = [], [], []
            data = b'a' * (20 * protection.BLOCK)
            source, state = Path(tmp) / 'usb', Path(tmp) / 'queue'
            source.mkdir()
            state.mkdir(mode=0o700)
            (source / 'big').write_bytes(data)
            remote = Fixture()
            remote.fail = 'offline'

            class Slow:
                def __init__(self):
                    self.digest = original()

                def update(self, chunk):
                    nonlocal now
                    now += 9
                    self.digest.update(chunk)

                def hexdigest(self):
                    return self.digest.hexdigest()

            class Schedule:
                next_poll = 0

                def is_set(self):
                    return bool(sends or ready or now > 1800)

                def wait(self, seconds):
                    nonlocal now
                    now += seconds

            def ask(stop, queue):
                if now < stop.next_poll or (mode == 'abandoned' and offsets):
                    return
                with patch.object(protection.hashlib, 'sha256', Slow), \
                        patch.object(protection.time, 'monotonic', side_effect=lambda: now):
                    if queue.restart_ready():
                        ready.append(now)
                    else:
                        offsets.append(queue._restart_partial[2] // protection.BLOCK)
                stop.next_poll = now + 65

            def send(dest):
                sends.append(now)
                return normal_send(dest)

            limit = 180 if mode == 'cap' else protection.CHECKPOINT_CAP
            with contextlib.closing(Backup(state, remote.binding, reserve=0, quiet=60,
                                           clock=lambda: now)) as queue:
                queue.scan(source, valid)
                now = 61
                self.assertEqual(queue.scan(source, valid)['queued'], 1)
                self.assertEqual(queue.send_one(remote), 'retry')
                now += protection.POLL
                start = now
                normal_send = queue.send_one
                queue.send_one = send
                queue.restart_pause = ask
                # In rescan mode, a periodic source read takes three minutes,
                # longer than the checkpoint's idle grace period.
                with patch.object(protection, 'CHECKPOINT_CAP', limit), \
                        patch.object(protection.hashlib, 'sha256', Slow if mode == 'rescan' else original):
                    run(queue, source, valid, remote, Schedule())
                self.assertEqual(queue.counts()['pending_versions'], 1)
                if mode in ('progress', 'rescan'):
                    self.assertTrue(ready)
                    self.assertFalse(sends)
                    self.assertEqual(offsets, [4, 8, 12, 16, 20])
                else:
                    self.assertFalse(ready)
                    self.assertTrue(sends)
                    self.assertEqual(len(offsets), 1 if mode == 'abandoned' else 2)
                    wait = protection.CHECKPOINT_GRACE if mode == 'abandoned' else limit
                    self.assertEqual(sends[0], start + 36 + wait)
                remote.fail = None
                now += protection.RESCAN
                self.assertEqual(normal_send(remote), 'verified')
                self.assertEqual(list(remote.store.values()), [data])

    def test_slow_file_resumes_without_trusting_partial_hashes(self):
        from unittest.mock import patch

        import protection
        with tempfile.TemporaryDirectory() as tmp:
            source, state = Path(tmp) / 'usb', Path(tmp) / 'queue'
            source.mkdir()
            state.mkdir(mode=0o700)
            data = b'q' * (protection.BLOCK * 4)
            (source / 'large').write_bytes(data)
            clock = 0
            with contextlib.closing(Backup(state, 'test', reserve=0, quiet=60, clock=lambda: clock)) as queue:
                queue.scan(source, valid)
                clock = 61
                self.assertEqual(queue.scan(source, valid)['queued'], 1)
                blob = next(state.glob('copy-*'))

                def slow_file():
                    # Four blocks, twenty simulated seconds each.
                    elapsed = 0
                    original = protection.hashlib.sha256

                    class Slow:
                        def __init__(self):
                            self.digest = original()

                        def update(self, chunk):
                            nonlocal elapsed
                            elapsed += 20
                            self.digest.update(chunk)

                        def hexdigest(self):
                            return self.digest.hexdigest()

                    with patch.object(protection.hashlib, 'sha256', Slow), \
                            patch.object(protection.time, 'monotonic', side_effect=lambda: elapsed):
                        self.assertFalse(queue.restart_ready())
                    self.assertEqual(elapsed, 40)
                    self.assertEqual(queue._restart_partial[2], 2 * protection.BLOCK)
                    self.assertFalse(queue._restart_verified)

                slow_file()
                self.assertFalse(queue.restart_ready(lambda: True))
                self.assertTrue(queue.restart_ready())
                self.assertIsNone(queue._restart_partial)
                queue._restart_verified.clear()
                slow_file()
                blob.write_bytes(b'x' + data[1:])
                self.assertFalse(queue.restart_ready())
                self.assertFalse(queue._restart_verified)
                self.assertEqual(queue.counts()['pending_versions'], 1)
