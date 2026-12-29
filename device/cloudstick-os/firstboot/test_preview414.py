"""Fresh-card publication and selection using synthetic local evidence."""
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.extend([str(HERE.parent / 'image/card'), str(HERE / '../../../installer/setup')])
import dashboard
import filen_graphical as gui
import panel
import sd_firstboot as first
import setup_progress


class Completion(unittest.TestCase):
    def setUp(self):
        from test_sd_completion import CompletionTests
        sample = CompletionTests()
        sample.setUp()
        self.addCleanup(sample.doCleanups)
        self.tree = sample.tree
        self.status = sample.status
        self.plan = sample.plan
        self.receipt = sample.receipt
        self.path = sample.phase
        self.claim = sample.claim
        self.image = sample.image
        self.sample = sample
        (sample.base / 'run').mkdir()
        self.enterContext(patch.object(setup_progress, 'STATUS', self.path))
        self.enterContext(patch.object(panel, 'RECEIPT', self.receipt))
        self.enterContext(patch.object(panel, 'UNIT', self.claim))

    def finish(self):
        self.sample.finish()

    def verify(self, ok=False):
        self.assertEqual(setup_progress.committed(self.receipt), ok)
        for state in (panel.status(), dashboard.installation(self.receipt)):
            self.assertEqual(state, 'ready' if ok else 'recovery-required')
        self.assertEqual(self.claim.read_bytes(), self.sample.old)
        self.assertEqual(self.image.read_bytes(), b'unchanged')

    def test_restart_after_receipt(self):
        first.write_completion_receipt(self.tree, self.plan, self.sample.version)
        self.verify()
        self.status.publish('recovery-required')
        self.verify()
        with self.assertRaises((RuntimeError, OSError)):
            self.finish()
        self.verify()

    def test_rollback_and_exclusive_claim(self):
        calls = []

        def control(verb, *args):
            unit = args[-1]
            calls.append((verb, *args))
            if verb != 'show':
                return 'active' if verb == 'is-active' else 'enabled'
            fields = 'LoadState=loaded\nActiveState=inactive\n'
            if unit == 'ssh.service':
                mode = 'enabled' if ('enable', unit) in calls and ('disable', unit) not in calls else 'disabled'
                return fields + 'Job=\nUnitFileState=' + mode
            prefix = '/etc/systemd/system/' + unit
            drops = ''
            state = 'disabled'
            if unit.endswith('.service'):
                state = 'static'
                drops = ' '.join(prefix + '.d/' + name for name in
                                 ('90-radio.conf', 'recovery.conf', 'wifi-timeout.conf'))
            return fields + f'FragmentPath={prefix}\nDropInPaths={drops}\nUnitFileState={state}'

        with (patch.object(first, 'unit_control', return_value=control),
              patch.object(first, 'stock_ssh', return_value=True),
              patch.object(first, 'require_ssh_port_free', create=True),
              patch.object(os, 'replace', side_effect=OSError), self.assertRaises(OSError),
              first.guardian_startup(self.tree, self.plan), first.ssh_startup(self.tree, self.plan, True)):
            self.finish()
        ssh = [row[0] for row in calls if row[-1] == 'ssh.service' and row[0] != 'show']
        self.assertEqual(ssh, ['enable', 'is-enabled', 'start', 'is-active', 'stop', 'disable'])
        # Both Guardian units are checked. Until setup commits, neither
        # unit can be enabled, started or otherwise modified.
        guardian = [row for row in calls if row[-1].startswith('cloudstick-guardian.')]
        self.assertEqual([(row[0], row[-1]) for row in guardian],
                         [('show', 'cloudstick-guardian.service'), ('show', 'cloudstick-guardian.timer')])
        self.assertFalse((self.sample.base / first.GUARDIAN_PENDING).exists())
        with self.assertRaises(FileExistsError):
            first.claim_once(self.tree, 'synthetic')
        self.verify()

    def test_write_failure(self):
        with patch.object(self.status, '_save', side_effect=OSError), self.assertRaises(OSError):
            self.finish()
        self.verify()

    def test_rename_failure(self):
        with patch.object(os, 'replace', side_effect=OSError), self.assertRaises(OSError):
            self.finish()
        self.verify()

    def test_sync_failure_after_rename(self):
        sync = os.fsync

        def fail(fd):
            if b'completed' in self.path.read_bytes():
                raise OSError
            sync(fd)

        with patch.object(os, 'fsync', fail), self.assertRaises(OSError):
            self.finish()
        self.assertIn(b'completed', self.path.read_bytes())
        self.verify()

    def test_missing_commit(self):
        first.write_completion_receipt(self.tree, self.plan, self.sample.version)
        self.status.publish('completed')
        self.verify()

    def test_isolated_launcher_can_drop_its_initial_import_path(self):
        self.finish()
        with patch.object(sys, 'path', []):
            self.assertTrue(setup_progress.committed(self.receipt))

    def test_committed_and_conflict(self):
        self.finish()
        self.verify(True)
        self.path.write_text('{"schema":1,"phase":"completed","boot":"00000000-0000-0000-0000-000000000001"}')
        self.verify(True)
        self.path.write_text('{"schema":1,"phase":"recovery-required","boot":"00000000-0000-0000-0000-000000000001"}')
        self.verify()


class FirstSelection(unittest.TestCase):
    def test_full_listing(self):
        rows = [{'name': f'Lab{i:02}', 'type': 'directory'} for i in range(61)]
        details = ('test@example.invalid', '/CloudStick', [r['name'] for r in rows[:60]])
        answer = panel.folder_reply('folder', details, '/Lab60')
        self.assertEqual(answer, 'select Lab60')
        with (patch.object(gui.os, 'getuid', return_value=1000),
              patch.object(gui.os, 'geteuid', return_value=1000),
              patch.object(gui, 'check_private_directory'), patch.object(gui.os.path, 'lexists', return_value=True),
              patch.object(gui, 'account', return_value=details[0]), patch.object(gui, 'send'),
              patch.object(gui, 'ask', return_value=answer), patch.object(gui, 'native') as client):
            for listing in ([rows, []], [rows[:-1]]):
                client.side_effect = listing
                self.assertEqual(gui.profile_action('choose', '/CloudStick', '')[1], '/Lab60')
            for listing in ([rows, rows], [rows + [rows[-1]]],
                            [rows + [{'name': 'lab60', 'type': 'directory'}]]):
                client.side_effect = listing
                with self.assertRaises(gui.Stop):
                    gui.profile_action('choose', '/CloudStick', '')
            self.assertTrue(all(c.args[1] == 'ls' for c in client.call_args_list))
