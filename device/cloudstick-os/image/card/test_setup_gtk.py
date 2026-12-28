"""Offline desktop regression tests. Use an isolated display with the packaged desktop."""
import os
import sys
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

BASE = Path(__file__).resolve().parents[4]
sys.path.extend([str(BASE / 'device/cloudstick-os/firstboot'), str(BASE / 'installer/setup')])
import panel
from account_events import event


@unittest.skipUnless(os.environ.get('CLOUDSTICK_OFFLINE_GTK') == '1', 'Use isolated GTK display')
class InlineTests(unittest.TestCase):
    def setUp(self):
        import setup_ui as ui
        self.ui = ui
        self.enterContext(patch.object(panel, 'status', return_value='ready'))
        self.enterContext(patch.object(ui.dashboard, 'measure', return_value={}))
        self.app = ui.Setup(panel)
        self.addCleanup(self.app.close)

    def wait(self, ready):
        deadline = time.monotonic() + 8
        while not ready():
            while self.ui.Gtk.events_pending():
                self.ui.Gtk.main_iteration()
            time.sleep(.01)
            self.assertLess(time.monotonic(), deadline)

    def test_cancel_login_and_clear(self):
        def simulate(action, prompt):
            flow = self.ui.accounts.Conversation(action, prompt)
            flow.handle(event('filen-login', 'a'*32 + ' new'))
            self.fail('Login continued after cancellation')

        with patch.object(self.ui.accounts, 'connect', side_effect=simulate):
            self.app.connect('guide-filen')
            self.wait(lambda: bool(self.app.secrets))
            self.app.secrets[0].set_text('fixture')
            self.app.left.get_children()[0].clicked()
            self.wait(lambda: not self.app.busy)
            self.assertFalse(self.app.secrets)
            self.assertIsNone(self.app.saved_password)
            self.assertNotIn('guide-filen', self.app.results)
            self.assertIn('Cancelled', self.app.note.get_text())

    def test_hash_is_off_thread_and_cannot_submit_twice(self):
        gate = threading.Event()
        workers = []
        submitted = []

        def derive():
            workers.append(threading.get_ident())
            gate.wait(timeout=5)
            return 'synthetic'

        self.app.website({'plan': 'later'})
        self.app.run('Test', derive, success=submitted.append)
        self.app.run('Duplicate', derive, success=submitted.append)
        self.wait(lambda: bool(workers))
        self.assertTrue(self.app.busy)
        self.assertFalse(self.app.secrets)
        self.assertNotEqual(workers[0], threading.get_ident())
        gate.set()
        self.wait(lambda: not self.app.busy)
        self.assertEqual(submitted, ['synthetic'])

    def test_connection_switch_refresh_and_duplicate_click(self):
        import dashboard_ui
        home = dashboard_ui.Home('CloudStick', True)
        self.addCleanup(home.updates.close)
        self.addCleanup(home.window.hide)
        home.open = lambda action: home.values({})
        home.window.show_all()
        home.buttons['Connection details'].clicked()
        self.assertEqual(home.pages.get_visible_child(), home.connection)
        for state, startup, target in [('Running', 'On', False), ('Stopped', 'Off', True)]:
            home.values({'ssh': state, 'ssh_startup': startup, 'address': '192.0.2.5'})
            self.assertTrue(home.ssh_button.get_sensitive())
            with patch.object(dashboard_ui.dashboard, 'change_ssh', return_value=True) as change:
                home.ssh_button.clicked()
                home.toggle_ssh()
                self.assertFalse(home.ssh_button.get_sensitive())
                self.wait(lambda: not home.ssh_busy)
                change.assert_called_once_with(target)
                self.assertEqual(home.fields['address'].get_text(), 'Checking…')
                self.assertFalse(home.ssh_button.get_sensitive())
