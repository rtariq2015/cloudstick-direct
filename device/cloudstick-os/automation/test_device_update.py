"""Offline checks. Never installs packages, requests network access or reads a device."""
import json
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import device_update as d
import release as r
import sign_release


class InterruptedCleanup(unittest.TestCase):
    def test_reconcile_site_gates_before_verification(self):
        for stage in ('armed', 'removing-guardian', 'removing-website'):
            with self.subTest(stage=stage), tempfile.TemporaryDirectory() as tmp:
                self.check_gates(Path(tmp), stage)

    def check_gates(self, root, stage):
        hold = root / 'hold'
        hold.write_bytes(b'held')
        result = 'waiting' if stage == 'armed' else 'recovered'
        state = {'outcome': result, 'site': [], 'running': []}
        units = (d.site.GUARDIAN, d.site.WEB)
        with (patch.object(d, 'UNITS', root), patch.object(d, 'ROOT', root),
              patch.object(d, 'HOLD', hold), patch.object(d, 'GUARDED', units),
              patch.object(d, 'raw', side_effect=Path.read_bytes),
              patch.object(d, 'system', return_value='') as manager,
              patch.object(d, 'journal') as journal, patch.object(d, 'report'),
              patch.object(d.site, 'verify') as check):
            for unit in units:
                guard = d.gate(unit)
                guard.parent.mkdir()
                guard.write_bytes(d.gate_content(unit))
            if stage != 'armed':
                d.gate(d.site.GUARDIAN).unlink()
            if stage == 'removing-website':
                d.gate(d.site.WEB).unlink()

            def verify(*args):
                manager.assert_called_once_with('daemon-reload')
                self.assertTrue(hold.exists())

            check.side_effect = verify
            d.resume(state, True)
            check.assert_called_once_with(d, state, False)
            journal.assert_not_called()
            self.assertFalse(hold.exists())
            self.assertTrue(all(not d.gate(unit).exists() for unit in units))


class Release(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.folder = Path(temp.name)
        key = cls.folder / 'key'
        subprocess.run(['/usr/bin/ssh-keygen', '-q', '-t', 'ed25519', '-N', '', '-C', 'test', '-f', key], check=True)
        cls.key = ' '.join(key.with_suffix('.pub').read_text().split()[:2])
        for name in r.NAMES:
            (cls.folder / name).write_bytes(b'fixture')
        with patch.object(subprocess, 'check_output', return_value='1.0'):
            sign_release.sign(cls.folder, key, 4)
        cls.envelope = (cls.folder / r.ENVELOPE).read_bytes()

    def test_signed(self):
        body = r.verify(self.envelope, self.key)
        for file in body['files'].values():
            r.validate_asset(file, b'fixture')
            for value in (b'Fixture', b'fixture2', b'fix'):
                with self.assertRaises(ValueError):
                    r.validate_asset(file, value)

    def test_offer_requires_the_capable_updater(self):
        body = r.verify(self.envelope, self.key)
        self.assertEqual(body['channel'], 'cloudstick-device-arm64-v2')
        self.assertEqual(body['requires_updater'], r.UPDATER)
        self.assertNotEqual(r.ENVELOPE, 'cloudstick-arm64.json')
        for bad in (dict(body, requires_updater='0.7.1~rc42.15'),
                    dict(body, channel='cloudstick-device-arm64-v1'),
                    {k: v for k, v in body.items() if k != 'requires_updater'}):
            with self.assertRaises(ValueError):
                r.schema(bad, body['issued'])

    def test_malformed_signature_and_replay(self):
        with self.assertRaises(subprocess.CalledProcessError):
            r.verify(self.envelope.replace(b'"revision":4', b'"revision":5'), self.key)
        for now in (0, time.time() + 100 * 86400):
            with self.assertRaises(ValueError):
                r.verify(self.envelope, self.key, now)
        with self.assertRaises(ValueError):
            r.verify(self.envelope + b'\n', self.key)

    def test_redirect_boundaries(self):
        for bad in ('http://github.com/x', 'https://github.com@bad.invalid/a', 'https://localhost/a',
                    'https://github.com.evil.invalid/a', 'https://objects.githubusercontent.com:88/'):
            with patch.object(r.http.client, 'HTTPSConnection') as connect:
                response = connect.return_value.getresponse.return_value
                response.status = 302
                response.getheader.return_value = bad
                with self.assertRaises(ValueError):
                    r.download(r.ENVELOPE)
                connect.assert_called_once()
        with self.assertRaises(ValueError):
            r.download('../anything')

    def test_delivery(self):
        with patch.object(r.http.client, 'HTTPSConnection') as connect:
            response = connect.return_value.getresponse.return_value
            response.status = 200
            response.read.return_value = self.envelope
            self.assertEqual(r.download(r.ENVELOPE), self.envelope)
            response.read.return_value = b'a' * 16385
            with self.assertRaises(ValueError):
                r.download(r.ENVELOPE)

    def test_private_key_never_published(self):
        obj = json.loads(self.envelope)
        self.assertEqual(set(obj), {'body', 'signature'})
        self.assertEqual(set(obj['body']['files']), set(r.NAMES))

    def test_no_replay_or_network_on_recovery(self):
        with patch.object(d, 'read_state', return_value={'phase': 'recovered', 'revision': 4}), \
                patch.object(d, 'fetch', return_value=self.envelope) as fetch, \
                patch.object(d, 'report') as report, patch.object(d, 'install') as install, \
                patch.object(r, 'KEY', self.folder / 'key.pub'), patch.object(d, 'raw', return_value=self.key.encode()):
            d.cycle(True)
            fetch.assert_not_called()
            # Historical v2 replay logic remains in the shared transaction engine.
            d.apply_offer(d.read_state(), r.verify(self.envelope, self.key), fetch)
            report.assert_called_once_with('recovered')
            install.assert_not_called()

    def test_recovery_first(self):
        self.enterContext(patch.object(d, 'installer_lock'))
        with patch.object(d, 'read_state', return_value={'phase': 'trial'}), patch.object(d, 'recover') as recover, \
                patch.object(d, 'fetch') as fetch:
            d.cycle()
            recover.assert_called_once()
            fetch.assert_not_called()

    def test_failed_recovery_does_not_loop(self):
        with patch.object(d, 'read_state', return_value={'phase': 'restoring'}), patch.object(d, 'report') as report, \
                patch.object(d, 'install') as install:
            d.cycle()
            report.assert_called_once_with('recovery-required')
            install.assert_not_called()

    def test_busy(self):
        for running in (False, True):
            with patch.object(d, 'disconnected', return_value=False):
                self.assertFalse(d.idle(running))
        with patch.object(d, 'disconnected', return_value=True), patch.object(d, 'command', return_value=b''):
            self.assertFalse(d.idle(True))

    def test_unknown_service_override(self):
        with patch.object(d, 'system', return_value='/etc/systemd/system/cloudstick-filen-usb.service.d/custom.conf'), self.assertRaises(ValueError):
            d.validate_overrides(self.folder)

    def test_invalid_signing_key(self):
        with self.assertRaises(ValueError):
            r.verify(self.envelope, 'not valid')

    def test_no_usb_controller_is_unknown(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(d, 'Path', return_value=Path(directory)):
            self.assertFalse(d.disconnected())
            controller = Path(directory) / 'port'
            controller.mkdir()
            status = controller / 'state'
            status.write_text('configured')
            self.assertFalse(d.disconnected())
            status.write_text('not attached')
            self.assertTrue(d.disconnected())

    def test_no_trust_anchor_no_download(self):
        with (patch.object(d, 'read_state', return_value={'phase': 'ready', 'revision': 0}),
              patch.object(d.github_release, 'AUTHORITY', self.folder / 'absent'),
              patch.object(d, 'fetch') as fetch, patch.object(d, 'report') as report):
            d.cycle()
            fetch.assert_not_called()
            report.assert_called_once_with('unconfigured')

    def test_download_failure_has_no_side_effects(self):
        with (patch.object(d, 'read_state', return_value={'phase': 'ready', 'revision': 0}),
              patch.object(r, 'KEY', self.folder / 'key.pub'),
              patch.object(d, 'raw', return_value=self.key.encode()),
              patch.object(d, 'fetch', side_effect=[OSError(), b'invalid']),
              patch.object(d, 'install') as install, patch.object(d, 'report') as report):
            d.cycle()
            report.assert_called_once_with('offline')
            d.cycle()
            report.assert_called_with('rejected')
            install.assert_not_called()

    def test_update_history_rotation(self):
        with (tempfile.TemporaryDirectory() as path,
              patch.object(d, 'REPORT', Path(path) / 'fixture'),
              patch.object(d, 'raw', side_effect=lambda p, size: p.read_bytes()),
              patch.object(d, 'trusted')):
            for _ in range(70):
                d.report('waiting')
                d.report('waiting')
                d.report('confirmed')
            self.assertEqual([x[1] for x in json.loads(d.REPORT.read_bytes())], ['waiting', 'confirmed'] * 64)

    def test_recovery_refuses_transitions_or_usb(self):
        for phase, detached in [('activating', True), ('active', True), ('deactivating', True),
                                ('failed', True), ('inactive', False)]:
            with (patch.object(d, 'phase', return_value=phase), patch.object(d, 'gates'),
                  patch.object(d, 'raw', return_value=b'held'), patch.object(d, 'install') as install,
                  patch.object(d, 'disconnected', return_value=detached),
                  self.assertRaises(ValueError)):
                d.recover({'phase': 'trial', 'revision': 2}, True)
            install.assert_not_called()

    def test_no_stop_without_ack(self):
        with (patch.object(d, 'gates'), patch.object(d, 'system') as system,
              patch.object(d, 'pause_worker', side_effect=TimeoutError), self.assertRaises(TimeoutError)):
            d.quiesce({'filen': True})
        system.assert_not_called()

    def test_boot_recovery_does_not_start_or_check_services(self):
        with (patch.object(d, 'report'), patch.object(d, 'journal') as journal,
              patch.object(d, 'release_hold'),
              patch.object(d, 'system') as system):
            state = {'filen': True, 'gadget': True}
            d.finish(state, 'recovered', True)
            journal.assert_called_once_with(dict(state, outcome='recovered'), 'resuming')
            system.assert_not_called()

    def test_service_failure_after_commit_does_not_replace_running_files(self):
        with (patch.object(d, 'report') as report, patch.object(d, 'journal') as journal,
              patch.object(d, 'release_hold', side_effect=ValueError), patch.object(d, 'install') as install):
            d.finish({}, 'confirmed')
            journal.assert_called_with({'outcome': 'confirmed', 'failures': 1}, 'resuming')
            d.resume({'outcome': 'confirmed', 'failures': 1}, False)
            journal.assert_called_with({'outcome': 'confirmed', 'failures': 2}, 'attention')
            self.assertEqual(report.call_count, 2)
            report.assert_called_with('recovery-required')
            install.assert_not_called()

    def test_rollback_requires_durable_hold(self):
        with (patch.object(d, 'gates'), patch.object(d, 'raw', side_effect=FileNotFoundError),
              patch.object(d, 'install') as install, self.assertRaises(FileNotFoundError)):
            d.recover({'phase': 'trial', 'revision': 1}, True)
        install.assert_not_called()

    def test_wrong_peer_cannot_stop_backup(self):
        with (patch.object(d, 'SOCK', self.folder / 'mock'), patch.object(d.socket, 'socket') as factory,
              patch.object(d.os, 'chown'), patch.object(Path, 'chmod'),
              patch.object(d, 'system', return_value='123') as system):
            listener = factory.return_value.__enter__.return_value
            peer = factory.return_value
            listener.accept.return_value = (peer, None)
            for pid, uid in ((99, 1000), (123, 999)):
                peer.getsockopt.return_value = d.struct.pack('3i', pid, uid, 1000)
                with self.assertRaises(ValueError):
                    d.pause_worker()
            self.assertTrue(all(c.args[0] == 'show' for c in system.call_args_list))

    def test_exclusion_required_at_install(self):
        with (patch.object(d, 'phase', return_value='inactive'),
              patch.object(d, 'raw', return_value=b'held'),
              patch.object(d, 'disconnected', return_value=False),
              patch.object(d, 'gates'), patch.object(d, 'install') as install,
              self.assertRaises(ValueError)):
            d.recover({'phase': 'trial', 'revision': 7})
        install.assert_not_called()

    def test_exit_after_release_before_restart(self):
        self.enterContext(patch.object(d, 'installer_lock'))
        self.enterContext(patch.object(d, 'worker_ready', return_value=(123, 'a' * 32)))
        state = {'revision': 5, 'gadget': True, 'filen': True, 'observer': True, 'running': []}
        with (patch.object(d, 'STATE', self.folder / 'resume-record'), patch.object(d, 'trusted'),
              patch.object(d, 'raw', side_effect=lambda p, *_: p.read_bytes()),
              patch.object(d, 'release_hold'), patch.object(d, 'report') as report,
              patch.object(d, 'fetch') as fetch, patch.object(d, 'install') as install,
              patch.object(d, 'system', side_effect=lambda *args:
                           'enabled' if 'UnitFileState' in args else 'success') as system,
              patch.object(d, 'active', return_value=True)):
            with patch.object(d, 'phase', side_effect=SystemExit), self.assertRaises(SystemExit):
                d.finish(state, 'confirmed')
            self.assertEqual(d.read_state()['phase'], 'resuming')
            report.assert_not_called()
            with patch.object(d, 'phase', return_value='inactive'):
                d.cycle()
            self.assertEqual(d.read_state()['phase'], 'confirmed')
            for unit in (d.FILEN, d.GADGET, d.OBSERVE):
                self.assertIn(('start', unit), [c.args for c in system.call_args_list])
            report.assert_called_once_with('confirmed')
            fetch.assert_not_called()
            install.assert_not_called()

    def test_do_not_resume_failed_service_as_current(self):
        self.enterContext(patch.object(d, 'installer_lock'))
        state = {'phase': 'resuming', 'outcome': 'recovered', 'filen': True, 'running': []}
        with (patch.object(d, 'read_state', return_value=state), patch.object(d, 'journal') as journal,
              patch.object(d, 'report') as report, patch.object(d, 'release_hold'),
              patch.object(d, 'system', return_value='enabled'),
              patch.object(d, 'phase', return_value='failed'), patch.object(d, 'active', return_value=False)):
            d.cycle()
            journal.assert_called_once_with(dict(state, failures=1), 'resuming')
            report.assert_called_once_with('recovery-required')

    def test_pause_after_snapshot_survives_aborted_preparation(self):
        # Simulate a pause accepted after the snapshot but before a worker
        # handoff fails. The durable service setting must override the snapshot.
        running = True
        def pause(_state, released):
            self.assertIsNone(released)
            nonlocal running
            self.assertTrue(_state['filen'])
            running = False
            raise OSError('handoff failed')

        def system(verb, unit, *args):
            self.assertEqual(verb, 'show', (verb, unit))
            if args[1] == 'ActiveState':
                return 'active' if unit == d.FILEN and running else 'inactive'
            self.assertEqual((unit, args[1]), (d.FILEN, 'UnitFileState'))
            return 'enabled' if running else 'disabled'

        old = {'phase': 'ready', 'revision': 1}
        with (patch.object(d, 'raw', return_value=b'{"account_runtime_version":"before","core_sha256":"fixture"}'),
              patch.object(d.companions, 'prepare') as prepare, patch.object(d.site, 'prepare'),
              patch.object(d, 'atomic'), patch.object(d, 'system', side_effect=system),
              patch.object(d, 'disconnected', return_value=True), patch.object(d, 'validate_completion'),
              patch.object(d, 'HOLD', self.folder / 'hold-absent'), patch.object(d, 'reserve'),
              patch.object(d, 'arm'), patch.object(d, 'release_hold'), patch.object(d, 'install') as install,
              patch.object(d, 'read_state', return_value=old), patch.object(d, 'quiesce', side_effect=pause),
              patch.object(d, 'journal') as journal, patch.object(d, 'report') as report):
            d.activate(self.folder, {'revision': 2, 'files': {}}, ['before'], [d.companions.NEW], False)
            prepare.assert_called_once()
            self.assertFalse(running)
            install.assert_not_called()
            journal.assert_called_with(old, 'ready')
            report.assert_called_with('waiting')

    def test_pause_beats_journal_even_after_reboot(self):
        for outcome in ('confirmed', 'waiting', 'recovered'):
            for enabled in (True, False):
                state = {'filen': True, 'running': [], 'previous_state': {'phase': 'ready'}}
                with (self.subTest(outcome=outcome, enabled=enabled),
                      patch.object(d, 'worker_ready', return_value=(321, 'b' * 32)) as ready,
                      patch.object(d, 'report') as report, patch.object(d, 'journal') as journal,
                      patch.object(d, 'release_hold'), patch.object(d, 'active', return_value=True),
                      patch.object(d, 'phase', return_value='inactive'),
                      patch.object(d, 'system') as system):
                    def control(*args, enabled=enabled):
                        if 'UnitFileState' in args:
                            return 'enabled' if enabled else 'disabled'
                        return 'success'
                    system.side_effect = control
                    d.finish(state, outcome, boot=True)
                    pending, stage = journal.call_args.args
                    self.assertEqual(stage, 'resuming')
                    system.assert_not_called()
                    d.resume(pending, False)
                    self.assertEqual(('start', d.FILEN) in [c.args for c in system.call_args_list], enabled)
                    report.assert_called_once_with(outcome)
                    self.assertEqual(ready.call_count, 2 if enabled and outcome == 'confirmed' else 0)

    def test_unknown_backup_setting_blocks_restart(self):
        for preference in ('', 'masked', 'indirect', 'enabled-runtime'):
            with (patch.object(d, 'system', return_value=preference) as system,
                  self.assertRaises(ValueError)):
                d.start_required(d.FILEN)
            self.assertFalse(any(c.args[0] == 'start' for c in system.call_args_list))

    def test_account_changes_exclude_recovery(self):
        import os
        from types import SimpleNamespace
        self.assertEqual(d.INSTALLER_LOCK, Path('/run/cloudstick-installer.lock'))
        name = self.folder / 'test.lock'
        actual = os.fstat

        def owner(fd):
            info = actual(fd)
            return SimpleNamespace(st_mode=info.st_mode, st_nlink=info.st_nlink, st_uid=0)

        with (patch.object(d, 'INSTALLER_LOCK', name), patch.object(d, 'trusted'),
              patch.object(d.os, 'fstat', owner), patch.object(d, 'resume') as resume,
              patch.object(d, 'read_state', return_value={'phase': 'resuming'})):
            with d.installer_lock(), self.assertRaises(BlockingIOError):
                d.cycle()
            resume.assert_not_called()
            d.cycle()
            resume.assert_called_once()
            with d.installer_lock(), name.open('rb') as other, self.assertRaises(BlockingIOError):
                d.fcntl.flock(other, d.fcntl.LOCK_EX | d.fcntl.LOCK_NB)
            name.chmod(0o644)
            with self.assertRaises(ValueError), d.installer_lock():
                self.fail()

    def test_guards_only_while_held(self):
        with (tempfile.TemporaryDirectory() as name, patch.object(d, 'UNITS', Path(name)),
              patch.object(d, 'ROOT', Path(name)), patch.object(d, 'HOLD', Path(name) / 'hold'),
              patch.object(d, 'trusted'), patch.object(d.os, 'fchmod', wraps=d.os.fchmod),
              patch.object(d, 'raw', side_effect=lambda p, *_: p.read_bytes()),
              patch.object(d, 'system', return_value='not-found')):
            original = d.gate(d.FILEN).with_name('90-radio.conf')
            original.parent.mkdir()
            original.write_text('fixture')
            d.reserve()
            d.arm()
            self.assertTrue(d.HOLD.exists())
            for unit in d.GUARDED:
                self.assertEqual(d.gate(unit).read_bytes(), d.gate_content(unit))
            d.release_hold({}, True)
            d.release_hold({}, False)
            self.assertEqual(original.read_text(), 'fixture')
            self.assertFalse(d.HOLD.exists())
            self.assertFalse(any(d.gate(unit).exists() for unit in d.GUARDED))

    def test_conflicting_rule_not_removed(self):
        with (tempfile.TemporaryDirectory() as name, patch.object(d, 'UNITS', Path(name)),
              patch.object(d, 'trusted'), patch.object(d, 'raw', side_effect=lambda p, *_: p.read_bytes())):
            guard = d.gate(d.FILEN)
            guard.parent.mkdir()
            guard.write_text('unrelated')
            with self.assertRaises(ValueError):
                d.reserve()
            with self.assertRaises(ValueError):
                d.release_hold({}, True)
            self.assertEqual(guard.read_text(), 'unrelated')


class MatchingVersions(unittest.TestCase):
    """A matching version must never bypass checks of the installed system."""

    def setUp(self):
        def mock(module, name, value=None):
            return self.enterContext(patch.object(module, name, return_value=value))

        kit = d.companions.KITS
        old, new = d.companions.OLD, d.companions.NEW
        files = {name: {'version': ver, 'sha256': sha} for name, (ver, sha) in d.private_bundle.PACKAGES.items()}
        self.offer = {'revision': 100, 'files': files}
        self.state = dict(phase='confirmed', kit={'before': kit[old], 'after': kit[new]}, **self.offer)
        self.enterContext(patch.object(r, 'KEY', Path(__file__)))
        mock(d.os.path, 'lexists', False)
        mock(d, 'raw', b'fixture')
        mock(d, 'fetch', b'fixture')
        mock(d.github_release, 'verified_plan', (self.offer, d.fetch))
        mock(d, 'read_state', self.state)
        mock(d, 'installed', [files[name]['version'] for name in r.NAMES[2:]])
        self.enterContext(patch.object(d, 'installer_lock'))
        self.files = mock(d, 'verify_packages')
        self.site = mock(d.site, 'verify')
        self.monitor = mock(d.companions, 'verify')
        self.saved = mock(d.companions, 'inventory', kit[old])
        self.receipt = mock(d, 'validate_completion')
        mock(d, 'verify_receipt')
        mock(d, 'system').side_effect = ['loaded', 'enabled'] * 4
        self.ready = mock(d, 'worker_ready')
        self.report = mock(d, 'report')
        for name in ('journal', 'install', 'command', 'activate'):
            mock(d, name).side_effect = AssertionError(name)

    def test_mixed_recovery_is_rejected_before_download(self):
        self.offer['files']['old-helper.deb']['sha256'] = '0' * 64
        with patch.object(d, 'installed', side_effect=AssertionError('unsupported offer')):
            d.cycle()
        self.report.assert_called_once_with('rejected')
        self.files.assert_not_called()

    def test_unqualified_desktop_is_rejected_before_download(self):
        self.offer['files']['new-desktop.deb']['version'] = '0.7.0~rc42.16~dev99'
        d.cycle()
        self.report.assert_called_once_with('rejected')
        self.files.assert_not_called()

    def test_repeat_and_new_offer_both_revalidate(self):
        for revision in (100, 101):
            self.offer['revision'] = revision
            d.cycle()
            self.report.assert_called_once_with('current')
            for check in (self.report, self.files, self.monitor, self.saved, self.receipt, self.ready):
                check.assert_called_once()
                check.reset_mock()

    def test_version_only_install_is_blocked(self):
        for changes in ({'phase': 'ready'}, {'kit': None}, {'files': {}}):
            with self.subTest(changes=changes), patch.dict(self.state, changes):
                d.cycle()
                self.report.assert_called_once_with('blocked')
                self.report.reset_mock()
        self.ready.assert_not_called()

    def test_incomplete_install_is_blocked(self):
        for name, check in [('package', self.files), ('monitor', self.monitor), ('slot', self.saved),
                            ('completion', self.receipt), ('worker', self.ready)]:
            with self.subTest(name=name):
                check.reset_mock()
                check.side_effect = ValueError(name)
                d.cycle()
                check.assert_called_once()
                self.report.assert_called_once_with('blocked')
                self.report.reset_mock()
                check.side_effect = None


class ReadyWorker(unittest.TestCase):
    first = (123, 'a' * 32)

    def peer(self):
        sock = self.enterContext(patch.object(d.socket, 'socket'))
        peer = sock.return_value.__enter__.return_value
        peer.getsockopt.return_value = d.struct.pack('3i', 123, 1000, 1000)
        peer.recv.return_value = b'R'
        return peer

    def test_instance_fields(self):
        info = ['UnitFileState=enabled', 'ActiveState=active', 'SubState=running', 'MainPID=123',
                'InvocationID=' + self.first[1]]
        with patch.object(d, 'system', return_value='\n'.join(info)):
            self.assertEqual(d.worker_identity(), self.first)
        for i, value in enumerate(('disabled', 'activating', 'auto-restart', '0', '0' * 32)):
            changed = info.copy()
            changed[i] = info[i].split('=')[0] + '=' + value
            with (self.subTest(value=value), patch.object(d, 'system', return_value='\n'.join(changed)),
                  self.assertRaises(ValueError)):
                d.worker_identity()

    def test_delay_then_ready(self):
        peer = self.peer()
        peer.connect.side_effect = [ConnectionRefusedError(), None]
        with patch.object(d, 'worker_identity', return_value=self.first), patch.object(d.time, 'sleep'):
            self.assertEqual(d.worker_ready(), self.first)
        peer.connect.assert_called_with('\0cloudstick-ready-' + self.first[1] + '-123')

    def test_no_ready_signal(self):
        peer = self.peer()
        peer.connect.side_effect = ConnectionRefusedError()
        with (patch.object(d, 'worker_identity', return_value=self.first),
              patch.object(d.time, 'monotonic', side_effect=[10, 56]), self.assertRaises(OSError)):
            d.worker_ready()
        peer.recv.assert_not_called()

    def test_wrong_instance_or_missing_reply(self):
        peer = self.peer()
        for pid, uid, response in ((124, 1000, b'R'), (123, 1001, b'R'), (123, 1000, b'')):
            peer.getsockopt.return_value = d.struct.pack('3i', pid, uid, 1000)
            peer.recv.return_value = response
            with (self.subTest(pid=pid, uid=uid, response=response),
                  patch.object(d, 'worker_identity', return_value=self.first), self.assertRaises(ValueError)):
                d.worker_ready()

    def test_identity_changes_during_proof(self):
        self.peer()
        with (patch.object(d, 'worker_identity', side_effect=[self.first, (123, 'b' * 32)]),
              self.assertRaises(ValueError)):
            d.worker_ready()

    def test_second_check_never_waits_for_replacement(self):
        peer = self.peer()
        with (patch.object(d, 'worker_identity', return_value=(124, 'b' * 32)), self.assertRaises(ValueError)):
            d.worker_ready(self.first)
        peer.connect.assert_not_called()

    def test_failure_during_collection(self):
        self.peer()
        for after in ('failed', 'activating', 'replacement', 'same'):
            with self.subTest(after=after):
                self.check_collection(after)

    def check_collection(self, after):
        states = {d.FILEN: 'inactive', d.OBSERVE: 'active'}
        invocation = self.first[1]
        def control(op, unit, *args):
            nonlocal invocation
            if op == 'start':
                if unit == d.COLLECT:
                    if after in ('failed', 'activating'):
                        states[d.FILEN] = after
                    elif after == 'replacement':
                        invocation = 'b' * 32
                else:
                    states[unit] = 'active'
                return ''
            if args[1] == 'Result':
                return 'success'
            if args[1] == 'UnitFileState':
                return 'enabled'
            if args[1] == 'ActiveState':
                return states[unit]
            return ('UnitFileState=enabled\nSubState=running\nMainPID=123\nActiveState=' +
                    states[unit] + '\nInvocationID=' + invocation)
        with (patch.object(d, 'release_hold'), patch.object(d, 'system', side_effect=control),
              patch.object(d, 'report') as report, patch.object(d, 'journal') as journal,
              patch.object(d, 'install') as install):
            d.resume({'outcome': 'confirmed', 'filen': True, 'running': []}, False)
            install.assert_not_called()
            report.assert_called_once_with('confirmed' if after == 'same' else 'recovery-required')
            self.assertEqual(journal.call_args.args[1], 'confirmed' if after == 'same' else 'resuming')
    def test_restored_dev18_must_reopen_queue_before_success(self):
        state = {'outcome': 'recovered', 'kit': {}, 'filen': True, 'running': []}
        with (patch.object(d.companions, 'verify') as verify, patch.object(d, 'validate_completion'),
              patch.object(d, 'verify_receipt'),
              patch.object(d, 'release_hold'), patch.object(d, 'start_required', return_value=True),
              patch.object(d, 'worker_ready', side_effect=ValueError) as ready,
              patch.object(d, 'journal') as journal, patch.object(d, 'report') as report):
            for count, next_phase in ((0, 'resuming'), (1, 'attention')):
                d.resume(dict(state, failures=count), False)
                self.assertEqual(verify.call_args.args[1], d.companions.OLD)
                ready.assert_called_once_with()
                ready.reset_mock()
                journal.assert_called_with(dict(state, failures=count + 1), next_phase)
                report.assert_called_once_with('recovery-required')
                report.reset_mock()

    def test_recovery_does_not_require_new_protocol(self):
        with (patch.object(d, 'release_hold'), patch.object(d, 'system', return_value='enabled'),
              patch.object(d, 'phase', return_value='active'), patch.object(d, 'active', return_value=True),
              patch.object(d, 'worker_ready') as ready, patch.object(d, 'journal'), patch.object(d, 'report') as report):
            d.resume({'outcome': 'recovered', 'filen': True, 'running': []}, False)
            ready.assert_not_called()
            report.assert_called_once_with('recovered')
