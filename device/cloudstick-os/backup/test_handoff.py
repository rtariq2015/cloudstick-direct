"""Disposable filesystem, fake kernel observations and clock. No device or network."""
import contextlib
import hashlib
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import protection
import source
from test_protection import Fixture, valid


class Handoff(unittest.TestCase):
    def setUp(self):
        temp = self.enterContext(tempfile.TemporaryDirectory())
        self.base = Path(temp)
        self.usb = self.base / 'usb'
        self.usb.mkdir()
        self.file = self.usb / 'report'
        self.file.write_bytes(b'part')
        queue = self.base / 'queue'
        queue.mkdir(mode=0o700)
        self.now = 0
        self.mount = '1'
        self.unit = ('123.usb', 99)
        self.loaded = True
        self.state = 'configured'
        self.view = source.ReleasedView()
        self.remote = Fixture()
        self.q = self.enterContext(contextlib.closing(protection.Backup(queue, 'offline', 0, lambda: self.now)))
        self.enterContext(patch.object(source, 'medium', lambda: (self.unit, self.loaded, self.state)))
        self.enterContext(patch.object(source, 'validate', lambda fd: self.mount))
        self.enterContext(patch.object(source, 'TICKET', self.base / 'handoff'))
        self.enterContext(patch.object(source, 'RECEIPT', self.base / 'captured'))

        source.TICKET.write_text('99-' + 'a' * 32)

    def scan(self):
        self.now += 30
        return self.q.scan(self.usb, self.view)

    def eject(self):
        self.loaded = False
        with self.assertRaises(protection.AwaitEject):
            self.scan()
        self.mount = '2'

    def test_paused_copy_does_not_even_open_until_eject_and_refresh(self):
        with patch.object(protection, 'observe', side_effect=AssertionError):
            for self.state in ('configured', 'suspended', 'not attached'):
                for _ in range(15):
                    with self.assertRaises(protection.AwaitEject):
                        self.scan()
                self.assertEqual(self.q.send_one(self.remote), 'idle')
            self.file.write_bytes(b'part and the rest')
            self.eject()
            self.mount = '1'
            with self.assertRaises(protection.AwaitEject):
                self.scan()
        self.mount = '3'
        for _ in range(10):
            self.assertEqual(self.scan()['waiting'], 1)
        self.assertEqual(self.scan()['queued'], 1)
        self.assertEqual(self.q.send_one(self.remote), 'verified')
        self.assertEqual(self.remote.store, {'/Trial/Current/report': self.file.read_bytes()})

    def test_reload_while_freezing(self):
        self.eject()
        for _ in range(10):
            self.scan()
        original = protection.observe

        def race(*args):
            digest = original(*args)
            if len(args) == 4:
                self.loaded = True
            return digest

        with patch.object(protection, 'observe', race), self.assertRaises(protection.ViewLost):
            self.scan()
        self.assertEqual(self.q.send_one(self.remote), 'idle')
        self.assertFalse(list(self.q.state.glob('copy-*')))

    def test_new_controller_requires_another_refresh(self):
        self.eject()
        self.scan()
        self.unit = ('123.usb', 100)
        source.TICKET.write_text('100-' + 'a' * 32)
        with self.assertRaises(protection.AwaitEject):
            self.scan()
        with patch.object(source, 'medium', side_effect=OSError), self.assertRaises(OSError):
            self.scan()
        self.mount = '3'
        source.TICKET.write_text('100-' + 'b' * 32)
        with self.assertRaises(protection.AwaitEject):
            self.scan()

    def test_same_unit_new_ticket_blocks_stale_view_and_receipt(self):
        self.eject()
        self.scan()
        source.TICKET.write_text('99-' + 'b' * 32)
        self.view.captured()
        self.assertFalse(os.path.lexists(source.RECEIPT))
        with self.assertRaises(protection.AwaitEject):
            self.scan()
        source.TICKET.unlink()
        with self.assertRaises(FileNotFoundError):
            self.scan()

    def test_stop_at_first_lost_view(self):
        self.eject()
        (self.usb / 'second').write_bytes(b'second')
        original = protection.observe

        def change(*args):
            self.loaded = True
            return original(*args)

        with patch.object(protection, 'observe', side_effect=change) as seen, self.assertRaises(protection.ViewLost):
            self.scan()
        self.assertEqual(seen.call_count, 1)

    def test_production_loop_does_not_acknowledge_early(self):
        self.loaded = False
        ticket = '99-' + 'a' * 32
        source.TICKET.write_text(ticket)
        stages = []
        self.q.reporter = lambda stage, *_: stages.append(stage)
        pauses = []
        self.q.update_pause = lambda _: pauses.append(self.now)
        self.is_set = lambda: self.now > 360

        def wait(delay):
            if self.now < 330:
                self.assertFalse(os.path.lexists(source.RECEIPT))
            self.mount = '2'
            self.now += delay

        self.wait = wait
        protection.run(self.q, self.usb, self.view, self.remote, self)
        self.assertEqual(os.readlink(source.RECEIPT), ticket)
        self.assertEqual(stages[0], 'eject')
        self.assertEqual(self.remote.store, {'/Trial/Current/report': b'part'})
        self.assertEqual(pauses, [360])

    def test_prior_frozen_transfer_and_disconnected_update_still_work(self):
        self.eject()
        for _ in range(11):
            self.scan()
        self.loaded = True
        self.state = 'not attached'
        pauses = []
        self.q.update_pause = lambda _: pauses.append(self.now)
        self.is_set = lambda: self.now > 390
        self.wait = lambda delay: setattr(self, 'now', self.now + delay)
        protection.run(self.q, self.usb, self.view, self.remote, self)
        self.assertEqual(self.q.counts()['verified_versions'], 1)
        self.assertEqual(pauses, [390])

    def test_same_size_rewrite_on_release(self):
        self.eject()
        for _ in range(8):
            self.scan()
        stamp = self.file.stat().st_mtime_ns
        self.file.write_bytes(b'done')
        os.utime(self.file, ns=(stamp, stamp))
        self.scan()
        self.scan()
        self.assertEqual(self.scan()['queued'], 0)
        for _ in range(10):
            self.scan()
        self.assertEqual(self.q.send_one(self.remote), 'verified')
        self.assertEqual(self.remote.store['/Trial/Current/report'], b'done')


class KernelView(unittest.TestCase):
    def test_real_reader_with_fake_sysfs(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        port = root / '123.usb'
        dev = root / 'devices/123.usb'
        port_real = dev / 'udc/123.usb'
        port_real.mkdir(parents=True)
        ctrl = root / 'controller'
        ctrl.mkdir()
        (ctrl / port.name).symlink_to(port_real)
        (port_real / 'device').symlink_to(dev)
        (root / 'dwc2').mkdir()
        (dev / 'driver').symlink_to(root / 'dwc2')
        (port_real / 'function').write_text('g_mass_storage\n')
        (port_real / 'state').write_text('configured\n')
        lun = dev / 'gadget/lun0'
        lun.mkdir(parents=True)
        path = lun / 'file'
        with patch.object(source, 'CONTROLLERS', ctrl):
            path.write_text(str(source.IMAGE) + '\n')
            self.assertTrue(source.medium()[1])
            path.write_bytes(b'')
            self.assertFalse(source.medium()[1])
            path.write_text('unknown\n')
            with self.assertRaises(protection.Deferred):
                source.medium()
            path.write_bytes(b'')
            (dev / 'gadget/lun1').mkdir()
            with self.assertRaises(protection.Deferred):
                source.medium()


class Conflict(unittest.TestCase):
    def setUp(self):
        base = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.usb = base / 'usb'
        self.usb.mkdir()
        self.state = base / 'state'
        self.state.mkdir(mode=0o700)
        self.remote = Fixture()
        self.remote.mkdir('/Trial/Current')
        self.key = '/Trial/Current/test'
        self.history = '/Trial/History/' + hashlib.sha256(b'old').hexdigest() + '/test'
        self.clock = 0
        self.open()

    def open(self):
        self.q = protection.Backup(self.state, 'offline', 0, lambda: self.clock, quiet=60)

    def tearDown(self):
        self.q.close()

    def stage(self, data):
        (self.usb / 'test').write_bytes(data)
        self.q.scan(self.usb, valid)
        self.clock += 61
        self.assertEqual(self.q.scan(self.usb, valid)['queued'], 1)

    def send(self):
        return self.q.send_one(self.remote)

    def test_untracked_exact_file_preserved_across_restart(self):
        self.remote.store[self.key] = b'other'
        self.stage(b'new')
        for _ in range(2):
            self.assertEqual(self.send(), 'retry')
            self.assertFalse(self.remote.writes)
            self.assertEqual(self.remote.store[self.key], b'other')
            self.assertEqual(self.q.counts()['pending_versions'], 1)
            self.q.close()
            self.open()
        del self.remote.store[self.key]  # owner resolves conflict in the fake store
        self.assertEqual(self.send(), 'verified')

    def test_existing_identical_copy_needs_no_write(self):
        self.remote.store[self.key] = b'new'
        self.stage(b'new')
        self.assertEqual(self.send(), 'verified')
        self.assertFalse(self.remote.writes)

    def test_history_collision(self):
        self.stage(b'old')
        self.assertEqual(self.send(), 'verified')
        self.remote.store[self.history] = b'bad'
        self.stage(b'new')
        before = dict(self.remote.store)
        self.assertEqual(self.send(), 'retry')
        self.assertEqual(before, self.remote.store)
        self.assertEqual(self.q.counts()['pending_versions'], 1)

    def test_changed_after_archive(self):
        self.stage(b'old')
        self.assertEqual(self.send(), 'verified')
        self.stage(b'new')
        archive = self.remote.archive

        def change(*args):
            archive(*args)
            self.remote.store[self.key] = b'xyz'

        with patch.object(self.remote, 'archive', change):
            self.assertEqual(self.send(), 'retry')
        self.assertEqual(self.remote.store, {self.key: b'xyz', self.history: b'old'})

    def test_recover_missing_current_after_verified_archive(self):
        self.stage(b'old')
        self.assertEqual(self.send(), 'verified')
        self.stage(b'new')
        self.remote.store[self.history] = self.remote.store.pop(self.key)
        self.assertEqual(self.send(), 'verified')
        self.assertEqual(self.remote.store, {self.key: b'new', self.history: b'old'})

    def test_unknown_upload_outcome_is_idempotent(self):
        self.stage(b'old')
        self.assertEqual(self.send(), 'verified')
        self.stage(b'new content')
        upload = self.remote.upload

        def interrupt(*args, **kw):
            upload(*args, **kw)
            raise TimeoutError

        with patch.object(self.remote, 'upload', interrupt):
            self.assertEqual(self.send(), 'retry')
        writes = self.remote.writes.copy()
        self.q.close()
        self.open()
        self.assertEqual(self.send(), 'verified')
        self.assertEqual(writes, self.remote.writes)
        self.assertEqual(self.remote.store, {self.key: b'new content', self.history: b'old'})
