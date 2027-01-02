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
        self.record = self.enterContext(patch.object(ui.event_history, 'record', return_value=True))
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

    def poll(self, result):
        panel.status.side_effect = [result]
        self.app.refresh()
        self.wait(lambda: not self.app.poll_pending)

    def test_progress_survives_missing_readings(self):
        app = self.app
        with patch.object(self.ui, 'time') as clock:
            for number, stage in enumerate(('packages', 'commissioning', 'account-runtime'), 1):
                clock.monotonic.return_value = 100
                app.draw(stage=stage)
                bar = app.progress_bar
                self.assertAlmostEqual(bar.get_fraction(), (number - 1) / 3)
                self.assertFalse(app.right.get_children())
                clock.monotonic.return_value = 108
                for result in ('check', OSError, 'waiting-packages'):
                    self.poll(result)
                    self.assertIs(app.progress_bar, bar)
                    self.assertIn('Last seen', app.current_line.get_text())
                    self.assertIn('automatic', app.step_note.get_text())
                    self.assertFalse(app.prepared)
                self.assertIn('system updater', app.step_note.get_text())
                self.poll('check')
                clock.monotonic.return_value = 171
                self.assertTrue(app.step_status())
                self.assertIn('No recent', app.step_note.get_text())
                self.assertEqual(app.step_note.get_name(), 'alert')
                self.assertIn('1:11', bar.get_text())
                self.poll(stage)
                self.assertIs(app.progress_bar, bar)
                self.assertIn('Working', app.current_line.get_text())
                self.assertEqual(app.step_note.get_name(), 'sub')
                self.assertIn('1:11', bar.get_text())
            self.poll('ready')
            self.assertEqual(app.page, 3)
            self.assertIsNone(app.progress_bar)
            self.assertIsNone(app.step_clock)
            self.assertFalse(app.step_status())

    def test_warning_immediately_replaces_delayed_status(self):
        for warning in ('package-busy', 'package-error', 'ssh-error', 'ssh-unconfirmed',
                        'recovery-required', 'interrupted-commissioning', 'interrupted-account-runtime'):
            self.app.draw(stage='account-runtime')
            self.poll('check')
            self.poll(warning)
            self.assertEqual(self.app.stage, warning)
            self.assertIsNone(self.app.progress_bar)
            self.assertIsNone(self.app.step_clock)
            self.assertFalse(self.app.prepared)
            self.assertEqual(self.app.right.get_children()[0].get_label(), 'Check again')

    def test_step_clock_and_stalled_poll(self):
        app = self.app
        with patch.object(self.ui, 'time') as clock:
            clock.monotonic.return_value = 0
            app.draw(stage='commissioning')
            clock.monotonic.return_value = 31
            app.step_status()
            self.assertIn('No recent', app.step_note.get_text())
            self.assertNotIn('Working', app.current_line.get_text())
            self.poll('account-runtime')
            self.assertIn('Step 3 of 3', app.progress_bar.get_text())
            self.assertIn('0:00', app.progress_bar.get_text())
            self.assertIn('Working', app.current_line.get_text())
            self.poll('check')
            self.poll('interrupted-account-runtime')
            self.assertEqual(app.stage, 'interrupted-account-runtime')

    def test_progress_history_records_only_changes(self):
        self.app.draw(stage='commissioning')
        for result in ('commissioning', 'check', OSError, 'waiting-packages', 'waiting-packages',
                       'commissioning', 'account-runtime', 'ready'):
            self.poll(result)
        self.wait(lambda: self.record.call_count >= 5)
        self.assertEqual([entry.args for entry in self.record.call_args_list],
                         [({'setup': state},) for state in ('check', 'waiting-packages', 'commissioning',
                                                            'account-runtime', 'ready')])

    def test_single_background_check_and_stale_result_discarded(self):
        gate = threading.Event()
        main = threading.get_ident()

        def delayed():
            self.assertNotEqual(threading.get_ident(), main)
            gate.wait(4)
            return 'ready'

        self.app.draw(stage='commissioning')
        self.assertIn('Step 2 of 3', self.app.progress_bar.get_text())
        panel.status.reset_mock()
        panel.status.side_effect = delayed
        try:
            for _ in range(6):
                self.app.refresh()
            self.assertTrue(self.app.poll_pending)
            self.app.draw(stage='package-error')
        finally:
            gate.set()
        self.wait(lambda: not self.app.poll_pending)
        self.assertEqual(panel.status.call_count, 1)
        self.assertEqual(self.app.stage, 'package-error')
        self.assertIsNone(self.app.progress_bar)

    def test_ready_poll_is_slower_but_actions_recheck(self):
        panel.status.reset_mock()
        for _ in range(4):
            self.app.refresh()
        panel.status.assert_not_called()
        self.app.refresh()
        self.wait(lambda: not self.app.poll_pending)
        panel.status.assert_called_once()
        panel.status.return_value = 'check'
        with patch.object(self.ui.accounts, 'connect') as connect:
            self.app.connect('guide-filen')
        connect.assert_not_called()
        self.assertGreater(panel.status.call_count, 1)

    def test_interrupted_status_never_advances_on_poll_failure(self):
        self.app.draw(stage='interrupted-packages')
        panel.status.side_effect = OSError
        self.app.refresh()
        self.wait(lambda: not self.app.poll_pending)
        self.assertEqual(self.app.stage, 'check')
        self.assertFalse(self.app.prepared)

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
