import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import dashboard as app


class Dashboard(unittest.TestCase):
    def test_install_progress(self):
        from test_sd_completion import CompletionTests
        progress = app.setup_progress
        for state in ('active', 'activating', 'inactive', 'failed'):
            for done, waiting in ((False, True), (False, False), (True, False)):
                case = CompletionTests()
                case.setUp()
                try:
                    if done:
                        case.finish()
                    elif waiting:
                        case.status.waiting(True)
                    if not done:
                        case.read_stage(state)
                    result = 'exit-code' if state == 'failed' else 'success'
                    case.service = f'LoadState=loaded\nActiveState={state}\nResult={result}'
                    with patch.object(progress, 'STATUS', case.phase):
                        stage = app.installation(case.receipt, case.claim)
                        if done:
                            self.assertEqual(stage, 'ready' if state in ('active', 'inactive')
                                             else 'recovery-required')
                            for field in ('core_sha256', 'account_runtime_version'):
                                import json
                                data = json.loads(case.receipt.read_bytes())
                                case.receipt.write_text(json.dumps(dict(data, **{field: 'wrong'})))
                                self.assertEqual(app.installation(case.receipt), 'recovery-required')
                                case.receipt.write_text(json.dumps(data))
                        elif state in ('active', 'activating'):
                            self.assertEqual(stage, 'waiting-packages' if waiting else 'account-runtime')
                        else:
                            self.assertEqual(stage, 'interrupted-account-runtime')
                finally:
                    case.doCleanups()
        self.assertIn('stopped', app.headline({'setup': 'package-busy'}, True)[1])

    def test_preclaim_progress_is_volatile_and_secondary(self):
        import json
        progress = app.setup_progress
        boot = self.path.with_suffix('.boot')
        boot.write_text('test')
        with patch.object(progress, 'BOOT', boot), patch.object(progress, 'STARTUP', self.path):
            self.assertEqual(progress.preliminary('unavailable'), 'pending')
            for stage in ('checking', 'connecting', 'waiting-packages', 'updater-timeout', 'offline'):
                self.path.write_text(json.dumps({'schema': 1, 'phase': stage, 'boot': 'test'}))
                self.assertEqual(progress.preliminary('waiting'), stage)
                if stage in ('checking', 'connecting', 'waiting-packages'):
                    self.assertEqual(progress.preliminary('recovery-required'), 'check')
            boot.write_text('next')
            self.assertEqual(progress.preliminary('waiting'), 'check')

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / 'settings'

    def test_name_only(self):
        prior = dict(app.wizard.initial(), finished=True, step='ready', network='desktop',
                     plan='both', revision=4)
        app.wizard.save(prior, self.path)
        self.assertEqual(app.rename(' Studio 2 ', self.path), 'Studio 2')
        self.assertEqual(app.wizard.read(self.path), dict(prior, name='Studio 2', revision=5))

    def test_invalid_name_preserves_file(self):
        state = dict(app.wizard.initial(), finished=True, step='ready')
        app.wizard.save(state, self.path)
        for value in ('', '../', 'a' * 31, '<tag>'):
            with self.assertRaises(ValueError):
                app.rename(value, self.path)
        self.assertEqual(app.wizard.read(self.path), state)

    def test_setup_guard(self):
        with self.assertRaises(ValueError):
            app.rename('New', self.path)
        self.assertFalse(self.path.exists())
        self.path.symlink_to('missing')
        with self.assertRaises(ValueError):
            app.rename('New', self.path)

    def test_setup_stages(self):
        unit = self.path.with_suffix('.service')
        self.assertEqual(app.installation(self.path, unit), 'new')
        unit.touch()
        self.assertEqual(app.installation(self.path, unit), 'pending')
        self.path.write_text('bad')
        self.assertEqual(app.installation(self.path, unit), 'recovery-required')
        self.path.write_text('{"state":"LOCAL_COMMISSIONED"}')
        self.assertEqual(app.installation(self.path, unit), 'recovery-required')

    def test_ssh_recovery_overrides_preferences(self):
        for finished in (None, False, True):
            for stage in ('ssh-unconfirmed', 'ssh-error'):
                self.assertEqual(app.headline({'setup': stage}, finished)[1], app.setup_progress.MESSAGES[stage])

    def test_cleanup_progress_keeps_accounts_closed(self):
        from test_sd_completion import CompletionTests
        c = CompletionTests()
        c.setUp()
        try:
            c.finish()
            c.phase.with_name('ssh-pending').write_bytes(b'stopped-disabled\n')
            with patch.object(app.setup_progress, 'STATUS', c.phase):
                for active, expected in (('active', 'account-runtime'), ('failed', 'ssh-unconfirmed')):
                    c.read_stage(active)
                    self.assertEqual(app.installation(c.receipt, c.claim), expected)
                    c.verify(False)
        finally:
            c.doCleanups()

    def test_headlines(self):
        data = {'setup': 'ready', 'drive': 'Read-only', 'filen_service': 'Running'}
        self.assertEqual(app.headline(data, True)[0], 'Backup source available')
        self.assertEqual(app.headline(data, False)[0], 'Finish setup')
        self.assertEqual(app.headline(data, None)[0], 'Check setup')
        for key, value, title in [('drive', 'Unconfirmed', 'Check USB drive'),
                                  ('filen_service', 'Failed', 'Backup needs attention'),
                                  ('internet', 'Sign-in needed', 'Sign in to Wi-Fi'),
                                  ('wifi', 'Disconnected', 'Wi-Fi disconnected')]:
            self.assertEqual(app.headline(dict(data, **{key:value}), True)[0], title)

    def test_background_reading_omits_unused_connection_probes(self):
        for fn in ('ssh_enabled', 'connection_details', 'remote_address'):
            self.enterContext(patch.object(app, fn, side_effect=AssertionError))
        self.enterContext(patch.object(app.cloudstick_status, 'boot_id', return_value='a'))
        self.enterContext(patch.object(app.readings, 'service_status', return_value={'ssh.service': 'inactive'}))
        self.enterContext(patch.object(app.readings, 'readonly_mount', return_value=None))
        self.enterContext(patch.object(app, 'installation', return_value='ready'))
        self.enterContext(patch.object(app.desktop_wifi, 'read_nm', return_value='wifi:disconnected'))
        with patch.object(app.subprocess, 'run', return_value=Mock(stdout='inactive')):
            result = app.measure(connection_info=False)
        self.assertEqual(result['ssh'], 'Stopped')
        self.assertFalse(set(result) & {'address', 'fingerprint', 'remote', 'ssh_startup'})

    def test_cached_status_and_boot_change(self):
        with patch.object(app.cloudstick_status, 'boot_id', side_effect=['a','a','a','b']), \
                patch.object(app.readings, 'service_status', return_value={'tailscaled.service':'active', 'ssh.service':'inactive'}), \
                patch.object(app.readings, 'readonly_mount', return_value=None), \
                patch.object(app, 'storage') as space, patch.object(app, 'installation', return_value='ready'), \
                patch.object(app.subprocess, 'run', return_value=Mock(stdout='inactive')), \
                patch.object(app.desktop_wifi, 'read_nm', side_effect=['wifi:connected','portal',OSError]) as nm:
            result = app.measure()
            self.assertEqual(result['tailscale_service'], 'Running')
            self.assertEqual(result['filen_service'], 'Unknown')
            self.assertEqual(result['internet'], 'Sign-in needed')
            self.assertEqual(result['ssh'], 'Stopped')
            nm.assert_called_with('-t', '-f', 'CONNECTIVITY', 'general')
            self.assertEqual(app.measure(), {})
            space.assert_not_called()

    def test_image_launch_targets(self):
        import sys

        import home
        self.path.parent.joinpath('image-edition').write_text('27')
        for action, expected in [('system', ['/usr/bin/rpcc']),
                                 ('wifi', [sys.executable, '-IB', str(self.path.parent / 'desktop_wifi.py')]),
                                 ('setup', [sys.executable, '-IB', str(self.path.parent / 'panel.py')])]:
            panel = self.path.parent / 'panel.py'
            panel.touch()
            ui = Mock()
            ui.Home.return_value.start.side_effect = lambda op, tick, auto, target=action: op(target)
            with patch.dict(sys.modules, dashboard_ui=ui), patch.object(home, 'HERE', self.path.parent), \
                    patch.object(home, 'PANEL', panel), patch.object(home.os, 'umask'), \
                    patch.object(home.Path, 'home', return_value=self.path.parent), \
                    patch.object(home, 'preferences', return_value=('Office', True)), \
                    patch.object(home.subprocess, 'Popen') as launch:
                home.run(False)
                launch.assert_called_once_with(expected)
