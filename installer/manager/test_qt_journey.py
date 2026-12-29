"""Actual QML, disposable registry and synthetic transports only."""
import json
import threading
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import discovery
import qt_dashboard
import sd_install
import setup_diagnostics
import test_qt_manager as base
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from qt_checklist import Checklist
from ssh_auth import KEY, PASSWORD, PasswordSession
from test_device_registry import synthetic_key
from test_setup_diagnostics import fixture


class JourneyTests(unittest.TestCase):
    setUpClass = classmethod(base.QtManagerTests.setUpClass.__func__)
    setUp = base.QtManagerTests.setUp
    cleanup_window = base.QtManagerTests.cleanup_window
    item = base.QtManagerTests.item
    enroll = base.QtManagerTests.enroll
    wait_job = base.QtManagerTests.wait_job

    def activate(self, name):
        button = self.item(name)
        self.assertTrue(button.isVisible() and button.isEnabled(), name)
        button.forceActiveFocus()
        QTest.keyClick(self.window, Qt.Key_Space)
        QTest.qWait(25)

    def test_home_one_read_shared_across_pages_and_selection(self):
        self.enroll()
        b = self.bridge
        self.window.resize(720, 600)
        self.window.setProperty('selectedPage', 'Home')
        for page in ('Overview', 'Diagnostics', 'Services', 'Terminal', 'Updates'):
            self.assertFalse(self.item('nav' + page).isVisible())
        report = setup_diagnostics.validate_report(dict(
            fixture(), first_boot='locally-installed',
            observation={'at': '2026-12-23T01:02:03Z', 'same_boot': True, 'monitor_active': True, 'port': 'ejected'}))
        with patch.object(b.routes, 'inspect', return_value=report) as inspect:
            self.activate('homeCheck')
            self.wait_job()
            self.assertIn('6 of 6 checks passed', self.item('homeCheckSummary').property('text'))
            self.activate('homeResults')
            self.assertEqual(self.window.property('selectedPage'), 'Diagnostics')
            self.assertEqual(len(b.state['diagnosticRows']), 10)
            self.assertIn('Last USB event: ejected', self.item('sharedObservation').property('text'))
            self.activate('navBackup')
            self.assertIn('Running', self.item('backupServiceReading').property('statusText'))
            self.assertFalse(b.accounts.state['verified'])
            b.accounts.backup_state = 'paused'
            for when, expected in (('2000-01-01T00:00:00+00:00', 'Running'),
                                   ('2099-01-01T00:00:00+00:00', 'Paused')):
                b.accounts.checked = when
                b.accounts.changed.emit()
                self.assertIn(expected, self.item('backupServiceReading').property('statusText'))
            self.activate('advancedNavigation')
            self.activate('navOverview')
            self.activate('overviewDiagnostics')
            self.assertEqual(self.window.property('selectedPage'), 'Diagnostics')
            inspect.assert_called_once()
            self.assertIs(inspect.call_args.args[1], setup_diagnostics.inspect_remote)
        b.selectDevice('')
        self.assertFalse(b.state['diagnosticRows'])
        self.assertEqual(b.state['sharedSummary'], '')
        self.assertFalse(b.state['hasReport'])
        self.assertFalse(self.item('homeResults').isVisible())

    def test_home_unknown_failed_and_unfinished_sign_in(self):
        self.enroll()
        b = self.bridge
        b.setAuthentication(PASSWORD)
        b.setAppearance('Dark')
        self.window.setProperty('selectedPage', 'Home')
        report = setup_diagnostics.validate_report(dict(fixture(), health_http=503, readonly_usb=None))
        with patch.object(b.routes, 'inspect', side_effect=[
                report, {'status': 'AUTHENTICATION_REQUIRED'}, {'status': 'HOST_IDENTITY_REJECTED'}]):
            self.activate('homeCheck')
            self.wait_job()
            self.assertIn('4 of 6 checks passed', self.item('homeCheckSummary').property('text'))
            self.activate('homeCheck')
            self.wait_job()
            self.assertIn('Pi password', self.item('homeCheckMessage').property('text'))
            self.assertFalse(b.state['diagnosticReceipt'])
            self.assertFalse(b.state['hasReport'])
            self.activate('homeCheck')
            self.wait_job()
            self.assertTrue(b.state['identityIssue'])
            self.assertFalse(self.item('homeCheck').isVisible())
            card = self.item('homeOpenUsb')
            self.assertTrue(card.isVisible())
            self.assertIn('identity', card.property('description'))
            self.assertEqual(card.property('actionText'), 'Review device')
            self.assertFalse(self.item('homeLinks').isVisible())
            card.activated.emit()
            self.assertEqual(self.window.property('selectedPage'), 'Devices')
            self.assertTrue(b.state['identityIssue'])

    def test_home_cancellation_discards_late_result_without_resetting_accounts(self):
        self.enroll()
        b = self.bridge
        self.window.setProperty('selectedPage', 'Home')
        release = threading.Event()
        self.addCleanup(release.set)
        report = setup_diagnostics.validate_report(fixture())
        with (patch.object(b.routes, 'inspect', side_effect=lambda *a, **k: release.wait(2) and report),
              patch.object(b.accounts, 'reset') as reset):
            self.activate('homeCheck')
            self.assertFalse(self.item('homeCheck').isEnabled())
            self.activate('stopHomeCheck')
            release.set()
            self.wait_job()
            self.assertFalse(b.state['diagnosticReceipt'])
            self.assertFalse(b.state['hasReport'])
            self.assertIn('cancelled', self.item('homeCheckMessage').property('text'))
            reset.assert_not_called()

    def test_large_website_controls_keyboard_copy_and_switch(self):
        self.enroll()
        b = self.bridge
        self.window.resize(720, 600)
        self.window.setProperty('selectedPage', 'Home')
        b.checklist.saveStep('filen')
        self.activate('homeLinks')
        self.assertTrue(self.window.property('linksOnly'))
        self.assertEqual(b.checklist.state['step'], 'filen')
        for theme in ('Light', 'Dark'):
            b.setAppearance(theme)
            QTest.qWait(30)
            button = self.item('openLocalWebsite')
            self.assertGreaterEqual(button.property('font').pixelSize(), 18)
            self.assertGreaterEqual(button.height(), 50)
            self.assertLessEqual(button.width(), 600)
        with (patch.object(qt_dashboard, 'LocalWebsite') as create,
              patch.object(qt_dashboard.QDesktopServices, 'openUrl') as browser,
              patch.object(qt_dashboard.QGuiApplication, 'clipboard') as clipboard):
            site = create.return_value
            site.route.context = b.context
            site.start.return_value = {'ready': True}
            site.address.return_value = 'http://127.0.0.1:54321/'
            self.activate('openLocalWebsite')
            self.wait_job()
            self.assertEqual(browser.call_args.args[0].toString(), site.address.return_value)
            self.assertTrue(b.update_controller.operation_active())
            self.assertFalse(b.update_controller.operation_active(include_site=False))
            self.activate('copyLocalWebsite')
            clipboard.return_value.setText.assert_called_once_with(site.address.return_value)
            browser.assert_called_once()
            create.assert_called_once()
            b.selectDevice('')
            site.close.assert_called_once()
            self.assertEqual(b.state['localAddress'], '')
            self.assertFalse(self.window.property('linksOnly'))

    def test_cancel_and_failed_website_never_launch_browser(self):
        self.enroll()
        b = self.bridge
        self.window.setProperty('selectedPage', 'Home')
        self.activate('homeLinks')
        with (patch.object(qt_dashboard, 'LocalWebsite') as create,
              patch.object(qt_dashboard.QDesktopServices, 'openUrl') as browser):
            site = create.return_value
            site.route.context = b.context
            release = threading.Event()
            self.addCleanup(release.set)
            site.start.side_effect = lambda: {'ready': release.wait(2)}
            self.activate('openLocalWebsite')
            self.activate('stopLocalWebsite')
            release.set()
            self.wait_job()
            site.close.assert_called()
            self.assertFalse(b.state['localAddress'])
            site.start.side_effect = None
            site.start.return_value = {'ready': False}
            site.result = 'Could not confirm the password screen.'
            self.activate('openLocalWebsite')
            self.wait_job()
            browser.assert_not_called()
            self.assertEqual(self.item('localSiteMessage').property('text'), site.result)
            self.assertFalse(b.state['localAddress'])

    def test_prepared_identity_selected_with_one_advertisement_and_checked_before_sign_in(self):
        b = self.bridge
        b.installation_controller.restore_pairing('a' * 64, synthetic_key())
        b.installation_controller.restore_pairing('b' * 64)
        self.assertFalse(b.installation_controller.card_identity)
        b.installation_controller.restore_pairing('a' * 64)
        self.window.setProperty('selectedPage', 'Installation')
        self.window.setProperty('journey', 'find')
        row = discovery.Candidate('stick.local', '192.0.2.5', 22, source='cloudstick')
        with patch.object(discovery, 'discover', return_value={'status': 'COMPLETED', 'candidates': [row]}):
            self.activate('findPreparedDevice')
            self.wait_job()
        self.assertEqual(b.form['host'], row.address)
        b.advanceEnrollment()
        self.assertEqual(b.form['public_key'], synthetic_key())
        with patch.object(PasswordSession, 'run') as login:
            b.advanceEnrollment()
            login.assert_not_called()
            b.acknowledge(True)
            reply = {'hostname': 'Stick', 'architecture': 'aarch64', 'model': 'Raspberry Pi Zero 2 W'}
            login.return_value = SimpleNamespace(returncode=0, stdout=json.dumps(reply), stderr='')
            with patch('device_integration.read_enrollment_key') as scan:
                b.advanceEnrollment()
                self.wait_job()
                scan.assert_not_called()
            self.assertIn('StrictHostKeyChecking=yes', login.call_args.args[0])
        self.assertEqual(b.name(), 'Stick')
        self.assertEqual(self.window.property('journey'), 'check')
        self.assertEqual(self.window.property('selectedPage'), 'Installation')

    def test_saved_address_cannot_override_prepared_identity(self):
        self.enroll(host='192.0.2.7')
        b = self.bridge
        b.openEnrollment()
        b.prepared_key = synthetic_key(2)
        b.setField('host', '192.0.2.7')
        with patch.object(qt_dashboard, 'check_enrollment') as sign_in:
            b.advanceEnrollment()
            sign_in.assert_not_called()
        self.assertIn('different saved', b.feedback)
        self.assertEqual(self.registry.get('Synthetic')['public_key'], synthetic_key())

    def test_skip_private_goes_to_filen_without_sign_in(self):
        self.enroll()
        self.window.setProperty('selectedPage', 'Home')
        self.activate('continueSetup')
        result = setup_diagnostics.validate_report(dict(fixture(), first_boot='locally-installed'))
        with patch.object(self.bridge.routes, 'inspect', return_value=result):
            self.activate('journeyCheck')
            self.wait_job()
        with patch.object(self.bridge.accounts, 'start') as start:
            self.activate('journeyContinue')
            self.activate('journeyNext')
            self.assertEqual(self.window.property('journey'), 'filen')
            self.assertEqual(Checklist(self.bridge).state['step'], 'filen')
            start.assert_not_called()

    def test_unavailable_completion_revokes_continue_even_after_success(self):
        self.enroll()
        self.window.setProperty('selectedPage', 'Home')
        self.activate('continueSetup')
        for phase in ('locally-installed', 'unavailable', 'recovery-required', 'ssh-unconfirmed'):
            result = setup_diagnostics.validate_report(dict(fixture(), first_boot=phase))
            with patch.object(self.bridge.routes, 'inspect', return_value=result):
                self.bridge.check('diagnostics')
                self.wait_job()
            expected = phase == 'locally-installed'
            self.assertEqual(self.bridge.checklist.state['installed'], expected)
            self.assertEqual(self.item('journeyContinue').isVisible(), expected)
            if not expected:
                self.assertFalse(self.bridge.checklist.state['ready'])

    def test_lost_contact_requires_fresh_installation_check(self):
        self.enroll()
        self.window.setProperty('selectedPage', 'Home')
        self.activate('continueSetup')
        for kind, report in (('connection', {'status': 'CONNECTION_FAILED'}),
                             ('monitoring', {'status': 'MONITORING_FAILED'}),
                             ('connection', {'status': 'CONNECTED', 'connected': False}),
                             ('connection', {'status': 'MONITORING_COMPLETE'}),
                             ('connection', {'status': 'HOST_IDENTITY_REJECTED'})):
            result = setup_diagnostics.validate_report(dict(fixture(), first_boot='locally-installed'))
            self.bridge.deliver('diagnostics', 'test', 'local', result)
            self.assertTrue(self.bridge.checklist.state['installed'])
            self.bridge.deliver(kind, 'test', 'local', report)
            self.assertFalse(self.bridge.diagnostic_receipt)
            self.assertFalse(self.bridge.checklist.state['installed'])
            self.assertFalse(self.bridge.checklist.state['ready'])
            self.assertFalse(self.item('journeyContinue').isVisible())
            self.bridge.deliver('connection', 'test', 'local', {'status': 'CONNECTED', 'connected': True})
            self.assertFalse(self.bridge.checklist.state['installed'])
            self.assertFalse(self.item('journeyContinue').isVisible())

    def test_keyboard_journey_and_saved_progress_never_authorize_actions(self):
        self.enroll()
        self.window.resize(720, 600)
        self.window.setProperty('selectedPage', 'Home')
        self.activate('continueSetup')
        result = setup_diagnostics.validate_report(dict(fixture(), first_boot='locally-installed'))
        with patch.object(self.bridge.routes, 'inspect', return_value=result):
            self.activate('journeyCheck')
            self.wait_job()
        with patch.object(self.bridge.accounts, 'start') as start:
            self.activate('journeyContinue')
            for stage in ['remote', 'public', 'filen']:
                self.assertEqual(self.window.property('journey'), stage)
                self.assertEqual(Checklist(self.bridge).state['step'], stage)
                self.bridge.setAppearance('Dark')
                self.activate('journeyOptionalPublic' if stage == 'remote' else 'journeyNext')
            start.assert_not_called()
        self.assertEqual(self.window.property('journey'), 'finish')
        self.assertEqual(self.window.property('selectedPage'), 'Installation')
        self.assertIn('No public link', self.item('summaryWebsite').property('text'))
        self.assertGreater(self.item('overviewScroll').property('contentHeight'), 550)
        self.bridge.selectDevice('')
        self.assertEqual(self.window.property('selectedPage'), 'Home')

    def test_monitor_requires_choice_key_idle_and_stops_after_two_misses(self):
        self.enroll()
        b = self.bridge
        c = b.checklist
        with patch.object(b, 'check') as check:
            c.tick(False)
            b.setAuthentication(PASSWORD)
            c.watch(True)
            check.assert_not_called()
            self.assertFalse(c.state['watch'])
            b.setAuthentication(KEY)
            b.busy = True
            c.watch(True)
            check.assert_not_called()
            b.busy = False
            c.tick(False)
            c.tick(False)
            check.assert_called_once_with('monitoring')
            c.last_probe -= 61
            c.tick(True)
            check.assert_called_once()
            c.tick(False)
            self.assertTrue(Checklist(b).state['paused'])
            c.last_probe -= 61
            c.tick(False)
            self.assertEqual(check.call_count, 2)
            c.observe('connection', 'CONNECTED', 'test time')
            self.assertTrue(c.state['recent'])
            self.assertFalse(c.state['paused'])
            b.deliver('monitoring', b.name(), 'local', {'status': 'HOST_IDENTITY_REJECTED'})
            c.tick(False)
            self.assertEqual(check.call_count, 2)
        self.enroll('Other', 2, host='another.invalid')
        self.assertFalse(c.state['watch'])
        self.assertFalse(c.state['seen'])

    def test_private_website_is_separate_from_public_and_expires(self):
        self.enroll()
        b = self.bridge
        origin = 'https://test.fixture.ts.net'
        data = dict(fixture(), private_origin=origin)
        report = setup_diagnostics.validate_report(data)
        self.assertNotIn(origin, str(setup_diagnostics.support_document(report, '2026-12-12 13:00:00 UTC')))
        b.deliver('diagnostics', b.name(), 'local', report)
        self.assertFalse(b.state['configuredWebsite'])
        with patch.object(qt_dashboard.QGuiApplication, 'clipboard') as clipboard:
            b.useWebsite(True, True)
            clipboard.return_value.setText.assert_called_once_with(origin)
            b.site_time -= 301
            b.useWebsite(True, True)
            self.assertFalse(b.state['privateWebsite'])
            clipboard.return_value.setText.assert_called_once()
        for bad in (dict(data, public_origin=origin), dict(data, private_origin=origin + '/?token=secret'),
                    dict(data, tailscale='not-connected')):
            with self.assertRaises(ValueError):
                setup_diagnostics.validate_report(bad)

    def test_card_identity_is_optional_and_reads_only_public_file(self):
        root = Mock()
        root.read.return_value = ((synthetic_key() + ' test comment\n').encode(), None)
        self.assertEqual(sd_install.card_public_identity(root), synthetic_key())
        root.read.assert_called_once_with('etc/ssh/ssh_host_ed25519_key.pub', 512)
        root.read.side_effect = sd_install.SDRejected('Required parent absent')
        self.assertEqual(sd_install.card_public_identity(root), '')

    def test_key_preference_changes_only_after_verified_pinned_agent_login(self):
        self.enroll()
        b = self.bridge
        b.setAuthentication(PASSWORD)
        b.service_agent_resolver = Mock(return_value=('/synthetic/agent', 1))
        reply = {'hostname': 'Stick', 'architecture': 'aarch64', 'model': 'Raspberry Pi Zero 2 W'}
        with patch('ssh_connection.run_bounded_probe') as probe:
            probe.return_value = SimpleNamespace(returncode=1, stdout='', stderr='Permission denied')
            b.trySavedKey()
            self.wait_job()
            self.assertEqual(b.authentication, PASSWORD)
            probe.return_value = SimpleNamespace(returncode=0, stdout=json.dumps(reply), stderr='')
            b.trySavedKey()
            self.wait_job()
            argv = probe.call_args.args[0]
            for arg in ('BatchMode=yes', 'StrictHostKeyChecking=yes', 'IdentityFile=none',
                        'IdentityAgent=/synthetic/agent'):
                self.assertIn(arg, argv)
            self.assertEqual(b.authentication, KEY)
            self.assertEqual(b.registry.connection_preferences()[2], KEY)

    def test_name_from_card_is_only_a_hint_and_uses_same_prepared_key(self):
        b = self.bridge
        root = Mock()
        root.read.return_value = (b'Stick-Test\n', None)
        hint = sd_install.card_network_name(root)
        self.assertEqual(hint, 'stick-test.local')
        root.read.return_value = (b'unsafe.example.invalid', None)
        self.assertFalse(sd_install.card_network_name(root))
        b.installation_controller.restore_pairing('c' * 64, synthetic_key(), hint)
        b.installation_controller.restore_pairing('c' * 64)
        other = discovery.Candidate('other.local', '192.0.2.5', 22, source='cloudstick')
        with patch.object(discovery, 'discover', return_value={'status': 'COMPLETED', 'candidates': [other]}):
            b.findForSetup()
            self.wait_job()
        self.assertEqual(b.form['host'], hint)
        b.advanceEnrollment()
        self.assertEqual(b.form['public_key'], synthetic_key())
        self.assertFalse(b.form['acknowledged'])
        self.assertEqual(b.registry.names(), [])

    def test_home_links_keep_unfinished_step_and_clear_on_device_change(self):
        self.enroll()
        self.bridge.checklist.saveStep('filen')
        self.window.setProperty('selectedPage', 'Home')
        self.activate('homeLinks')
        self.assertTrue(self.window.property('linksOnly'))
        self.assertEqual(self.bridge.checklist.state['step'], 'filen')
        self.assertTrue(self.item('summaryFiles').isVisible())
        self.enroll('Second', 2, host='second.invalid')
        self.assertEqual(self.window.property('selectedPage'), 'Home')
        self.assertFalse(self.bridge.checklist.state['step'])
        self.assertFalse(self.item('summaryWebsite').isVisible())
