"""Qt account paths with synthetic events and all external I/O denied."""
import os
import time
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from PySide6.QtCore import Qt, QUrl
from PySide6.QtTest import QTest

import test_qt_manager as base
from account_events import event
from ssh_auth import PASSWORD

TOKEN = '1' * 32


class Session:
    def __init__(self):
        self.sent = []
        self.done = False
        self.data = None
        self.code = 0

    def start(self):
        return True

    def close(self):
        self.done = True

    def output(self):
        return self.data

    def acknowledge(self, _):
        self.data = None

    def status(self):
        return SimpleNamespace(returncode=self.code, output_incomplete=False)

    def wait(self, _):
        return self.done

    def send(self, data):
        self.sent.append(data)
        return True


class AccountTests(base.unittest.TestCase):
    setUpClass = classmethod(base.QtManagerTests.setUpClass.__func__)
    item = base.QtManagerTests.item
    cleanup_window = base.QtManagerTests.cleanup_window
    enroll = base.QtManagerTests.enroll
    def approve(self):
        button = self.item('accountApprove')
        self.assertTrue(button.isVisible() and button.isEnabled())
        button.forceActiveFocus()
        QTest.keyClick(self.window, Qt.Key_Space)
        self.assertFalse(self.a.challenge)


    def setUp(self):
        base.QtManagerTests.setUp(self)
        self.enroll()
        self.bridge.setAuthentication(PASSWORD)
        self.window.resize(720, 600)
        self.window.setProperty('selectedPage', 'Account setup')
        self.a = self.bridge.accounts
        self.session = Session()
        self.a.factory = lambda *a, **k: self.session
        self.enterContext(patch('discovery.discover_tailscale', return_value={'status':'DISCOVERY_TAILSCALE_MISSING'}))
        QTest.qWait(50)

    def start(self, action='guide-filen'):
        self.a.start(action)
        for _ in range(160):
            time.sleep(0.005)
            QTest.qWait(10)
            if self.a.session:
                break
        self.assertIs(self.a.session, self.session)

    def feed(self, code, value=TOKEN):
        line = event(code, value)
        for part in (line[:5], line[5:]):
            self.session.data = SimpleNamespace(data=part, sequence=1)
            self.a.poll()
        QTest.qWait(5)

    def capture(self, name):
        if os.environ.get('ACCOUNT_FIXTURE_DIR'):
            QTest.qWait(80)
            self.window.grabWindow().save(str(Path(os.environ['ACCOUNT_FIXTURE_DIR']) / (name + '.png')))

    def test_sign_in_keyboard_mfa_folder_activation_and_reopen(self):
        self.assertTrue(self.item('setupCloudBackup').isVisible())
        self.assertGreater(self.item('overviewScroll').property('contentHeight'), 580)
        self.capture('start')
        self.start()
        self.feed('filen-login', TOKEN + ' new')
        self.approve()
        for step, text in [('email','fixture@example.invalid'), ('password','synthetic'), ('mfa','123456')]:
            self.feed('filen-' + step)
            field = self.item('accountEntry')
            self.assertTrue(field.isVisible())
            field.setProperty('text', text)
            field.forceActiveFocus()
            QTest.keyClick(self.window, Qt.Key_Return)
            self.assertEqual(field.property('text'), '')
            self.assertNotIn(text, str(self.a.state))
        self.feed('filen-identity', 'fixture@example.invalid')
        self.feed('filen-destination','/Suggested')
        self.feed('filen-option', 'Fixture')
        self.feed('filen-folder')
        self.assertEqual(self.item('accountFolder').property('count'), 3)
        self.capture('folders')
        self.a.submit('use Fixture')
        self.feed('filen-destination','/Fixture')
        self.feed('filen-review', TOKEN + ' enable')
        self.bridge.setAppearance('Dark')
        self.capture('review')
        self.assertEqual(self.a.phase, 'enable')
        self.approve()
        self.feed('filen-running', 'checked')
        self.feed('filen-result', 'running')
        self.assertFalse(self.a.state['result'])
        self.session.done = True
        self.a.poll()
        self.assertEqual(self.a.state['result'], 'running')
        self.capture('result')
        self.a.close()
        self.assertFalse(self.a.state['identity'])
        for file in self.directory.rglob('*'):
            if file.is_file():
                self.assertNotIn(b'123456\n', file.read_bytes())

    def test_automatic_status_accounts_home_files_and_return_local(self):
        from test_qt_files import Session as Files, until
        self.bridge.routes.register_tailscale('Synthetic', '100.64.0.8')
        self.bridge.invalidate()
        self.assertEqual(self.bridge.mode, 'automatic')
        attempts, files = [], []
        def probe(device, **kwargs):
            attempts.append(device.host)
            if device.host == 'synthetic.invalid':
                return dict(status='CONNECTION_UNAVAILABLE', connected=False)
            return dict(status='CONNECTED', connected=True)
        def factory(routes, name, **kwargs):
            files.append(kwargs['mode'])
            owner = Files(name, kwargs['authentication'])
            self.addCleanup(setattr, owner, 'finished', True)
            return owner
        controller = self.bridge.files_controller
        controller.factory = factory
        with patch('ssh_connection.inspect_device', side_effect=probe) as check, \
                patch('qt_dashboard.inspect_device', check), patch('device_integration.inspect_device', check):
            self.bridge.check('connection')
            until(lambda: not self.bridge.busy)
            self.assertIn('observed route: tailscale', self.bridge.result)
            self.start()
            self.assertEqual(self.a.mode, 'tailscale')
            self.a.cancel()
            self.a.poll()
            self.window.setProperty('selectedPage', 'Home')
            QTest.qWait(80)
            self.item('homeOpenUsb').activated.emit()
            until(lambda: controller.connection == 'ready')
            self.assertEqual(files, ['tailscale'])
            self.assertEqual(controller.route, 'tailscale')
            self.assertEqual(attempts, ['synthetic.invalid','100.64.0.8'] * 3)
            controller.disconnectSession()
            controller.owner.finished = True
            until(lambda: controller.owner is None)
            check.side_effect = lambda *a, **k: dict(status='CONNECTED', connected=True)
            controller.openUsb('Synthetic', 'automatic', PASSWORD)
            until(lambda: controller.connection == 'ready')
            self.assertEqual(files, ['tailscale','local'])
            self.assertEqual(self.bridge.mode, 'automatic')

    def test_automatic_rejection_and_changed_route_never_dispatch(self):
        from device_integration import SessionRoute
        from device_registry import EnrollmentBlocked
        self.bridge.routes.register_tailscale('Synthetic', '100.64.0.8')
        for status in ('HOST_IDENTITY_REJECTED', 'AUTHENTICATION_REQUIRED'):
            route = SessionRoute(self.bridge.routes, 'Synthetic','automatic', PASSWORD,'Light')
            with patch.object(self.registry, 'inspect_with_endpoint', return_value=dict(status=status)) as probe:
                with self.assertRaises(EnrollmentBlocked):
                    route.resolve()
                probe.assert_called_once()
        self.bridge.routes.register_tailscale('Synthetic', '100.64.0.9')
        with self.assertRaises(EnrollmentBlocked):
            route.resolve()

    def test_failed_backup_pause_and_restart_buttons(self):
        self.start()
        self.feed('filen-destination','/Saved')
        self.feed('filen-review', TOKEN + ' pause-repair')
        self.assertIn('Pause', self.item('accountApprove').property('text'))
        self.approve()
        self.feed('filen-paused','checked')
        self.feed('filen-identity','fixture@example.invalid')
        self.feed('filen-destination','/Saved')
        self.feed('filen-review', TOKEN + ' restart')
        self.assertIn('Restart', self.item('accountApprove').property('text'))
        self.approve()
        self.assertEqual(len(self.session.sent), 2)
        self.feed('filen-running','checked')
        self.feed('filen-result','running')
        self.session.done = True
        self.a.poll()
        self.assertEqual(self.a.state['backupState'], 'running')

    def test_long_saved_folder_fragmented_terminal_frame(self):
        self.start('guide-check')
        self.feed('backup-state','failed-disabled')
        path = ('/' + 'a' * 64) * 8
        wire = event('filen-destination', path).replace(b'\n', b'\r\n')
        for index in range(0, len(wire), 32):
            self.a.consume(wire[index:index+32])
        self.feed('backup-result','expired')
        self.session.done = True
        self.a.poll()
        self.assertEqual(self.a.state['destination'], path)
        self.assertEqual(self.a.state['backupState'], 'failed-disabled')
        self.assertEqual(self.a.state['result'], 'expired')

    def test_cloud_only_never_records_verified_backup(self):
        self.start('guide-check')
        self.feed('backup-state','running')
        self.feed('filen-destination','/Test')
        self.feed('backup-result','cloud')
        self.session.done = True
        self.a.poll()
        self.assertTrue(self.a.state['checked'])
        self.assertFalse(self.a.state['verified'])
        self.window.setProperty('selectedPage', 'Backup')
        QTest.qWait(50)
        self.capture('backup')

    def test_interrupted_sample_checks_original_without_rewriting(self):
        import qt_accounts
        self.a.test_settings.setValue(self.a.test_key + 'pending', TOKEN)
        with patch.object(qt_accounts, 'write_sample') as write:
            reopened = qt_accounts.Accounts(self.bridge, None)
            self.assertEqual(reopened.test_token, TOKEN)
            self.assertIn('interrupted', reopened.sample_message)
            write.assert_not_called()
            reopened.close()

    def test_failed_save_after_usb_write_never_verifies_previous_sample(self):
        import qt_accounts
        previous = '2' * 32
        self.a.test_token = previous
        store = self.a.test_settings
        store.setValue(self.a.test_key + 'sample', previous)
        persist = store.setValue
        with (patch.object(qt_accounts, 'write_sample'),
              patch.object(qt_accounts.secrets, 'token_hex', return_value=TOKEN),
              patch.object(store, 'setValue', side_effect=lambda key, value:
                           False if key.endswith('/sample') else persist(key, value))):
            self.a.createSample(QUrl.fromLocalFile(str(self.directory)), self.a.test_key)
            for _ in range(40):
                QTest.qWait(10)
                if not self.a.writing:
                    break
        self.assertFalse(self.a.writing)
        self.assertEqual(store.value(self.a.test_key + 'sample'), previous)
        self.assertEqual(self.a.test_token, TOKEN)
        reopened = qt_accounts.Accounts(self.bridge, None)
        self.assertEqual(reopened.test_token, TOKEN)
        reopened.close()
        self.start('guide-sample')
        self.feed('backup-state', 'running')
        challenge = '3' * 32
        self.feed('sample-token', challenge)
        self.assertEqual(self.session.sent, [(challenge + ' ' + TOKEN + '\n').encode()])

    def test_sample_held_file_and_verification_reopen(self):
        import qt_accounts
        with patch.object(qt_accounts, 'usb_volume', return_value=False), self.assertRaises(ValueError):
            qt_accounts.write_sample(self.directory, TOKEN)
        with patch.object(qt_accounts, 'usb_volume', return_value=True):
            self.a.createSample(QUrl.fromLocalFile(str(self.directory)), self.a.test_key)
            for _ in range(40):
                QTest.qWait(10)
                if not self.a.writing:
                    break
            token = self.a.test_token
            name, text = qt_accounts.sample_file(token)
            self.assertEqual((self.directory / name).read_text(), text)
            with self.assertRaises(FileExistsError):
                qt_accounts.write_sample(self.directory, token)
        self.start('guide-sample')
        self.feed('backup-state','running')
        self.feed('sample-token')
        self.assertEqual(self.session.sent[-1], (TOKEN + ' ' + token + '\n').encode())
        self.feed('filen-destination','/Test')
        self.feed('backup-result','sample')
        self.assertFalse(self.a.state['verified'])
        self.session.done = True
        self.a.poll()
        self.assertTrue(self.a.state['verified'])
        self.assertTrue(self.bridge.checklist.state['sample'])
        self.session = Session()
        self.start('guide-check')
        self.feed('backup-state','running')
        self.feed('filen-destination','/Test')
        self.feed('backup-result','cloud')
        self.session.done = True
        self.a.poll()
        self.assertTrue(self.bridge.checklist.state['sample'])
        self.session = Session()
        self.start('guide-check')
        self.feed('backup-state','running')
        self.feed('filen-destination','/Changed')
        self.feed('backup-result','cloud')
        self.session.done = True
        self.a.poll()
        self.assertFalse(self.bridge.checklist.state['sample'])
        reopened = qt_accounts.Accounts(self.bridge, None)
        self.assertEqual(reopened.state['verified'], self.a.state['verified'])
        self.bridge.selectDevice('')
        self.assertFalse(reopened.state['verified'])
        reopened.close()

    def test_failed_cloud_check_preserves_local_running_warning(self):
        self.start()
        self.feed('filen-identity', 'fixture@example.invalid')
        self.feed('filen-destination', '/Fixture')
        self.feed('filen-review', TOKEN + ' resume')
        self.a.submit('approve')
        self.feed('filen-running', 'checked')
        self.feed('account-error', 'network')
        self.a.poll()
        self.assertIn('Uploads may continue', self.a.message)
        self.assertFalse(self.a.state['result'])

    def test_tailscale_browser_is_not_success(self):
        self.start('guide-private')
        self.feed('confirm-connect')
        self.a.submit('approve')
        self.feed('browser', 'https://login.tailscale.com/a/12345678')
        with patch('qt_accounts.QDesktopServices.openUrl', return_value=True):
            self.a.openLogin()
        self.feed('helper-finished', 'connected')
        self.assertFalse(self.a.state['result'])
        self.feed('private-verified','online')
        self.session.done = True
        self.a.poll()
        self.assertEqual(self.a.state['result'], 'private')
        self.assertIn('Install Tailscale', self.a.local)

    def test_website_rejects_mismatched_verification(self):
        self.start('guide-website')
        self.feed('confirm-public', TOKEN + ' https://fixture.example.ts.net')
        self.a.submit('approve')
        self.feed('helper-finished', 'public-configured')
        self.feed('website-verified', 'https://other.example.ts.net')
        self.assertEqual(self.a.phase, 'error')
        self.assertFalse(self.a.website)

    def test_offline_pause_no_account_or_upload_prompt(self):
        self.start()
        self.feed('filen-destination', '/Synthetic')
        self.feed('filen-review', TOKEN + ' pause-offline')
        self.assertEqual(self.a.phase, 'pause-offline')
        self.assertFalse(self.a.identity)
        self.a.submit('approve')
        self.feed('filen-result', 'paused')
        self.session.done = True
        self.a.poll()
        self.assertEqual(self.a.state['result'], 'paused')

    def test_existing_site_link_only_after_successful_readback(self):
        self.start('guide-website')
        origin = 'https://fixture.example.ts.net'
        self.feed('website-verified', origin)
        self.assertFalse(self.a.website)
        self.session.done = True
        self.a.poll()
        self.assertEqual(self.a.website, origin)
        with patch('qt_accounts.QDesktopServices.openUrl', return_value=True) as opened:
            self.a.websiteAction(False)
            self.assertEqual(opened.call_args.args[0].toString(), origin)
        self.enroll('Other', 2, 'second.invalid')
        self.assertFalse(self.a.website)

    def test_deadline_with_queued_noise_and_late_result(self):
        self.start()
        self.feed('filen-destination','/Saved')
        self.feed('filen-review', TOKEN + ' pause-offline')
        self.a.submit('approve')
        with patch('qt_accounts.time.monotonic', return_value=self.a.deadline):
            for data in (b'noise', b'noise', event('filen-result','paused')):
                self.session.data = SimpleNamespace(data=data, sequence=1)
                self.a.poll()
                self.assertEqual(self.a.phase, 'error')
                self.assertIn('outcome is unknown', self.a.message)
                self.assertIsNone(self.session.data)
                self.assertTrue(self.session.done)
            self.a.poll()
        self.assertFalse(self.a.busy)
        self.assertFalse(self.a.state['result'])

    def test_deadline_at_prompt_blocks_late_approval(self):
        self.start()
        self.feed('filen-login', TOKEN + ' expired')
        with patch('qt_accounts.time.monotonic', return_value=self.a.deadline + 1):
            self.a.submit('approve')
        self.assertFalse(self.session.sent)
        self.assertTrue(self.session.done)
        self.assertIn('timed out', self.a.message)
        self.assertNotIn('outcome is unknown', self.a.message)

    def test_preparation_timeout_cancel_and_late_worker_isolation(self):
        with patch('qt_accounts.threading.Thread') as worker:
            self.a.start('guide-filen')
            old = self.a.pending
            old_work = worker.call_args.kwargs['target']
            with patch('qt_accounts.time.monotonic', return_value=self.a.deadline):
                self.a.poll()
            self.assertFalse(self.a.busy)
            self.assertTrue(self.a.route_plan.cancelled.is_set())
            self.a.start('guide-check')
            old_work()
            self.assertFalse(old.empty())
            self.a.poll()
            self.assertTrue(self.a.busy)
            self.assertIsNone(self.a.session)
            self.a.cancel()
            self.assertFalse(self.a.busy)
            self.assertTrue(self.a.route_plan.cancelled.is_set())
            worker.call_args.kwargs['target']()
            self.a.poll()
            self.assertIsNone(self.a.session)

    def test_interruption_and_late_prompt(self):
        self.start()
        self.feed('filen-login', TOKEN + ' new')
        self.a.cancel()
        self.a.submit('approve')
        self.a.poll()
        self.assertEqual(self.a.phase, 'error')
        self.assertEqual(self.session.sent, [])

    def test_selection_change_blocks_reply(self):
        self.start()
        self.feed('administrator')
        self.enroll('Other',2,'second.invalid')
        self.a.submit('synthetic')
        self.assertFalse(self.session.sent)
        self.assertFalse(self.a.state['result'])

    def test_no_success_by_exit_or_missing_verification(self):
        self.start('guide-private')
        self.feed('helper-finished', 'preserved')
        self.session.done = True
        self.a.poll()
        self.assertEqual(self.a.phase, 'error')
