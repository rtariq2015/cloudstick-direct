"""Offline checks for the packaged desktop and first-install helper."""
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

import dashboard
import graphical
import setup_progress
import wizard

ROOT = Path(__file__).resolve().parent
sys.path.extend([str(ROOT.parent / 'image/card'), str(ROOT / '../../../installer/setup')])
import accounts
import filen_graphical as gui
from account_events import event


class Preview40(unittest.TestCase):
    def test_existing_folder_challenge(self):
        prompts = []

        def prompt(kind, label):
            prompts.append(kind)
            return 'use Lab'

        flow = accounts.Conversation('guide-filen', prompt)
        token = 'a' * 32
        with self.assertRaises(ValueError):
            flow.handle(event('filen-existing', token))
        for code, value in [('identity', 'lab@example.invalid'), ('destination', '/Lab'),
                            ('option', 'Lab'), ('existing', token)]:
            result = flow.handle(event('filen-' + code, value))
        self.assertEqual(prompts, ['existing'])
        self.assertEqual(result, (token + ' use Lab\n').encode())
        with self.assertRaises(ValueError):
            flow.handle(event('filen-existing', token))

    def test_recovery_allows_only_empty_existing_folder(self):
        root = [{'name': 'Lab', 'type': 'directory'}]
        with (patch.object(gui.os, 'getuid', return_value=1000),
              patch.object(gui.os, 'geteuid', return_value=1000),
              patch.object(gui, 'check_private_directory'),
              patch.object(gui.os.path, 'lexists', return_value=True),
              patch.object(gui, 'account', return_value='lab@example.invalid'),
              patch.object(gui, 'send'), patch.object(gui, 'ask') as ask,
              patch.object(gui, 'native') as client):
            for choice, rows in [('new New', [root]), ('default', [[]]), ('use Lab', [root, root])]:
                ask.return_value = choice
                client.side_effect = rows
                with self.assertRaises(gui.Stop):
                    gui.profile_action('choose-existing', '/Lab', '')
            client.side_effect = [root, []]
            self.assertEqual(gui.profile_action('choose-existing', '/Lab', '')[1], '/Lab')
            ask.assert_called_with('existing')
            self.assertTrue(all(c.args[1] == 'ls' for c in client.call_args_list))

    def test_preference_handoff(self):
        with patch.object(graphical, 'needs_card_setup', return_value=True), patch.object(Path, 'is_file', return_value=True):
            state = dict(wizard.initial(), network='desktop', plan='both', step='review')
            self.assertIn('Save choices', graphical.render(state, '/lab', False))
            state['step'] = 'ready'
            self.assertIn('Continue to storage', graphical.render(state, '/lab', False))

    def test_no_early_completion(self):
        for stage in ('pending', 'check', 'new', 'interrupted-commissioning', *setup_progress.INSTALL_STEPS):
            self.assertLess(setup_progress.guide(stage)[1], 3)
        self.assertEqual(setup_progress.guide('ready')[1], 3)

    def test_activity_guidance(self):
        data = {'setup': 'ready', 'drive': 'Read-only', 'filen_service': 'Running'}
        data['activity'] = 'Waiting for stable files'
        self.assertIn('5 minutes', dashboard.headline(data, True)[1])
        data['activity'] = 'Retry scheduled'
        self.assertIn('retry', dashboard.headline(data, True)[0])
        data['wifi'] = 'Disconnected'
        self.assertEqual(dashboard.headline(data, True)[0], 'Wi-Fi disconnected')

    def test_lost_create_response_never_replays(self):
        import tempfile

        import account_setup

        steps = []
        folder = '/Lab'

        def probe(action, *args):
            steps.append(action)
            if action == 'create':
                raise gui.Stop('network')
            return 'lab@example.invalid', folder

        def activate(**kwargs):
            kwargs['graphical_review'](folder)

        with (tempfile.TemporaryDirectory() as tmp,
              patch.object(gui, 'STATE', Path(tmp)),
              patch.object(gui, 'BINDING', Path(tmp) / 'binding'),
              patch.object(gui, 'require_context'), patch.object(gui, 'send'),
              patch.object(account_setup, '_LOCAL_GUIDE', True),
              patch.object(gui, 'approve'), patch.object(gui, 'probe', side_effect=probe),
              patch.object(gui, 'claim', side_effect=lambda name: (Path(tmp) / name).touch(exist_ok=False)),
              patch.object(gui, 'service', side_effect=['absent'] * 4 + ['running']),
              patch.object(gui.activation, 'activate_filen_backup', side_effect=activate),
              patch.object(gui.activation, 'verified_service_configuration',
                           return_value=(folder, gui.render_service(folder)))):
            with self.assertRaises(gui.Stop):
                gui.journey()
            gui.journey()
        self.assertEqual(steps, ['inspect', 'choose', 'create', 'inspect',
                                 'choose-existing', 'empty', 'empty', 'check'])

    def test_native_choices_require_connectivity_and_current_revision(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'prefs'
            for connection in ('portal', 'limited', 'unknown', 'disconnected'):
                with self.assertRaises(ValueError):
                    wizard.desktop_choices(0, 'Desk', 'both', connection, path)
            self.assertFalse(path.exists())
            wizard.desktop_choices(0, 'Desk', 'both', 'full', path)
            self.assertTrue((path.parent / '.cloudstick-resume').is_dir())
            with self.assertRaises(ValueError):
                wizard.desktop_choices(0, 'Old', 'later', 'full', path)
            self.assertEqual(wizard.read(path), dict(wizard.initial(), step='ready', finished=True,
                             revision=1, name='Desk', network='desktop', plan='both'))

    def test_native_autostart_and_resume(self):
        import tempfile
        from unittest.mock import Mock

        import home
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            (base / 'image-edition').touch()
            panel = base / 'panel.py'
            panel.touch()
            ui = Mock()
            ui.Home.return_value.start.side_effect = lambda op, tick, auto: tick()
            with (patch.dict(sys.modules, dashboard_ui=ui), patch.object(home, 'HERE', base),
                  patch.object(home, 'PANEL', panel), patch.object(home.os, 'umask'),
                  patch.object(home.Path, 'home', return_value=base),
                  patch.object(home, 'preferences') as prefs, patch.object(dashboard, 'measure'),
                  patch.object(home.subprocess, 'Popen') as launch):
                for done, resume in [(False, False), (True, False), (True, True)]:
                    prefs.return_value = ('Desk', done)
                    if resume:
                        (base / '.cloudstick-resume').mkdir()
                    home.run(True)
                    if not done or resume:
                        launch.assert_called_once_with([sys.executable, '-IB', str(panel)])
                    else:
                        launch.assert_not_called()
                    launch.reset_mock()
