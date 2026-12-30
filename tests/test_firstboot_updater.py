"""Fresh-card checks with temporary keys and simulated systemd, never host services."""
import importlib.util
import shutil
import stat
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, call, patch

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ROOT / 'release/publisher-ed25519.pub'


def local_module(name, path):
    spec = importlib.util.spec_from_file_location(name, ROOT / path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


setup = local_module('firstboot_updater', 'device/cloudstick-os/image/firstboot_updater.py')
builder = local_module('build_candidate', 'tools/build_candidate.py')


class Provision(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.stage = root / 'staged'
        self.key = root / 'existing'
        shutil.copyfile(PUBLIC, self.stage)
        self.stage.chmod(0o644)
        self.enterContext(patch.object(setup, 'KEY', self.key))
        self.enterContext(patch.object(setup, 'STAGED', self.stage))
        self.enterContext(patch.object(setup.os, 'geteuid', return_value=0))
        self.enterContext(patch.object(sys, 'flags', SimpleNamespace(isolated=True)))
        self.enterContext(patch.object(sys, 'path', sys.path.copy()))
        self.enterContext(patch.dict(sys.modules, updater_hooks=Mock()))
        self.register = self.enterContext(patch.object(setup, 'check_recovery'))
        # Simulate only the uid of these temporary files. Check real types, modes and bytes.
        lstat = Path.lstat

        def simulated_uid(path):
            info = lstat(path)
            if path not in (self.stage, self.key):
                return info
            return SimpleNamespace(st_uid=0, st_size=info.st_size, st_mode=info.st_mode)

        self.enterContext(patch.object(Path, 'lstat', simulated_uid))

    def test_first_boot_and_cleanup_resume(self):
        setup.main('preflight')
        self.assertFalse(self.key.exists())
        setup.main('configure')
        self.assertEqual(self.key.read_bytes(), PUBLIC.read_bytes())
        first = self.key.stat().st_ino
        setup.main('configure')
        self.assertEqual(self.key.stat().st_ino, first)
        self.stage.unlink()
        setup.main('check')
        self.assertEqual(stat.S_IMODE(self.key.stat().st_mode), 0o644)
        self.assertEqual(self.key.stat().st_nlink, 1)

    def test_existing_unrelated_or_linked_keys_preserved(self):
        for candidate in (b'other', b'', None):
            with self.subTest(candidate=candidate):
                if candidate is None:
                    self.key.symlink_to(self.stage)
                else:
                    self.key.write_bytes(candidate)
                for action in ('preflight', 'configure', 'check'):
                    with self.assertRaises(SystemExit):
                        setup.main(action)
                if candidate is None:
                    self.assertTrue(self.key.is_symlink())
                else:
                    self.assertEqual(self.key.read_bytes(), candidate)
                self.key.unlink()
        self.register.assert_not_called()

    def test_untrusted_or_changed_staging(self):
        for mode, key in ((0o666, PUBLIC.read_bytes()), (0o644, b'different')):
            self.stage.write_bytes(key)
            self.stage.chmod(mode)
            with self.assertRaises(SystemExit):
                setup.main('preflight')
        self.assertFalse(self.key.exists())

    def test_no_new_key_before_recovery_succeeds(self):
        self.register.side_effect = SystemExit('registration incomplete')
        with self.assertRaises(SystemExit):
            setup.main('configure')
        self.assertFalse(self.key.exists())

    def test_key_appearing_during_registration_survives(self):
        self.register.side_effect = lambda *_: self.key.write_bytes(b'other')
        with self.assertRaises(SystemExit):
            setup.main('configure')
        self.assertEqual(self.key.read_bytes(), b'other')


class Completion(unittest.TestCase):
    def setUp(self):
        self.module = Mock(FRESH_RUNTIME='card-runtime')
        self.module.installation_receipt.return_value = 'recorded'
        self.module.first_boot_status.return_value = 'locally-installed'
        self.enterContext(patch.dict(sys.modules, card_completion=self.module))
        self.enterContext(patch.object(sys, 'path', sys.path.copy()))
        self.state = self.enterContext(patch.object(setup.subprocess, 'check_output', return_value='inactive'))
        self.sleep = self.enterContext(patch.object(setup.time, 'sleep'))

    def test_wait_for_last_setup_writes_then_verify(self):
        self.state.side_effect = ['active', 'deactivating', 'inactive']
        setup.require_completion()
        self.assertEqual(self.sleep.call_count, 2)
        self.module.installation_receipt.assert_called_once_with('card-runtime')
        self.module.first_boot_status.assert_called_once()

    def test_failed_or_not_loaded(self):
        for state in ('failed', 'unknown', ''):
            with self.subTest(state=state), self.assertRaises(SystemExit):
                self.state.return_value = state
                setup.require_completion()
        self.module.installation_receipt.assert_not_called()

    def test_finalizer_wait_is_bounded(self):
        self.state.return_value = 'active'
        with patch.object(setup.time, 'monotonic', side_effect=[0, 181]), self.assertRaises(SystemExit):
            setup.require_completion()
        self.sleep.assert_not_called()

    def test_marker_alone_cannot_install(self):
        for receipt, status in (('recorded', 'ssh-unconfirmed'), ('recorded', 'recovery-required'),
                                ('recorded', 'account-runtime'), ('unavailable', 'locally-installed')):
            with self.subTest(receipt=receipt, status=status), self.assertRaises(SystemExit):
                self.module.installation_receipt.return_value = receipt
                self.module.first_boot_status.return_value = status
                setup.require_completion()


class Recovery(unittest.TestCase):
    def setUp(self):
        self.hooks = Mock(TIMER='update.timer', RECOVERY=('recover.service', 'resume.service'),
                          WORKER='update.service')
        self.enabled = set()
        self.hooks.enabled.side_effect = self.enabled.__contains__
        self.run = self.enterContext(patch.object(setup.subprocess, 'run'))
        self.show = self.enterContext(patch.object(setup.subprocess, 'check_output', return_value='inactive\n'))

    def test_finish_only_missing_unit_then_read_only(self):
        self.enabled.add('recover.service')

        def register(argv, **kwargs):
            if 'enable' in argv:
                self.enabled.update(argv[3:])

        self.run.side_effect = register
        setup.check_recovery(self.hooks, True)
        self.assertEqual(self.run.call_args_list, [
            call([setup.SYSTEMCTL, '--root=/', 'enable', 'resume.service'], check=True, timeout=60)])
        self.assertEqual(self.hooks.check_loaded.call_count, 3)
        self.run.reset_mock()
        setup.check_recovery(self.hooks, False)
        self.run.assert_not_called()

    def test_already_registered_does_not_reload_ssh_or_ignore_a_stale_worker(self):
        self.enabled.update(self.hooks.RECOVERY)
        self.hooks.check_loaded.side_effect = SystemExit('Unverified worker')
        with self.assertRaisesRegex(SystemExit, 'Unverified worker'):
            setup.check_recovery(self.hooks, True)
        self.run.assert_not_called()
        self.hooks.check_loaded.assert_called_once_with(self.hooks.WORKER)

    def test_defer_discovery_only_once_after_verified_boot_links(self):
        def register(argv, **kwargs):
            self.enabled.update(argv[3:])

        self.run.side_effect = register
        self.hooks.check_loaded.side_effect = SystemExit('Missing unit')
        with self.assertRaises(SystemExit) as pending:
            setup.check_recovery(self.hooks, True)
        self.assertEqual(pending.exception.code, 75)
        self.assertEqual(self.enabled, set(self.hooks.RECOVERY))
        with self.assertRaisesRegex(SystemExit, 'Missing unit'):
            setup.check_recovery(self.hooks, True)
        with self.assertRaisesRegex(SystemExit, 'Missing unit'):
            setup.check_recovery(self.hooks, False)
        self.run.assert_called_once()

    def test_unconfirmed_registration_fails(self):
        with self.assertRaises(SystemExit):
            setup.check_recovery(self.hooks, True)

    def test_enabled_or_running_timer_stops_setup(self):
        self.enabled.add('update.timer')
        with self.assertRaises(SystemExit):
            setup.check_recovery(self.hooks, True)
        self.run.assert_not_called()
        self.enabled = set(self.hooks.RECOVERY)
        self.hooks.enabled.side_effect = self.enabled.__contains__
        self.show.return_value = 'active\n'
        with self.assertRaises(SystemExit):
            setup.check_recovery(self.hooks, False)


class Build(unittest.TestCase):
    def test_builder_rejects_different_publisher(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / 'release').mkdir()
            (root / 'release/publisher-ed25519.pub').write_bytes(b'another key')
            with patch.object(builder, 'ROOT', root), self.assertRaisesRegex(ValueError, 'publisher'):
                builder.first_boot(root, root, {}, 'desktop', 'updater')


if __name__ == '__main__':
    unittest.main()
