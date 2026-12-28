"""Preview 41 staged desktop logic without GTK, privileges or network."""
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent
sys.path.extend([str(ROOT.parent / 'image/card'), str(ROOT / '../../../installer/setup')])
import filen_graphical as gui
import panel


class RecoveryTests(unittest.TestCase):
    def test_exact_folder_beyond_suggestions(self):
        root = [{'name': f'Lab{i:02}', 'type': 'directory'} for i in range(61)]
        choices = [row['name'] for row in root[:60]]
        details = ('lab@example.invalid', '/CloudStick', choices)
        answer = panel.folder_reply('existing', details, '/Lab60')
        self.assertEqual(answer, 'use Lab60')
        with (patch.object(gui.os, 'getuid', return_value=1000),
              patch.object(gui.os, 'geteuid', return_value=1000),
              patch.object(gui, 'check_private_directory'), patch.object(gui.os.path, 'lexists', return_value=True),
              patch.object(gui, 'account', return_value=details[0]), patch.object(gui, 'send') as send,
              patch.object(gui, 'ask', return_value=answer), patch.object(gui, 'native') as client):
            client.side_effect = [root, []]
            self.assertEqual(gui.profile_action('choose-existing', '/CloudStick', '')[1], '/Lab60')
            self.assertEqual([c.args[1] for c in send.call_args_list if c.args[0] == 'filen-option'], choices)
            for rows in ([root[:-1]], [root, root], [root + [root[-1]]],
                         [root + [{'name': 'lab60', 'type': 'directory'}]]):
                client.side_effect = rows
                with self.assertRaises(gui.Stop):
                    gui.profile_action('choose-existing', '/CloudStick', '')
            self.assertTrue(all(c.args[1] == 'ls' for c in client.call_args_list))

    def test_recovery_never_requests_creation(self):
        details = ('lab@example.invalid', '/Lab', [])
        for value in ('', '/', '../x', 'abc def', 'a'*65):
            with self.assertRaises(ValueError):
                panel.folder_reply('existing', details, value)
        self.assertEqual(panel.folder_reply('existing', details, '/Lab'), 'default')
        self.assertEqual(panel.folder_reply('existing', details, 'Lab2'), 'use Lab2')

    def test_recheck_before_staging(self):
        prefs = {'plan': 'both'}
        with (patch.object(panel, 'status') as status, patch.object(panel.wizard, 'read') as read,
              patch.object(panel, 'available', return_value=[16]), patch.object(panel, 'stage') as stage):
            for status.return_value, read.return_value, size in [('pending', prefs, 16), ('new', {}, 16),
                                                                ('new', prefs, 32)]:
                with self.assertRaises(ValueError):
                    panel.prepare(prefs, size, 'Lab', {})
            stage.assert_not_called()
            panel.prepare(prefs, 16, 'Lab', {})
            stage.assert_called_once()
            self.assertTrue(stage.call_args.args[0]['filen'] and stage.call_args.args[0]['tailscale'])

    def test_wifi_returns_home_without_setup(self):
        import tempfile
        from unittest.mock import Mock

        import home
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            (base / 'image-edition').touch()
            panel_path = base / 'panel.py'
            panel_path.touch()
            ui = Mock()
            window = ui.Home.return_value

            def simulate(op, tick, auto):
                tick()
                window.reveal.reset_mock()
                op('wifi')
                tick()
                window.reveal.assert_called_once()

            window.start.side_effect = simulate
            with (patch.dict(sys.modules, dashboard_ui=ui), patch.object(home, 'HERE', base),
                  patch.object(home, 'PANEL', panel_path), patch.object(home.os, 'umask'),
                  patch.object(home.Path, 'home', return_value=base), patch.object(home, 'ThreadPoolExecutor'),
                  patch.object(home, 'preferences', return_value=('Office', True)),
                  patch.object(home.subprocess, 'Popen') as launch):
                launch.return_value.args = [sys.executable, '-IB', str(base / 'desktop_wifi.py')]
                launch.return_value.poll.return_value = 0
                launch.return_value.returncode = 0
                home.run(False)
                launch.assert_called_once_with(launch.return_value.args)
