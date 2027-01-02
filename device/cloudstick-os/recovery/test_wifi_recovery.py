"""Only synthetic observations. No system calls to a network or service manager."""
import contextlib
import errno
import json
import os
import socket
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import wifi_events as events
import wifi_recovery as wifi

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'laptop'))
import radio_recovery as radio
import restart_guard as guard


class Outage(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        for module, key in ((wifi, 'STATE'), (events, 'PUBLIC'), (wifi, 'SAMPLE'), (radio, 'WLAN')):
            self.enterContext(patch.object(module, key, root / key))
        self.boot = 'a' * 36
        self.now = 0
        self.enterContext(patch.object(wifi.STATE.__class__, 'lstat', self.local_stat()))
        self.command = self.enterContext(patch.object(radio, 'command', side_effect=AssertionError))

    def local_stat(self):
        # Model the guest root-owned output for an unprivileged test runner.
        original = Path.lstat

        def read(path):
            info = original(path)
            if path == wifi.STATE:
                values = list(info)
                values[4] = 0
                return os.stat_result(values)
            return info
        return read

    def step(self, status, minutes=1):
        for _ in range(minutes):
            self.watch = wifi.Watch(wifi.load(), radio.read(wifi.SAMPLE), self.boot, self.now)
            due = self.watch.observe(status)
            self.watch.save()
            self.now += 60
        return due

    def test_one_request_reboot_and_rearm(self):
        self.step('up', 16)
        self.assertFalse(self.step('down', 10))
        self.assertTrue(self.step('down'))

        def request(manual, reserve):
            self.assertFalse(manual)
            reserve()
            self.assertTrue(wifi.load()['locked'])

        self.watch.attempt(False, request)
        self.boot = 'b' * 36
        for _ in range(80):
            self.assertFalse(self.step('down'))
        self.assertFalse(self.step('up', 10))
        self.assertFalse(self.step('down', 15))
        self.step('up', 16)
        self.assertTrue(self.step('down', 11))
        rows = [code for _, code in wifi.load()['events']]
        self.assertEqual(rows.count('automatic'), 1)
        self.assertIn('boot', rows)
        self.assertIn('restored', rows)

    def test_unproven_connection_unknown_disabled_and_gap(self):
        self.assertFalse(self.step('down', 18))
        for status in ('unknown', 'disabled'):
            self.step('up', 16)
            self.step('down', 8)
            self.step(status)
            self.assertFalse(self.step('down', 8))
            self.assertEqual(self.step('down', 3), status == 'unknown')
        self.step('up', 16)
        self.step('down', 6)
        self.now += 300
        self.assertFalse(self.step('down'))

    def test_abort_and_retry_while_still_down(self):
        self.step('up', 16)
        self.assertTrue(self.step('down', 11))
        self.watch.attempt(False, lambda *_: 'drive')
        self.assertFalse(wifi.load()['locked'])
        self.assertTrue(self.step('down'))
        self.watch.attempt(False, lambda *_: 'backup')
        self.assertTrue(self.step('down'))
        self.watch.attempt(False, lambda *_: 'changed')
        self.assertFalse(self.step('up'))

    def test_manual_loss_is_never_replayed(self):
        self.step('up')

        def lost_reply(manual, reserve):
            reserve()
            return 'blocked'

        self.watch.attempt(True, lost_reply)
        self.step('up', 16)
        self.watch.attempt(True, Mock(side_effect=AssertionError))
        self.assertEqual(wifi.load()['events'][-1][1], 'uncertain')

    def test_not_started_preserves_lock_without_replaying(self):
        self.step('up', 2)
        self.assertTrue(self.step('down', 11))

        def refused(manual, reserve):
            reserve()
            return 'not_started'

        self.watch.attempt(False, refused)
        state = wifi.load()
        self.assertTrue(state['locked'])
        self.assertEqual(state['request'], '')
        self.assertEqual(state['events'][-1][1], 'not_started')
        self.assertFalse(self.step('down', 30))
        self.step('up', 16)
        self.assertTrue(self.step('down', 11))

    def test_partial_reservation_failure_returns_to_monitoring(self):
        self.step('up', 2)
        self.assertTrue(self.step('down', 11))
        durable = radio.durable

        def interrupt(path, value):
            if path == events.PUBLIC and value[-1][1] == 'automatic':
                raise OSError('simulated save failure')
            durable(path, value)

        def blocked(manual, reserve):
            with self.assertRaises(OSError):
                reserve()
            self.assertEqual(wifi.load()['request'], self.boot)
            return 'not_started'

        with patch.object(radio, 'durable', side_effect=interrupt):
            self.watch.attempt(False, blocked)
        self.assertEqual(wifi.load()['request'], '')
        # The real reader deliberately rejects a non-root test runner's file.
        rows = json.loads(events.PUBLIC.read_bytes())
        self.assertTrue(events.valid(rows))
        self.assertEqual(rows, wifi.load()['events'])
        self.assertEqual(rows[-1][1], 'not_started')
        self.assertFalse(self.step('down', 30))

    def test_lost_sample_after_clearing_request_needs_new_healthy_interval(self):
        self.step('up', 20)
        durable = radio.durable

        def interrupt(path, value):
            if path == wifi.SAMPLE and value == {'boot': self.boot}:
                raise OSError(errno.ENOSPC, 'simulated unavailable sample')
            durable(path, value)

        def refuse(manual, reserve):
            reserve()
            return 'not_started'

        with patch.object(radio, 'durable', side_effect=interrupt), self.assertRaises(OSError):
            self.watch.attempt(True, refuse)
        self.assertFalse(wifi.load()['request'])
        self.step('up', 15)
        self.assertTrue(wifi.load()['locked'])
        self.step('up')
        self.assertFalse(wifi.load()['locked'])

    def test_preparation_failure_releases_only_own_intent(self):
        original = radio.reboot
        original_open = Path.open
        marker = wifi.STATE.parent / 'shutdown'

        def deny_marker(path, *args, **kwargs):
            if path == marker:
                raise OSError(errno.ENOSPC, 'simulated marker creation failure')
            return original_open(path, *args, **kwargs)

        for manual in (True, False):
            for unreadable in (True, False):
                with self.subTest(manual=manual, unreadable=unreadable), contextlib.ExitStack() as stack:
                    self.step('up', 16)
                    self.assertTrue(self.step('down', 11))
                    fixture = Safety()
                    stack.callback(fixture.doCleanups)
                    fixture.setUp()
                    radio.reboot.side_effect = original
                    stack.enter_context(patch.object(radio, 'SHUTDOWN', marker))
                    stack.enter_context(patch.object(radio, 'boot_id', return_value=self.boot,
                                                   side_effect=OSError if unreadable else None))
                    stack.enter_context(patch.object(Path, 'open', deny_marker))
                    launch = stack.enter_context(patch.object(radio.subprocess, 'Popen', side_effect=AssertionError))
                    self.watch.attempt(manual, lambda m, reserve: guard.restart(m, reserve, lambda: 'down'))
                    launch.assert_not_called()
                    self.assertFalse(marker.exists())
                    self.assertEqual(wifi.load()['request'], '')
                    self.assertEqual(wifi.load()['events'][-1][1], 'not_started')
                    self.assertFalse(self.step('down', 12))
                    ready = Mock(return_value='drive')
                    self.watch.attempt(True, ready)
                    ready.assert_called_once()
                    self.step('up', 16)
                    self.assertTrue(self.step('down', 11))

    def test_unavailable_history_is_distinct_from_empty(self):
        real = os.fstat

        def owner(fd):
            values = list(real(fd))
            values[4] = 0
            return os.stat_result(values)

        with patch.object(os, 'fstat', side_effect=owner):
            self.assertIsNone(events.recent())
            events.PUBLIC.write_text('[]')
            events.PUBLIC.chmod(0o644)
            self.assertEqual(events.recent(), [])
            with patch.object(os, 'open', side_effect=PermissionError):
                self.assertIsNone(events.recent())
            events.PUBLIC.write_bytes(b'{')
            self.assertIsNone(events.recent())
            events.PUBLIC.write_text('[[1, "boot"]]')
            self.assertEqual(events.recent(), [[1, 'boot']])
            events.PUBLIC.chmod(0o666)
            self.assertIsNone(events.recent())

    def test_manual_capability_independent_of_history(self):
        root = wifi.STATE.parent
        unit, engine, hold = root / 'test.service', root / 'engine.py', root / 'hold'
        for path in (unit, engine, root / 'restart_guard.py'):
            path.touch()
        info = list(unit.lstat())
        info[4] = 0
        result = f'LoadState=loaded\nNeedDaemonReload=no\nFragmentPath={unit}\nDropInPaths=\nActiveState=inactive'
        with (patch.object(events, 'UNIT', unit), patch.object(events, 'ENGINE', engine),
              patch.object(events, 'HOLD', hold), patch.object(events.subprocess, 'run') as run):
            self.assertEqual(events.restart_capability(), 'unavailable')
            with patch.object(type(unit), 'lstat', return_value=os.stat_result(info)):
                run.return_value.stdout = result
                self.assertEqual(events.restart_capability(), 'guarded-v1')
                for invalid in ('NeedDaemonReload=yes', 'ActiveState=active', 'DropInPaths=changed',
                                'LoadState=masked', 'FragmentPath=/does-not-exist'):
                    run.return_value.stdout = result + '\n' + invalid
                    self.assertEqual(events.restart_capability(), 'unavailable')
                hold.touch()
                self.assertEqual(events.restart_capability(), 'held')

    def test_corruption_fail_closed(self):
        self.step('up')
        wifi.STATE.write_bytes(b'{}')
        with self.assertRaises(ValueError):
            wifi.load()
        wifi.STATE.unlink()
        with self.assertRaises(ValueError):
            wifi.load()

    def test_scan_history_filtered(self):
        self.command.side_effect = None
        self.command.return_value = '\n'.join(json.dumps(
            {'MESSAGE': msg, '__MONOTONIC_TIMESTAMP': str(index)}) for index, msg in enumerate(
                ['private', 'Wi-Fi controller: WIFI_SCAN_REQUESTED', 'private network name',
                 'Wi-Fi controller: WIFI_SCAN_UNAVAILABLE']))
        self.assertEqual(list(wifi.scans(0)), [(1, 'scan'), (3, 'scan_failed')])
        self.assertEqual(list(wifi.scans(1)), [(3, 'scan_failed')])
        self.assertFalse(events.valid([[1, 'private']]))
        self.assertFalse(events.valid([[True, 'lost']]))
        for index in range(300):
            if not index:
                self.step('up')
            self.watch.note('scan')
        self.assertEqual(len(self.watch.data['events']), events.LIMIT)

    def test_link_not_internet(self):
        radio.WLAN.mkdir()
        (radio.WLAN / 'flags').write_text('0x1003')
        for enabled, state, carrier, expected in [
            ('enabled', '100 (connected)\nyes', '1', 'up'),
            ('enabled', '30 (disconnected)\nyes', '0', 'down'),
            ('enabled', '30 (disconnected)\nno', '0', 'disabled'),
            ('disabled', '30 (disconnected)\nyes', '0', 'disabled'),
            ('enabled', '30 (disconnected)\nyes', '1', 'unknown'),
            ('enabled', '50 (connecting)\nyes', '0', 'unknown'),
        ]:
            (radio.WLAN / 'carrier').write_text(carrier)
            self.command.side_effect = [enabled, state]
            self.assertEqual(wifi.connection(), expected)


class Safety(unittest.TestCase):
    def setUp(self):
        self.w = Mock()
        self.w.read_port.return_value = radio_port = SimpleNamespace(
            state='configured', controller='test', instance=32, loaded=False, suspended=False, status='ejected')
        self.port = radio_port
        folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.w.RUN = self.w.CAPTURE = folder
        ticket = '32-' + 'a' * 32
        (folder / 'handoff').write_text(ticket)
        (folder / 'status').write_text('ejected')
        (folder / 'captured').symlink_to(ticket)
        self.enterContext(patch.object(guard.usb, 'protected', side_effect=lambda path: path.lstat()))
        self.w.capture_lock.side_effect = contextlib.nullcontext
        self.peer, self.other = socket.socketpair()
        self.addCleanup(self.peer.close)
        self.addCleanup(self.other.close)
        self.reserve = Mock()
        self.fakes = {}
        for obj, key, result in [
                (radio, 'admission', contextlib.nullcontext()), (radio, 'command', 'running'),
                (radio, 'reboot', None), (guard.usb, 'monitor', self.w),
                (guard.usb, 'exclusive', contextlib.nullcontext()),
                (guard.usb, 'clean_scan', contextlib.nullcontext(self.peer)),
                (guard.usb, 'check_update', None), (guard.usb, 'service_instances', ['id'])]:
            self.fakes[key] = self.enterContext(patch.object(obj, key, return_value=result))

    def test_no_unsafe_drive(self):
        for loaded, suspended, state in ((True, False, 'configured'), (False, True, 'configured'),
                                          (True, True, 'not attached'), (True, False, 'transition')):
            self.port.state, self.port.loaded, self.port.suspended = state, loaded, suspended
            self.port.status = 'unknown'
            self.assertEqual(guard.restart(True, self.reserve, Mock()), 'drive')
        self.reserve.assert_not_called()
        radio.reboot.assert_not_called()

    def test_cable_attached_requires_matching_eject_and_capture(self):
        folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.w.RUN = self.w.CAPTURE = folder
        self.port.state, self.port.status, self.port.loaded = 'configured', 'ejected', False
        ticket = '32-' + 'a' * 32
        (folder / 'handoff').write_text(ticket)
        (folder / 'status').write_text('ejected')
        with patch.object(guard.usb, 'protected', side_effect=lambda path: path.lstat()):
            self.assertEqual(guard.restart(False, self.reserve, lambda: 'down'), 'backup')
            self.reserve.assert_not_called()
            (folder / 'captured').symlink_to(ticket)
            self.assertIsNone(guard.restart(False, self.reserve, lambda: 'down'))
            self.reserve.assert_called_once_with()
            radio.reboot.assert_called_once_with()

    def test_returned_during_check(self):
        self.assertEqual(guard.restart(False, self.reserve, lambda: 'up'), 'changed')
        self.reserve.assert_not_called()

    def test_busy_and_stale(self):
        self.fakes['check_update'].side_effect = guard.usb.Blocked('update')
        self.assertEqual(guard.restart(True, self.reserve, Mock()), 'update')
        self.fakes['check_update'].side_effect = None
        self.other.close()
        self.assertEqual(guard.restart(True, self.reserve, Mock()), 'backup')
        self.reserve.assert_not_called()

    def test_durable_before_submit(self):
        self.reserve.side_effect = OSError
        self.assertEqual(guard.restart(True, self.reserve, Mock()), 'not_started')
        radio.reboot.assert_not_called()
        self.reserve.side_effect = None
        self.assertIsNone(guard.restart(True, self.reserve, Mock(side_effect=AssertionError)))
        radio.reboot.assert_called_once_with()
        self.fakes['clean_scan'].assert_called_with(self.w, restart=True)

    def test_detached_loaded_never_permits_restart(self):
        self.port.state, self.port.loaded, self.port.status = 'not attached', True, 'detached'
        for manual in (False, True):
            self.assertEqual(guard.restart(manual, self.reserve, lambda: 'down'), 'drive')
        self.reserve.assert_not_called()
        radio.reboot.assert_not_called()

    def test_detached_unloaded_requires_capture(self):
        self.port.state, self.port.status = 'not attached', 'detached-ejected'
        (self.w.RUN / 'status').write_text(self.port.status)
        self.assertIsNone(guard.restart(False, self.reserve, lambda: 'down'))
        (self.w.CAPTURE / 'captured').unlink()
        self.assertEqual(guard.restart(True, self.reserve, Mock()), 'backup')
        radio.reboot.assert_called_once()

    def test_late_reload_during_intent_write(self):
        for manual in (True, False):
            self.port.loaded = False
            self.reserve.side_effect = lambda: setattr(self.port, 'loaded', True)
            self.assertEqual(guard.restart(manual, self.reserve, lambda: 'down'), 'not_started')
        radio.reboot.assert_not_called()

    def test_cable_returns_after_last_check_with_no_writable_medium(self):
        locked = False

        @contextlib.contextmanager
        def capture():
            nonlocal locked
            locked = True
            try:
                yield
            finally:
                locked = False

        def plug_in():
            self.port.state = 'configured'
            self.assertTrue(locked)
            self.assertFalse(self.port.loaded)

        self.w.capture_lock.side_effect = capture
        radio.reboot.side_effect = plug_in
        for manual in (True, False):
            self.port.state, self.port.status = 'not attached', 'detached-ejected'
            (self.w.RUN / 'status').write_text(self.port.status)
            self.assertIsNone(guard.restart(manual, self.reserve, lambda: 'down'))
            self.assertFalse(locked)
        self.assertEqual(radio.reboot.call_count, 2)

    def test_last_minute_reconnection_and_worker_loss(self):
        self.assertEqual(guard.restart(False, self.reserve, Mock(side_effect=['down','down','up'])),
                         'not_started')
        self.reserve.side_effect = self.other.close
        self.assertEqual(guard.restart(True, self.reserve, Mock()), 'not_started')
        radio.reboot.assert_not_called()

    def test_failure_classification(self):
        radio.reboot.side_effect = radio.NotSubmitted()
        self.assertEqual(guard.restart(True, self.reserve, Mock()), 'not_started')
        radio.reboot.side_effect = OSError()
        self.assertEqual(guard.restart(True, self.reserve, Mock()), 'blocked')
