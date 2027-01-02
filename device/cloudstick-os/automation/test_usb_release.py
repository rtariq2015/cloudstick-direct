"""Synthetic DWC2 and watcher handoff, with real locks on temporary files only."""
import fcntl
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import device_update as update
import usb_release as usb

REJECTED = (ValueError, OSError)


class Release(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.sys = root / 'sys'
        self.dev = self.sys / 'devices/123.usb'
        self.port = self.dev / 'udc/123.usb'
        self.lun = self.dev / 'gadget.0/lun0'
        self.ports = self.sys / 'class/udc'
        self.params = self.sys / 'module/g_mass_storage/parameters'
        self.driver = self.sys / 'bus/platform/drivers/dwc2'
        self.debug = self.sys / 'kernel/debug/usb/123.usb/state'
        for path in (self.port, self.lun, self.ports, self.params, self.driver, self.debug.parent):
            path.mkdir(parents=True)
        (self.ports / self.port.name).symlink_to(self.port)
        (self.port / 'device').symlink_to(self.dev)
        (self.dev / 'driver').symlink_to(self.driver)
        for path, value in (
            (self.port / 'state', 'configured'), (self.port / 'function', 'g_mass_storage'),
            (self.params / 'file', '/piusb.img'), (self.params / 'ro', 'N'),
            (self.params / 'removable', 'Y'), (self.lun / 'ro', '0'),
            (self.debug, 'DCFG=0x00000000, DCTL=0x00000000, DSTS=0x00002a00'),
        ):
            path.write_text(value + '\n')
        (self.lun / 'file').write_bytes(b'')
        self.ticket = root / 'handoff'
        self.captured = root / 'captured'
        self.handoff = f"{self.lun.stat().st_ino}-" + 'a' * 32
        self.ticket.write_text(self.handoff)
        self.ticket.chmod(0o644)
        self.captured.symlink_to(self.handoff)
        self.enterContext(patch.multiple(usb, SYS=self.sys, TICKET=self.ticket, CAPTURED=self.captured))

    def test_single_configured_ejection(self):
        token = usb.ejected()
        self.assertIsNotNone(token)
        self.assertEqual(token, usb.ejected())

    def test_nonempty_medium_never_counts_as_ejected(self):
        for medium in (b'/piusb.img\n', b'/other.img\n', b'\n', b' ', b'\x00'):
            (self.lun / 'file').write_bytes(medium)
            with self.subTest(medium=medium), self.assertRaises(REJECTED):
                usb.ejected()

    def test_unknown_detached_suspended_and_wrong_parameters(self):
        for path, values in (
            (self.port / 'state', ('not attached', 'suspended', 'addressed', '')),
            (self.port / 'function', ('other', '')),
            (self.params / 'file', ('/other.img', '/piusb.img,/piusb.img')),
            (self.params / 'removable', ('N', '')),
            (self.params / 'ro', ('Y', '')),
            (self.lun / 'ro', ('1', '')),
        ):
            valid = path.read_bytes()
            for value in values:
                path.write_text(value + '\n')
                with self.subTest(path=path.name, value=value), self.assertRaises(REJECTED):
                    usb.ejected()
            path.unlink()
            with self.subTest(missing=path.name), self.assertRaises(REJECTED):
                usb.ejected()
            path.write_bytes(valid)

    def test_suspended_erratic_or_unreadable_bus(self):
        for value in ('DSTS=0x00002a01', 'DSTS=0x00002a08', 'DSTS=0x00002a09',
                      'DSTS=0x123', 'DCFG=0x00000000', ''):
            self.debug.write_text(value + '\n')
            with self.subTest(value=value), self.assertRaises(REJECTED):
                usb.ejected()
        self.debug.unlink()
        with self.assertRaises(REJECTED):
            usb.ejected()

    def test_missing_file_indicator_is_not_ejection(self):
        (self.lun / 'file').unlink()
        with self.assertRaises(REJECTED):
            usb.ejected()

    def test_ambiguous_or_absent_controller(self):
        extra = self.ports / '456.usb'
        extra.mkdir()
        with self.assertRaises(REJECTED):
            usb.ejected()
        extra.rmdir()
        (self.ports / self.port.name).unlink()
        with self.assertRaises(REJECTED):
            usb.ejected()

    def test_wrong_driver(self):
        self.driver.rename(self.driver.with_name('other'))
        (self.dev / 'driver').unlink()
        (self.dev / 'driver').symlink_to(self.driver.with_name('other'))
        with self.assertRaises(REJECTED):
            usb.ejected()

    def test_ambiguous_or_wrong_lun(self):
        extra = self.lun.with_name('lun1')
        extra.mkdir()
        with self.assertRaises(REJECTED):
            usb.ejected()
        extra.rmdir()
        self.lun.rename(extra)
        with self.assertRaises(REJECTED):
            usb.ejected()

    def test_lun_outside_controller(self):
        other = self.sys / 'elsewhere'
        self.lun.rename(other)
        self.lun.symlink_to(other)
        with self.assertRaises(REJECTED):
            usb.ejected()

    def ownership(self):
        # Exercise the real ticket validator, substituting only root ownership.
        trusted = usb.trusted_ticket

        def as_root(info):
            fields = list(info)
            fields[4:6] = [0, 0]
            return trusted(os.stat_result(fields))

        self.enterContext(patch.object(usb, 'trusted_ticket', side_effect=as_root))

    def refused(self, token):
        with self.assertRaises(REJECTED), usb.capture(token):
            self.fail('unsafe release was admitted')

    def test_exclusive_until_exit_including_exception(self):
        self.ownership()
        token = usb.ejected()
        with self.ticket.open() as competitor:
            with self.assertRaisesRegex(RuntimeError, 'simulated stop'), usb.capture(token):
                with self.assertRaises(BlockingIOError):
                    fcntl.flock(competitor, fcntl.LOCK_SH | fcntl.LOCK_NB)
                raise RuntimeError('simulated stop')
            fcntl.flock(competitor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with usb.capture(token):
            self.assertEqual(os.readlink(self.captured), self.handoff)
            self.assertEqual(self.ticket.read_text(), self.handoff)

    def test_busy_worker_or_watcher_prevents_capture(self):
        self.ownership()
        token = usb.ejected()
        for lock in (fcntl.LOCK_SH, fcntl.LOCK_EX):
            with self.subTest(lock=lock), self.ticket.open() as worker:
                fcntl.flock(worker, lock | fcntl.LOCK_NB)
                self.refused(token)
        with usb.capture(token):
            self.assertEqual(usb.ejected(), token)

    def test_both_halves_of_handoff_required(self):
        self.ownership()
        token = usb.ejected()
        self.captured.unlink()
        self.refused(token)
        self.captured.write_text(self.handoff)
        self.refused(token)
        self.captured.unlink()
        self.captured.symlink_to(self.handoff[:-1] + 'b')
        self.refused(token)
        self.captured.unlink()
        self.captured.symlink_to(self.handoff)
        self.ticket.unlink()
        self.refused(token)

    def test_matching_but_malformed_or_stale_ticket(self):
        self.ownership()
        token = usb.ejected()
        for bad in ('0-' + 'a' * 32, self.handoff.upper(), self.handoff[:-1],
                    self.handoff + 'a', self.handoff + '\n', '../' + self.handoff):
            with self.subTest(ticket=bad):
                self.ticket.write_text(bad)
                self.captured.unlink()
                self.captured.symlink_to(bad)
                self.refused(token)

    def test_unsafe_ticket_or_directory(self):
        self.ownership()
        token = usb.ejected()
        self.ticket.chmod(0o666)
        self.refused(token)
        self.ticket.chmod(0o644)
        self.ticket.parent.chmod(0o770)
        self.refused(token)
        self.ticket.parent.chmod(0o700)
        self.ticket.with_name('alias').hardlink_to(self.ticket)
        self.refused(token)

    def test_indirect_ticket_rejected(self):
        self.ownership()
        token = usb.ejected()
        real = self.ticket.with_name('original')
        self.ticket.rename(real)
        self.ticket.symlink_to(real)
        self.refused(token)

    def test_changed_or_reloaded_after_observation(self):
        self.ownership()
        token = usb.ejected()
        (self.lun / 'file').write_text('/piusb.img\n')
        self.refused(token)
        (self.lun / 'file').write_bytes(b'')
        (self.port / 'state').write_text('suspended\n')
        self.refused(token)
        (self.port / 'state').write_text('configured\n')
        # Keep the old directory allocated, so the new LUN cannot reuse its inode.
        self.lun.rename(self.sys / 'retired')
        self.lun.mkdir()
        (self.lun / 'file').write_bytes(b'')
        (self.lun / 'ro').write_text('0\n')
        current = usb.ejected()
        self.assertNotEqual(current, token)
        self.refused(current)
        replacement = f"{self.lun.stat().st_ino}-" + 'b' * 32
        self.ticket.write_text(replacement)
        self.captured.unlink()
        self.captured.symlink_to(replacement)
        self.refused(token)
        with usb.capture(current):
            self.assertEqual(usb.ejected(), current)

    def transaction(self):
        """Run the real pause protocol against a synthetic peer and service manager."""
        self.ownership()
        self.running = {update.FILEN, update.WATCHER, update.GADGET}
        self.stopped = []
        self.state = {'private_delivery': True, 'filen': True, 'gadget': True, 'running': [update.WATCHER]}
        self.reloaded = False
        self.held = self.enterContext(self.ticket.open())

        def service(verb, unit, *args):
            if verb == 'show':
                field = args[1]
                if field == 'ActiveState':
                    return 'active' if unit in self.running else 'inactive'
                return {'MainPID': '123', 'Result': 'success'}[field]
            self.assertEqual(verb, 'stop')
            with self.assertRaises(BlockingIOError):
                fcntl.flock(self.held, fcntl.LOCK_SH | fcntl.LOCK_NB)
            self.running.remove(unit)
            self.stopped.append(unit)
            if unit == update.WATCHER:
                self.ticket.unlink()
                if self.reloaded:
                    (self.lun / 'file').write_text('/piusb.img\n')

        self.enterContext(patch.object(update, 'system', side_effect=service))
        self.enterContext(patch.object(update, 'disconnected', return_value=False))
        self.enterContext(patch.object(update, 'gates'))
        self.enterContext(patch.object(update, 'SOCK', self.sys / 'mock'))
        self.enterContext(patch.object(update.os, 'chown'))
        self.enterContext(patch.object(Path, 'chmod'))
        factory = self.enterContext(patch.object(update.socket, 'socket'))
        peer = factory.return_value
        peer.getsockopt.return_value = update.struct.pack('3i', 123, 1000, 1000)
        peer.recv.return_value = b'P'
        self.listener = peer.__enter__.return_value
        self.listener.accept.return_value = (peer, None)
        self.exclusion = self.enterContext(patch.object(update, 'excluded'))
        return update.connected_release(True, True)

    def test_online_update_uses_existing_ejected_drive_handshake(self):
        released = self.transaction()
        del self.state['private_delivery']
        update.quiesce(self.state, released, supervised=True)
        self.assertEqual(self.stopped, [update.FILEN, update.WATCHER, update.GADGET])
        self.exclusion.assert_called_once_with()

    def test_regular_public_timer_cannot_use_supervised_drive(self):
        released = self.transaction()
        del self.state['private_delivery']
        with self.assertRaises(ValueError):
            update.quiesce(self.state, released)
        self.assertFalse(self.stopped)

    def test_online_install_waits_for_scan_instead_of_forcing_a_pause(self):
        released = self.transaction()
        del self.state['private_delivery']
        fcntl.flock(self.held, fcntl.LOCK_SH)
        with self.assertRaises(BlockingIOError):
            update.quiesce(self.state, released, supervised=True)
        self.assertFalse(self.stopped)

    def test_only_supervised_update_with_all_three_services(self):
        self.transaction()
        self.assertTrue(update.idle(True, True))
        self.assertFalse(update.idle(True))
        self.assertFalse(update.idle(False, True))
        for service in self.running.copy():
            self.running.remove(service)
            self.assertFalse(update.idle(True, True))
            self.running.add(service)
        self.assertFalse(self.stopped)

    def test_release_locked_until_gadget_stops(self):
        released = self.transaction()
        update.quiesce(self.state, released)
        self.assertEqual(self.stopped, [update.FILEN, update.WATCHER, update.GADGET])
        self.exclusion.assert_called_once_with()
        fcntl.flock(self.held, fcntl.LOCK_EX | fcntl.LOCK_NB)

    def test_changed_release_while_waiting_for_worker_preserves_services(self):
        released = self.transaction()
        replacement = self.handoff[:-1] + 'b'
        self.ticket.write_text(replacement)
        self.captured.unlink()
        self.captured.symlink_to(replacement)
        with self.assertRaises(ValueError):
            update.quiesce(self.state, released)
        self.assertFalse(self.stopped)
        self.exclusion.assert_not_called()

    def test_worker_timeout_preserves_services_and_does_not_lock_ticket(self):
        released = self.transaction()
        self.listener.accept.side_effect = TimeoutError
        with self.assertRaises(TimeoutError):
            update.quiesce(self.state, released)
        self.assertFalse(self.stopped)
        fcntl.flock(self.held, fcntl.LOCK_EX | fcntl.LOCK_NB)

    def test_scan_in_progress_blocks_even_with_matching_marker(self):
        released = self.transaction()
        fcntl.flock(self.held, fcntl.LOCK_SH)
        with self.assertRaises(BlockingIOError):
            update.quiesce(self.state, released)
        self.assertFalse(self.stopped)

    def test_loaded_again_during_stop_keeps_gadget_online(self):
        released = self.transaction()
        self.reloaded = True
        with self.assertRaises(ValueError):
            update.quiesce(self.state, released)
        self.assertIn(update.GADGET, self.running)
        self.exclusion.assert_not_called()

    def test_no_switch_until_module_removal_is_verified(self):
        released = self.transaction()
        self.exclusion.side_effect = ValueError
        with self.assertRaises(ValueError):
            update.quiesce(self.state, released)
        self.assertEqual(self.stopped[-1], update.GADGET)
        fcntl.flock(self.held, fcntl.LOCK_EX | fcntl.LOCK_NB)
