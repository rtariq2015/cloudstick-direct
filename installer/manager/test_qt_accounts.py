"""Qt account paths with synthetic events and all external I/O denied."""
import os
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from PySide6.QtCore import Qt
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
    click = base.QtManagerTests.click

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
        for _ in range(40):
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
        self.click('accountApprove')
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
        self.click('accountApprove')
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
