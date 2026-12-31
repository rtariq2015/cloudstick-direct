"""Offline Link reconnect checks. No system bus, SSH, hardware or real units."""
import json
import os
import shlex
import socket
import struct
import tempfile
import unittest
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from test_usb_eject import B, MOUNT, PIN, snapshot
import usb_eject as usb
import usb_hold as holder
import usb_reconnect as app
import usb_reconnect_pi as pi

TICKET = '45-' + 'a' * 32
SIZE = PIN['bytes']
UUID = PIN['uuid']


class Guard(unittest.TestCase):
    def setUp(self):
        tmp = Path(self.enterContext(tempfile.TemporaryDirectory()))
        watch = self.w = SimpleNamespace(RUN=tmp/'watch', CAPTURE=tmp/'worker', SYS=tmp/'sys',
                                         ERRORS=(OSError,), admission=Mock(side_effect=nullcontext))
        for p in (watch.RUN, watch.CAPTURE, tmp/'update'):
            p.mkdir()
        self.enterContext(patch.multiple(pi, UPDATE=tmp/'update', CLAIMS=tmp, INSTALLER=tmp/'setup',
                                          PAUSE=tmp/'sock'))
        # Exercise all path checks on a private fixture as its unprivileged owner.
        real = pi.protected
        self.enterContext(patch.object(pi, 'protected',
                                       side_effect=lambda p, **kw: real(p, owner=os.getuid(), **kw)))
        self.ticket = watch.RUN/'handoff'
        self.ticket.write_text(TICKET)
        self.capture = watch.CAPTURE/'captured'
        self.capture.symlink_to(TICKET)
        self.status = watch.RUN/'status'
        self.status.write_text('ejected\n')
        self.block = watch.SYS/'class/block/loop0'
        (self.block/'loop').mkdir(parents=True)
        for key, val in [('ro', '1'), ('loop/offset', '0'), ('loop/sizelimit', '0')]:
            (self.block/key).write_text(val)
        self.record = f'TYPE=vfat\nUUID={UUID}\nLABEL=CLOUDSTICK'
        self.service = 'ActiveState=active\nSubState=running\nInvocationID=' + '2'*32
        watch.run = lambda exe, *args: {
            '/usr/bin/systemctl': '72' if 'MainPID' in args else self.service,
            '/usr/bin/findmnt': '/dev/loop0', '/usr/sbin/blkid': self.record}[exe]
        watch.check_mount = Mock(return_value=(7, 12, SIZE))
        self.port = SimpleNamespace(controller='usb', instance=45, state='configured', loaded=False,
                                    suspended=False, status='ejected')
        watch.read_port = Mock(return_value=self.port)
        watch.restart_gadget = Mock(side_effect=self.reload)
        self.peer = Mock()
        self.peer.recv.side_effect = BlockingIOError
        self.pause = self.enterContext(patch.object(pi, 'clean_scan', return_value=nullcontext(self.peer)))
        self.enterContext(patch.object(pi.time, 'sleep'))

    def reload(self):
        self.port.loaded = True
        self.port.instance += 1
        self.port.status = 'configured'
        self.status.write_text('configured')
        self.ticket.unlink()

    def action(self):
        pi.reconnect(self.w, TICKET, SIZE, UUID)

    def test_reconnect_only_one_service_and_verify(self):
        self.action()
        self.w.restart_gadget.assert_called_once_with()
        self.assertEqual(self.w.check_mount.call_count, 2)
        self.assertEqual(self.w.admission.call_count, 1)
        self.pause.assert_called_once_with(self.w)

    def test_uncertain_effect_consumes_only_claim(self):
        self.w.restart_gadget.side_effect = OSError
        with self.assertRaisesRegex(pi.Blocked, 'unconfirmed'):
            self.action()
        with self.assertRaisesRegex(pi.Blocked, 'claimed'):
            self.action()
        self.w.restart_gadget.assert_called_once()

    def test_postcheck_never_reports_false_success(self):
        self.w.check_mount.side_effect = [(7, 12, SIZE), (7, 99, SIZE)]
        with self.assertRaisesRegex(pi.Blocked, 'unconfirmed'):
            self.action()
        self.w.restart_gadget.assert_called_once()

    def test_no_return_or_watcher_not_ready(self):
        self.w.restart_gadget.side_effect = None
        with self.assertRaisesRegex(pi.Blocked, 'unconfirmed'):
            self.action()
        self.w.restart_gadget.assert_called_once()

    def test_busy_update_locks_and_migration(self):
        for lock in (pi.UPDATE/'lock', pi.INSTALLER):
            with pi.exclusive(lock), self.assertRaises(BlockingIOError):
                self.action()
        for record in ({'phase': 'updater-install'}, {'phase': 'confirmed', 'pending_report': {}}):
            (pi.UPDATE/'transaction.json').write_text(json.dumps(record))
            with self.assertRaisesRegex(pi.Blocked, 'update'):
                self.action()
        self.pause.assert_not_called()
        self.w.restart_gadget.assert_not_called()

    def test_wrong_or_unavailable_receipt(self):
        self.capture.unlink()
        with self.assertRaisesRegex(pi.Blocked, 'backup'):
            self.action()
        self.capture.symlink_to('45-' + 'b'*32)
        with self.assertRaisesRegex(pi.Blocked, 'backup'):
            self.action()
        self.w.restart_gadget.assert_not_called()

    def test_replaced_ticket_and_service_after_scan(self):
        def swap():
            other = self.ticket.with_name('replacement')
            other.write_text(TICKET)
            other.replace(self.ticket)
            return nullcontext()

        self.w.admission.side_effect = swap
        with self.assertRaisesRegex(pi.Blocked, 'drive'):
            self.action()
        self.w.admission.side_effect = nullcontext
        with patch.object(pi, 'service_instances', side_effect=[['a'], ['b']]), self.assertRaises(pi.Blocked):
            self.action()
        self.w.restart_gadget.assert_not_called()

    def test_suspended_detached_or_loaded_refused(self):
        for attrs in ({'loaded': True}, {'suspended': True}, {'state': 'not attached'}, {'instance': 99}):
            with patch.multiple(self.port, **attrs), self.assertRaisesRegex(pi.Blocked, 'drive'):
                self.action()
        self.pause.assert_not_called()
        self.w.restart_gadget.assert_not_called()

    def test_no_mismatch_or_partial_loop(self):
        with self.assertRaises(pi.Blocked):
            pi.reconnect(self.w, TICKET, SIZE-1, UUID)
        with self.assertRaises(pi.Blocked):
            pi.reconnect(self.w, TICKET, SIZE, 'EEEE-1234')
        (self.block/'loop/offset').write_text('512')
        with self.assertRaises(pi.Blocked):
            self.action()
        self.w.restart_gadget.assert_not_called()

    def test_worker_left_or_scan_held(self):
        self.peer.recv.side_effect = None
        self.peer.recv.return_value = b''
        with self.assertRaisesRegex(pi.Blocked, 'backup'):
            self.action()
        self.w.admission.side_effect = BlockingIOError
        with self.assertRaises(BlockingIOError):
            self.action()
        self.w.restart_gadget.assert_not_called()

    def test_worker_protocol_checks_sender_and_no_existing_socket_replacement(self):
        # Exercise the actual handshake using an in-process stand-in for the kernel peer.
        self.pause.side_effect = self.handshake
        pi.PAUSE.touch()
        with self.assertRaisesRegex(pi.Blocked, 'busy'):
            self.action()
        pi.PAUSE.unlink()
        with patch.object(socket, 'socket') as factory, patch.object(os, 'chown'):
            listener = factory.return_value.__enter__.return_value
            listener.bind.side_effect = lambda p: Path(p).touch()
            listener.accept.return_value = (factory.return_value, None)
            channel = factory.return_value
            for pid, uid, message in ((73, 1000, b'P'), (72, 999, b'P'), (72, 1000, b'X')):
                channel.getsockopt.return_value = struct.pack('3i', pid, uid, 1000)
                channel.recv.return_value = message
                with self.assertRaisesRegex(pi.Blocked, 'backup'):
                    self.action()
                self.assertFalse(pi.PAUSE.exists())
            listener.accept.side_effect = TimeoutError
            with self.assertRaisesRegex(pi.Blocked, 'backup'):
                self.action()
            self.w.restart_gadget.assert_not_called()
            listener.accept.side_effect = None
            channel.recv.side_effect = [b'P', BlockingIOError]
            self.action()
            self.w.restart_gadget.assert_called_once()

    handshake = staticmethod(pi.clean_scan)


class Holder(unittest.TestCase):
    def test_pin_must_be_the_same_generation_and_read_only(self):
        with (patch.object(holder, 'validate', return_value=12),
              patch.object(os, 'open', return_value=70) as opened, patch.object(os, 'close') as closed,
              patch.object(os, 'fstat', return_value=SimpleNamespace(st_mode=0o060600, st_rdev=12)),
              patch.object(holder.fcntl, 'ioctl', return_value=struct.pack('=Q', 41)) as ioctl,
              patch.object(os, 'write') as reply, patch.object(os, 'read', return_value=b'') as read):
            with self.assertRaises(ValueError):
                holder.hold('/dev/sdz', '42', PIN)
            reply.assert_not_called()
            closed.assert_called_once_with(70)
            ioctl.return_value = struct.pack('=Q', 42)
            holder.hold('/dev/sdz', '42', PIN)
            self.assertEqual(opened.call_args.args[1], os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC | os.O_NONBLOCK)
            reply.assert_called_once_with(1, b'P')
            read.assert_called_once_with(0, 1)
            self.assertEqual(closed.call_count, 2)

    def test_only_whole_disks_and_decimal_sequences(self):
        for name, seq in [('/dev/sdz1', '1'), ('/dev/nvme0', '1'), ('/dev/sdz', '-1'), ('/tmp/sdz', '1')]:
            with self.assertRaises(ValueError):
                holder.validate(name, seq, PIN)

    def test_guard_exits_before_pin(self):
        with (patch.object(app.os.path, 'isfile', return_value=True), patch.object(app.subprocess, 'Popen') as popen,
              patch.object(app.select, 'select', return_value=([1], [], []))):
            proc = popen.return_value.__enter__.return_value
            proc.stdout.read.return_value = b''
            with self.assertRaises(usb.Stop), app.hold_disk(SimpleNamespace(device='/dev/sdz', sequence='42')):
                self.fail('Did not obtain an instance pin')
            self.assertEqual(popen.call_args.args[0], ['/usr/bin/pkexec', '--disable-internal-agent',
                             '/usr/lib/cloudstick-link/usb-hold', '/dev/sdz', '42'])
            proc.stdin.close.assert_called_once()


class AutoMount(unittest.TestCase):
    def setUp(self):
        self.disks = Mock()
        self.disks.mount.return_value = MOUNT
        self.seq = self.enterContext(patch.object(usb, 'sequence', return_value='42'))
        self.paths = self.enterContext(patch.object(usb, 'mounts', return_value=[]))
        self.enterContext(patch.object(app.time, 'sleep'))
        self.ready = usb.identify(snapshot(), PIN)
        self.mounted = usb.replace(self.ready, mounted=True)
        self.check = Mock()
        self.pin = Mock()
        self.pin.poll.return_value = None
        self.hold = self.enterContext(patch.object(app, 'hold_disk', side_effect=lambda _: nullcontext(self.pin)))
        self.writable = self.enterContext(patch.object(app, 'writable_mount', return_value=True))

    def perform(self):
        return app.mount_returned(self.disks, PIN, self.ready, self.check)

    def test_desktop_already_mounted(self):
        self.disks.objects.return_value = snapshot(True)
        self.paths.return_value = [MOUNT]
        self.assertEqual(self.perform(), self.mounted)
        self.disks.mount.assert_not_called()
        self.hold.assert_not_called()

    def test_pin_loss_or_changed_device_inside_guard_stops(self):
        self.disks.objects.return_value = snapshot()
        self.pin.poll.return_value = 1
        with self.assertRaises(usb.Stop):
            self.perform()
        self.pin.poll.return_value = None
        self.seq.side_effect = ['42', '43']
        with self.assertRaises(usb.Stop):
            self.perform()
        self.disks.mount.assert_not_called()

    def test_late_or_lost_reply_never_resubmits(self):
        for error in (None, usb.Stop(usb.UNKNOWN)):
            self.disks.reset_mock()
            self.disks.mount.side_effect = error
            self.disks.objects.side_effect = [snapshot(), snapshot(), snapshot(), snapshot(), snapshot(True), snapshot(True)]
            self.paths.side_effect = [[], [], [], [MOUNT], [MOUNT], [MOUNT]]
            self.assertEqual(self.perform(), self.mounted)
            self.disks.mount.assert_called_once_with(self.ready)

    def test_denied_no_retry_or_unmount(self):
        self.disks.objects.return_value = snapshot()
        self.disks.mount.side_effect = usb.Stop(usb.DENIED)
        with self.assertRaisesRegex(usb.Stop, 'Check drive'):
            self.perform()
        self.disks.mount.assert_called_once_with(self.ready)
        self.disks.release.assert_not_called()

    def test_wrong_drive_or_changed_pairing_before_mount(self):
        self.disks.objects.return_value = snapshot()
        self.seq.return_value = '43'
        with self.assertRaises(usb.Stop):
            self.perform()
        self.seq.return_value = '42'
        self.check.side_effect = usb.Stop('pairing changed')
        with self.assertRaises(usb.Stop):
            self.perform()
        self.check.side_effect = None
        self.disks.objects.return_value[B][usb.BLOCK]['IdUUID'] = 'DEAD-BEEF'
        with self.assertRaises(usb.Stop):
            self.perform()
        self.disks.mount.assert_not_called()

    def test_swapped_device_after_mount_is_never_accepted(self):
        self.disks.objects.side_effect = [snapshot(), snapshot(), snapshot(True)]
        self.paths.side_effect = [[], [], [MOUNT]]
        self.seq.side_effect = ['42', '42', '43']
        with self.assertRaises(usb.Stop):
            self.perform()
        self.disks.mount.assert_called_once()
        self.disks.release.assert_not_called()

    def test_unexpected_path_and_read_only_stop(self):
        self.disks.objects.return_value = snapshot()
        self.disks.mount.return_value = MOUNT + '1'
        with self.assertRaises(usb.Stop):
            self.perform()
        self.disks.objects.return_value = snapshot(True)
        self.paths.return_value = [MOUNT]
        self.writable.return_value = False
        with self.assertRaises(usb.Stop):
            self.perform()
        self.disks.mount.assert_called_once()


class MountCheck(unittest.TestCase):
    def test_actual_mount_is_checked_without_opening_files(self):
        disk = SimpleNamespace(number=123)
        with (patch.object(usb, 'mounts', return_value=[MOUNT]), patch.object(app, 'Path') as path,
              patch.object(app.os, 'access', return_value=True) as access, patch.object(app.os, 'statvfs') as fs):
            node = path.return_value
            node.resolve.return_value = node
            node.stat.return_value.st_dev = disk.number
            fs.return_value.f_flag = 0
            self.assertTrue(app.writable_mount(disk, PIN, MOUNT))
            self.assertFalse(app.writable_mount(disk, PIN, MOUNT+'1'))
            fs.return_value.f_flag = os.ST_RDONLY
            self.assertFalse(app.writable_mount(disk, PIN, MOUNT))
            fs.return_value.f_flag = 0
            node.stat.return_value.st_dev = 124
            self.assertFalse(app.writable_mount(disk, PIN, MOUNT))
            node.stat.return_value.st_dev = disk.number
            access.return_value = False
            self.assertFalse(app.writable_mount(disk, PIN, MOUNT))
            node.open.assert_not_called()


class Link(unittest.TestCase):
    def setUp(self):
        self.data = {'ip': 'fixture'}
        self.target = object()
        self.disks = Mock()
        self.empty = snapshot(empty=True)
        self.disks.objects.return_value = self.empty
        self.enterContext(patch.object(usb, 'Disks', return_value=self.disks))
        self.paths = self.enterContext(patch.object(usb, 'mounts', return_value=[]))
        self.disks.mount.side_effect = self.attach
        self.enterContext(patch.object(app, 'hold_disk', side_effect=lambda _: nullcontext(Mock(poll=lambda: None))))
        self.enterContext(patch.object(app, 'writable_mount', return_value=True))
        self.enterContext(patch.object(usb, 'sequence', return_value='1'))
        self.enterContext(patch.object(usb, 'enrollment', return_value=PIN))
        self.enterContext(patch.object(app.link, 'profile_lock', side_effect=lambda _: nullcontext()))
        self.enterContext(patch.object(app.link, 'read', return_value=self.data))
        self.enterContext(patch.object(app.delivery, 'destination', return_value=('alias', 'pin')))
        self.hold = self.enterContext(patch.object(app.delivery, 'install_hold', return_value=False))
        self.good = {'USB monitor': 'Running', 'Filen backup': 'Running', 'USB access': 'Read-only'}
        self.enterContext(patch.object(app.remote, 'inspect', return_value=(self.good, {app.remote.STATUS}, None)))
        self.login = self.enterContext(patch.object(app, 'sign_in', side_effect=self.authorize))
        self.enterContext(patch.object(app.time, 'sleep'))

    def attach(self, disk):
        self.paths.return_value = [MOUNT]
        self.disks.objects.return_value = snapshot(True)
        return MOUNT

    def test_no_mount_when_backup_blocks_reconnect(self):
        self.login.side_effect = None
        self.login.return_value = 'backup'
        self.assertFalse(app.run(self.target, self.data)[2])
        self.disks.mount.assert_not_called()

    def test_failed_mount_reports_handoff_without_repeating_it(self):
        self.disks.mount.side_effect = usb.Stop(usb.DENIED)
        self.assertEqual(app.run(self.target, self.data), (None, app.MOUNT_FAILED, False))
        self.login.assert_called_once()
        self.disks.mount.assert_called_once()
        self.disks.release.assert_not_called()

    def authorize(self, ip, alias, data, verify):
        verify()
        self.disks.objects.return_value = snapshot()
        return 'loaded'

    def test_saved_reconnect_uses_one_session_and_rechecks_drive(self):
        with (patch.object(app.pi_login, 'enabled', return_value=True),
              patch.object(app.saved_session, 'connect') as connect):
            transport = connect.return_value.__enter__.return_value
            transport.ticket.return_value = SimpleNamespace(stdout=TICKET.encode(), returncode=0)

            def complete(action):
                self.assertEqual(action, app.operation(TICKET, SIZE, UUID))
                self.disks.objects.return_value = snapshot()
                return b'CLOUDSTICK USB loaded', 0

            transport.admin.side_effect = complete
            self.assertTrue(app.run(self.target, self.data)[2])
            connect.assert_called_once()
            transport.admin.assert_called_once()
            self.disks.mount.assert_called_once()
            self.login.assert_not_called()

    def test_unavailable_saved_login_never_falls_back(self):
        with (patch.object(app.pi_login, 'enabled', return_value=True),
              patch.object(app.saved_session, 'connect', side_effect=app.pi_login.Unavailable) as connect):
            self.assertEqual(app.run(self.target, self.data), (None, app.pi_login.NOTICE, False))
            connect.assert_called_once()
            self.login.assert_not_called()

    def test_empty_then_stable_correct_volume(self):
        disk, _, ok = app.run(self.target, self.data)
        self.assertTrue(ok)
        self.assertEqual(disk.device, '/dev/sdz')
        self.assertTrue(disk.mounted)
        self.disks.mount.assert_called_once()
        self.login.assert_called_once()
        self.disks.release.assert_not_called()

    def test_no_login_if_busy_or_media_present(self):
        for obj in (snapshot(), snapshot(mounted=True), {}):
            self.disks.objects.return_value = obj
            self.assertFalse(app.run(self.target, self.data)[2])
        self.disks.objects.return_value = self.empty
        self.hold.return_value = True
        self.assertFalse(app.run(self.target, self.data)[2])
        self.hold.return_value = False
        self.good['Filen backup'] = 'Unknown'
        self.assertFalse(app.run(self.target, self.data)[2])
        self.login.assert_not_called()

    def test_no_second_submission_if_drive_swaps_or_reply_lost(self):
        self.login.side_effect = None
        self.login.return_value = 'loaded'
        wrong = snapshot()
        wrong[B][usb.BLOCK]['IdUUID'] = '1111-1111'
        self.disks.objects.side_effect = [self.empty, self.empty, wrong]
        with patch.object(app.time, 'monotonic', side_effect=[0, 1, 40]):
            self.assertFalse(app.run(self.target, self.data)[2])
        self.login.assert_called_once()
        self.disks.release.assert_not_called()

    def test_slot_rechecked_at_login(self):
        self.disks.objects.side_effect = [self.empty, self.empty, snapshot()]
        self.assertFalse(app.run(self.target, self.data)[2])
        self.login.assert_called_once()

    def test_only_fixed_command_and_exact_reply(self):
        parts = shlex.split(app.operation(TICKET, SIZE, UUID))
        self.assertEqual(parts[:2], ['/usr/bin/sudo', '-k'])
        self.assertEqual(parts[-7:-4], ['/usr/bin/python3', '-ISB', '-c'])
        self.assertEqual(parts[-3:], [TICKET, str(SIZE), UUID])
        for args in ((TICKET+' x', SIZE, UUID), (TICKET, True, UUID), (TICKET, SIZE, UUID+'x')):
            with self.assertRaises(ValueError):
                app.operation(*args)
        self.assertEqual(app.parse(b'CLOUDSTICK USB loaded', 0), 'loaded')
        for text, code in ((None, 0), (b'CLOUDSTICK USB loaded', 1), (b'CLOUDSTICK USB backup', 0)):
            self.assertEqual(app.parse(text, code), 'unconfirmed')
