"""Fresh-card checks with temporary files and simulated systemd, never host services."""
import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, call, patch

ROOT = Path(__file__).resolve().parents[1]
CERT = ROOT / 'device/cloudstick-os/automation/github-release-ca.pem'


def local_module(name, path):
    spec = importlib.util.spec_from_file_location(name, ROOT / path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


setup = local_module('firstboot_updater', 'device/cloudstick-os/image/firstboot_updater.py')
hooks = local_module('updater_hooks', 'device/cloudstick-os/automation/updater_hooks.py')
builder = local_module('build_candidate', 'tools/build_candidate.py')
overlay = local_module('recovery_overlay', 'device/cloudstick-os/image/recovery_overlay.py')


class Provision(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.stage = root / 'stage'
        self.stage.mkdir()
        self.ca = root / 'github-release-ca.pem'
        self.ca.write_bytes(CERT.read_bytes())
        self.ca.chmod(0o644)
        self.enterContext(patch.object(setup, 'AUTHORITY', self.ca))
        self.enterContext(patch.object(setup, 'STAGED', self.stage))
        self.enterContext(patch.object(setup.os, 'geteuid', return_value=0))
        self.enterContext(patch.object(sys, 'flags', SimpleNamespace(isolated=True)))
        self.enterContext(patch.object(sys, 'path', sys.path.copy()))
        self.enterContext(patch.dict(sys.modules, updater_hooks=hooks))
        self.register = self.enterContext(patch.object(setup, 'check_recovery'))
        actual = Path.lstat

        def simulated_uid(path):
            info = actual(path)
            if path not in (self.ca, setup.DEFAULTS_DONE):
                return info
            return SimpleNamespace(st_uid=0, st_size=info.st_size, st_mode=info.st_mode, st_nlink=info.st_nlink)

        self.enterContext(patch.object(Path, 'lstat', simulated_uid))

    def test_registration_uses_packaged_authority_without_owner_keys(self):
        setup.main('preflight')
        setup.main('configure')
        setup.main('check')
        self.assertEqual(self.register.call_args_list, [call(hooks, True), call(hooks, False)])
        self.assertFalse(list(self.stage.iterdir()))
        self.assertEqual(self.ca.read_bytes(), CERT.read_bytes())

    def test_mixed_staging_refused_and_left_intact(self):
        for name in ('cloudstick-approval.pub', 'cloudstick-release.pub'):
            key = self.stage / name
            key.write_bytes(b'other')
            for action in ('preflight', 'configure', 'check', 'configure-timers', 'check-timers'):
                with self.assertRaises(SystemExit):
                    setup.main(action)
            self.assertEqual(key.read_bytes(), b'other')
            key.unlink()
        self.register.assert_not_called()

    def test_corrupt_or_writable_authority_stops_before_recovery(self):
        for data, mode in ((b'other', 0o644), (CERT.read_bytes(), 0o666)):
            self.ca.write_bytes(data)
            self.ca.chmod(mode)
            with self.assertRaises(SystemExit):
                setup.main('configure')
        self.ca.unlink()
        self.ca.symlink_to(CERT)
        with self.assertRaises(SystemExit):
            setup.main('configure')
        self.register.assert_not_called()

    def test_changed_during_registration_stops(self):
        self.register.side_effect = lambda *_: self.ca.write_bytes(b'other')
        with self.assertRaises(SystemExit):
            setup.main('configure')

    def simulate_timers(self):
        self.wants = self.stage.parent / 'timers.target.wants'
        self.wants.mkdir()
        self.done = self.stage.parent / 'applied'
        units = {name: self.stage.parent / name for name in setup.TIMERS}
        for path in units.values():
            path.touch()
        self.enterContext(patch.object(setup, 'TIMERS', units))
        self.enterContext(patch.object(setup, 'WANTS', self.wants))
        self.enterContext(patch.object(setup, 'DEFAULTS_DONE', self.done))
        self.complete = self.enterContext(patch.object(setup, 'require_completion'))
        self.layout = self.enterContext(patch.object(hooks, 'check_layout'))
        self.loaded = self.enterContext(patch.object(hooks, 'check_loaded'))
        self.clock = self.enterContext(patch.object(setup, 'check_clock'))
        self.states = dict.fromkeys(units, 'inactive')
        self.show = self.enterContext(patch.object(setup.subprocess, 'check_output'))
        self.show.side_effect = lambda argv, **kw: self.states[argv[2]]
        self.run = self.enterContext(patch.object(setup.subprocess, 'run', side_effect=self.systemctl))

    def systemctl(self, argv, **kwargs):
        verb, name = argv[-2:]
        self.assertIn(name, setup.TIMERS)
        if verb == 'enable':
            self.assertEqual(argv[1], '--root=/')
            (self.wants / name).symlink_to(setup.TIMERS[name])
        elif verb == 'start':
            self.states[name] = 'active'
        elif verb == 'stop':
            self.states[name] = 'inactive'
        else:
            self.fail(argv)

    def test_only_fresh_recovery_image_applies_once_and_respects_opt_out(self):
        self.simulate_timers()
        setup.main('configure')
        setup.main('check')
        with self.assertRaisesRegex(SystemExit, 'incomplete'):
            setup.main('check-timers')
        self.run.assert_not_called()
        setup.main('configure-timers')
        self.complete.assert_called_once_with()
        self.clock.assert_called_once_with()
        units = (setup.WIFI_SERVICE, setup.WIFI_TIMER, setup.OBSERVER_SERVICE, setup.OBSERVER_TIMER)
        self.layout.assert_called_once_with(units, installed=True)
        self.assertEqual(self.loaded.call_args_list, [call(unit) for unit in units])
        self.assertEqual(self.run.call_args_list, [
            call([setup.SYSTEMCTL, '--root=/', 'enable', setup.CLOCK_TIMER], check=True, timeout=60),
            call([setup.SYSTEMCTL, 'start', setup.CLOCK_TIMER], check=True, timeout=60),
            call([setup.SYSTEMCTL, '--root=/', 'enable', setup.WIFI_TIMER], check=True, timeout=60),
            call([setup.SYSTEMCTL, 'start', setup.WIFI_TIMER], check=True, timeout=60),
            call([setup.SYSTEMCTL, '--root=/', 'enable', 'cloudstick-observe.timer'], check=True, timeout=60),
            call([setup.SYSTEMCTL, 'start', 'cloudstick-observe.timer'], check=True, timeout=60)])
        self.assertTrue(self.done.is_dir())
        for name in setup.TIMERS:
            self.assertTrue(setup.timer_active(name) and setup.timer_linked(name))
            (self.wants / name).unlink()
            self.states[name] = 'inactive'
        self.run.reset_mock()
        setup.main('check-timers')
        setup.main('configure-timers')
        self.run.assert_not_called()
        self.assertFalse(any(setup.timer_linked(n) or setup.timer_active(n) for n in setup.TIMERS))

    def test_deferred_registration_incomplete_card_and_unit_overrides_never_activate(self):
        self.simulate_timers()
        for blocked in (self.register, self.complete, self.layout, self.loaded, self.clock):
            blocked.side_effect = SystemExit(75 if blocked is self.register else 1)
            with self.subTest(stage=blocked), self.assertRaises(SystemExit):
                setup.main('configure-timers')
            blocked.side_effect = None
        self.run.assert_not_called()
        self.assertFalse(self.done.exists())

    def test_unexpected_link_record_or_state_leaves_setup_unmodified(self):
        self.simulate_timers()
        self.done.symlink_to(self.stage)
        with self.assertRaisesRegex(SystemExit, 'setup record'):
            setup.main('configure-timers')
        self.done.unlink()
        for name in setup.TIMERS:
            link = self.wants / name
            link.symlink_to(self.ca)
            with self.subTest(name=name), self.assertRaisesRegex(SystemExit, 'startup link'):
                setup.main('configure-timers')
            link.unlink()
            self.states[name] = 'failed'
            with self.assertRaisesRegex(SystemExit, 'timer state'):
                setup.main('configure-timers')
            self.states[name] = 'inactive'
        self.run.assert_not_called()

    def test_observer_override_blocks_changes_before_the_first_start(self):
        self.simulate_timers()

        def loaded(unit):
            if unit == setup.OBSERVER_SERVICE:
                raise SystemExit('unexpected observer override')

        self.loaded.side_effect = loaded
        with self.assertRaisesRegex(SystemExit, 'observer override'):
            setup.main('configure-timers')
        self.run.assert_not_called()
        self.assertFalse(self.done.exists())

    def test_observer_failure_restores_only_new_settings(self):
        self.simulate_timers()
        (self.wants / setup.CLOCK_TIMER).symlink_to(setup.TIMERS[setup.CLOCK_TIMER])
        self.states[setup.WIFI_TIMER] = 'active'
        original = self.states.copy()

        def failed(argv, **kw):
            self.systemctl(argv, **kw)
            if argv[-2:] == ['start', setup.OBSERVER_TIMER]:
                raise setup.subprocess.TimeoutExpired(argv, 60)

        self.run.side_effect = failed
        with self.assertRaises(setup.subprocess.TimeoutExpired):
            setup.main('configure-timers')
        self.assertEqual(self.states, original)
        self.assertEqual(list(self.wants.iterdir()), [self.wants / setup.CLOCK_TIMER])
        self.assertFalse(self.done.exists())

    def test_failed_second_start_rolls_back_prior_changes(self):
        self.simulate_timers()

        def failed(argv, **kw):
            self.systemctl(argv, **kw)
            if argv[-2:] == ['start', setup.WIFI_TIMER]:
                raise setup.subprocess.TimeoutExpired(argv, 60)

        self.run.side_effect = failed
        with self.assertRaises(setup.subprocess.TimeoutExpired):
            setup.main('configure-timers')
        self.assertEqual(set(self.states.values()), {'inactive'})
        self.assertFalse(self.done.exists() or list(self.wants.iterdir()))

    def test_verification_failure_undoes_only_changes_made_by_setup(self):
        self.simulate_timers()
        (self.wants / setup.CLOCK_TIMER).symlink_to(setup.TIMERS[setup.CLOCK_TIMER])
        self.states[setup.WIFI_TIMER] = 'active'
        (self.wants / setup.OBSERVER_TIMER).symlink_to(setup.TIMERS[setup.OBSERVER_TIMER])
        self.states[setup.OBSERVER_TIMER] = 'active'
        self.show.side_effect = ['inactive', 'active', 'active', 'inactive']
        with self.assertRaisesRegex(SystemExit, 'did not start'):
            setup.main('configure-timers')
        self.assertEqual(self.run.call_args_list, [
            call([setup.SYSTEMCTL, 'start', setup.CLOCK_TIMER], check=True, timeout=60),
            call([setup.SYSTEMCTL, '--root=/', 'enable', setup.WIFI_TIMER], check=True, timeout=60),
            call([setup.SYSTEMCTL, 'stop', setup.CLOCK_TIMER], check=True, timeout=60)])
        self.assertTrue(setup.timer_linked(setup.CLOCK_TIMER))
        self.assertFalse(setup.timer_linked(setup.WIFI_TIMER) or self.done.exists())
        self.assertTrue(setup.timer_linked(setup.OBSERVER_TIMER))
        self.assertEqual(self.states, {setup.WIFI_TIMER: 'active', setup.CLOCK_TIMER: 'inactive',
                                       setup.OBSERVER_TIMER: 'active'})

    def test_existing_enabled_running_timers_untouched_on_marker_error(self):
        self.simulate_timers()
        for name in setup.TIMERS:
            (self.wants / name).symlink_to(setup.TIMERS[name])
            self.states[name] = 'active'
        with patch.object(Path, 'mkdir', side_effect=OSError), self.assertRaises(OSError):
            setup.main('configure-timers')
        self.assertTrue(all(setup.timer_linked(n) and setup.timer_active(n) for n in setup.TIMERS))
        self.run.assert_not_called()


class ClockFiles(unittest.TestCase):
    def setUp(self):
        self.output = self.enterContext(patch.object(setup.subprocess, 'check_output'))
        self.run = self.enterContext(patch.object(setup.subprocess, 'run'))
        self.files = {p: str(p).encode() for p in setup.CLOCK_FILES}
        hashes = {p: setup.hashlib.sha256(data).hexdigest() for p, data in self.files.items()}
        self.enterContext(patch.object(setup, 'CLOCK_FILES', hashes))
        self.enterContext(patch.object(Path, 'read_bytes', lambda path: self.files[path]))
        self.enterContext(patch.object(Path, 'resolve', lambda path, **kw: path))
        self.enterContext(patch.object(Path, 'lstat', lambda path: SimpleNamespace(
            st_mode=0o100644 if path in self.files else 0o40755, st_uid=0, st_size=100, st_nlink=1)))
        self.output.side_effect = self.loaded

    @staticmethod
    def loaded(argv, **kw):
        unit = argv[2]
        drop = 'guardian.conf' if unit == setup.CLOCK_SERVICE else 'interval.conf'
        return (f'LoadState=loaded\nNeedDaemonReload=no\nFragmentPath=/etc/systemd/system/{unit}\n'
                f'DropInPaths=/etc/systemd/system/{unit}.d/{drop}\n')

    def test_only_expected_units_and_dropins_accepted(self):
        self.assertEqual(len(self.files), 6)
        setup.check_clock()
        self.assertEqual(self.output.call_count, 2)
        for old, new in (('loaded', 'masked'), ('Reload=no', 'Reload=yes'), ('/etc/', '/run/'),
                         ('guardian.conf', 'guardian.conf /run/other.conf'), ('interval.conf', '')):
            self.output.side_effect = [
                self.loaded([setup.SYSTEMCTL, 'show', name]).replace(old, new)
                for name in (setup.CLOCK_SERVICE, setup.CLOCK_TIMER)]
            with self.subTest(change=old), self.assertRaises(SystemExit):
                setup.check_clock()
        self.run.assert_not_called()

    def test_changed_clock_files_rejected_before_any_action(self):
        for path, data in self.files.items():
            self.files[path] = data + b'changed'
            with self.subTest(path=path), self.assertRaises(SystemExit):
                setup.check_clock()
            self.files[path] = data
        self.output.assert_not_called()
        self.run.assert_not_called()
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
    def test_recovery_overlay_only_activates_after_verified_files(self):
        script = overlay.bootstrap()
        self.assertEqual(script.count('updater configure-timers'), 1)
        self.assertIn('installed_files\n        updater configure-timers ||', script)
        self.assertIn('installed_files && updater check-timers', script)
        self.assertIn(overlay.RECOVERY, script)
        self.assertNotIn('updater configure-timers', (overlay.HERE / 'prepare').read_text())

    def test_builder_requires_pinned_authority(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            with self.assertRaisesRegex(ValueError, 'authority'):
                builder.first_boot(root, root, {}, 'desktop', 'updater')


if __name__ == '__main__':
    unittest.main()
