"""Offline route, device and rollback exercises with real temporary files."""
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import account_events as events
import website_name as wn

ts, site = wn.ts, wn.site
OLD = 'https://garden.example.ts.net'
NEW = 'https://my-files.example.ts.net'


def route(url):
    at = url.removeprefix('https://') + ':443'
    return {'TCP': {'443': {'HTTPS': True}},
            'Web': {at: {'Handlers': {'/': {'Proxy': ts.FUNNEL_TARGET}}}},
            'AllowFunnel': {at: True}}


class Names(unittest.TestCase):
    def test_only_a_machine_label(self):
        self.assertEqual(events.named_origin(OLD, 'my-files'), NEW)
        self.assertTrue(events.named_origin(OLD, 'n' * 63))
        for name in ('', 'x/y', 'a.b', 't.test.ts.net', 'a_', '2', 'x'*64, 'e\n', '-a', 'a-', 'a&b', 'é', '--help'):
            with self.assertRaises(ValueError, msg=repr(name)):
                events.named_origin(OLD, name)
        for url in (OLD + '/login', NEW + '.invalid', 'http://garden.example.ts.net', 'https://example.ts.net'):
            with self.assertRaises(ValueError):
                events.named_origin(url, 'my-files')

    def test_independent_bounded_challenge(self):
        with patch.object(wn.secrets, 'token_hex', return_value='a'*32), patch.object(wn.account, 'emit_event'), \
                patch.object(wn.select, 'select', return_value=([1], [], [])):
            for content in (b'b'*32 + b' approve\n', b'a'*32 + b' xx', b'a'*32 + b' ' + b'x'*100 + b'\n'):
                with patch.object(wn.sys, 'stdin', SimpleNamespace(buffer=io.BytesIO(content))), \
                        self.assertRaises(wn.account.AccountSetupBlocked):
                    wn.request('approve-name', NEW)


class WebsiteChange(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.current = self.route = OLD
        self.node = 'stable-device'
        self.changes = []
        self.events = []
        self.record = self.root / 'state.json'
        self.address = self.root / 'address'
        self.original = b"PUBLIC = '" + OLD.encode() + b"'\n"
        files = ('web.py', 'guardian.py')
        for name in files:
            (self.root / name).write_bytes(self.original)
        self.record.write_text(json.dumps({'state': 'LOCAL_COMMISSIONED', 'origin': OLD,
            'installed_hashes': dict.fromkeys(files, site.digest(self.original)), 'unchanged': 123}))
        self.address.write_text(OLD)
        self.record_before = self.record.read_bytes()

        def bind(module, **values):
            for key, value in values.items():
                self.enterContext(patch.object(module, key, value))

        bind(site, DIRECTORY=self.root / 'original', RECORD=self.record, FILES=files, open_source=self.open_source)
        bind(wn, PENDING=self.root / 'pending', UPDATE_HOLD=self.root / 'hold',
             SAVED=self.address, command=self.command,
             check_root_directory=lambda path: self.assertIn(path, [self.root, *self.root.parents]))
        bind(wn.account, require_context=lambda: None, _LOCAL_GUIDE=True, emit_event=self.event)
        self.enterContext(patch.object(wn, 'request', side_effect=['my-files', 'approve']))
        self.enterContext(patch.object(site.os, 'fchown'))
        bind(ts, read_status=lambda: {'BackendState':'Running', 'Self': {'ID':self.node, 'Online': True,
                'DNSName':self.current.removeprefix('https://') + '.'}},
             load_installed_record=lambda: json.loads(self.record.read_text()),
             verify_protected_website=lambda url: None, require_empty_routes=self.empty,
             current_route=lambda: route(self.route) if self.route else {}, wait_for_website=self.wait)
        # In particular do not call the real Tailscale CLI on the test host.
        self.enterContext(patch.object(ts.subprocess, 'run', side_effect=lambda args, **kw: self.command(args)))

    def event(self, code, detail):
        events.event(code, detail)
        self.events.append((code, detail))

    def empty(self):
        if self.route:
            raise ValueError('Unexpected route')

    def wait(self, url, **kwargs):
        if url != wn.LOOPBACK:
            self.assertEqual(self.route, url)

    def open_source(self, name, digest):
        path = self.root / name
        data = path.read_bytes()
        if site.digest(data) != digest:
            raise site.OriginChangeBlocked('Unexpected bytes')
        return os.open(self.root, os.O_RDONLY | os.O_DIRECTORY), path, path.stat(), data

    def command(self, args):
        if args == [ts.BINARY, 'serve', 'status', '--json']:
            return SimpleNamespace(stdout=json.dumps(route(self.route)))
        self.changes.append(args)
        if args == ts.funnel_stop_command():
            self.route = ''
        elif args == ts.funnel_command():
            self.assertFalse(self.route)
            self.route = self.current
        elif args[:2] == [ts.BINARY, 'set']:
            self.assertFalse(self.route)
            self.current = events.named_origin(OLD, args[2].removeprefix('--hostname='))
        else:
            self.assertEqual(args, ['/usr/bin/systemctl', 'restart', 'cloudstick-direct-ui.service'])

    def private(self):
        self.route = ''
        self.address.unlink()
        self.record.write_text(json.dumps(dict(json.loads(self.record_before), origin=wn.LOCAL)))

    def test_crashed_update_blocks_new_address_until_recovery(self):
        wn.UPDATE_HOLD.write_bytes(b'held')
        with self.assertRaises(wn.account.AccountSetupBlocked):
            wn.change()
        self.assertFalse(self.changes)
        self.assertFalse(self.events)
        self.assertFalse(wn.PENDING.exists())
        self.assertEqual(self.record.read_bytes(), self.record_before)
        self.assertEqual(self.address.read_text(), OLD)
        wn.UPDATE_HOLD.unlink()
        wn.check_pending()

    def test_private_saves_without_publishing(self):
        self.private()
        record = self.record.read_bytes()
        wn.change()
        self.assertEqual(self.current, NEW)
        self.assertEqual(self.changes, [[ts.BINARY, 'set', '--hostname=my-files']])
        self.assertFalse(self.address.exists())
        self.assertEqual(self.record.read_bytes(), record)
        self.assertEqual(self.events[-1], ('name-saved', NEW))

    def test_public_rebind_preserves_state_and_login(self):
        wn.change()
        self.assertEqual((self.route, self.current, self.address.read_text()), (NEW, NEW, NEW))
        data = json.loads(self.record.read_bytes())
        self.assertEqual(data['unchanged'], 123)
        self.assertEqual(data['origin'], NEW)
        for name in site.FILES:
            content = (self.root/name).read_bytes()
            self.assertEqual(content, self.original.replace(OLD.encode(), NEW.encode()))
            self.assertEqual(site.digest(content), data['installed_hashes'][name])
        self.assertEqual(next(self.root.glob('website-rename-*/state.original.json')).read_bytes(), self.record_before)
        self.assertEqual(self.events[-1], ('name-saved', NEW))
        self.assertFalse(wn.PENDING.exists())

    def original_restored(self):
        self.assertEqual(self.record.read_bytes(), self.record_before)
        self.assertTrue(all((self.root/name).read_bytes() == self.original for name in site.FILES))
        self.assertEqual((self.current, self.route, self.address.read_text()), (OLD, OLD, OLD))
        self.assertFalse(wn.PENDING.exists())
        self.assertEqual(self.events[-1], ('name-error', 'restored'))

    def test_failed_public_check_rolls_back_exactly(self):
        def wait(url, **kw):
            if url == NEW:
                raise ts.WebsiteUnavailable('https')
        with patch.object(ts, 'wait_for_website', wait), self.assertRaises(ts.WebsiteUnavailable):
            wn.change()
        self.original_restored()

    def test_failed_second_replace_recovers(self):
        replace = wn.replace_one
        def inject(index, before, after):
            if index == 1 and before == self.original:
                raise OSError('interrupted')
            replace(index, before, after)
        with patch.object(wn, 'replace_one', inject), self.assertRaises(OSError):
            wn.change()
        self.original_restored()

    def test_failure_after_atomic_replace_recovers(self):
        replace = wn.replace_one

        def inject(index, before, after):
            replace(index, before, after)
            if index == 0 and before == self.original:
                raise OSError('readback failed after replacement')
        with patch.object(wn, 'replace_one', inject), self.assertRaises(OSError):
            wn.change()
        self.original_restored()

    def test_unknown_on_disk_bytes_block_reopening_and_restore_claim(self):
        def changed(index, before, after):
            (self.root / site.FILES[0]).write_bytes(b'unexpected')
            raise OSError
        with patch.object(wn, 'replace_one', changed), self.assertRaises(wn.account.AccountSetupBlocked):
            wn.change()
        self.assertTrue(wn.PENDING.exists())
        self.assertFalse(self.route or self.address.exists())
        self.assertEqual(self.events[-1], ('name-error', 'review'))

    def test_provider_collision_does_not_publish_wrong_name(self):
        def collide(args):
            self.command(args)
            if self.current == NEW:
                self.current = 'https://my-files-1.example.ts.net'
        with patch.object(wn, 'command', side_effect=lambda args: self.command(args) if args[1]=='serve' else collide(args)), \
                self.assertRaises(wn.account.AccountSetupBlocked):
            wn.change()
        self.original_restored()
        self.assertEqual(self.changes.count(ts.funnel_command()), 1)

    def test_unknown_identity_stops_recovery_and_replay(self):
        def changed(url, **kw):
            if url == NEW:
                self.node = 'different-node'
                raise OSError
        with patch.object(ts, 'wait_for_website', changed), self.assertRaises(wn.account.AccountSetupBlocked):
            wn.change()
        self.assertTrue(wn.PENDING.exists())
        self.assertFalse(self.address.exists())
        self.assertEqual(self.events[-1], ('name-error', 'review'))
        self.assertEqual(self.changes.count(ts.funnel_stop_command()), 1)
        with self.assertRaises(wn.account.AccountSetupBlocked):
            wn.check_pending()

    def test_foreign_route_and_cancellation_have_no_effects(self):
        with patch.object(ts, 'current_route', return_value=route(NEW)), self.assertRaises(ts.TailscaleActivationBlocked):
            wn.change()
        with patch.object(wn, 'request', side_effect=['my-files', 'no']), self.assertRaises(wn.account.AccountSetupBlocked):
            wn.change()
        self.assertFalse(self.changes)
        self.assertFalse(wn.PENDING.exists())

    def test_no_unchecked_rebinding(self):
        self.current = NEW
        with self.assertRaises(ts.TailscaleActivationBlocked):
            wn.change()
        self.assertFalse(self.changes)
        self.assertFalse(wn.PENDING.exists())
