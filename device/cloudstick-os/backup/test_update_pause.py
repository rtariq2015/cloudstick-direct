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
