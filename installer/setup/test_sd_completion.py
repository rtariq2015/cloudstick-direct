"""Synthetic Manager and privileged account checks. No services or remote access."""
import json
import os
import stat
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.append(str(Path(__file__).resolve().parents[1] / 'manager'))
import card_completion as card
import privileged_helper as helper
import sd_firstboot as first
import setup_diagnostics as manager


class CompletionTests(unittest.TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.tree = first.Tree(str(self.base), lambda: None, owner=os.getuid())
        self.addCleanup(self.tree.close)
        first.claim_once(self.tree, 'fixture')
        self.claim = self.base / first.STATE / 'FIRSTBOOT_CLAIMED.json'
        self.old = self.claim.read_bytes()
        self.image = self.base / 'piusb.img'
        self.image.write_bytes(b'unchanged')
        self.status = first.FirstbootStatus(self.tree)
        for stage in first.STATUS_STAGES[:-1]:
            self.status.publish(stage)
        self.version = card.FRESH_RUNTIME
        self.card_file = self.base / 'usr/share/cloudstick-card/manager.manifest.json'
        self.card_file.parent.mkdir(parents=True)
        self.card_file.write_text(json.dumps({'product': 'cloudstick-installer', 'version': self.version,
                                              'filename': f'cloudstick-installer_{self.version}_all.deb'}))
        self.plan = {'schema': 3, 'release': first.FRESH_RELEASE, 'helper': {'release': {'version': self.version}}}
        self.receipt = self.base / 'var/lib/cloudstick-public-status/installation.json'
        self.phase = self.base / first.FIRSTBOOT_STATUS / 'status.json'
        self.marker = self.phase.with_name('setup-complete')
        self.service = 'LoadState=loaded\nActiveState=inactive\nResult=success'
        self.enterContext(patch.object(helper, 'CARD_PATHS', (self.claim.parent,)))
        self.enterContext(patch.object(helper.subprocess, 'run', side_effect=self.run_command))
        self.assertIn(Path(card.__file__).read_text(), manager.PROBE)

        class FixturePath(type(self.base)):
            def lstat(path):
                if path.name in ('ssh-pending', 'guardian-pending'):
                    return Path(path).lstat()
                if path == self.marker:
                    return SimpleNamespace(st_mode=self.marker.lstat().st_mode, st_uid=0)
                return SimpleNamespace(st_mode=stat.S_IFDIR | 0o755, st_uid=0)

        def fstat(fd):
            info = os.fstat(fd)
            return SimpleNamespace(st_mode=info.st_mode, st_uid=0, st_gid=0, st_size=info.st_size,
                                   st_nlink=info.st_nlink)

        self.enterContext(patch.object(card, 'Path', lambda path: FixturePath(self.base / path.lstrip('/'))))
        self.enterContext(patch.object(card, 'os', SimpleNamespace(
            open=os.open, fdopen=os.fdopen, fstat=fstat, O_RDONLY=os.O_RDONLY,
            O_NOFOLLOW=os.O_NOFOLLOW, O_NONBLOCK=os.O_NONBLOCK)))

    def run_command(self, args, **kwargs):
        if args[0] == '/usr/bin/dpkg-query':
            return SimpleNamespace(stdout=self.version)
        self.assertEqual(args[0:2], ['/usr/bin/systemctl', 'show'])
        return SimpleNamespace(stdout=self.service)

    def finish(self):
        first.finish_setup(self.tree, self.plan, self.version, self.status)

    def verify(self, expected=False):
        receipt = card.installation_receipt(self.version)
        phase = card.first_boot_status(receipt, lambda args: self.run_command(args).stdout)
        report = {'first_boot': phase, 'installation': receipt, 'installer_version': self.version}
        self.assertEqual(manager.installation_stage(report)['canContinue'], expected, report)
        def guard():
            helper.require_completed_local_installation(None, lambda _: {'stage':'commission','state':'COMPLETED'})
        if expected:
            guard()
        else:
            with self.assertRaises(helper.InstallationBlocked):
                guard()
        self.assertEqual(self.claim.read_bytes(), self.old)
        self.assertEqual(self.image.read_bytes(), b'unchanged')

    def read_stage(self, active='active', old_boot=False):
        boot = self.base / 'proc/sys/kernel/random/boot_id'
        boot.parent.mkdir(parents=True, exist_ok=True)
        boot.write_text('earlier' if old_boot else self.status.boot_id)
        self.service = f'LoadState=loaded\nActiveState={active}\nResult=success'
        self.verify()
        return card.first_boot_status('unavailable', lambda _: self.service)

    def test_exec_progress_and_waiting_use_published_records(self):
        self.phase.unlink()
        self.phase.parent.rmdir()
        self.status = first.FirstbootStatus(self.tree)
        for phase in first.STATUS_STAGES[:-1]:
            self.status.publish(phase)
            for active in ('activating', 'active'):
                self.assertEqual(self.read_stage(active), phase)
            for stopped in ('failed', 'inactive'):
                self.assertEqual(self.read_stage(stopped), 'recovery-required')
            self.assertEqual(self.read_stage(old_boot=True), 'recovery-required')
            if phase != 'commissioning':
                self.status.waiting(True)
                self.assertEqual(self.read_stage(), 'waiting-packages')
                self.assertEqual(self.read_stage(old_boot=True), 'recovery-required')
                self.status.waiting(False)
                self.assertEqual(self.read_stage(), phase)

    def test_recovery_reasons_persist_without_authorizing_accounts(self):
        for reason in ('package-busy', 'package-error', 'ssh-error', 'ssh-unconfirmed'):
            self.status._save('recovery-required', reason=reason)
            self.assertEqual(self.read_stage('failed'), reason)
            self.assertEqual(self.read_stage('inactive', old_boot=True), reason)

    def test_invalid_optional_fields_remain_blocked(self):
        base = json.loads(self.phase.read_text())
        for extra in ({'unknown': True}, {'waiting_packages': 1}, {'waiting_packages': False},
                      {'reason': 'package-error'}, {'phase': 'commissioning', 'waiting_packages': True},
                      {'phase': 'recovery-required', 'reason': 'other'},
                      {'phase': 'completed', 'waiting_packages': True},
                      {'phase': 'recovery-required', 'reason': 'package-busy', 'waiting_packages': True}):
            self.phase.write_text(json.dumps({**base, **extra}))
            self.assertEqual(self.read_stage(), 'unavailable')

    def test_failure_after_publication_and_restart(self):
        real = os.mkdir
        def fail(name, *args, **kwargs):
            if name == 'setup-complete':
                raise OSError('interrupt')
            return real(name, *args, **kwargs)
        with patch.object(os, 'mkdir', fail), self.assertRaisesRegex(OSError, 'interrupt'):
            self.finish()
        self.assertEqual(json.loads(self.phase.read_text())['phase'], 'completed')
        self.service = 'LoadState=loaded\nActiveState=failed\nResult=exit-code'
        self.verify()
        self.service = 'LoadState=loaded\nActiveState=inactive\nResult=success'
        self.verify()

    def test_pending_ssh_before_and_after_receipt(self):
        pending = self.phase.with_name('ssh-pending')
        pending.write_bytes(b'stopped-disabled\n')
        self.assertEqual(self.read_stage(), 'account-runtime')
        def check(state):
            receipt = card.installation_receipt(self.version)
            self.verify()
            self.assertEqual(card.first_boot_status(receipt, lambda _: self.service), state)
        first.write_completion_receipt(self.tree, self.plan, self.version)
        check('account-runtime')
        self.status.publish('completed')
        check('account-runtime')
        self.marker.mkdir(mode=0o755)
        check('account-runtime')
        for state in ('inactive', 'failed', 'deactivating'):
            self.read_stage(state)
            check('ssh-unconfirmed')
        self.read_stage(old_boot=True)
        check('ssh-unconfirmed')
        self.read_stage()
        pending.unlink()
        self.verify(True)

    def test_final_sync_precedes_ssh_cleanup_and_guardian(self):
        import test_sd_guardian
        timers = test_sd_guardian.GuardianStartup()
        timers.setUp()
        self.addCleanup(timers.doCleanups)
        (self.base / 'run').mkdir()

        def ssh(*args):
            if args[0] == 'show':
                return ('Job=\nLoadState=loaded\nActiveState=active\nUnitFileState=disabled\n'
                        'FragmentPath=/' + first.SSH_FRAGMENT + '\nDropInPaths=\nNeedDaemonReload=no')
            return 'active' if args[0] == 'is-active' else 'enabled'

        def units(root, timeout=30):
            return ssh if timeout == 120 else timers.control

        actual = os.fsync

        def fail(fd):
            if self.marker.is_dir() and os.path.samestat(os.fstat(fd), self.marker.parent.stat()):
                raise OSError('simulated SD write confirmation failure')
            actual(fd)

        with (patch.object(first, 'unit_control', units), patch.object(first, 'stock_ssh', return_value=True),
              patch.object(os, 'fsync', fail), patch.object(first, 'end_ssh') as cleanup):
            with (self.assertRaises(first.SetupSyncPending), first.guardian_startup(self.tree, self.plan),
                  first.ssh_startup(self.tree, self.plan, True)):
                self.finish()
            for routine in (first.recover_ssh, first.reconcile_guardian):
                with self.assertRaises(OSError):
                    routine(self.tree)
            cleanup.assert_not_called()
            for name in (first.GUARDIAN_PENDING, first.SSH_PENDING, first.SSH_GUARD):
                self.assertTrue((self.base / name).is_file())
            self.assertTrue(all(cmd[0] == 'show' for cmd in timers.calls))
            self.verify(False)
        with patch.object(first, 'end_ssh', side_effect=OSError), self.assertRaises(OSError):
            first.recover_ssh(self.tree)
        first.reconcile_guardian(self.tree)
        self.verify(False)
        first.recover_ssh(self.tree)
        first.reconcile_guardian(self.tree)
        self.assertEqual(timers.calls.count(('start', timers.timer)), 1)
        self.verify(True)

    def test_cleanup_errors_leave_guardian_enabled(self):
        import test_sd_guardian
        for name in (first.SSH_GUARD, first.SSH_PENDING):
            case = CompletionTests()
            case.setUp()
            timers = test_sd_guardian.GuardianStartup()
            timers.setUp()
            try:
                (case.base / 'run').mkdir()
                def ssh(*args):
                    if args[0] == 'show':
                        return ('Job=\nLoadState=loaded\nActiveState=active\nUnitFileState=disabled\n'
                                'FragmentPath=/' + first.SSH_FRAGMENT + '\nDropInPaths=\nNeedDaemonReload=no')
                    return 'active' if args[0] == 'is-active' else 'enabled'
                original = first.remove_owned
                def interrupt(root, path, expected, name=name, original=original):
                    if path == name:
                        raise OSError('simulated cleanup failure')
                    original(root, path, expected)
                def units(root, timeout=30, timers=timers):
                    return ssh if timeout == 120 else timers.control
                with (patch.object(first, 'unit_control', units), patch.object(first, 'stock_ssh', return_value=True),
                      patch.object(first, 'remove_owned', interrupt), self.assertRaises(first.SSHCleanupPending),
                      first.guardian_startup(case.tree, case.plan), first.ssh_startup(case.tree, case.plan, True)):
                    case.finish()
                self.assertNotIn(('disable', '--now', timers.timer), timers.calls)
                self.assertTrue(case.marker.is_dir())
                case.verify(False)
                first.recover_ssh(case.tree)
                first.recover_ssh(case.tree)
                case.verify(True)
            finally:
                timers.doCleanups()
                case.doCleanups()

    def test_guardian_pending_locks_accounts_until_reconciled(self):
        self.finish()
        pending = self.phase.with_name('guardian-pending')
        pending.write_bytes(first.GUARDIAN_INTENT)
        self.verify()
        self.service = 'LoadState=loaded\nActiveState=active\nResult=success'
        self.verify()
        self.service = 'LoadState=loaded\nActiveState=inactive\nResult=success'
        pending.unlink()
        self.verify(True)

    def test_receipt_alone(self):
        first.write_completion_receipt(self.tree, self.plan, self.version)
        self.phase.unlink()
        self.verify()

    def test_missing_receipt(self):
        self.finish()
        self.receipt.unlink()
        self.verify()

    def test_restart_then_conflict(self):
        self.finish()
        self.verify(True)
        data = json.loads(self.phase.read_text())
        data['boot'] = '00000000-0000-0000-0000-000000000001'
        self.phase.write_text(json.dumps(data))
        self.verify(True)
        data['phase'] = 'recovery-required'
        self.phase.write_text(json.dumps(data))
        self.verify()

    def test_unsafe_marker(self):
        self.finish()
        self.marker.chmod(0o777)
        self.verify()
        self.marker.rmdir()
        self.marker.symlink_to(self.phase.parent)
        self.verify()

    def test_fresh_requires_current_manifest_and_core(self):
        self.finish()
        self.assertEqual(card.installation_receipt(self.version), 'recorded')
        self.assertEqual(card.installation_receipt(card.BRIDGE_RUNTIME), 'unavailable')
        self.card_file.unlink()
        self.assertEqual(card.installation_receipt(self.version), 'unavailable')

    def test_previous_runtime_still_requires_its_own_card(self):
        self.finish()
        receipt = dict(json.loads(self.receipt.read_bytes()), account_runtime_version=card.PREVIOUS_RUNTIME)
        self.receipt.write_text(json.dumps(receipt))
        self.assertEqual(card.installation_receipt(card.PREVIOUS_RUNTIME), 'unavailable')
        self.card_file.write_text(json.dumps({'product': 'cloudstick-installer', 'version': card.PREVIOUS_RUNTIME,
                                             'filename': f'cloudstick-installer_{card.PREVIOUS_RUNTIME}_all.deb'}))
        self.receipt.write_text(json.dumps(dict(receipt, core_sha256=card.FRESH_CORE)))
        self.assertEqual(card.installation_receipt(card.PREVIOUS_RUNTIME), 'unavailable')
        for core in (card.BRIDGE_CORE, card.PREVIOUS_CORE):
            self.receipt.write_text(json.dumps(dict(receipt, core_sha256=core)))
            self.assertEqual(card.installation_receipt(card.PREVIOUS_RUNTIME), 'recorded')
            self.assertEqual(card.installation_receipt(card.FRESH_RUNTIME), 'unavailable')

    def test_both_dev18_starting_identities_remain_readable(self):
        self.finish()
        manifest = json.loads(self.card_file.read_bytes())
        receipt = json.loads(self.receipt.read_bytes())
        for version in (card.DEV18_RUNTIME, card.FRESH_RUNTIME):
            self.card_file.write_text(json.dumps(dict(manifest, version=version,
                                                      filename=f'cloudstick-installer_{version}_all.deb')))
            for core in (card.FRESH_CORE, card.BRIDGE_CORE):
                self.receipt.write_text(json.dumps(dict(receipt, core_sha256=core, account_runtime_version=version)))
                self.assertEqual(card.installation_receipt(version), 'recorded')
            self.receipt.write_text(json.dumps(dict(receipt, core_sha256=card.PREVIOUS_CORE,
                                                    account_runtime_version=version)))
            self.assertEqual(card.installation_receipt(version), 'unavailable')

    def test_new_runtime_accepts_original_core_only_with_current_card(self):
        self.finish()
        receipt = dict(json.loads(self.receipt.read_bytes()), core_sha256=card.BRIDGE_CORE)
        self.receipt.write_text(json.dumps(receipt))
        self.assertEqual(card.installation_receipt(card.FRESH_RUNTIME), 'recorded')
        self.assertEqual(json.loads(self.receipt.read_bytes()), receipt)
        self.receipt.write_text(json.dumps(dict(receipt, core_sha256=card.PREVIOUS_CORE)))
        self.assertEqual(card.installation_receipt(card.FRESH_RUNTIME), 'unavailable')
        self.receipt.write_text(json.dumps(dict(receipt, core_sha256='0' * 64)))
        self.assertEqual(card.installation_receipt(card.FRESH_RUNTIME), 'unavailable')
        self.receipt.write_text(json.dumps(receipt))
        self.card_file.write_text(json.dumps(dict(json.loads(self.card_file.read_bytes()),
                                                  version=card.BRIDGE_RUNTIME)))
        self.assertEqual(card.installation_receipt(card.FRESH_RUNTIME), 'unavailable')

    def legacy_receipt(self):
        self.finish()
        self.card_file.unlink()
        self.version = '0.7.1~rc42.15'
        old = dict(json.loads(self.receipt.read_bytes()), core_sha256=card.BRIDGE_CORE,
                   account_runtime_version=self.version)
        self.receipt.write_text(json.dumps(old))

    def test_bridge_requires_matching_card_and_core(self):
        self.legacy_receipt()
        baseline = json.loads(self.receipt.read_bytes())
        self.assertEqual(baseline['core_sha256'], card.BRIDGE_CORE)
        runtime = card.BRIDGE_RUNTIME
        data = dict(baseline, account_runtime_version=runtime)
        self.receipt.write_text(json.dumps(data))
        def check():
            return card.installation_receipt(runtime)
        self.assertEqual(check(), 'unavailable')
        path = self.base / 'usr/share/cloudstick-card/manager.manifest.json'
        path.parent.mkdir(parents=True, exist_ok=True)
        manifest = {'product': 'cloudstick-installer', 'version': runtime,
                    'filename': f'cloudstick-installer_{runtime}_all.deb'}
        path.write_text(json.dumps(dict(manifest, version=self.version)))
        self.assertEqual(check(), 'unavailable')
        path.write_text(json.dumps(manifest))
        self.assertEqual(check(), 'recorded')
        self.assertEqual(card.installation_receipt(self.version), 'version-mismatch')
        self.receipt.write_text(json.dumps(dict(data, core_sha256='0' * 64)))
        self.assertEqual(check(), 'unavailable')
        self.receipt.write_text(json.dumps(dict(data, core_sha256=
            'b7eed55464a505b1ca70d34a133d16c5efe55554c113a69371aa6f7af5f1d303')))
        self.assertEqual(check(), 'unavailable')

    def test_bridge_preserves_old_receipt_and_rejects_unqualified_versions(self):
        self.legacy_receipt()
        original = self.receipt.read_bytes()
        self.assertEqual(card.installation_receipt(self.version), 'recorded')
        for version in ('0.7.1~rc42.16~dev6', '0.7.1~rc42.16~dev7', '0.7.1~rc42.16~dev8', '0.7.1~rc42.16~dev9', '0.7.1~rc42.16~dev11', ''):
            self.assertEqual(card.installation_receipt(version), 'unavailable')
        self.assertEqual(original, self.receipt.read_bytes())

    def test_bridge_rejects_untrusted_manifest(self):
        self.legacy_receipt()
        data = dict(json.loads(self.receipt.read_bytes()), account_runtime_version=card.BRIDGE_RUNTIME)
        self.receipt.write_text(json.dumps(data))
        path = self.base / 'usr/share/cloudstick-card/manager.manifest.json'
        path.parent.mkdir(parents=True, exist_ok=True)
        path.symlink_to(self.receipt)
        self.assertEqual(card.installation_receipt(card.BRIDGE_RUNTIME), 'unavailable')
        path.unlink()
        path.write_bytes(b' ' * 2049)
        self.assertEqual(card.installation_receipt(card.BRIDGE_RUNTIME), 'unavailable')

    def test_wrong_core_or_version(self):
        self.finish()
        data = json.loads(self.receipt.read_text())
        self.receipt.write_text(json.dumps({**data, 'core_sha256':'0'*64}))
        self.verify()
        self.receipt.write_text(json.dumps({**data, 'account_runtime_version':'other'}))
        self.verify()

    def test_non_card_preserves_legacy_checks(self):
        with patch.object(helper, 'CARD_PATHS', (self.base / 'missing',)):
            helper.require_card_completion()
            helper.subprocess.run.assert_not_called()
            with self.assertRaises(helper.InstallationBlocked):
                helper.require_completed_local_installation(None, lambda _: {})

    def test_account_dispatch_stops_before_effects(self):
        operations = ('configure-filen', 'authenticate-filen', 'authenticate-filen-ssh',
                      'activate-filen', 'activate-filen-ssh', 'activate-funnel', 'activate-funnel-ssh',
                      'activate-funnel-gui-ssh', 'authenticate-tailscale-ssh', 'authenticate-tailscale-gui-ssh',
                      'guide-filen', 'guide-check', 'guide-sample', 'guide-private', 'guide-website',
                      'prepare-filen-folder-ssh')
        self.finish()
        self.marker.rmdir()
        with (patch.object(helper, 'sys', wraps=sys) as runtime,
              patch.object(helper, 'os', wraps=os) as system,
              patch.object(helper, 'verify_trusted_tree'), patch.object(helper, 'check_metadata'),
              patch.object(helper.fcntl, 'flock')):
            runtime.flags.isolated = 1
            runtime.stdin.isatty.return_value = True
            system.geteuid.return_value = 0
            system.environ = {'PKEXEC_UID':'1000'}
            system.open.return_value = 99
            system.fstat.return_value = SimpleNamespace(st_mode=0o100600, st_nlink=1)
            system.close.return_value = None
            for desktop in (False, True):
                for action in (('guide-filen','guide-private') if desktop else operations):
                    with (self.subTest(action=action, desktop=desktop),
                          self.assertRaisesRegex(helper.InstallationBlocked, 'Prepared card setup incomplete')):
                        helper.execute(action, '/Fixture' if action == 'configure-filen' else None,
                                       desktop=desktop)
        self.verify()
