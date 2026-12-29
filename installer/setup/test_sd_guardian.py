"""Synthetic fresh-card startup and failure handling."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import sd_firstboot as first


class GuardianStartup(unittest.TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.root = first.Tree(str(self.base), lambda: None, owner=os.getuid())
        self.addCleanup(self.root.close)
        first.claim_once(self.root, 'guardian-test')
        self.marker = self.base / first.FIRSTBOOT_STATUS / 'setup-complete'
        self.marker.parent.mkdir(parents=True, exist_ok=True)
        self.pending = self.base / first.GUARDIAN_PENDING
        self.plan = {'schema': 3, 'release': first.FRESH_RELEASE}
        self.timer = 'cloudstick-guardian.timer'
        self.calls = []
        self.answer = 'active'
        self.enterContext(patch.object(first, 'unit_control', return_value=self.control))

    def control(self, *args):
        self.calls.append(args)
        unit = args[-1]
        if args[0] == 'show':
            prefix = '/etc/systemd/system/' + unit
            drops = '' if unit == self.timer else ' '.join(prefix + '.d/' + item for item in
                                                          ('90-radio.conf', 'recovery.conf', 'wifi-timeout.conf'))
            state = 'disabled' if unit == self.timer else 'static'
            return (f'FragmentPath={prefix}\nDropInPaths={drops}\nLoadState=loaded\n'
                    f'ActiveState=inactive\nUnitFileState={state}')
        return self.answer if args[0] == 'is-active' else 'enabled'

    def test_timer_only(self):
        with first.guardian_startup(self.root, self.plan):
            self.assertEqual(self.pending.read_bytes(), first.GUARDIAN_INTENT)
            self.assertTrue(all(cmd[0] == 'show' for cmd in self.calls))
            self.marker.mkdir()
        self.assertEqual(self.calls[4:], [('--no-reload', 'enable', self.timer),
                         ('is-enabled', self.timer), ('start', self.timer), ('is-active', self.timer)])
        self.assertFalse(self.pending.exists())
        self.assertTrue((self.base / first.GUARDIAN_ENABLED).is_file())

    def test_recover_interrupted_before_commit(self):
        self.pending.write_bytes(first.GUARDIAN_INTENT)
        first.reconcile_guardian(self.root)
        first.reconcile_guardian(self.root)
        self.assertFalse(self.calls)
        self.assertFalse(self.pending.exists())

    def test_recover_interrupted_after_commit(self):
        self.pending.write_bytes(first.GUARDIAN_INTENT)
        self.marker.mkdir()
        first.reconcile_guardian(self.root)
        self.assertIn(('start', self.timer), self.calls)
        self.assertFalse(self.pending.exists())
        self.calls.clear()
        self.pending.write_bytes(first.GUARDIAN_INTENT)
        first.reconcile_guardian(self.root)
        self.assertFalse(self.calls)
        self.assertFalse(self.pending.exists())

    def test_damaged_intent_never_activates(self):
        self.pending.write_bytes(b'unknown')
        self.marker.mkdir()
        with self.assertRaises(RuntimeError):
            first.reconcile_guardian(self.root)
        self.assertFalse(self.calls)
        self.assertTrue(self.pending.exists())

    def test_legacy_unchanged(self):
        for plan in [{'schema': 2}, {'schema': 3, 'release': {}}]:
            with first.guardian_startup(self.root, plan):
                pass
        self.assertFalse(self.calls)

    def test_unexpected_unit_stops_before_enable(self):
        for bad in ('enabled', 'unexpected.conf'):
            def altered(*args, value=bad):
                reply = self.control(*args)
                return reply.replace('disabled', value) if value == 'enabled' else reply.replace('DropInPaths=\n', 'DropInPaths=x\n')
            with patch.object(first, 'unit_control', return_value=altered), self.assertRaises(RuntimeError), \
                    first.guardian_startup(self.root, self.plan):
                self.fail()
        self.assertTrue(all(item[0] == 'show' for item in self.calls))

    def test_inactive_timer_holds_intent_then_recovers(self):
        self.answer = 'inactive'
        with self.assertRaises(RuntimeError), first.guardian_startup(self.root, self.plan):
            self.marker.mkdir()
        self.assertTrue(self.pending.exists())
        self.assertFalse((self.base / first.GUARDIAN_ENABLED).exists())
        self.answer = 'active'
        first.reconcile_guardian(self.root)
        self.assertFalse(self.pending.exists())

    def test_completion_failure_leaves_timer_untouched(self):
        with self.assertRaises(OSError), first.guardian_startup(self.root, self.plan):
            raise OSError
        self.assertTrue(all(cmd[0] == 'show' for cmd in self.calls))
        self.assertFalse(self.pending.exists())


class SshStartup(unittest.TestCase):
    def setUp(self):
        self.root = Mock()
        self.plan = {'schema': 3, 'release': first.FRESH_RELEASE}
        self.enterContext(patch.object(first, 'begin_ssh'))
        self.enterContext(patch.object(first, 'end_ssh'))
        self.control = Mock()
        self.enterContext(patch.object(first, 'unit_control', return_value=self.control))
        self.enterContext(patch.object(first.Path, 'exists', return_value=False))

        self.root.read.return_value = (b'stock', None)
        self.enterContext(patch.object(first, 'SSH_SHA256', first.hashlib.sha256(b'stock').hexdigest()))
        self.fields = 'FragmentPath=/' + first.SSH_FRAGMENT + '\nDropInPaths=\nNeedDaemonReload=no'

    def test_preserve_custom_service(self):
        for fields, raw in [(self.fields.replace('/usr/lib/', '/etc/'), b'stock'),
                            (self.fields.replace('Paths=', 'Paths=override.conf'), b'stock'),
                            (self.fields.replace('Reload=no', 'Reload=yes'), b'stock'),
                            (self.fields, b'modified'), ('', b'stock')]:
            self.control.reset_mock()
            self.root.read.return_value = (raw, None)
            self.control.return_value = 'LoadState=loaded\nActiveState=inactive\nUnitFileState=disabled\n' + fields
            with first.ssh_startup(self.root, self.plan, True):
                pass
            self.assertEqual([c.args[0] for c in self.control.call_args_list], ['show'])

    def test_timeout_is_attributed_to_the_operation_that_failed(self):
        error = first.subprocess.TimeoutExpired('synthetic', 120)
        self.assertEqual(first.recovery_reason(error, 'ssh'), 'ssh-error')
        self.assertEqual(first.recovery_reason(error, 'packages'), 'package-error')
        self.assertIsNone(first.recovery_reason(error, None))
        self.assertEqual(first.recovery_reason(first.SSHRecoveryRequired(), None), 'ssh-unconfirmed')

    def initial(self, active):
        return f'Job=\nLoadState=loaded\nActiveState={active}\nUnitFileState=disabled\n{self.fields}'

    def test_default_and_rollback(self):
        for active in ['inactive', 'active']:
            self.control.reset_mock()
            self.root.new.reset_mock()
            running = active == 'active'
            initial = self.initial(active)
            enabled = initial.replace('disabled', 'enabled')
            start = [] if running else [enabled, None]
            cleanup = [None] if running else [enabled, None, None, initial]
            self.control.side_effect = [initial, None, 'enabled', *start, 'active', *cleanup]
            with patch.object(first, 'require_ssh_port_free') as free, self.assertRaises(OSError), \
                    first.ssh_startup(self.root, self.plan, True):
                self.assertEqual(self.root.new.call_count, 1 if running else 2)
                raise OSError
            calls = [item.args for item in self.control.call_args_list]
            self.assertEqual(free.call_count, 0 if running else 3)
            self.assertEqual(calls[1], ('--no-reload', 'enable', 'ssh.service') if running
                             else ('enable', 'ssh.service'))
            self.assertEqual(('start', 'ssh.service') in calls, not running)
            if running:
                self.assertEqual(calls[-1], ('--no-reload', 'disable', 'ssh.service'))
                self.assertNotIn(('stop', 'ssh.service'), calls)
            else:
                self.assertEqual(calls[-3:-1], [('stop', 'ssh.service'), ('disable', 'ssh.service')])

    def test_accepted_start_timeout_reconciles_running_and_queued_jobs(self):
        for timing in ('immediate', 'delayed'):
            with self.subTest(timing=timing):
                self.check_start_timeout(timing)

    def check_start_timeout(self, timing):
        state = {'active': False, 'pending': False, 'enabled': False}

        def command(*args):
            if args[0] == 'show':
                fields = self.initial('active' if state['active'] else 'inactive')
                if state['enabled']:
                    fields = fields.replace('disabled', 'enabled')
                return fields.replace('Job=', 'Job=42') if state['pending'] else fields
            if args[0] == 'enable':
                state['enabled'] = True
            elif args[0] == 'is-enabled':
                return 'enabled'
            elif args[0] == 'start':
                state['active'] = timing == 'immediate'
                state['pending'] = not state['active']
                raise first.subprocess.TimeoutExpired('synthetic', 120)
            elif args[0] == 'stop':
                state.update(active=False, pending=False)
            elif args[0] == 'disable':
                state['enabled'] = False
            else:
                self.fail(args)
        self.control.side_effect = command
        with patch.object(first, 'require_ssh_port_free'), self.assertRaises(first.subprocess.TimeoutExpired), \
                first.ssh_startup(self.root, self.plan, True):
            self.fail()
        self.assertFalse(any(state.values()))
        self.assertIn('SSH_START_REQUESTED', self.root.new.call_args.args[0])

    def test_unconfirmed_rollback_is_explicit(self):
        inactive = self.initial('inactive')
        enabled = inactive.replace('disabled', 'enabled')
        for bad in [self.initial('active'), inactive.replace('Job=', 'Job=42'), enabled]:
            self.control.side_effect = [inactive, None, 'enabled', enabled,
                                        first.subprocess.TimeoutExpired('synthetic', 120),
                                        enabled, None, None, bad]
            with patch.object(first, 'require_ssh_port_free'), self.assertRaises(first.SSHRecoveryRequired), \
                    first.ssh_startup(self.root, self.plan, True):
                self.fail()
            self.assertIn('SSH_ROLLBACK_UNCONFIRMED', self.root.new.call_args.args[0])

    def test_do_not_stop_an_unrelated_start(self):
        inactive = self.initial('inactive')
        other = self.initial('active').replace('disabled', 'enabled')
        self.control.side_effect = [inactive, None, 'enabled', other, None]
        with patch.object(first, 'require_ssh_port_free'), self.assertRaises(RuntimeError), \
                first.ssh_startup(self.root, self.plan, True):
            self.fail()
        self.assertNotIn('stop', [call.args[0] for call in self.control.call_args_list])

    def test_inactive_service_with_existing_listener(self):
        self.control.return_value = self.initial('inactive')
        with patch.object(first.subprocess, 'run', return_value=Mock(stdout=b'LISTEN')) as probe, \
                self.assertRaises(RuntimeError), first.ssh_startup(self.root, self.plan, True):
            self.fail()
        self.assertEqual(probe.call_args.args[0], ['/usr/bin/ss', '-H', '-lnt', 'sport = :22'])
        self.assertEqual(self.control.call_count, 1)
        self.root.new.assert_not_called()

    def test_listener_appears_during_enable(self):
        self.control.side_effect = [self.initial('inactive'), None, 'enabled',
                                    self.initial('inactive').replace('disabled', 'enabled'), None]
        with patch.object(first.subprocess, 'run', side_effect=[Mock(stdout=b''), Mock(stdout=b'LISTEN')]), \
                self.assertRaises(RuntimeError), first.ssh_startup(self.root, self.plan, True):
            self.fail()
        self.assertEqual([item.args for item in self.control.call_args_list if item.args[0] != 'show'], [
            ('enable', 'ssh.service'), ('is-enabled', 'ssh.service'), ('--no-reload', 'disable', 'ssh.service')])
        self.root.new.assert_not_called()

    def test_running_service_with_lost_state_is_never_started_again(self):
        self.control.side_effect = [self.initial('active'), None, 'enabled', 'inactive', None]
        with self.assertRaises(RuntimeError), first.ssh_startup(self.root, self.plan, True):
            self.fail()
        self.assertEqual([item.args for item in self.control.call_args_list][1:], [
            ('--no-reload', 'enable', 'ssh.service'), ('is-enabled', 'ssh.service'),
            ('is-active', 'ssh.service'), ('--no-reload', 'disable', 'ssh.service')])
        self.root.new.assert_not_called()

    def test_ssh_unchanged_on_probe_failure(self):
        self.control.return_value = self.initial('inactive')
        with patch.object(first.subprocess, 'run', side_effect=OSError), \
                self.assertRaises(OSError), first.ssh_startup(self.root, self.plan, True):
            self.fail()
        self.assertEqual(self.control.call_count, 1)
        self.root.new.assert_not_called()

    def test_no_key_or_legacy_plan(self):
        for plan, paired in [(self.plan, False), ({'schema': 2}, True)]:
            with first.ssh_startup(self.root, plan, paired):
                pass
        self.control.assert_not_called()

    def test_preserve_existing_policy(self):
        for state in ['masked', 'enabled', 'unknown']:
            self.control.reset_mock()
            self.control.return_value = f'LoadState=loaded\nActiveState=inactive\nUnitFileState={state}'
            with first.ssh_startup(self.root, self.plan, True):
                pass
            self.assertEqual(self.control.call_count, 1)


class InterruptedSSH(unittest.TestCase):
    """Use real exclusive records and only a simulated service manager."""

    def setUp(self):
        self.base = Path(self.enterContext(tempfile.TemporaryDirectory()))
        (self.base / 'run').mkdir()
        self.tree = first.Tree(self.base, lambda: None, owner=os.getuid())
        self.addCleanup(self.tree.close)
        first.claim_once(self.tree, 'fixture')
        self.tree.mkdir(first.FIRSTBOOT_STATUS)
        self.image = self.base / 'piusb.img'
        self.image.write_bytes(b'leave this drive alone')
        self.claim = self.tree.read(first.STATE + '/FIRSTBOOT_CLAIMED.json')[0]
        self.enabled = True
        self.active = True
        self.pending = ''
        self.calls = []
        self.enterContext(patch.object(first, 'unit_control', return_value=self.control))
        self.enterContext(patch.object(first, 'stock_ssh', return_value=True))
        self.enterContext(patch.object(first, 'require_ssh_port_free'))

    def control(self, *cmd):
        self.calls.append(cmd)
        if cmd[0] == 'show':
            return ('LoadState=loaded\nActiveState=' + ('active' if self.active else 'inactive')
                    + '\nJob=' + self.pending + '\nUnitFileState=' + ('enabled' if self.enabled else 'disabled'))
        if 'stop' in cmd:
            self.active = False
            self.pending = ''
        elif 'disable' in cmd:
            self.enabled = False
        else:
            self.fail(cmd)

    def verify(self):
        first.recover_ssh(self.tree)
        before = self.calls.copy()
        first.recover_ssh(self.tree)
        self.assertEqual(self.calls, before)
        self.assertFalse((self.base / first.SSH_PENDING).exists())
        self.assertFalse((self.base / first.SSH_GUARD).exists())
        self.assertEqual(self.tree.read(first.STATE + '/FIRSTBOOT_CLAIMED.json')[0], self.claim)
        self.assertEqual(self.image.read_bytes(), b'leave this drive alone')

    def test_accepted_start(self):
        first.begin_ssh(self.tree, False)
        first.journal(self.tree, 'SSH_START_REQUESTED')
        self.verify()
        self.assertFalse(self.active or self.enabled or self.pending)

    def test_queued_start(self):
        self.pending = '83'
        self.active = False
        self.test_accepted_start()

    def test_preserve_running(self):
        first.begin_ssh(self.tree, True)
        self.verify()
        self.assertFalse(self.enabled)
        self.assertTrue(self.active)

    def test_already_committed(self):
        first.begin_ssh(self.tree, False)
        first.journal(self.tree, 'SSH_START_REQUESTED')
        self.tree.mkdir(first.FIRSTBOOT_STATUS + '/setup-complete')
        self.verify()
        self.assertFalse(self.calls)
        self.assertTrue(self.enabled and self.active)

    def test_rollback_rejects_altered_service(self):
        first.begin_ssh(self.tree, False)
        first.journal(self.tree, 'SSH_START_REQUESTED')
        with patch.object(first, 'stock_ssh', return_value=False), self.assertRaises(RuntimeError):
            first.recover_ssh(self.tree)
        self.assertTrue(all(c[0] == 'show' for c in self.calls))
        self.assertTrue((self.base / first.SSH_PENDING).exists())


class InterruptedRunningSSH(unittest.TestCase):
    """Use real on-disk guards, an existing process and a stale manager view."""

    def setUp(self):
        self.base = Path(self.enterContext(tempfile.TemporaryDirectory()))
        (self.base / 'run').mkdir()
        self.tree = first.Tree(self.base, lambda: None, owner=os.getuid())
        self.addCleanup(self.tree.close)
        first.claim_once(self.tree, 'fixture')
        self.tree.mkdir(first.FIRSTBOOT_STATUS)
        self.tree.new(first.SSH_FRAGMENT, b'stock', 0o644)
        self.enterContext(patch.object(first, 'SSH_SHA256', first.hashlib.sha256(b'stock').hexdigest()))
        first.begin_ssh(self.tree, True)
        self.service = {
            'LoadState': 'loaded', 'ActiveState': 'active', 'MainPID': '325',
            'UnitFileState': 'enabled', 'Job': '', 'NeedDaemonReload': 'yes',
            'FragmentPath': '/' + first.SSH_FRAGMENT, 'DropInPaths': '/' + first.SSH_GUARD,
        }
        self.paths = '/etc/systemd/system /run/systemd/system /usr/lib/systemd/system'
        self.actions = []
        self.outcome = {}
        self.enterContext(patch.object(first, 'unit_control', return_value=self.control))

    def control(self, *args):
        if args == ('show', '--property=UnitPath', '--value'):
            return self.paths
        if args[0] == 'show':
            return '\n'.join(k + '=' + v for k, v in self.service.items())
        if args == ('--no-reload', 'disable', 'ssh.service'):
            self.actions.append(args)
            self.service.update(UnitFileState='disabled')
            self.service.update(self.outcome)
            return ''
        self.fail(args)

    def blocked(self):
        with self.assertRaises((RuntimeError, OSError)):
            first.recover_ssh(self.tree)
        self.assertTrue((self.base / first.SSH_PENDING).is_file())
        self.assertEqual(self.actions, [])

    def test_expected_reload_only_restores_startup_and_replays_safely(self):
        self.assertFalse(first.stock_ssh(self.tree, self.service))
        first.recover_ssh(self.tree)
        first.recover_ssh(self.tree)
        self.assertEqual(self.actions, [('--no-reload', 'disable', 'ssh.service')])
        self.assertEqual(self.service['MainPID'], '325')
        self.assertEqual(self.service['ActiveState'], 'active')
        self.assertEqual(self.service['UnitFileState'], 'disabled')
        self.assertFalse((self.base / first.SSH_PENDING).exists())
        self.assertFalse((self.base / first.SSH_GUARD).exists())

    def test_unloaded_stock_guard_requires_verified_disk_content(self):
        self.service['DropInPaths'] = ''
        self.service['UnitFileState'] = 'disabled'
        guard = self.base / first.SSH_GUARD
        guard.write_bytes(b'not our guard')
        self.blocked()
        guard.write_bytes(first.SSH_RULE)
        self.test_expected_reload_only_restores_startup_and_replays_safely()

    def test_unrelated_manager_change_rejected(self):
        for key, value in [('FragmentPath', '/run/systemd/system/ssh.service'),
                           ('DropInPaths', '/etc/other.conf'), ('ActiveState', 'failed'),
                           ('Job', '38'), ('UnitFileState', 'masked'), ('LoadState', 'error'),
                           ('MainPID', '0'), ('NeedDaemonReload', 'unknown')]:
            with self.subTest(key=key), patch.dict(self.service, {key: value}):
                self.blocked()

    def test_unloaded_overrides_rejected(self):
        for other in ('etc/systemd/system/ssh.service', 'run/systemd/system/sshd.service',
                      'run/systemd/system/ssh.service.d/custom.conf',
                      'etc/systemd/system/sshd.service.d/custom.conf',
                      'usr/lib/systemd/system/service.d/all.conf'):
            with self.subTest(other=other):
                path = self.base / other
                path.parent.mkdir(mode=0o755, parents=True, exist_ok=True)
                path.write_bytes(b'new')
                self.blocked()
                path.unlink()

    def test_missing_or_replaced_guard_rejected(self):
        guard = self.base / first.SSH_GUARD
        guard.unlink()
        self.blocked()
        guard.write_bytes(b'changed')
        self.blocked()

    def test_modified_service_rejected(self):
        (self.base / first.SSH_FRAGMENT).write_bytes(b'changed')
        self.blocked()

    def test_unknown_unit_search_path_rejected(self):
        self.paths = ''
        self.blocked()

    def test_invalid_request_does_not_authorize_stop(self):
        first.journal(self.tree, 'SSH_START_REQUESTED')
        self.blocked()

    def test_stale_stopped_transaction_rejected(self):
        (self.base / first.SSH_PENDING).write_bytes(b'stopped-disabled\n')
        self.blocked()

    def test_readback_failure_retains_pending_state(self):
        for changes in [{'MainPID': '419'}, {'ActiveState': 'inactive'}, {'UnitFileState': 'enabled'}]:
            with self.subTest(changes=changes), patch.dict(self.service):
                self.outcome = changes
                with self.assertRaises(RuntimeError):
                    first.recover_ssh(self.tree)
                self.assertTrue((self.base / first.SSH_PENDING).exists())
                self.assertTrue((self.base / first.SSH_GUARD).exists())

    def test_custom_alias_does_not_authorize_changes(self):
        alias = self.base / 'etc/systemd/system/sshd.service'
        alias.symlink_to('/usr/lib/systemd/system/other.service')
        self.blocked()

    def test_stale_override_directory_symlink_rejected(self):
        link = self.base / 'etc/systemd/system/sshd.service.d'
        link.symlink_to('absent')
        self.blocked()


class UnitControlTests(unittest.TestCase):
    def test_only_native_ssh_startup_uses_native_unit_switch(self):
        cli = first.unit_control(Mock())
        with patch.object(first.subprocess, 'run') as execute:
            execute.return_value.stdout = b'enabled'
            for args in [('--no-reload', 'enable', 'ssh.service'), ('--no-reload', 'disable', 'ssh.service'),
                         ('is-enabled', 'ssh.service'), ('enable', 'ssh.service'), ('disable', 'ssh.service')]:
                cli(*args)
                self.assertEqual(execute.call_args.kwargs['env'], {**first.ENVIRONMENT, 'SYSTEMCTL_SKIP_SYSV': '1'})
            for args in [('show', 'ssh.service'), ('start', 'ssh.service'), ('enable', first.GUARDIAN_TIMER),
                         ('daemon-reload',)]:
                cli(*args)
                self.assertNotIn('SYSTEMCTL_SKIP_SYSV', execute.call_args.kwargs['env'])
        self.assertNotIn('SYSTEMCTL_SKIP_SYSV', first.ENVIRONMENT)
