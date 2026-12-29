"""Complete offline product check/download/consent/restart state flows."""
import copy
import json
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from PySide6.QtCore import QCoreApplication
from PySide6.QtGui import QGuiApplication

import qt_updates as updates
import desktop_update
from product_release import CORE, DESKTOP_RUNTIME

def product(number=2):
    version=f'0.7.0~rc{number}'
    manager=dict(CORE, version=version, filename=f'cloudstick-installer_{version}_all.deb',
                 sha256=str(number)*64, size=500000, source_commit='a'*40)
    return {'schema':1,'product':'CloudStick Direct','version':f'0.7.0-preview.{number}',
            'desktop_runtime':dict(DESKTOP_RUNTIME),
            'channel':'preview','manager':manager,'pi_core':{'release_id':3,'manifest':dict(CORE)},
            'account_runtime':{'component':'manager','install_after':'pi_core_commissioned',
                               'version':version,'sha256':manager['sha256']}}


def receipt(release):
    return {'status':'CHECKSUM_PACKAGE_STAGED','checksum_verified':True,'sha256':release['sha256'],
            'release':release,'artifact':{'path':'/synthetic/'+release['sha256']+'.deb',
                                        'sha256':release['sha256'],'size':release['size']}}


class Client:
    def list_products(self, channel):
        return [{'id':2},{'id':1}] if channel=='preview' else []
    def resolve_product(self, identifier):
        return {'release_id':identifier,'product':product(identifier),'manifest_sha256':str(identifier)*64}
    def metadata(self, suffix):
        return {'body':'Synthetic release notes, plain text.'}
    def stage_manager(self, descriptor, directory):
        return receipt(descriptor['product']['manager'])
    def stage_components(self, descriptor, directory):
        return {'product':descriptor['product'],'manager':self.stage_manager(descriptor,directory),
                'pi_core':receipt(CORE)}


class UpdateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QGuiApplication.instance() or QGuiApplication([])
        cls.app.setQuitOnLastWindowClosed(False)

    def setUp(self):
        temporary=tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory=Path(temporary.name)
        self.manager=SimpleNamespace(registry=SimpleNamespace(directory=self.directory), busy=False,
                                     installation_controller=SimpleNamespace(busy=False,adoptProduct=Mock()),
                                     terminal_controller=SimpleNamespace(panes=[]))
        self.client=Client()
        self.factory=Mock(return_value=self.client)
        self.controller=updates.UpdateController(self.manager, client_factory=self.factory,
                        version_reader=lambda:'0.7.0~rc1', compare=lambda a,b:a!=b)
        self.addCleanup(self.controller.close)
        for target in ('subprocess.run','subprocess.Popen','socket.socket'):
            guard=patch(target, side_effect=AssertionError('No real processes/network in update tests'))
            guard.start();self.addCleanup(guard.stop)

    def wait(self):
        end=time.monotonic()+3
        while self.controller.busy and time.monotonic()<end:
            self.controller.poll();QCoreApplication.processEvents();time.sleep(.005)
        self.assertFalse(self.controller.busy)

    def downloaded(self):
        self.controller.check();self.wait()
        self.controller.download();self.wait()
        self.assertIsNotNone(self.controller.staged)

    def test_constructor_and_navigation_do_not_check_or_download(self):
        self.factory.assert_not_called()
        self.assertFalse(self.controller.auto.isActive())
        self.assertEqual(self.controller.state['availableVersion'],'Not checked')

    def test_development_build_is_not_offered_an_older_public_package(self):
        self.controller.version_reader = lambda: "0.7.0~gui3.1"
        self.controller.compare = Mock(return_value=True)
        self.downloaded()
        self.assertEqual(self.controller.state["installedProductVersion"], "Development build")
        self.assertFalse(self.controller.state["canInstall"])
        self.assertFalse(self.controller.state["canUse"])
        self.controller.compare.assert_not_called()

    def test_one_explicit_setup_action_checks_stages_and_advances_matching_pair(self):
        installation = self.manager.installation_controller
        installation.apply_claimed = False
        installation.epoch = 1
        installation.step = 0
        installation.method = "sd-card"
        installation.nextStep = Mock()
        installation.adoptProduct.return_value = True
        self.controller.version_reader = lambda: "0.7.0~rc2"
        self.controller.compatibility_reader = Mock(return_value=True)
        self.controller.prepareForInstallation()
        self.wait()
        self.controller.compatibility_reader.assert_called_once()
        installation.adoptProduct.assert_called_once()
        installation.nextStep.assert_called_once()

    def test_complete_check_download_and_matching_install_component_selection(self):
        self.downloaded()
        self.assertEqual(self.controller.state['availableVersion'],'0.7.0-preview.2')
        self.assertTrue(self.controller.state['canInstall'])
        self.assertFalse(self.controller.state['canUse'])
        self.controller.installed='0.7.0~rc2'
        self.controller.compatible=True  # Separate positive inventory test below.
        self.controller.useForInstallation()
        self.manager.installation_controller.adoptProduct.assert_called_once()

    def test_matching_version_requires_actual_inventory_verifier(self):
        self.controller.version_reader=lambda:'0.7.0~rc2'
        verify=Mock(return_value=True)
        self.controller.compatibility_reader=verify
        self.downloaded()
        verify.assert_called_once()
        self.assertTrue(self.controller.state['canUse'])

    def test_interrupted_download_never_enables_installation(self):
        self.controller.check();self.wait()
        with patch.object(self.client,'stage_components',side_effect=RuntimeError('interrupted')):
            self.controller.download();self.wait()
        self.assertIsNone(self.controller.staged)
        self.assertFalse(self.controller.state['canInstall'])
        self.assertFalse(self.controller.claim.exists())

    def test_persisted_channel_and_download_preferences_without_background_start(self):
        self.controller.setAutomaticChecks(False)
        self.controller.setAutomaticDownloads(True)
        self.controller.setChannel('stable')
        second=updates.UpdateController(self.manager,client_factory=self.factory)
        self.addCleanup(second.close)
        self.assertEqual(second.preferences,dict(schema=1,channel='stable',automatic_checks=False,automatic_downloads=True))
        self.factory.assert_not_called()

    def test_device_card_file_and_terminal_operations_prevent_update_start(self):
        self.manager.installation_controller.busy=True
        self.assertFalse(self.controller.state['canCheck'])
        self.controller.check()
        self.factory.assert_not_called()
        self.manager.installation_controller.busy=False
        self.manager.installation_controller.sd_phase='prepared-offline'
        self.manager.installation_controller.eject_status='idle'
        self.controller.check();self.factory.assert_not_called()
        self.manager.installation_controller.eject_status='ejected'
        self.manager.installation_controller.busy=False
        self.manager.terminal_controller.panes=[SimpleNamespace(session=SimpleNamespace(wait=lambda n:False))]
        self.controller.automaticCheck()
        self.factory.assert_not_called()

    def test_changed_approval_blocks_before_any_install_work(self):
        self.downloaded()
        before=self.factory.call_count
        self.controller.requestInstall('changed-manifest')
        self.assertEqual(self.factory.call_count,before)
        self.assertFalse(self.controller.claim.exists())

    def test_native_handoff_verified_recovery_and_explicit_restart(self):
        self.downloaded()
        expected=SimpleNamespace(release_identity=product()['manager'],admission_bytes=b'synthetic')
        with (patch.object(desktop_update,'verify_download',return_value=expected) as verify,
              patch.object(desktop_update,'verify_installed'),
              patch.object(desktop_update,'open_native_installer') as native):
            self.controller.requestInstall(self.controller.state['approvalIdentity']);self.wait()
        self.assertEqual(verify.call_count,2)  # Selected and prior recovery package.
        native.assert_called_once()
        self.assertTrue(self.controller.installing)
        self.assertTrue(self.controller.claim.is_file())
        self.assertEqual(self.controller.claim.stat().st_mode & 0o777,0o600)
        ready=Mock();self.controller.restartReady.connect(ready)
        with patch.object(desktop_update,'verify_installed'),patch.object(desktop_update,'restart_manager') as restart:
            self.controller.verifyAndRestart()
        restart.assert_called_once();ready.assert_called_once()
        self.assertFalse(self.controller.claim.exists())
        self.assertEqual(len(list(self.directory.glob('desktop-update-completed-*.json'))),1)

    def test_verified_relaunch_retry_safe_close_and_one_archive(self):
        c = self.controller
        c.installing = c.recovery = True
        c.expected = object()
        c.preserved = {}
        c.claim.write_bytes(b'synthetic retained record')
        ready = Mock()
        c.restartReady.connect(ready)
        with (patch.object(desktop_update, 'verify_installed'),
              patch.object(desktop_update, 'verify_preferences'),
              patch.object(desktop_update, 'restart_manager', side_effect=[OSError(), OSError(), 123]) as launch):
            for _ in range(2):
                c.verifyAndRestart()
                self.assertFalse(c.state['installing'])
                self.assertTrue(c.state['relaunchPending'])
                self.assertTrue(c.operationsBlocked)
                self.assertIn('Update verified', c.message)
                self.assertFalse(c.claim.exists())
                self.assertEqual(c.completed_claim.read_bytes(), b'synthetic retained record')
                c.reviewRecovery()
                self.assertFalse(c.busy)
                ready.assert_not_called()
            c.verifyAndRestart()
            c.verifyAndRestart()
            self.assertEqual(launch.call_count, 3)
            ready.assert_called_once()
            self.assertFalse(c.state['relaunchPending'])
            self.assertEqual(list(self.directory.glob('desktop-update-completed-*')), [c.completed_claim])

    def test_archive_failure_before_and_after_rename(self):
        c = self.controller
        c.installing = c.recovery = True
        c.expected = object()
        c.preserved = {}
        c.claim.write_bytes(b'fixture')
        with (patch.object(desktop_update, 'verify_installed'),
              patch.object(desktop_update, 'verify_preferences'),
              patch.object(desktop_update, 'restart_manager') as launch):
            with patch.object(updates.os, 'rename', side_effect=OSError()):
                c.verifyAndRestart()
            self.assertTrue(c.claim.is_file())
            with patch.object(desktop_update, 'sync_directory', side_effect=OSError()):
                c.verifyAndRestart()
            self.assertTrue(c.completed_claim.is_file())
            launch.assert_not_called()
            with patch.object(updates.os, 'rename', side_effect=AssertionError):
                c.verifyAndRestart()
            launch.assert_called_once()

    def test_failed_verification_does_not_restart_or_remove_recovery(self):
        self.downloaded()
        expected=SimpleNamespace(release_identity=product()['manager'],admission_bytes=b'synthetic')
        with patch.object(desktop_update,'verify_download',return_value=expected),patch.object(desktop_update,'verify_installed'),patch.object(desktop_update,'open_native_installer'):
            self.controller.requestInstall(self.controller.state['approvalIdentity']);self.wait()
        with patch.object(desktop_update,'verify_installed',side_effect=RuntimeError('incomplete')),patch.object(desktop_update,'restart_manager') as restart:
            self.controller.verifyAndRestart()
        restart.assert_not_called();self.assertTrue(self.controller.claim.exists())

    def test_existing_claim_blocks_replay_after_manager_restart(self):
        self.controller.claim.write_text('{}');self.controller.claim.chmod(0o600)
        second=updates.UpdateController(self.manager,client_factory=self.factory)
        self.addCleanup(second.close)
        second.check()
        self.factory.assert_not_called()
        self.assertTrue(second.state['recovery'])

    def test_recovery_review_never_replays_package_installation(self):
        self.controller.claim.write_text('{}');self.controller.claim.chmod(0o600)
        self.controller.recovery=True
        expected=SimpleNamespace(release_identity=product(1)['manager'])
        with (patch.object(desktop_update,'pending_update',return_value=('previous-intact',expected,{})),
              patch.object(desktop_update,'open_native_installer') as native):
            self.controller.reviewRecovery();self.wait()
        native.assert_not_called()
        self.assertFalse(self.controller.claim.exists())
        self.assertFalse(self.controller.recovery)

    def test_cancelled_handoff_recovery_allows_new_explicit_attempt_and_retains_backups(self):
        self.downloaded()
        def verified(path, release):
            return SimpleNamespace(release_identity=release,admission_bytes=b'synthetic')
        with (patch.object(desktop_update,'verify_download',side_effect=verified),
              patch.object(desktop_update,'verify_installed'),
              patch.object(desktop_update,'open_native_installer',side_effect=RuntimeError('cancelled'))):
            self.controller.requestInstall(self.controller.state['approvalIdentity']);self.wait()
            first=set(self.directory.glob('update-recovery-*'))
            self.assertEqual(len(first),1)
            record=json.loads(self.controller.claim.read_text())
            self.assertEqual(self.directory/record['backup'],next(iter(first)))
            self.controller.reviewRecovery();self.wait()
            self.assertFalse(self.controller.claim.exists(),self.controller.message)
            self.assertFalse(self.controller.recovery)
            self.controller.requestInstall(self.controller.state['approvalIdentity']);self.wait()
            second=set(self.directory.glob('update-recovery-*'))
            self.assertEqual(len(second),2)
            self.assertTrue(first < second)
            self.assertTrue(self.controller.claim.exists())
            self.assertNotEqual(json.loads(self.controller.claim.read_text())['backup'],record['backup'])

    def test_older_release_never_enables_update(self):
        self.controller.compare=lambda a,b:False
        self.downloaded()
        self.assertFalse(self.controller.state['canInstall'])


if __name__=='__main__':unittest.main()
