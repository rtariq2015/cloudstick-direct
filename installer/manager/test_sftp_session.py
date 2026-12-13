"""Backend API/security and protocol behavior; no real registry or agent access."""
import os
import subprocess
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from sftp_policy import Refused
from sftp_session import EVENT_LIMIT, FileSession, sftp_arguments
from sftp_transfer import Interrupted, PipeStream, UnknownCommit
from ssh_askpass import presentation_text
from ssh_auth import KEY, PASSWORD
from ssh_connection import ConnectionBlocked
from terminal_test_fixture import routes_at
from test_sftp_transfer import ROOT, WireFS, private_local_data


class FixturePayload(unittest.TestCase):
    def test_open_payload_keeps_request_number_separate_and_original_cursor(self):
        from inspect import getclosurevars

        from paramiko import Message, SFTPServer
        from paramiko.sftp import CMD_OPEN, SFTP_FLAG_READ

        from sftp_fixture import SFTPFixture

        # Construct the nested Wire class without sockets, keys or agent startup.
        fixture = SFTPFixture.__new__(SFTPFixture)
        fixture.requests, fixture.faults = [], set()
        observed = []

        def hook(owner, number, payload):
            observed.append((owner, number, payload.get_text(), payload.get_int()))
            return False

        fixture.hooks = {'open': hook}
        with patch('sftp_fixture.threading.Thread') as thread:
            fixture._serve()
        wire_class = getclosurevars(thread.call_args.kwargs['target']).nonlocals['Wire']
        wire = wire_class.__new__(wire_class)
        message = Message()
        message.add_int(7)
        message.add_string('/home/pi/second')
        message.add_int(SFTP_FLAG_READ)
        message.add_int(0)  # Empty OPEN attributes.
        message.rewind()
        number = message.get_int()  # Match SFTPServer.start_subsystem framing.
        payload = message.get_remainder()

        with patch.object(SFTPServer, '_process') as process:
            wire._process(CMD_OPEN, number, message)
        process.assert_called_once_with(CMD_OPEN, 7, message)
        self.assertEqual(observed, [(fixture, 7, '/home/pi/second', SFTP_FLAG_READ)])
        self.assertEqual(fixture.requests, [('open', payload)])
        self.assertEqual(message.get_remainder(), payload)
        recorded = Message(fixture.requests[0][1])
        self.assertEqual(recorded.get_text(), '/home/pi/second')
        self.assertEqual(recorded.get_int(), SFTP_FLAG_READ)
        self.assertEqual(message.get_text(), '/home/pi/second')
        self.assertEqual(message.get_int(), SFTP_FLAG_READ)


class Sessions(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='.ss-', dir=ROOT)
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / 'registry-holder').mkdir(mode=0o700)
        self.routes = routes_at(self.root / 'registry-holder')
        self.owner = FileSession.create(self.routes, 'Fixture', mode='local', approved=True)
        self.server = self.root / 'server'
        (self.server / 'home/pi').mkdir(parents=True, mode=0o700)
        self.wire = WireFS(self.server)
        self.addCleanup(self.wire.close)
        self.owner._client = self.wire.client
        self.owner._home = '/home/pi'
        self.owner._state = 'ready'
        self.home = self.wire.path('/home/pi')

    def plan(self, operation, **kwargs):
        self.owner._plan('r', operation=operation, **kwargs)
        return next(e for e in self.owner.events() if e['event'] == 'plan')

    def confirm(self, plan, **kwargs):
        self.owner._confirm('c', plan_id=plan['plan_id'], approved=True, **kwargs)
        return self.owner.events()

    def authorize(self):
        self.confirm(self.plan('authorize'))
        return self.home / 'CloudStick-Transfers'

    def test_start_failure_and_approval_are_explicit(self):
        with self.assertRaises(ConnectionBlocked):
            FileSession.create(self.routes, 'Fixture', mode='local')
        with patch('sftp_session.threading.Thread.start', side_effect=RuntimeError('synthetic')):
            self.assertFalse(self.owner.start())
        self.assertEqual(self.owner.status()['state'], 'error')
        self.assertTrue(self.owner.wait(0))
        self.assertFalse(self.owner.start())

    def test_arguments_only_subsystem_no_pty_and_pinned_agent(self):
        args = sftp_arguments(self.owner.context.endpoint, '/tmp/cloudstick-trust-fixture/known_hosts', KEY)
        self.assertEqual(args[0], '/usr/bin/ssh')
        self.assertIn('-T', args)
        self.assertNotIn('-tt', args)
        self.assertIn('-s', args)
        self.assertEqual(args[-1], 'sftp')
        self.assertIn('IdentityFile=none', args)
        self.assertIn('IdentityAgent=none', args)
        self.assertIn('StrictHostKeyChecking=yes', args)
        self.assertEqual(args[args.index('--') + 1:], ['pi@127.0.0.1', 'sftp'])
        args = sftp_arguments(self.owner.context.endpoint, '/tmp/cloudstick-trust-fixture/known_hosts', PASSWORD)
        self.assertIn('PreferredAuthentications=password', args)
        self.assertIn('PubkeyAuthentication=no', args)
        self.assertIn('NumberOfPasswordPrompts=1', args)

    def test_readonly_browse_and_authorization_requires_confirmation(self):
        self.owner._list('r', '')
        self.assertEqual(self.owner.events()[0]['path'], '/home/pi')
        before = len(self.wire.requests)
        with self.assertRaises(Refused):
            self.plan('mkdir', destination='/home/pi', name='unapproved')
        self.assertEqual(len(self.wire.requests), before)
        plan = self.plan('authorize')
        self.assertFalse((self.home / 'CloudStick-Transfers').exists())
        self.assertFalse(self.owner.status()['writable'])
        self.confirm(plan)
        self.assertTrue(self.owner.status()['writable'])
        self.assertEqual((self.home / 'CloudStick-Transfers').stat().st_mode & 0o777, 0o700)
        with self.assertRaises(Refused):
            self.confirm(plan)

    def test_server_home_change_cannot_retarget_existing_grant(self):
        self.authorize()
        self.wire.path('/home/other').mkdir(mode=0o700)
        with patch.object(self.owner._client, 'normalize', return_value='/home/other'), self.assertRaises(Refused):
            self.plan('authorize')
        self.assertEqual(self.owner._policy.workspace, '/home/pi/CloudStick-Transfers')
        self.assertEqual(self.owner.status()['workspace'], '/home/pi/CloudStick-Transfers')

    def test_rejected_confirmation_consumes_plan(self):
        plan = self.plan('authorize')
        with self.assertRaises(Refused):
            self.owner._confirm('r', plan_id=plan['plan_id'])
        with self.assertRaises(Refused):
            self.confirm(plan)
        self.assertFalse((self.home / 'CloudStick-Transfers').exists())

    def test_revoke_invalidates_pending_authorization_and_mutation(self):
        plan = self.plan('authorize')
        self.owner.revoke_writes()
        with self.assertRaises(Refused):
            self.confirm(plan)
        workspace = self.authorize()
        plan = self.plan('mkdir', destination='/home/pi/CloudStick-Transfers', name='new')
        self.owner.revoke_writes()
        with self.assertRaises(Refused):
            self.confirm(plan)
        self.assertFalse((workspace / 'new').exists())

    def test_stale_context_and_agent_are_refused(self):
        self.authorize()
        plan = self.plan('mkdir', destination='/home/pi/CloudStick-Transfers', name='new')
        with patch.object(self.routes, 'candidates', return_value=[]), self.assertRaises(ConnectionBlocked):
            self.confirm(plan)
        self.assertFalse((self.home / 'CloudStick-Transfers/new').exists())

    def test_upload_download_recursive_empty_unicode_and_spaces(self):
        workspace = self.authorize()
        source = self.root / 'tree ☃'
        (source / 'empty').mkdir(parents=True)
        (source / 'file space').write_bytes(b'123' * 40000)
        plan = self.plan('upload', sources=[str(source)], destination='/home/pi/CloudStick-Transfers')
        self.assertEqual(plan['item_count'], 3)
        self.confirm(plan)
        self.assertTrue((workspace / 'tree ☃/empty').is_dir())
        self.assertEqual((workspace / 'tree ☃/file space').read_bytes(), b'123' * 40000)
        target = private_local_data(self) / 'download'
        target.mkdir()
        self.confirm(self.plan('download', sources=['/home/pi/CloudStick-Transfers/tree ☃'], destination=str(target)))
        self.assertTrue((target / 'tree ☃/empty').is_dir())
        self.assertEqual((target / 'tree ☃/file space').read_bytes(), b'123' * 40000)

    def test_duplicate_skip_keep_both_replace_and_overwrite_confirmation(self):
        workspace = self.authorize()
        source = self.root / 'file'
        source.write_bytes(b'new')
        (workspace / 'file').write_bytes(b'old')
        (workspace / 'file').chmod(0o600)
        args = {'sources': [str(source)], 'destination': '/home/pi/CloudStick-Transfers'}
        with self.assertRaises(Refused):
            self.confirm(self.plan('upload', **args))
        self.confirm(self.plan('upload', conflict='skip', **args))
        self.assertEqual((workspace / 'file').read_bytes(), b'old')
        self.confirm(self.plan('upload', conflict='keep-both', **args))
        self.assertEqual((workspace / 'file (1)').read_bytes(), b'new')
        plan = self.plan('upload', conflict='replace', **args)
        self.assertTrue(plan['requires_overwrite'])
        with self.assertRaises(Refused):
            self.confirm(plan)
        self.confirm(self.plan('upload', conflict='replace', **args), overwrite=True)
        self.assertEqual((workspace / 'file').read_bytes(), b'new')

    def test_replace_requires_server_extension(self):
        workspace = self.authorize()
        source = self.root / 'file'
        source.write_bytes(b'new')
        (workspace / 'file').write_bytes(b'old')
        (workspace / 'file').chmod(0o600)
        self.owner._client.extensions.clear()
        with self.assertRaises(Refused):
            self.plan('upload', sources=[str(source)], destination='/home/pi/CloudStick-Transfers', conflict='replace')
        self.assertEqual((workspace / 'file').read_bytes(), b'old')

    def test_stale_manifest_and_destination_refused(self):
        workspace = self.authorize()
        source = self.root / 'file'
        source.write_bytes(b'old')
        plan = self.plan('upload', sources=[str(source)], destination='/home/pi/CloudStick-Transfers')
        source.write_bytes(b'changed')
        with self.assertRaises(Refused):
            self.confirm(plan)
        self.assertFalse((workspace / 'file').exists())
        plan = self.plan('upload', sources=[str(source)], destination='/home/pi/CloudStick-Transfers')
        (workspace / 'file').write_bytes(b'appeared')
        with self.assertRaises(Refused):
            self.confirm(plan)
        self.assertEqual((workspace / 'file').read_bytes(), b'appeared')

    def test_mkdir_rename_delete_and_no_recursive_deletion(self):
        workspace = self.authorize()
        self.confirm(self.plan('mkdir', destination='/home/pi/CloudStick-Transfers', name='empty'))
        self.confirm(self.plan('rename', sources=['/home/pi/CloudStick-Transfers/empty'],
                               destination='/home/pi/CloudStick-Transfers', name='renamed'))
        self.assertTrue((workspace / 'renamed').is_dir())
        (workspace / 'renamed/file').write_bytes(b'a')
        with self.assertRaises(Refused):
            self.plan('delete', sources=['/home/pi/CloudStick-Transfers/renamed'])
        (workspace / 'renamed/file').chmod(0o600)
        self.confirm(self.plan('delete', sources=['/home/pi/CloudStick-Transfers/renamed/file']))
        self.confirm(self.plan('delete', sources=['/home/pi/CloudStick-Transfers/renamed']))
        self.assertFalse((workspace / 'renamed').exists())

    def test_protected_and_custom_roots_remain_denied_after_grant(self):
        self.authorize()
        for path in ('/etc', '/home/pi/custom', '/mnt/usb', '/home/pi/CloudStick-Transfers/.ssh'):
            with self.subTest(path=path), self.assertRaises(Refused):
                self.plan('mkdir', destination=path, name='x')

    def test_bounded_ui_queue_copy_generation_and_close(self):
        self.owner.events()
        for _ in range(16):
            self.assertIsInstance(self.owner.request('list', path=''), str)
        self.assertIsNone(self.owner.request('list', path=''))
        self.assertIsNone(self.owner.request('plan', sources=['x' * 5000]))
        self.assertIsNone(self.owner.request('unknown'))
        self.owner._emit('listing', path='/', entries=[])
        events = self.owner.events()
        self.assertEqual(events[0]['generation'], self.owner.generation)
        events[0]['entries'].append('changed')
        self.assertEqual(self.owner.events(), ())
        self.owner.close()
        self.assertTrue(self.owner.wait(0))
        self.assertFalse(self.owner.start())
        self.assertFalse(self.owner.cancel('not-a-job'))

    def test_job_coalesces_bounded_progress(self):
        for n in range(500):
            self.owner._emit('job', job_id='one', bytes=n)
        self.assertEqual(len(self.owner._events), 1)
        self.assertLessEqual(len(self.owner._events), EVENT_LIMIT)
        self.assertEqual(self.owner.events()[0]['bytes'], 499)

    def test_fixed_password_purpose_never_uses_prompt(self):
        self.assertIn('File manager', presentation_text('sftp-session', 'Fixture'))
        self.assertNotIn('bad\nname', presentation_text('sftp-session', 'bad\nname'))
        self.assertNotIn('arbitrary prompt', presentation_text('arbitrary prompt', 'Fixture'))

    def test_rename_keep_both_and_skip_are_non_destructive(self):
        workspace = self.authorize()
        for label, data in (('source', b'new'), ('target', b'old')):
            (workspace / label).write_bytes(data)
            (workspace / label).chmod(0o600)
        args = {'sources': ['/home/pi/CloudStick-Transfers/source'],
                'destination': '/home/pi/CloudStick-Transfers', 'name': 'target'}
        self.confirm(self.plan('rename', conflict='skip', **args))
        self.assertTrue((workspace / 'source').exists())
        self.confirm(self.plan('rename', conflict='keep-both', **args))
        self.assertEqual((workspace / 'target').read_bytes(), b'old')
        self.assertEqual((workspace / 'target (1)').read_bytes(), b'new')

    def test_local_destination_identity_changed_after_plan(self):
        (self.home / 'file').write_bytes(b'remote')
        local = private_local_data(self)
        destination = local / 'out'
        destination.mkdir()
        plan = self.plan('download', sources=['/home/pi/file'], destination=str(destination))
        destination.rename(local / 'moved')
        destination.mkdir()
        with self.assertRaises(Refused):
            self.confirm(plan)
        self.assertFalse((destination / 'file').exists())

    def test_added_child_invalidates_full_recursive_manifest(self):
        workspace = self.authorize()
        source = self.root / 'tree'
        source.mkdir()
        plan = self.plan('upload', sources=[str(source)], destination='/home/pi/CloudStick-Transfers')
        (source / 'new-child').write_bytes(b'new')
        with self.assertRaises(Refused):
            self.confirm(plan)
        self.assertFalse((workspace / 'tree').exists())

    def test_serial_mutation_lock_shared_by_identity_workspace(self):
        import sftp_session
        self.authorize()
        plan = self.plan('mkdir', destination='/home/pi/CloudStick-Transfers', name='new')
        key = (self.owner.context.public_key, self.owner._policy.workspace)
        sftp_session._ACTIVE.add(key)
        try:
            with self.assertRaises(Refused):
                self.confirm(plan)
        finally:
            sftp_session._ACTIVE.discard(key)
        self.assertFalse((self.home / 'CloudStick-Transfers/new').exists())

    def test_bulk_reports_each_entry_and_aggregate(self):
        self.authorize()
        source = self.root / 'tree'
        (source / 'empty').mkdir(parents=True)
        (source / 'one').write_bytes(b'one')
        (source / 'two').write_bytes(b'two')
        plan = self.plan('upload', sources=[str(source)], destination='/home/pi/CloudStick-Transfers')
        events = self.confirm(plan)
        complete = [e for e in events if e['event'] == 'job' and e['state'] == 'complete']
        self.assertEqual(len(complete), 5)  # four entries plus exact batch outcome
        self.assertEqual(len({e['job_id'] for e in complete}), 5)
        verified = [e for e in complete if e['verification'] == 'sha256-readback']
        self.assertEqual(sum(e['bytes'] for e in verified), 6)

    def test_discard_repeated_replans_is_idempotent_and_has_no_wire_effects(self):
        for _ in range(40):
            plan = self.plan('authorize')
            before = len(self.wire.requests)
            self.assertIsInstance(self.owner.request('discard', plan_id=plan['plan_id']), str)
            self.assertIsInstance(self.owner.request('discard', plan_id=plan['plan_id']), str)
            self.assertEqual(len(self.wire.requests), before)
            self.assertEqual(self.owner.events(), ())
            self.assertEqual(self.owner._plans, {})
        self.assertFalse((self.home / 'CloudStick-Transfers').exists())

    def test_full_confirm_enqueue_retains_plan_for_review(self):
        plan = self.plan('authorize')
        for _ in range(16):
            self.assertIsNotNone(self.owner.request('list', path=''))
        self.assertIsNone(self.owner.request('confirm', plan_id=plan['plan_id'], approved=True))
        self.assertIn(plan['plan_id'], self.owner._plans)
        self.assertEqual(self.owner._pending_confirms, {})

    def test_pending_cancel_does_not_touch_active_batch_and_consumes_plan(self):
        plan = self.plan('authorize')
        request = self.owner.request('confirm', plan_id=plan['plan_id'], approved=True)
        self.owner._active_job = 'active-entry'
        self.owner._batch_job = 'active-batch'
        self.assertTrue(self.owner.cancel(request))
        self.assertFalse(self.owner._cancelled.is_set())
        self.assertEqual(self.owner._batch_job, 'active-batch')
        before = len(self.wire.requests)
        rid, action, payload = self.owner._requests.get_nowait()
        self.assertEqual((rid, action), (request, 'confirm'))
        self.owner._confirm(rid, **payload)
        self.assertEqual(len(self.wire.requests), before)
        event = self.owner.events()[0]
        self.assertEqual((event['job_id'], event['batch_id'], event['role'], event['state'], event['bytes']),
                         (request, request, 'batch', 'cancelled', 0))
        self.assertNotIn(plan['plan_id'], self.owner._plans)
        self.assertFalse((self.home / 'CloudStick-Transfers').exists())

    def test_cancel_pending_during_real_wire_upload_active_finishes(self):
        workspace = self.authorize()
        first, second = self.root / 'first', self.root / 'second'
        first.write_bytes(b'x' * 70000)
        second.write_bytes(b'never transferred')
        plans = [self.plan('upload', sources=[str(source)], destination='/home/pi/CloudStick-Transfers')
                 for source in (first, second)]
        active, pending = [self.owner.request('confirm', plan_id=p['plan_id'], approved=True) for p in plans]
        emit = self.owner._emit
        cancelled = []

        def cancel_pending(event, **fields):
            emit(event, **fields)
            if event == 'job' and fields['role'] == 'batch' and fields['state'] == 'transferring':
                cancelled.append(self.owner.cancel(pending))
                self.assertFalse(self.owner._cancelled.is_set())
                self.assertEqual(self.owner._batch_job, active)

        with patch.object(self.owner, '_emit', side_effect=cancel_pending):
            rid, _, payload = self.owner._requests.get_nowait()
            self.assertEqual(rid, active)
            self.owner._confirm(rid, **payload)
        self.assertTrue(cancelled and all(cancelled))
        self.assertEqual((workspace / 'first').read_bytes(), first.read_bytes())
        before = len(self.wire.requests)
        rid, _, payload = self.owner._requests.get_nowait()
        self.assertEqual(rid, pending)
        self.owner._confirm(rid, **payload)
        self.assertEqual(len(self.wire.requests), before)
        self.assertFalse((workspace / 'second').exists())
        batches = {e['job_id']: e for e in self.owner.events() if e.get('role') == 'batch'}
        self.assertEqual(batches[active]['state'], 'complete')
        self.assertEqual((batches[pending]['state'], batches[pending]['bytes']), ('cancelled', 0))

    def test_lost_commit_has_unknown_entry_preserving_completed_entry(self):
        workspace = self.authorize()
        first, second = self.root / 'first', self.root / 'second'
        first.write_bytes(b'first')
        second.write_bytes(b'second')
        plan = self.plan('upload', sources=[str(first), str(second)], destination='/home/pi/CloudStick-Transfers')
        emit = self.owner._emit

        def lose_second_commit(event, **fields):
            emit(event, **fields)
            if event == 'job' and fields['role'] == 'entry' and fields['state'] == 'complete':
                self.wire.faults.add('lost-commit')

        with patch.object(self.owner, '_emit', side_effect=lose_second_commit), self.assertRaises(UnknownCommit):
            self.confirm(plan)
        jobs = [e for e in self.owner.events() if e['event'] == 'job']
        entries = {e['name']: e for e in jobs if e['role'] == 'entry'}
        self.assertEqual(entries['first']['state'], 'complete')
        self.assertEqual(entries['second']['state'], 'unknown')
        batch = next(e for e in jobs if e['role'] == 'batch')
        self.assertEqual((batch['state'], batch['bytes']), ('unknown', 11))
        self.assertEqual((workspace / 'first').read_bytes(), b'first')
        self.assertEqual((workspace / 'second').read_bytes(), b'second')

    def test_accepted_then_discarded_confirm_has_terminal_failure(self):
        plan = self.plan('authorize')
        request = self.owner.request('confirm', plan_id=plan['plan_id'], approved=True)
        self.owner.request('discard', plan_id=plan['plan_id'])
        with self.assertRaises(Refused):
            self.owner._confirm(request, plan_id=plan['plan_id'], approved=True)
        self.assertEqual(self.owner.events()[0]['state'], 'failed')

    def test_batch_progress_is_acknowledged_and_entry_fault_is_terminal(self):
        self.authorize()
        source = self.root / 'file'
        source.write_bytes(b'x' * 70000)
        plan = self.plan('upload', sources=[str(source)], destination='/home/pi/CloudStick-Transfers')
        observed = []
        emit = self.owner._emit

        def record(event, **fields):
            if event == 'job':
                observed.append(fields.copy())
            emit(event, **fields)

        # A recoverable policy refusal after acknowledged progress exercises the
        # actual wire transfer and existing identifiable-part cleanup.
        check = self.owner._check

        def fail_after_progress(value):
            if any(e['role'] == 'batch' and e['bytes'] > 0 for e in observed):
                raise Refused('Synthetic recovered policy refusal')
            check(value)

        with patch.object(self.owner, '_emit', side_effect=record), \
                patch.object(self.owner, '_check', side_effect=fail_after_progress), self.assertRaises(Refused):
            self.confirm(plan)
        jobs = [e for e in self.owner.events() if e['event'] == 'job']
        self.assertEqual({e['state'] for e in jobs}, {'failed'})
        self.assertEqual({e['role'] for e in jobs}, {'entry', 'batch'})
        self.assertTrue(all(e['batch_id'] == 'c' for e in jobs))
        progress = [e for e in observed if e['role'] == 'batch' and e['state'] == 'transferring']
        self.assertEqual(progress[0]['bytes'], 32768)
        self.assertFalse(list((self.home / 'CloudStick-Transfers').glob('.cloudstick-part-*')))
        self.assertFalse((self.home / 'CloudStick-Transfers/file').exists())
        self.confirm(self.plan('upload', sources=[str(source)], destination='/home/pi/CloudStick-Transfers'))

    def test_mixed_and_all_skipped_batches_report_exact_counts(self):
        workspace = self.authorize()
        a, b = self.root / 'a', self.root / 'b'
        a.write_bytes(b'aaa')
        b.write_bytes(b'bbbbb')
        (workspace / 'a').write_bytes(b'old')
        (workspace / 'a').chmod(0o600)
        args = {'sources': [str(a), str(b)], 'destination': '/home/pi/CloudStick-Transfers', 'conflict': 'skip'}
        jobs = [e for e in self.confirm(self.plan('upload', **args)) if e['event'] == 'job']
        batch = next(e for e in jobs if e['role'] == 'batch')
        self.assertEqual((batch['job_id'], batch['bytes'], batch['total'], batch['state']), ('c', 5, 8, 'complete'))
        self.assertEqual(batch['detail'], '1 completed; 1 skipped')
        jobs = [e for e in self.confirm(self.plan('upload', **args)) if e['event'] == 'job']
        batch = next(e for e in jobs if e['role'] == 'batch')
        self.assertEqual((batch['bytes'], batch['state'], batch['detail']), (0, 'skipped', '0 completed; 2 skipped'))

    def test_active_cancel_retains_entry_terminal_and_part_cleanup(self):
        self.authorize()
        source = self.root / 'file'
        source.write_bytes(b'x' * 70000)
        plan = self.plan('upload', sources=[str(source)], destination='/home/pi/CloudStick-Transfers')
        emit = self.owner._emit

        def cancel_on_progress(event, **fields):
            emit(event, **fields)
            if event == 'job' and fields['role'] == 'batch' and fields['state'] == 'transferring':
                self.assertTrue(self.owner.cancel(fields['job_id']))

        with patch.object(self.owner, '_emit', side_effect=cancel_on_progress), self.assertRaises(Interrupted):
            self.confirm(plan)
        jobs = [e for e in self.owner.events() if e['event'] == 'job']
        self.assertEqual({e['role'] for e in jobs}, {'entry', 'batch'})
        self.assertEqual({e['state'] for e in jobs}, {'cancelled'})
        self.assertFalse(list((self.home / 'CloudStick-Transfers').glob('.cloudstick-part-*')))
        self.assertFalse((self.home / 'CloudStick-Transfers/file').exists())

    def test_virtual_usb_download_and_source_revalidation(self):
        mounts = self.wire.path('/proc/self/mountinfo')
        mounts.parent.mkdir(parents=True)
        mounts.write_bytes(b'32 1 7:0 / /mnt/cloudstick_ro ro,nodev - vfat /dev/loop0 ro\n')
        tree = self.wire.path('/mnt/cloudstick_ro')
        tree.mkdir(parents=True)
        (tree / 'file').write_bytes(b'synthetic USB')
        output = private_local_data(self) / 'out'
        output.mkdir()
        args = {'sources': ['/mnt/cloudstick_ro/file'], 'destination': str(output)}
        plan = self.plan('download', **args)
        original = mounts.read_bytes()
        mounts.write_bytes(original.replace(b'ro,nodev', b'rw,nodev'))
        with self.assertRaises(Refused):
            self.confirm(plan)
        self.assertFalse((output / 'file').exists())
        mounts.write_bytes(original)
        self.confirm(self.plan('download', **args))
        self.assertEqual((output / 'file').read_bytes(), b'synthetic USB')
        (output / 'file').unlink()
        plan = self.plan('download', **args)
        (tree / 'file').write_bytes(b'changed source')
        with self.assertRaises(Refused):
            self.confirm(plan)
        self.assertFalse((output / 'file').exists())
        self.authorize()
        for operation in ('upload', 'mkdir', 'rename', 'delete'):
            with self.subTest(operation=operation), self.assertRaises(Refused):
                self.plan(operation, sources=['/mnt/cloudstick_ro/file'], destination='/mnt/cloudstick_ro', name='x')
        with self.assertRaises(Refused):
            self.plan('download', sources=['/mnt/cloudstick_ro/file'], destination='/mnt/cloudstick_ro')

    def test_owned_process_cleanup_leaves_no_live_group(self):
        child = subprocess.Popen(['/usr/bin/python3', '-I', '-c', 'import time; time.sleep(5)'],
                                 env={'PATH': '/usr/bin:/bin'}, start_new_session=True)
        try:
            self.owner._cleanup(child)
            self.assertIsNotNone(child.returncode)
        finally:
            if child.returncode is None:
                child.kill()
                child.wait(2)

    def test_quarantine_status_does_not_claim_finished_password_cleanup(self):
        # No signals/process access: simulate a still-live owned cleanup worker.
        gate = threading.Event()
        self.owner._context = __import__('dataclasses').replace(self.owner.context, authentication=PASSWORD)
        self.owner._started = True
        self.owner._thread = threading.Thread(target=gate.wait, daemon=False)
        self.owner._thread.start()
        try:
            self.owner._transition('error', 'CLEANUP_UNVERIFIED')
            self.assertTrue(self.owner.password_busy())
            self.assertFalse(self.owner.wait(0))
        finally:
            gate.set()
            self.owner._thread.join(1)
        self.assertFalse(self.owner.password_busy())

    def test_stalled_pipe_read_and_write_cancel_promptly(self):
        # Owned local child only; no shell, sockets, SSH or inherited agent env.
        child = subprocess.Popen(['/usr/bin/python3', '-I', '-c', 'import time; time.sleep(5)'],
                                 stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                 env={'PATH': '/usr/bin:/bin'}, bufsize=0)
        stop, cancel = threading.Event(), threading.Event()
        stream = PipeStream(child, stop, cancel)
        errors = []

        def read():
            try:
                stream.recv(1)
            except Interrupted:
                errors.append('cancelled')

        thread = threading.Thread(target=read)
        thread.start()
        time.sleep(0.03)
        cancel.set()
        thread.join(0.3)
        try:
            self.assertFalse(thread.is_alive())
            self.assertEqual(errors, ['cancelled'])
            self.assertTrue(stream.poisoned)
            with self.assertRaises(Interrupted):
                stream.send(b'a')
            # Fill this child's undrained stdin, then cancel an actually blocked
            # write. No sleeping reader or kernel pipe capacity is assumed.
            cancel.clear()
            writer = PipeStream(child, stop, cancel)
            while True:
                try:
                    os.write(child.stdin.fileno(), b'x' * 32768)
                except BlockingIOError:
                    break
            def write():
                try:
                    writer.send(b'data')
                except Interrupted:
                    errors.append('write-cancelled')
            thread = threading.Thread(target=write)
            thread.start()
            time.sleep(0.03)
            cancel.set()
            thread.join(0.3)
            self.assertFalse(thread.is_alive())
            self.assertIn('write-cancelled', errors)
        finally:
            child.terminate()
            child.wait(2)
            for f in (child.stdin, child.stdout, child.stderr):
                f.close()


if __name__ == '__main__':
    unittest.main()
