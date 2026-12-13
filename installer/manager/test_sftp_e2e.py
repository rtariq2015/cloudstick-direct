"""Actual local OpenSSH -> subsystem -> Paramiko fixture. No Pi or real identity.

Sandbox socket/agent denial is an explicit skip. Rerun under the coordinator's
approved local socket/display environment; this module never installs anything.
"""
import os
import socket
import threading
import time
import unittest
from unittest.mock import patch

import ssh_auth
from device_registry import fingerprint
from paramiko import Message
from sftp_fixture import SFTPFixture, wait_ready
from ssh_auth import PASSWORD
from terminal_test_fixture import generated_key


def until(predicate, timeout=10):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        value = predicate()
        if value:
            return value
        time.sleep(0.01)
    raise AssertionError('Bounded synthetic SSH condition did not complete')


class ActualSFTP(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        listener = None
        try:
            listener = socket.socket()
            listener.bind(('127.0.0.1', 0))
        except OSError as error:
            raise unittest.SkipTest(f'Actual localhost SSH blocked: {type(error).__name__} errno={error.errno}; '
                                   'coordinator rerun required; no SSH proof') from error
        finally:
            if listener is not None:
                listener.close()

    def rig(self, **kwargs):
        fixture = self.enterContext(SFTPFixture(**kwargs))
        return fixture

    def ready(self, fixture, authentication=ssh_auth.KEY):
        owner = fixture.session(authentication=authentication)
        self.assertTrue(owner.start())
        self.assertTrue(wait_ready(owner), owner.status())
        owner.events()
        return owner

    def reply(self, owner, request_id, event):
        result = []

        def poll():
            result.extend(owner.events())
            return next((e for e in result if e.get('request_id') == request_id and e['event'] == event), None)

        return until(poll)

    def authorize(self, owner):
        plan = self.reply(owner, owner.request('plan', operation='authorize'), 'plan')
        request = owner.request('confirm', plan_id=plan['plan_id'], approved=True)
        event = self.reply(owner, request, 'job')
        if event['state'] != 'complete':
            until(lambda: owner.status()['writable'])
        self.assertTrue(owner.status()['writable'])

    def test_key_readonly_structured_browse_and_cleanup(self):
        fixture = self.rig()
        (fixture.server_root / 'home/pi/space ☃').write_bytes(b'test')
        owner = self.ready(fixture)
        event = self.reply(owner, owner.request('list', path=''), 'listing')
        self.assertEqual(event['path'], fixture.remote_home)
        self.assertEqual(event['entries'][0]['name'], 'space ☃')
        self.assertFalse(fixture.effects)
        self.assertIn(('subsystem', 'sftp'), fixture.requests)
        self.assertNotIn(('forbidden', 'exec'), fixture.requests)
        self.assertNotIn(('forbidden', 'pty'), fixture.requests)
        self.assertFalse(owner._thread.daemon)
        owner.close()
        self.assertTrue(owner.wait(5))
        self.assertIsNotNone(owner._returncode)

    def test_actual_recursive_upload_and_download(self):
        fixture = self.rig()
        owner = self.ready(fixture)
        self.authorize(owner)
        source = fixture.local_root / 'tree ☃'
        (source / 'empty').mkdir(parents=True)
        (source / 'large file').write_bytes(bytes(range(256)) * 8192)
        request = owner.request('plan', operation='upload', sources=[str(source)],
                                destination='/home/pi/CloudStick-Transfers')
        plan = self.reply(owner, request, 'plan')
        confirm = owner.request('confirm', plan_id=plan['plan_id'], approved=True)
        events = []

        def complete():
            events.extend(owner.events())
            return any(e['event'] == 'job' and e.get('request_id') == confirm and e['state'] == 'complete'
                       and e['verification'] == 'sha256-readback' for e in events)

        until(complete)
        self.assertTrue((fixture.server_root / 'home/pi/CloudStick-Transfers/tree ☃/empty').is_dir())
        output = fixture.local_root / 'download'
        output.mkdir()
        plan = self.reply(owner, owner.request('plan', operation='download',
                          sources=['/home/pi/CloudStick-Transfers/tree ☃'], destination=str(output)), 'plan')
        confirm = owner.request('confirm', plan_id=plan['plan_id'], approved=True)
        events.clear()

        def downloaded():
            events.extend(owner.events())
            return any(e['event'] == 'job' and e.get('request_id') == confirm and e['state'] == 'complete'
                       and e['verification'] == 'sha256-local-reread' for e in events)

        until(downloaded)
        self.assertEqual((output / 'tree ☃/large file').read_bytes(), (source / 'large file').read_bytes())

    def batch_terminal(self, owner, request_id, events):
        def poll():
            events.extend(owner.events())
            return next((e for e in events if e['event'] == 'job' and
                         e['job_id'] == request_id and e['role'] == 'batch' and
                         e['state'] in ('complete', 'skipped', 'failed', 'cancelled', 'unknown')), None)
        return until(poll)

    def test_virtual_usb_readonly_download_no_remote_writes(self):
        fixture = self.rig()
        mounts = fixture.server_root / 'proc/self/mountinfo'
        mounts.parent.mkdir(parents=True)
        mounts.write_bytes(b'32 1 7:0 / /mnt/cloudstick_ro ro,nodev - vfat /dev/loop0 ro\n')
        tree = fixture.server_root / 'mnt/cloudstick_ro/tree'
        (tree / 'empty').mkdir(parents=True)
        (tree / 'file ☃').write_bytes(b'synthetic read tree' * 4096)
        owner = self.ready(fixture)
        plan = self.reply(owner, owner.request('plan', operation='download',
                          sources=['/mnt/cloudstick_ro/tree'], destination=str(fixture.local_root)), 'plan')
        request = owner.request('confirm', plan_id=plan['plan_id'], approved=True)
        events = []
        self.assertEqual(self.batch_terminal(owner, request, events)['state'], 'complete')
        self.assertEqual((fixture.local_root / 'tree/file ☃').read_bytes(), (tree / 'file ☃').read_bytes())
        self.assertTrue((fixture.local_root / 'tree/empty').is_dir())
        self.assertFalse(fixture.effects)
        opened = []
        for label, raw in fixture.requests:
            if label == 'open':
                message = Message(raw)
                opened.append((message.get_text(), message.get_int()))
        self.assertTrue(opened)
        self.assertTrue(all((path.startswith('/mnt/cloudstick_ro/') or path == '/proc/self/mountinfo') and flags == 1 for path, flags in opened))
        self.assertFalse(any(label in ('write', 'mkdir', 'remove', 'rmdir', 'rename', 'extended')
                             for label, _ in fixture.requests))
        self.assertFalse(owner.status()['writable'])

    def test_cancel_pending_confirm_keeps_active_real_transfer_running(self):
        entered, release = threading.Event(), threading.Event()

        def pause_write(fixture, number, message):
            if not entered.is_set():
                entered.set()
                release.wait(5)
            return False

        fixture = self.rig(hooks={'write': pause_write})
        self.addCleanup(release.set)
        owner = self.ready(fixture)
        self.authorize(owner)
        first, second = fixture.local_root / 'first', fixture.local_root / 'second'
        first.write_bytes(b'a' * 100000)
        second.write_bytes(b'never sent')
        plans = [self.reply(owner, owner.request('plan', operation='upload', sources=[str(source)],
                            destination='/home/pi/CloudStick-Transfers'), 'plan') for source in (first, second)]
        active = owner.request('confirm', plan_id=plans[0]['plan_id'], approved=True)
        self.assertTrue(entered.wait(5))
        pending = owner.request('confirm', plan_id=plans[1]['plan_id'], approved=True)
        self.assertIsInstance(pending, str)
        self.assertTrue(owner.cancel(pending))
        self.assertFalse(owner._cancelled.is_set())
        self.assertEqual(owner._batch_job, active)
        release.set()
        events = []
        self.assertEqual(self.batch_terminal(owner, active, events)['state'], 'complete')
        cancelled = self.batch_terminal(owner, pending, events)
        self.assertEqual((cancelled['state'], cancelled['bytes']), ('cancelled', 0))
        self.assertEqual((fixture.server_root / 'home/pi/CloudStick-Transfers/first').read_bytes(), first.read_bytes())
        self.assertFalse((fixture.server_root / 'home/pi/CloudStick-Transfers/second').exists())
        for label, raw in fixture.requests:
            if label == 'open':
                self.assertNotIn('second', Message(raw).get_text())
        self.assertNotIn(plans[1]['plan_id'], owner._plans)
        self.assertEqual(owner.status()['state'], 'ready')

    def test_recovered_second_entry_denial_preserves_first_completion(self):
        def deny_second_open(fixture, number, message):
            if message.get_text() == '/home/pi/second':
                fixture.faults.add('deny')
            return False

        fixture = self.rig(hooks={'open': deny_second_open})
        (fixture.server_root / 'home/pi/first').write_bytes(b'first completed')
        (fixture.server_root / 'home/pi/second').write_bytes(b'refused second')
        owner = self.ready(fixture)
        plan = self.reply(owner, owner.request('plan', operation='download',
                          sources=['/home/pi/first', '/home/pi/second'],
                          destination=str(fixture.local_root)), 'plan')
        request = owner.request('confirm', plan_id=plan['plan_id'], approved=True)
        events = []
        batch = self.batch_terminal(owner, request, events)
        self.assertEqual((batch['state'], batch['bytes']), ('failed', 15))
        entries = {e['name']: e for e in events if e.get('batch_id') == request and e.get('role') == 'entry'}
        self.assertEqual(entries['first']['state'], 'complete')
        self.assertEqual(entries['second']['state'], 'failed')
        self.assertEqual((fixture.local_root / 'first').read_bytes(), b'first completed')
        self.assertFalse((fixture.local_root / 'second').exists())
        self.assertFalse(list(fixture.local_root.glob('.cloudstick-part-*')))
        self.assertEqual(self.reply(owner, owner.request('list', path=''), 'listing')['path'], '/home/pi')
        self.assertFalse(fixture.effects)

    def helper(self, fixture, response):
        helper = fixture.root / 'askpass'
        helper.write_text('#!/usr/bin/python3 -I\nprint(' + repr(response) + ')\n')
        helper.chmod(0o700)
        self.enterContext(patch.object(ssh_auth, 'HELPER', helper))
        self.enterContext(patch.dict(os.environ, {'DISPLAY': ':9999', 'XAUTHORITY': str(fixture.root / 'xauth')}, clear=True))

    def test_password_forced_external_helper_full_lifecycle(self):
        fixture = self.rig()
        self.helper(fixture, 'fixture-only')
        owner = self.ready(fixture, PASSWORD)
        self.assertTrue(owner.password_busy())
        self.assertEqual(set(fixture.auths), {'password'})
        owner.close()
        self.assertTrue(owner.wait(5))
        self.assertFalse(owner.password_busy())

    def test_wrong_password_no_sftp(self):
        fixture = self.rig()
        self.helper(fixture, 'wrong-synthetic')
        owner = fixture.session(authentication=PASSWORD)
        owner.start()
        self.assertFalse(wait_ready(owner))
        self.assertTrue(owner.wait(5))
        self.assertNotIn(('subsystem', 'sftp'), fixture.requests)
        self.assertFalse(fixture.effects)

    def test_changed_host_identity_no_authentication(self):
        fixture = self.rig()
        key, _ = generated_key()
        public = key.get_name() + ' ' + key.get_base64()
        with fixture.routes.registry.connect() as db:
            db.execute('UPDATE devices SET public_key=?, fingerprint=?', (public, fingerprint(public)))
        owner = fixture.session()
        owner.start()
        self.assertFalse(wait_ready(owner))
        self.assertTrue(owner.wait(5))
        self.assertEqual(fixture.auths, [])
        self.assertFalse(fixture.effects)

    def test_independent_devices_never_cross_populate(self):
        first, second = self.rig(), self.rig()
        a, b = self.ready(first), self.ready(second)
        self.assertNotEqual(a.generation, b.generation)
        (first.server_root / 'home/pi/only-first').write_bytes(b'a')
        (second.server_root / 'home/pi/only-second').write_bytes(b'b')
        ea = self.reply(a, a.request('list', path=''), 'listing')
        eb = self.reply(b, b.request('list', path=''), 'listing')
        self.assertEqual([e['name'] for e in ea['entries']], ['only-first'])
        self.assertEqual([e['name'] for e in eb['entries']], ['only-second'])
        a.close()
        self.assertTrue(a.wait(5))
        self.assertEqual(b.status()['state'], 'ready')

    def test_stalled_download_cancel_interrupts_owned_transport(self):
        entered = threading.Event()

        def stall_read(fixture, number, message):
            # Suppress the actual READ reply so cancellation interrupts protocol
            # I/O, rather than cancelling a queued batch before its first read.
            entered.set()
            return True

        fixture = self.rig(hooks={'read': stall_read})
        (fixture.server_root / 'home/pi/file').write_bytes(b'data')
        owner = self.ready(fixture)
        plan = self.reply(owner, owner.request('plan', operation='download',
                          sources=['/home/pi/file'], destination=str(fixture.local_root)), 'plan')
        request = owner.request('confirm', plan_id=plan['plan_id'], approved=True)
        self.assertTrue(entered.wait(5), 'Download did not reach the stalled SFTP READ')
        with owner._lock:
            self.assertEqual(owner._batch_job, request)
            active = owner._active_job
        self.assertIsInstance(active, str)
        self.assertNotEqual(active, request)
        self.assertTrue(owner.cancel(active))
        self.assertTrue(owner.wait(5))
        self.assertFalse((fixture.local_root / 'file').exists())
        self.assertFalse(list(fixture.local_root.glob('.cloudstick-part-*')))


if __name__ == '__main__':
    unittest.main()
