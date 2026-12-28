"""Exercise actual Tk controls with isolated state and no network."""
import gc
import os
import sys
import tempfile
import threading
import time
import tkinter as tk
import unittest
from pathlib import Path
from unittest.mock import patch

# In the Pi package the Link appearance module is copied beside direct_ui.
sys.path.append(str(Path(__file__).resolve().parents[1] / 'laptop'))

import cloudstick_link as link
import direct_ui as ui


@unittest.skipUnless(os.environ.get('DISPLAY'), 'Run under Xvfb')
class Controls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Tcl must free the destroyed windows on their creating thread.
        # Background test workers can otherwise trigger collection mid-test.
        if gc.isenabled():
            gc.disable()
            cls.addClassCleanup(gc.enable)
        cls.addClassCleanup(gc.collect)

    def setUp(self):
        gc.collect()
        self.root = tk.Tk()
        self.addCleanup(self.root.destroy)
        self.addCleanup(self.clear_timers)
        self.target = Path(self.enterContext(tempfile.TemporaryDirectory())) / 'profile'
        self.gate = threading.Event()
        self.addCleanup(self.gate.set)
        self.main = threading.get_ident()
        self.enterContext(patch.object(link, 'fingerprint', return_value='ABCD'))
        self.enterContext(patch.object(ui, 'fingerprint', return_value='ABCD'))
        self.confirm = self.enterContext(patch.object(ui.messagebox, 'askyesno', return_value=True))

    def clear_timers(self):
        for timer in self.root.tk.call("after", "info"):
            self.root.after_cancel(timer)

    def pump(self, condition):
        deadline = time.monotonic() + 4
        while not condition():
            self.root.update()
            self.assertLess(time.monotonic(), deadline)
            time.sleep(.01)

    def client(self):
        self.enterContext(patch.object(link, 'confirm_fingerprint', self.confirm))
        ip, pin, pair, cancel, note = link.pairing_panel(self.root, self.target)
        ip.insert(0, '10.0.0.1')
        pin.insert(0, '12345678')
        pair.invoke()
        pair.invoke()
        self.assertEqual(pin.get(), '')
        return cancel, note

    def test_cancel_probe(self):
        with patch.object(link.ssl, 'get_server_certificate', side_effect=lambda *a, **kw: self.gate.wait(3)) as probe, \
                patch.object(link, 'exchange') as send:
            cancel, note = self.client()
            self.root.after(10, cancel.invoke)
            self.pump(lambda: note.get().startswith('Cancelling'))
            self.gate.set()
            self.pump(lambda: note.get().startswith('Cancelled'))
            probe.assert_called_once()
            self.confirm.assert_not_called()
            send.assert_not_called()
            self.assertFalse(self.target.exists())

    def test_close_during_approved_send(self):
        threads = []

        def send(*args, **kwargs):
            threads.append(threading.get_ident())
            self.gate.wait(3)
            return {'token': 'a' * 64}, None

        self.confirm.side_effect = lambda *a, **kw: threading.get_ident() == self.main
        with patch.object(link.ssl, 'get_server_certificate', return_value='test'), \
                patch.object(link, 'exchange', side_effect=send):
            _, note = self.client()
            self.pump(lambda: bool(threads))
            self.root.tk.call(self.root.protocol('WM_DELETE_WINDOW'))
            self.assertIn('Finishing', note.get())
            self.gate.set()
            self.pump(lambda: note.get().startswith('Paired'))
            self.assertNotIn(self.main, threads)
            self.assertEqual(link.read(self.target)['ip'], '10.0.0.1')

    def test_uncertain_send(self):
        with patch.object(link.ssl, 'get_server_certificate', return_value='test'), \
                patch.object(link, 'exchange', side_effect=TimeoutError):
            _, note = self.client()
            self.pump(lambda: 'unconfirmed' in note.get())
            self.assertFalse(self.target.exists())

    def panel(self, paired=True):
        self.state = self.enterContext(patch.object(ui, 'state'))
        self.enterContext(patch.object(ui.maintenance, "current", return_value=None))
        self.start = self.enterContext(patch.object(ui, 'start'))
        self.state.interfaces.return_value = {'10.0.0.1': 'eth0'}
        self.state.active.return_value = False
        self.grant = {'ip': '10.0.0.1', 'dev': 'eth0', 'generation': 'test',
                      'enabled': True, 'digest': 'test' if paired else None}
        self.state.grant.return_value = self.grant if paired else None
        panel = ui.Access(self.root)
        self.pump(lambda: not panel.busy)
        return panel

    def test_pause_timeout(self):
        panel = self.panel()
        self.state.change.side_effect = TimeoutError
        panel.pause_button.invoke()
        self.pump(lambda: not panel.busy)
        self.assertIn('Pause unconfirmed', panel.notice.get())
        self.assertEqual(panel.pause_button['text'], 'Pause')
        self.state.change.assert_called_once_with(self.grant, enabled=False)

    def test_revoke_timeout(self):
        panel = self.panel()
        self.state.revoke.side_effect = TimeoutError
        panel.remove_button.invoke()
        self.pump(lambda: not panel.busy)
        self.assertIn('Revoke unconfirmed', panel.notice.get())
        self.assertIn('may still be enabled', panel.notice.get())
        self.state.revoke.assert_called_once_with(self.grant)

    def test_stopped_pause(self):
        panel = self.panel()
        paused = dict(self.grant, enabled=False)
        self.state.change.return_value = paused
        self.state.grant.return_value = paused
        panel.pause_button.invoke()
        self.pump(lambda: not panel.busy)
        self.state.change.assert_called_once_with(self.grant, enabled=False)
        self.start.assert_not_called()
        self.assertEqual(panel.status.get(), 'Paused')
        self.assertEqual(panel.pause_button['text'], 'Resume')
        panel.restart_button.invoke()
        self.start.assert_not_called()

    def test_restart(self):
        panel = self.panel()
        panel.restart_button.invoke()
        self.start.assert_called_once_with()
        self.state.change.assert_not_called()

    def test_cancel_creation(self):
        panel = self.panel(False)
        self.state.create.side_effect = lambda ip: self.gate.wait(3) and self.grant
        panel.pair_button.invoke()
        panel.back.invoke()
        self.gate.set()
        self.pump(lambda: not panel.busy)
        self.state.revoke.assert_called_once_with(self.grant)
        self.start.assert_not_called()

    def test_cancel_racing_pair(self):
        panel = self.panel(False)
        panel.setup = True
        panel.current = self.grant
        panel.code = '12345678'
        self.state.active.return_value = True
        self.state.grant.return_value = dict(self.grant, digest='test')
        self.state.revoke.side_effect = ValueError
        panel.close()
        self.pump(lambda: not panel.busy)
        self.state.revoke.assert_called_once_with(self.grant)
        self.assertIsNone(panel.code)
        self.assertFalse(panel.approved)
        panel.update()
        self.root.update_idletasks()
        self.assertTrue(panel.remove_button.winfo_ismapped())
        self.assertIn('Revoke', panel.notice.get())
        self.assertIn('changed', panel.notice.get())

    def test_reopened_invitation_keeps_code_hidden_and_can_be_revoked(self):
        panel = self.panel(False)
        self.state.grant.return_value = self.grant
        self.state.active.return_value = True
        panel.update()
        self.root.update_idletasks()
        self.assertEqual(panel.status.get(), 'Pairing')
        self.assertIn('Revoke', panel.notice.get())
        self.assertFalse(panel.digits.get() or panel.countdown.get())
        self.assertTrue(panel.remove_button.winfo_ismapped())
        self.state.active.return_value = False
        panel.update()
        self.assertEqual(panel.status.get(), 'Stopped')
        self.state.grant.return_value = None
        panel.remove_button.invoke()
        self.pump(lambda: not panel.busy)
        self.state.revoke.assert_called_once_with(self.grant)
        self.assertEqual(panel.status.get(), 'Off')

    def test_setup_ignores_changed_invitation(self):
        panel = self.panel(False)
        panel.setup = True
        self.state.active.return_value = True
        for change in ({'generation': 'replacement'}, {'ip': '10.0.0.2'}, {'dev': 'wlan0'}):
            with self.subTest(change=change):
                panel.current = self.grant
                panel.code = '12345678'
                panel.warning = None
                self.state.grant.return_value = dict(self.grant, digest='accepted', **change)
                panel.update()
                self.assertFalse(panel.approved)
                self.assertIn('changed', panel.notice.get())
                self.assertIsNone(panel.code)

    def test_setup_cancel_timeout_stays_visible_when_approval_arrives_later(self):
        panel = self.panel(False)
        panel.setup = True
        panel.current = self.state.grant.return_value = self.grant
        panel.code = '12345678'
        self.state.active.return_value = True
        self.state.revoke.side_effect = TimeoutError
        panel.close()
        self.pump(lambda: not panel.busy)
        self.state.grant.return_value = dict(self.grant, digest='accepted')
        panel.update()
        self.assertFalse(panel.approved)
        self.assertIn('Cancel unconfirmed', panel.notice.get())
        self.assertIn('Revoke', panel.notice.get())

    def test_setup_accepts_only_the_current_invitation(self):
        panel = self.panel(False)
        panel.setup = True
        panel.current = self.grant
        panel.code = '12345678'
        self.state.active.return_value = True
        self.state.grant.return_value = dict(self.grant, digest='accepted')
        with patch.object(self.root, 'destroy') as close:
            panel.update()
            self.assertTrue(panel.approved)
            close.assert_called_once_with()

    def test_competing_client_reports_no_send(self):
        with link.profile_lock(self.target), patch.object(link.ssl, 'get_server_certificate', return_value='test'), \
                patch.object(link, 'exchange') as send:
            _, note = self.client()
            self.pump(lambda: 'No code sent' in note.get())
            send.assert_not_called()
            self.assertFalse(self.target.exists())

    def test_actions_fit_pi_screen(self):
        panel = self.panel()
        self.root.geometry('710x400')
        self.root.update_idletasks()
        # A saved Pi has access controls in one row. Pairing is only available when off.
        self.assertFalse(panel.pair_button.winfo_ismapped())
        edge = self.root.winfo_rootx()
        for button in (panel.back, panel.remove_button, panel.pause_button, panel.restart_button):
            self.assertTrue(button.winfo_ismapped())
            self.assertEqual(button.winfo_width(), button.winfo_reqwidth())
            self.assertGreaterEqual(button.winfo_rootx(), edge)
            edge = button.winfo_rootx() + button.winfo_width()
            self.assertLessEqual(edge, self.root.winfo_rootx() + self.root.winfo_width())

    def test_slow_pause_serializes_actions(self):
        panel = self.panel()
        writes = []

        def delayed(expected, **values):
            writes.append(threading.get_ident())
            self.gate.wait(3)
            self.state.grant.return_value = dict(expected, **values)
            return self.state.grant.return_value

        self.state.change.side_effect = delayed
        panel.pause_button.invoke()
        self.pump(lambda: bool(writes))
        panel.close()
        panel.pause_button.invoke()
        panel.remove_button.invoke()
        self.assertTrue(panel.saving)
        self.assertFalse(panel.cancelled)
        self.assertNotIn(self.main, writes)
        self.state.revoke.assert_not_called()
        self.root.after(5, self.gate.set)
        self.pump(lambda: not panel.busy)
        self.assertEqual(panel.status.get(), 'Paused')
        self.assertEqual(len(writes), 1)

    def test_resume_write_failure(self):
        panel = self.panel()
        self.state.grant.return_value = dict(self.grant, enabled=False)
        panel.update()
        self.state.change.side_effect = OSError
        panel.pause_button.invoke()
        self.pump(lambda: not panel.busy)
        self.start.assert_not_called()
        self.assertEqual(panel.status.get(), 'Paused')
        self.assertIn('save failed', panel.notice.get())

    def test_revoke_worker(self):
        panel = self.panel()
        writes = []

        def remove(expected):
            writes.append((expected, threading.get_ident()))
            self.state.grant.return_value = None

        self.state.revoke.side_effect = remove
        panel.remove_button.invoke()
        self.pump(lambda: not panel.busy)
        self.assertEqual(writes[0][0], self.grant)
        self.assertNotEqual(writes[0][1], self.main)
        self.assertEqual(panel.status.get(), 'Off')

    def test_laptop_must_confirm(self):
        panel = self.panel()
        self.state.active.return_value = True
        panel.update()
        self.assertIn('Approved on this Pi', panel.notice.get())
        self.assertIn('Check the laptop', panel.notice.get())
        self.assertNotIn('remembers', panel.notice.get())

    def test_laptop_profile_save_failure(self):
        with patch.object(link.ssl, 'get_server_certificate', return_value='test'), \
                patch.object(link, 'exchange', return_value=({'token': 'a' * 64}, None)), \
                patch.object(link, 'save', side_effect=OSError):
            _, note = self.client()
            self.pump(lambda: 'unconfirmed' in note.get())
            self.assertIn('revoke', note.get())
            self.assertFalse(self.target.exists())

    def interrupt_work(self, revoke):
        panel = self.panel()
        self.state.active.return_value = True
        ui.maintenance.current.return_value = {'action': 'cloudstick_request_update_check', 'status': 'pending'}
        panel.update()
        started = threading.Event()

        def stall(*args):
            started.set()
            self.gate.wait(4)
            raise ValueError

        def remove(expected):
            self.state.grant.return_value = None

        def pause(expected, **changes):
            self.state.grant.return_value = dict(expected, **changes)
            return self.state.grant.return_value

        self.state.change.side_effect = pause
        self.state.revoke.side_effect = remove
        with patch.object(ui.maintenance, 'decide', side_effect=stall) as decide:
            panel.review_button.invoke()
            self.pump(started.is_set)
            panel.review_button.invoke()
            self.assertTrue(panel.working)
            self.assertFalse(panel.busy)
            self.assertEqual(str(panel.remove_button['state']), 'normal')
            self.assertEqual(str(panel.pause_button['state']), 'normal')
            (panel.remove_button if revoke else panel.pause_button).invoke()
            self.pump(lambda: not panel.busy)
            self.assertTrue(panel.working)
            self.gate.set()
            self.pump(lambda: not panel.working)
            self.assertEqual(panel.status.get(), 'Off' if revoke else 'Paused')
            self.assertNotIn('unconfirmed', panel.notice.get())
            decide.assert_called_once()

    def test_pause_during_approved_work(self):
        self.interrupt_work(False)

    def test_revoke_during_approved_work(self):
        self.interrupt_work(True)

    def test_pair_passes_display_deadline(self):
        panel = self.panel(False)
        with patch.object(ui.time, 'monotonic', return_value=150):
            panel.created(self.grant)
        self.assertEqual(panel.until, 450)
        self.start.assert_called_once_with(panel.code, panel.until)

    def test_code_and_full_comparison_until_expired(self):
        panel = self.panel(False)
        panel.current = self.state.grant.return_value = self.grant
        self.state.active.return_value = True
        mark = ' '.join(f'{n:04X}' for n in range(16))
        ui.fingerprint.return_value = mark
        panel.code = '00112233'
        with patch.object(ui.time, 'monotonic', return_value=150):
            panel.until = 451
            panel.update()
            self.assertEqual(panel.digits.get(), panel.code)
            self.assertEqual(panel.countdown.get(), '5:01')
            self.assertEqual(panel.detail.get().splitlines(), [mark[:39], mark[40:]])
            self.root.geometry('710x400')
            self.root.update_idletasks()
            for widget in (panel.mark, panel.heading, panel.help, panel.back):
                self.assertTrue(widget.winfo_ismapped())
                self.assertGreaterEqual(widget.winfo_width(), widget.winfo_reqwidth())
                self.assertGreaterEqual(widget.winfo_height(), widget.winfo_reqheight())
            panel.until = 150
            panel.update()
        self.root.update_idletasks()
        self.assertEqual(panel.digits.get(), '')
        self.assertFalse(panel.code_field.winfo_ismapped())
        self.assertEqual(panel.status.get(), 'Expired')
        self.assertIn('Cancel pairing', panel.notice.get())
        self.assertIn('Pair laptop', panel.notice.get())
        self.state.create.assert_not_called()

    def test_negative_consent_creates_no_invitation(self):
        panel = self.panel(False)
        self.confirm.return_value = False
        panel.pair_button.invoke()
        self.assertEqual(self.confirm.call_args.kwargs['default'], 'no')
        self.state.create.assert_not_called()
        self.start.assert_not_called()
        self.assertFalse(panel.digits.get())

    def test_invitation_disappears_on_access_change(self):
        panel = self.panel(False)
        panel.current = self.state.grant.return_value = self.grant
        self.state.active.return_value = True
        panel.until = time.monotonic() + 90
        panel.code = '00000001'
        panel.update()
        self.assertTrue(panel.digits.get())
        self.state.grant.return_value = None
        self.state.active.return_value = False
        panel.update()
        self.assertFalse(panel.digits.get())
        self.assertFalse(panel.countdown.get())
        self.assertFalse(panel.detail.get())

    def test_review_visible_even_after_revoke(self):
        panel = self.panel(False)
        ui.maintenance.current.return_value = {'status': 'interrupted'}
        panel.update()
        self.root.update_idletasks()
        self.assertTrue(panel.review_button.winfo_ismapped())
        self.assertFalse(panel.review_button.instate(['disabled']))
