"""Synthetic transport and desktop integration. No account or USB device."""
import contextlib
import io
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from filen_transport import Filen
from protection import Backup, Deferred
from test_protection import Fixture, valid
from worker import Progress


class Activity(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.folder = self.root / 'source'
        self.folder.mkdir()
        (self.folder / 'example').write_bytes(b'example')
        self.auth = self.root / 'mock'
        self.auth.write_bytes(b'fixture')
        self.auth.chmod(0o600)

    def test_only_repeated_display_writes_are_coalesced(self):
        report = Progress(self.root)
        with patch('worker.os.replace', wraps=os.replace) as replace, patch('worker.time.monotonic') as now:
            now.return_value = 11
            for _ in range(20):
                report('checking', {'pending_versions': 2})
            self.assertEqual(replace.call_count, 1)
            report('checking', {'pending_versions': 1})
            report('uploading', {'pending_versions': 1})
            self.assertEqual(replace.call_count, 3)
            now.return_value += 5
            report('uploading', {'pending_versions': 1})
            self.assertEqual(replace.call_count, 4)
            replace.side_effect = OSError
            report('idle', {})
            replace.side_effect = None
            report('idle', {})
            self.assertEqual(replace.call_count, 6)

    def transfer(self, change):
        transport = Filen.__new__(Filen)
        transport.destination = '/Lab'
        calls = []

        @contextlib.contextmanager
        def process(fd, *args, **kwargs):
            calls.append(args[0])
            if change and args[0] == 'mkdir':
                self.auth.write_bytes(b'replaced')
            yield io.BytesIO(b'[]')

        with patch.dict(sys.modules, filen_service=SimpleNamespace(AUTH=self.auth)), \
                patch.object(transport, '_check_client') as check, \
                patch.object(transport, '_process', process), \
                patch.object(transport, '_identity') as identity:
            if change:
                with self.assertRaises(Deferred):
                    transport.upload(self.folder, 'Current', 7)
                self.assertEqual(calls, ['mkdir'])
            else:
                transport.upload(self.folder, 'Current', 7)
                self.assertEqual(calls, ['mkdir', '--json', '--quiet'])
            self.assertEqual(identity.call_count, 1)
            with transport.download('Current', 'example', 7):
                pass
            self.assertEqual(identity.call_count, 2)
            self.assertEqual(check.call_count, 3 if change else 4)

    def test_identity_rechecked_for_readback(self):
        self.transfer(False)

    def test_stop_if_auth_changes_mid_upload(self):
        self.transfer(True)

    def test_display_highlights_unresolved_damage_until_repaired(self):
        with patch.object(sys, 'path', [str(Path(__file__).resolve().parents[1] / 'firstboot'), *sys.path]):
            import dashboard
        report = Progress(self.root)
        latest = {'pending_versions': 2, 'verified_versions': 8, 'damaged': 1, 'repair_exhausted': 1}
        report("verified", latest)
        def read():
            return dashboard.activity('Running', dashboard.cloudstick_status.boot_id(), self.root / 'activity.json')
        self.assertEqual(read()['activity'], 'Check backup storage')
        self.assertIn('1 damaged', read()['queue'])
        self.assertIn('1 out of retries', read()['queue'])
        report('verified', dict(latest, damaged=0, repair_exhausted=0))
        self.assertEqual(read()['activity'], 'Last transfer verified')
        report('idle', {'pending_versions': 0, 'verified_versions': 0, 'unindexed': 2})
        self.assertEqual(read()['activity'], 'Check backup storage')
        self.assertIn('2 retained for review', read()['queue'])

    def test_display(self):
        with patch.object(sys, 'path', [str(Path(__file__).resolve().parents[1] / 'firstboot'), *sys.path]):
            import dashboard
        remote = Fixture()
        state = self.root / 'state'
        state.mkdir(mode=0o700)
        report = Progress(state)
        path = state / 'activity.json'
        observed = []
        boot = dashboard.cloudstick_status.boot_id()

        def show(stage, counts, stats):
            report(stage, counts, stats)
            observed.append(dashboard.activity('Running', boot, path))
            self.assertNotIn('example', path.read_text())

        with contextlib.closing(Backup(state, remote.binding, 1, lambda: now)) as q:
            q.reporter = show
            for now in [0, 120, 300]:
                q.scan(self.folder, valid)
            self.assertEqual(observed[0]['activity'], 'Waiting for stable files')
            self.assertEqual(q.send_one(remote), 'verified')
            self.assertEqual([o['activity'] for o in observed[-3:]],
                             ['Uploading', 'Checking cloud copy', 'Last transfer verified'])
            self.assertEqual(observed[-1]['versions'], '1')
            self.assertEqual(observed[-2]['versions'], '0')
        for service, key in [('Stopped', boot), ('Running', 'different')]:
            self.assertEqual(dashboard.activity(service, key, path)['versions'], 'Unknown')
        with patch.object(dashboard.time, 'monotonic', return_value=10**12):
            self.assertEqual(dashboard.activity('Running', boot, path)['versions'], 'Unknown')
        path.unlink()
        os.mkfifo(path)
        self.assertEqual(dashboard.activity('Running', boot, path)['versions'], 'Unknown')
