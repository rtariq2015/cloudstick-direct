"""Run the extracted laptop and Pi packages in an isolated home under Xvfb."""
import io
import json
import runpy
import shlex
import sys
import tempfile
import tkinter as tk
import unittest
from pathlib import Path
from unittest.mock import patch

import cloudstick_mcp as mcp
import direct_server
import event_history
import home_updates
import link_state as state
import maintenance
import remote
import start

SITE, WIFI, UPDATE = maintenance.ACTIONS
HEALTH = {'filen': 'active', 'guardian': 'active', 'usb_monitor': 'failed',
          'website': 'private-value', 'tailscale': 'active', 'wifi': 'connected', 'usb_readonly': True}
SUMMARY = {'history_available': True, 'collector_seen_within_20_minutes': True,
           'last_observed_changes': {'guardian_run': {'state': 'Failed'}, 'collector': {'state': 'Checked'}}}


class Companion(unittest.TestCase):
    def setUp(self):
        temp = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.target = temp / 'client/profile.json'
        self.profile = {'ip': '100.64.0.4', 'token': 'a'*64, 'cert': 'fixture'}
        self.grant = {'enabled': True, 'digest': direct_server.digest(self.profile['token']), 'generation': 'test'}
        self.gate = direct_server.Gate(self.grant, None)
        self.calls = []
        self.enterContext(patch.object(state, 'ROOT', temp))
        self.enterContext(patch.object(state, 'STATE', temp / 'grant.json'))
        self.enterContext(patch.object(state, 'active', return_value=True))
        self.audit = maintenance.audit
        self.perform_real = maintenance.perform
        self.events = self.enterContext(patch.object(maintenance, 'audit'))
        self.enterContext(patch.object(event_history, 'summary', return_value=SUMMARY))
        # This protocol fixture can also stand in for a previous Pi release.
        import readings
        self.enterContext(patch.object(readings, 'for_link', lambda summary, capture: summary, create=True))
        self.enterContext(patch.dict(mcp.TOOLS, cloudstick_health=(lambda: HEALTH, '')))
        self.enterContext(patch.object(start.link, 'CLIENT', self.target.parent))
        self.processes = temp / 'processes'
        self.processes.mkdir()
        self.enterContext(patch.object(start.link, 'PROCESSES', self.processes))
        self.enterContext(patch.object(start.link, 'fingerprint', return_value='fixture'))
        self.perform = self.enterContext(patch.object(maintenance, 'perform', return_value='website_active'))
        self.transport = self.enterContext(patch.object(start.link, 'exchange', side_effect=self.exchange))
        start.link.save(self.target, self.profile)
        start.link.save(state.STATE, self.grant)

    def exchange(self, profile, body, sid=None):
        self.assertEqual(profile, self.profile)
        if not self.gate.authorized('Bearer ' + profile['token']):
            raise ValueError
        if body is None:
            del self.gate.sessions[sid]
            return None, None
        message = json.loads(body)
        self.calls.append(message.get('params', {}).get('name', message['method']))
        code, answer, new = self.gate.dispatch(message, sid, None)
        if code not in (200, 202):
            raise ValueError
        return answer, new or sid

    def view(self):
        root = tk.Tk()
        self.addCleanup(root.destroy)

        def cancel_callbacks():
            # Each test owns a separate Tk root in the same interpreter.
            # Do not let an install progress timer fire in the next test.
            for timer in root.tk.call('after', 'info'):
                root.after_cancel(timer)

        self.addCleanup(cancel_callbacks)
        view = start.show(root, self.target)
        root.update()
        return view

    def read(self):
        return remote.inspect(self.target, self.profile)

    def test_laptop_and_pi_protocol(self):
        rows, tools, last = self.read()
        self.assertEqual(self.calls, ['initialize', 'notifications/initialized', 'tools/list',
                                     remote.HEALTH, remote.SUMMARY, remote.STATUS])
        self.assertEqual(tools, set(remote.ACTIONS) | set(remote.TOOLS))
        self.assertFalse(self.gate.sessions)
        self.assertIsNone(last)
        self.assertEqual(rows['Guardian schedule'], 'Scheduled')
        self.assertEqual(rows['Guardian last result'], 'Failed')
        self.assertEqual(rows['USB monitor'], 'Failed')
        self.assertNotIn('private-value', str(rows))
        self.assertIsNone(maintenance.current(self.grant))
        self.perform.assert_not_called()

    def test_paired_website_and_stale_controls(self):
        url = 'https://my-files.example.ts.net'
        with patch('setup_progress.website_address', return_value=url):
            view = self.view()
            payload = self.read()
            self.assertEqual(payload[0]['public_address'], url)
            view.checked(payload)
            view.root.update()
            self.assertEqual(view.site_value['text'], url)
            self.assertTrue(view.site_open.winfo_ismapped())
            view.site_copy.invoke()
            self.assertEqual(view.root.clipboard_get(), url)
            with patch('webbrowser.open', return_value=True) as opened:
                view.site_open.invoke()
                opened.assert_called_once_with(url)
                view.stale()
                view.root.update()
                self.assertEqual(view.site_value['text'], url)
                self.assertFalse(view.site_open.winfo_ismapped())
                view.open_website()
                opened.assert_called_once_with(url)
            with patch('setup_progress.website_address', return_value=''):
                view.checked(self.read())
            self.assertFalse(view.site)
            self.assertNotIn(url, view.site_value['text'])

    def test_no_site_address_on_ordinary_requests_or_invalid_reply(self):
        with patch('setup_progress.website_address') as address:
            with remote.session(self.target, self.profile) as send:
                remote.capabilities(send)
            address.assert_not_called()
            for item in ('https://files.example.ts.net.bad', 'https://files.ts.net', 'file:///tmp/a', None, 2):
                address.return_value = item
                self.assertNotIn('public_address', self.read()[0])

    def test_stale_observation_never_becomes_success(self):
        for summary in ({}, dict(SUMMARY, history_available=False),
                        dict(SUMMARY, collector_seen_within_20_minutes=False),
                        dict(SUMMARY, last_observed_changes={'guardian_run': {'state': 'Passed'}})):
            self.assertEqual(remote.guardian(summary), 'No recent report')

    def test_fresh_guardian_findings_and_legacy_completion(self):
        changes = dict(SUMMARY['last_observed_changes'], guardian_run={'state': 'Passed'})
        legacy = dict(SUMMARY, last_observed_changes=changes)
        self.assertEqual(remote.guardian(legacy), 'Run finished')
        view = self.view()
        for label, badge in [('Run finished', 'unknown'), ('Check website', 'bad'), ('Passed', 'good'),
                             ('No recent report', 'unknown'), ('Reporting failed', 'bad')]:
            data = dict(legacy, guardian_check=label)
            rows = remote.readings(HEALTH, data)
            view.checked((rows, set(), None))
            self.assertEqual(rows['Guardian last result'], label)
            self.assertIs(view.rows['Guardian last result'].badge, view.root.art[badge])
        for label in ('private detail', [], None, False):
            self.assertEqual(remote.guardian(dict(legacy, guardian_check=label)), 'Unknown')

    def test_backup_report_is_bounded_and_expires_with_connection(self):
        view = self.view()
        changes = dict(SUMMARY['last_observed_changes'], activity={'state': 'Waiting for safe eject'})
        summary = dict(SUMMARY, last_observed_changes=changes)
        rows = remote.readings(HEALTH, summary)
        view.checked((rows, set(), None))
        self.assertIn('Waiting for safe eject', view.activity['text'])
        self.assertIn('Needs attention', view.health['text'])
        view.begin('Checking')
        self.assertNotIn('Waiting for safe eject', view.activity['text'])
        view.failed()
        self.assertEqual(view.check['text'], 'Try again')
        self.assertFalse(view.fresh)
        for body in (dict(summary, collector_seen_within_20_minutes=False),
                     dict(summary, last_observed_changes=None),
                     dict(summary, last_observed_changes=dict(changes, activity={'state': 'private-value'})),
                     dict(summary, last_observed_changes=dict(changes, collector=[]))):
            self.assertNotIn('activity', remote.readings(HEALTH, body))
        self.assertNotIn('activity', remote.readings(dict(HEALTH, filen='inactive'), summary))

    def test_changed_pairing(self):
        with self.assertRaises(ValueError):
            remote.inspect(self.target, {})
        self.transport.assert_not_called()

    def test_changed_during_request(self):
        def changed(*args):
            result = self.exchange(*args)
            start.link.save(self.target, dict(self.profile, token='b'*64))
            return result
        self.transport.side_effect = changed
        with self.assertRaises(ValueError):
            remote.request(self.target, self.profile, UPDATE)
        self.assertEqual(self.calls, ['initialize'])

    def test_saved_not_live(self):
        view = self.view()
        self.assertEqual(view.heading['text'], 'Pairing saved')
        self.assertEqual(view.check['text'], 'Check now')
        self.assertTrue(all(button.instate(['disabled']) for button in view.actions.values()))
        self.transport.assert_not_called()

    def test_panel_cache_preserves_corners_and_reuses_large_tiles(self):
        root = self.view().root
        original = tk.PhotoImage(master=root, file=str(Path(start.__file__).parent / 'art/card.png'))
        cached = root.art['card']
        self.assertGreaterEqual(cached.width() - 22, 100)
        # The center repeats every four pixels. Both corners stay fixed.
        def offset(n, new, old):
            if n < 11:
                return n
            if n >= new - 11:
                return n - new + old
            return 11 + (n - 11) % 4

        for x in (0, 6, 10, 11, 15, 105, cached.width() - 4, cached.width() - 1):
            for y in (0, 6, 10, 11, 15, 105, cached.height() - 4, cached.height() - 1):
                a = offset(x, cached.width(), original.width())
                b = offset(y, cached.height(), original.height())
                self.assertEqual(original.get(a, b), cached.get(x, y))
                self.assertEqual(original.transparency_get(a, b), cached.transparency_get(x, y))
        start.prepare(root)
        self.assertIs(root.art['card'], cached)

    def test_enter_code_requires_consent(self):
        view = self.view()
        root = view.root
        root.geometry('770x550')
        root.update()
        self.assertTrue(view.enter_code.winfo_ismapped())
        self.assertEqual(view.enter_code.winfo_reqwidth(), view.enter_code.winfo_width())
        with patch.object(start.messagebox, 'askyesno', side_effect=[False, True]) as confirm:
            view.enter_code.invoke()
            self.assertEqual(confirm.call_args.kwargs['default'], 'no')
            self.assertEqual(start.link.read(self.target), self.profile)
            view.enter_code.invoke()
        self.assertFalse(self.target.exists())
        root.update()
        panel = next(w for w in root.winfo_children() if isinstance(w, start.ttk.Frame))
        ip, code = [w for w in panel.winfo_children() if isinstance(w, start.ttk.Entry)]
        self.assertTrue(ip.winfo_ismapped() and code.winfo_ismapped())
        self.assertTrue(code['show'])
        self.transport.assert_not_called()

    def test_enter_code_preserves_changed_pairing(self):
        view = self.view()
        newer = dict(self.profile, token='c'*64)
        start.link.save(self.target, newer)
        with patch.object(start.messagebox, 'askyesno', return_value=True), \
                patch.object(start.messagebox, 'showerror') as failed:
            view.enter_code.invoke()
        failed.assert_called_once()
        self.assertEqual(start.link.read(self.target), newer)
        self.transport.assert_not_called()

    def test_forget_sync_error_reloads_code_entry_once(self):
        view = self.view()
        with patch.object(start.messagebox, 'askyesno', return_value=True), \
                patch.object(start.messagebox, 'showerror') as warn, \
                patch.object(start.link, 'sync_directory', side_effect=OSError) as sync:
            view.forget.invoke()
            view.root.update()
        sync.assert_called_once()
        warn.assert_called_once()
        self.assertIn('could not be confirmed', warn.call_args.args[1])
        self.assertFalse(self.target.exists())
        self.assertFalse(view.heading.winfo_exists())
        panel = next(w for w in view.root.winfo_children() if isinstance(w, start.ttk.Frame))
        self.assertEqual(sum(isinstance(w, start.ttk.Entry) for w in panel.winfo_children()), 2)
        self.transport.assert_not_called()

    def test_forget_error_before_removal_keeps_profile(self):
        view = self.view()
        with patch.object(start.messagebox, 'askyesno', return_value=True), \
                patch.object(start.messagebox, 'showerror') as warn, \
                patch.object(start.link, 'forget_profile', side_effect=PermissionError) as remove, \
                patch.object(start, 'Dashboard', wraps=start.Dashboard) as reopen:
            view.enter_code.invoke()
        remove.assert_called_once()
        warn.assert_called_once()
        reopen.assert_called_once()
        self.assertEqual(start.link.read(self.target), self.profile)
        self.transport.assert_not_called()

    def test_old_window_warning_does_not_send_code(self):
        self.target.unlink()
        old = self.processes / '98765432'
        old.mkdir()
        (old / 'comm').write_text('python3')
        (old / 'cmdline').write_bytes(b'python3\0-IB\0/usr/share/cloudstick-link/start.py\0')
        root = tk.Tk()
        self.addCleanup(root.destroy)
        ip, code, pair, _, note = start.link.pairing_panel(root, self.target)
        ip.insert(0, self.profile['ip'])
        code.insert(0, '0'*8)
        with patch.object(start.link, 'background', lambda root, work, done, failed: done(work())), \
                patch.object(start.link, 'probe', return_value=self.profile), \
                patch.object(start.link, 'confirm_fingerprint', return_value=True):
            pair.invoke()
        self.assertIn('No code sent', note.get())
        self.assertIn('other CloudStick Link window', note.get())
        self.assertEqual(code.get(), '')
        self.assertFalse(self.target.exists())
        self.transport.assert_not_called()

    def test_interrupted_save_offers_local_review_without_resending(self):
        self.target.unlink()
        root = tk.Tk()
        self.addCleanup(root.destroy)
        start.show(root, self.target)
        root.update()
        panel = next(w for w in root.winfo_children() if isinstance(w, start.ttk.Frame))
        ip, code = [w for w in panel.winfo_children() if isinstance(w, start.ttk.Entry)]
        button = next(w for w in panel.winfo_children()
                      if isinstance(w, start.ttk.Button) and w['text'] == 'Pair this laptop')
        ip.insert(0, self.profile['ip'])
        code.insert(0, '0'*8)

        def run(window, work, done, failed):
            try:
                value = work()
            except start.link.FAILURES:
                failed()
            else:
                done(value)

        with patch.object(start.link, 'background', run), patch.object(start.link, 'probe',
                return_value=self.profile), patch.object(start.link, 'confirm_fingerprint', return_value=True), \
                patch.object(start.link, 'exchange', return_value=({'token': self.profile['token']}, None)) as send, \
                patch.object(start.link, 'sync_directory', side_effect=OSError):
            button.invoke()
            root.update()
            self.assertEqual(button['text'], 'Review saved pairing')
            self.assertTrue(code.instate(['disabled']))
            self.assertEqual(code.get(), '')
            self.assertEqual(remote.profile(self.target), self.profile)
            send.assert_called_once()
        with patch.object(start, 'Dashboard', wraps=start.Dashboard) as create:
            button.invoke()
            root.update()
            create.assert_called_once()
        buttons = [w for frame in root.winfo_children() for w in frame.winfo_children()
                   if isinstance(w, start.ttk.Button) and str(w['text']).strip() == 'Forget pairing']
        self.assertEqual(len(buttons), 1)
        with patch.object(start.messagebox, 'askyesno', side_effect=[False, True]) as ask:
            buttons[0].invoke()
            self.assertEqual(ask.call_args.kwargs['default'], 'no')
            self.assertEqual(remote.profile(self.target), self.profile)
            buttons[0].invoke()
        root.update()
        self.assertFalse(self.target.exists())
        self.assertTrue(any(isinstance(x, start.ttk.Frame) for x in root.winfo_children()))
        self.transport.assert_not_called()
        self.perform.assert_not_called()

    def test_invalid_entry_does_not_use_pairing_attempt(self):
        self.target.unlink()
        root = tk.Tk()
        self.addCleanup(root.destroy)
        ip, code, button, _, note = start.link.pairing_panel(root, self.target)
        with patch.object(start.link, 'probe') as lookup:
            ip.insert(0, '10.0.0.1:8743')
            button.invoke()
            self.assertIn('address', note.get())
            ip.delete(0, 'end')
            ip.insert(0, '10.0.0.1')
            code.insert(0, '1234')
            button.invoke()
            self.assertIn('8 digits', note.get())
            lookup.assert_not_called()
        self.transport.assert_not_called()

    def test_revoke_stops_checks(self):
        start.link.save(state.STATE, dict(self.grant, enabled=False))
        with self.assertRaises(ValueError):
            self.read()
        self.assertFalse(self.calls)

    def test_unusable_profile_never_connects(self):
        self.target.chmod(0o644)
        self.assertIsNone(self.view())
        self.transport.assert_not_called()

    def test_unsupported_action(self):
        with self.assertRaises(ValueError):
            remote.request(self.target, self.profile, 'other')
        self.transport.assert_not_called()

    def test_older_pi_diagnostics_only(self):
        with patch.object(maintenance, 'DESCRIPTIONS', {}):
            rows, tools, current = self.read()
            self.assertEqual(tools, {remote.HEALTH, 'cloudstick_resources'})
            self.assertIsNone(current)
            self.assertEqual(rows['Guardian last result'], 'No recent report')
            with self.assertRaises(ValueError):
                remote.request(self.target, self.profile, SITE)
        self.assertNotIn(SITE, self.calls)

    def test_all_three_require_pi_approval(self):
        for name in remote.ACTIONS:
            request = remote.request(self.target, self.profile, name)
            self.assertEqual(request.status, 'pending')
            self.assertTrue(request.same_as(remote.check_request(self.target, self.profile)))
            self.assertIsNone(remote.request(self.target, self.profile, name))
            self.assertEqual(self.calls.count(name), 1)
            maintenance.decide(self.grant, maintenance.current(self.grant), False)
            last = remote.check_request(self.target, self.profile)
            self.assertEqual(last.status, 'declined')
            self.assertTrue(request.same_as(last))
            (state.ROOT / 'maintenance.json').unlink()
        self.perform.assert_not_called()

    def test_offer_wording_through_real_handlers(self):
        # Stub external I/O only. Exercise both the Pi result parser and the
        # laptop's status decoder with a real request, decision and refresh.
        publisher = state.ROOT / 'publisher'
        self.perform.side_effect = self.perform_real
        self.events.side_effect = self.audit
        view = self.view()
        for result, label in [('publisher_unconfigured', 'trusted update source'),
                              ('update_available', 'available'), ('home_current', 'Matches the signed release'),
                              ('update_already_queued', 'queued'), ('check_unconfirmed', 'could not confirm')]:
            if result != 'publisher_unconfigured':
                publisher.touch()
            local = dict(home_updates.initial(), highest=1, active='one', event='installed',
                         pending='two' if result == 'update_already_queued' else None)
            revision = 2 if result == 'update_available' else 1

            def offer(*args, result=result):
                if result == 'check_unconfirmed':
                    raise OSError
                data = home_updates.offer_report()
                return home_updates.canonical(data) if isinstance(data, dict) else data

            with (self.subTest(result=result), patch.object(Path, 'home', return_value=state.ROOT),
                  patch.object(home_updates, 'TRUST', publisher),
                  patch.object(home_updates, 'LOCAL', state.ROOT / 'absent'),
                  patch.object(home_updates, 'load', return_value=local),
                  patch.object(home_updates, 'download', return_value='fixture'),
                  patch.object(home_updates, 'verify',
                               side_effect=lambda v, rev=revision: {'revision': 1 if v == 'one' else rev}),
                  patch.object(home_updates, 'STATE', state.ROOT / 'home-state'),
                  home_updates.live_home({'revision': 1}),
                  patch.object(home_updates, 'bounded_process', side_effect=offer),
                  patch.object(home_updates, 'stage') as stage):
                req = remote.request(self.target, self.profile, UPDATE)
                maintenance.decide(self.grant, maintenance.current(self.grant), True)
                last = remote.check_request(self.target, self.profile)
                self.assertTrue(req.same_as(last))
                self.assertEqual(last.status, result)
                self.assertIn(label, last.label)
                self.assertIn(result, event_history.ALLOWED['maintenance'])
                if Path(maintenance.__file__).with_name('image-edition').exists():
                    self.assertIn(result, [e['state'] for e in event_history.recent()['events']])
                data = self.read()
                self.assertEqual(data[0]['Guardian schedule'], 'Scheduled')
                self.assertEqual(data[2], last)
                view.checked(data)
                self.assertIn(label, view.outcome.cget('text'))
                self.assertTrue(view.fresh)
                stage.assert_not_called()
            (state.ROOT / 'maintenance.json').unlink()

    def test_lost_fallback_save_cannot_make_link_green(self):
        h = home_updates
        self.perform.side_effect = self.perform_real
        self.events.side_effect = self.audit
        self.enterContext(patch.object(Path, 'home', return_value=state.ROOT))
        for attr in ('TRUST', 'LOCAL', 'STATE'):
            self.enterContext(patch.object(h, attr, state.ROOT / attr))
        h.TRUST.touch()
        h.LOCAL.write_text('signed')
        self.enterContext(patch.object(h, 'verify', return_value={'revision': 1}))
        self.enterContext(patch.object(h, 'bounded_process', side_effect=lambda *args: h.offer_report()))
        h.save(dict(h.initial(), event='installed', active='signed', highest=1))
        def crash(data, auto, commit):
            commit()
            raise ValueError
        with patch.object(h, 'save', side_effect=OSError):
            self.assertFalse(h.activate(False, crash))
        with h.live_home(None):
            req = remote.request(self.target, self.profile, UPDATE)
            maintenance.decide(self.grant, maintenance.current(self.grant), True)
        view = self.view()
        info = self.read()
        view.checked(info)
        self.assertTrue(req.same_as(info[2]))
        self.assertEqual(info[2].status, 'check_unconfirmed')
        self.assertNotEqual(view.outcome.cget('fg'), start.GOOD)
        self.assertIn('could not confirm', view.outcome.cget('text'))
        if Path(maintenance.__file__).with_name('image-edition').is_file():
            fields = {row['component']:row['state'] for row in event_history.recent()['events']}
            self.assertEqual(fields['home_revision'], 'unconfirmed')
            self.assertEqual(fields['home_outcome'], 'unconfirmed')

    def test_access_rotation_hides_old_details_but_keeps_actions_locked(self):
        req = remote.request(self.target, self.profile, SITE)
        self.perform.side_effect = SystemExit
        with self.assertRaises(SystemExit):
            maintenance.decide(self.grant, maintenance.current(self.grant), True)
        previous = maintenance.current(self.grant)
        paused = state.change(self.grant, enabled=False)
        self.grant = state.change(paused, enabled=True)
        self.gate = direct_server.Gate(self.grant, None)
        view = self.view()
        data = self.read()
        view.checked(data)
        self.assertEqual(data[2].status, 'review_required')
        self.assertFalse(req.same_as(data[2]))
        self.assertTrue(all(button.instate(['disabled']) for button in view.actions.values()))
        self.assertIn('Review', view.outcome.cget('text'))
        self.assertIsNone(remote.request(self.target, self.profile, UPDATE))
        with self.assertRaises(ValueError):
            maintenance.acknowledge(self.grant, previous)
        maintenance.acknowledge(self.grant, maintenance.current(self.grant))
        view.checked(self.read())
        self.assertTrue(view.actions[SITE].instate(['!disabled']))
        self.perform.assert_called_once_with(SITE)

    def test_home_result_after_activation_failure_and_rollback(self):
        h = home_updates
        view = self.view()
        self.perform.side_effect = self.perform_real
        self.events.side_effect = self.audit
        self.enterContext(patch.object(Path, 'home', return_value=state.ROOT))
        for attr in ('TRUST', 'LOCAL', 'STATE'):
            self.enterContext(patch.object(h, attr, state.ROOT / attr))
        h.TRUST.touch()
        h.LOCAL.write_text('two')
        self.enterContext(patch.object(h, 'verify', side_effect=lambda v: {'revision': {'one': 1, 'two': 2}[v]}))
        self.enterContext(patch.object(h, 'bounded_process', side_effect=lambda *args: h.canonical(h.offer_report())))

        def healthy(data, auto, commit):
            commit()

        def fail_update(data, auto, commit):
            if data['revision'] == 2:
                raise ValueError
            commit()

        for event, revision, message in [('failed', 1, 'Update failed'), ('restored', 1, 'Rolled back'),
                                         ('installed', 2, 'Matches the signed release')]:
            with self.subTest(event=event):
                h.save(h.initial())
                h.stage('one')
                h.activate(False, healthy)
                h.stage('two')
                h.activate(False, fail_update if event == 'failed' else healthy)
                if event == 'restored':
                    h.rollback()
                    h.activate(False, healthy)
                snapshot = h.STATE.read_bytes()
                req = remote.request(self.target, self.profile, UPDATE)
                with h.live_home({'revision': revision}):
                    maintenance.decide(self.grant, maintenance.current(self.grant), True)
                current = remote.check_request(self.target, self.profile)
                self.assertTrue(req.same_as(current))
                self.assertEqual(current.home_outcome, event)
                self.assertEqual(current.home_revision, revision)
                self.assertEqual(current.status, 'home_current' if event == 'installed' else 'home_held')
                self.assertEqual(snapshot, h.STATE.read_bytes())
                self.assertEqual(h.load()['highest'], 2)
                with self.assertRaises(ValueError):
                    h.stage('two')
                if Path(maintenance.__file__).with_name('image-edition').exists():
                    changes = {row['component']: row['state'] for row in event_history.recent()['events']}
                    self.assertEqual(changes['home_revision'], str(revision))
                    self.assertEqual(changes['home_outcome'], event)
                view.checked(self.read())
                text = view.outcome.cget('text')
                self.assertIn(f'Home revision {revision}', text)
                self.assertIn(message, text)
                self.assertNotIn('Pi is up to date', text)
                self.assertEqual(view.outcome.cget('fg'), start.GOOD if event == 'installed' else start.WARNING)
                (state.ROOT / 'maintenance.json').unlink()

    def test_restart_preserves_uncertainty_until_matching_review(self):
        with patch.object(maintenance, 'boot', return_value='before') as boot:
            first = remote.request(self.target, self.profile, SITE)
            self.perform.side_effect = SystemExit
            with self.assertRaises(SystemExit):
                maintenance.decide(self.grant, maintenance.current(self.grant), True)
            old = maintenance.current(self.grant)
            boot.return_value = 'after'
            view = self.view()
            data = self.read()
            view.checked(data)
            self.assertTrue(first.same_as(data[2]))
            self.assertEqual(data[2].status, 'interrupted')
            self.assertIn('Review', view.outcome.cget('text'))
            self.assertTrue(all(w.instate(['disabled']) for w in view.actions.values()))
            self.assertIsNone(remote.request(self.target, self.profile, UPDATE))
            with self.assertRaises(ValueError):
                maintenance.acknowledge(self.grant, old)
            maintenance.acknowledge(self.grant, maintenance.current(self.grant))
            self.assertEqual(remote.check_request(self.target, self.profile).status, 'unconfirmed')
            second = remote.request(self.target, self.profile, UPDATE)
            self.assertFalse(first.same_as(second))
            self.assertEqual(second.status, 'pending')
            self.perform.assert_called_once_with(SITE)

    def test_legacy_offer_never_confirms_the_installed_version(self):
        for code in ('current', 'no_newer_update'):
            value = remote.request_state({'action': UPDATE, 'status': code, 'request_id': 'a'*24})
            self.assertIn('Check the installed version', value.label)
            self.assertNotIn('up to date', value.label)

    def test_malformed_home_result_cannot_confirm_success(self):
        row = {'action': UPDATE, 'status': 'home_current', 'request_id': 'a'*24}
        for data in ({}, {'home_revision': True, 'home_outcome': 'installed'},
                     {'home_revision': 2, 'home_outcome': 'restored'},
                     {'home_revision': 2**31, 'home_outcome': 'installed'},
                     {'action': SITE, 'status': 'website_active', 'home_revision': 2, 'home_outcome': 'installed'}):
            with self.assertRaises(ValueError):
                remote.request_state(row | data)

    def test_owner_gone_needs_local_review(self):
        req = remote.request(self.target, self.profile, SITE)
        self.perform.side_effect = SystemExit
        with self.assertRaises(SystemExit):
            maintenance.decide(self.grant, maintenance.current(self.grant), True)
        data = self.read()
        self.assertTrue(req.same_as(data[2]))
        self.assertEqual(data[2].status, 'interrupted')
        view = self.view()
        view.checked(data)
        self.assertIn('Review', view.outcome.cget('text'))
        self.assertTrue(all(btn.instate(['disabled']) for btn in view.actions.values()))
        self.assertIsNone(remote.request(self.target, self.profile, WIFI))
        self.assertNotIn(WIFI, self.calls)
        maintenance.acknowledge(self.grant, maintenance.current(self.grant))
        self.assertEqual(remote.check_request(self.target, self.profile).status, 'unconfirmed')
        self.perform.assert_called_once_with(SITE)

    def test_reject_update_text_for_other_actions(self):
        for status in ('update_available', 'check_unconfirmed', 'no_newer_update', 'update_already_queued'):
            with self.assertRaises(ValueError):
                remote.request_state({'action': WIFI, 'status': status, 'request_id': '1'*24})

    def test_decision_and_result(self):
        request = remote.request(self.target, self.profile, SITE)
        self.perform.assert_not_called()
        maintenance.decide(self.grant, maintenance.current(self.grant), True)
        last = remote.check_request(self.target, self.profile)
        self.assertTrue(request.same_as(last))
        self.assertEqual(last.status, 'website_active')
        self.assertIn('restarted', last.label)
        self.perform.assert_called_once_with(SITE)

    def test_expiry(self):
        remote.request(self.target, self.profile, WIFI)
        with patch.object(state, 'expired', return_value=True):
            item = maintenance.current(self.grant)
            self.assertEqual(item['status'], 'expired')
            with self.assertRaises(ValueError):
                maintenance.decide(self.grant, item, True)
        self.perform.assert_not_called()

    def test_lost_reply_no_resend(self):
        def lost(profile, body, sid):
            result = self.exchange(profile, body, sid)
            if body and json.loads(body)['params'].get('name') == UPDATE:
                raise start.link.ExpiredSession
            return result
        self.transport.side_effect = lost
        with self.assertRaises(start.link.ExpiredSession):
            remote.request(self.target, self.profile, UPDATE)
        self.assertEqual(self.calls.count(UPDATE), 1)
        self.assertEqual(maintenance.current(self.grant)['status'], 'pending')
        self.perform.assert_not_called()

    def test_invalid_or_mixed_result(self):
        for field, value in [('action', 'other'), ('status', 'website_active'), ('request_id', 'wrong')]:
            raw = {'action': WIFI, 'status': 'pending', 'request_id': 'f'*24}
            raw[field] = value
            with self.assertRaises(ValueError):
                remote.request_state(raw)

    def test_another_request_is_not_success(self):
        view = self.view()
        view.sent(remote.Request(SITE, 'a'*24, 'pending'))
        view.reviewed(remote.Request(SITE, 'b'*24, 'website_active'))
        self.assertIn('unknown', view.heading['text'])
        self.assertNotIn('restarted', view.outcome['text'])
        self.assertTrue(all(button.instate(['disabled']) for button in view.actions.values()))

    def test_failed_or_stale_removes_readings(self):
        view = self.view()
        for callback in (view.failed, view.stale):
            view.checked(self.read())
            self.assertTrue(view.actions[SITE].instate(['!disabled']))
            callback()
            self.assertTrue(view.actions[SITE].instate(['disabled']))
            self.assertEqual(view.rows['Filen backup']['text'], '—')
            self.assertNotIn('Connected', view.heading['text'])

    def test_cancel_stays_local(self):
        view = self.view()
        view.checked(self.read())
        before = list(self.calls)
        with patch.object(start.messagebox, 'askyesno', return_value=False):
            view.actions[SITE].invoke()
        self.assertEqual(self.calls, before)

    def test_controls_follow_one_request(self):
        def background(root, work, done, failed):
            done(work())
        view = self.view()
        with patch.object(start.link, 'background', background), patch.object(start.messagebox, 'askyesno',
                                                                            return_value=True):
            view.check.invoke()
            view.actions[SITE].invoke()
            view.actions[SITE].invoke()
            self.assertIn('Review', view.outcome['text'])
            self.perform.assert_not_called()
            maintenance.decide(self.grant, maintenance.current(self.grant), True)
            view.poll()
        self.assertIn('restarted', view.outcome['text'])
        self.assertEqual(self.calls.count(SITE), 1)

    def test_laptop_updates_available_without_pi_login(self):
        with patch.object(start.pi_login, 'enabled', return_value=True), \
             patch.object(start.pi_login, 'ready', return_value=False):
            view = self.view()
            view.root.geometry('770x550')
            view.root.update()
            button = view.link_updates
            self.assertTrue(button.winfo_ismapped() and button.instate(['!disabled']))
            button.invoke()
            self.assertTrue(view.root.link_update.win.winfo_exists())
            view.root.link_update.close()
            self.transport.assert_not_called()
            for key in ('busy', 'tracking'):
                setattr(view, key, True)
                view.enable()
                self.assertTrue(button.instate(['disabled']))
                setattr(view, key, False)
            with patch.object(start.delivery, 'install_hold', return_value='pending'):
                view.enable()
                self.assertTrue(button.instate(['disabled']))

    def test_copy_only_connector(self):
        view = self.view()
        view.copy.invoke()
        self.assertEqual(view.root.clipboard_get(), '/usr/bin/cloudstick-link-mcp')
        self.transport.assert_not_called()

    def test_old_connector_stops_on_laptop_update(self):
        command = Path(start.__file__).resolve().parents[2]/'bin/cloudstick-link-mcp'
        stream = io.TextIOWrapper(io.BytesIO(b'{}\n'))
        errors = io.StringIO()
        real = Path.read_bytes
        versions = iter([b'old', b'new'])

        def read(path):
            return next(versions) if path.name == 'link-version' else real(path)

        with patch.object(sys, 'argv', [str(command)]), patch.object(sys, 'stdin', stream), \
             patch.object(sys, 'stderr', errors), patch.object(sys, 'path', list(sys.path)), \
             patch.object(Path, 'read_bytes', read), self.assertRaises(SystemExit):
            runpy.run_path(str(command), run_name='__main__')
        self.assertIn('Restart this connector', errors.getvalue())
        self.transport.assert_not_called()

    def test_installed_stdio_command(self):
        command = Path(start.__file__).resolve().parents[2]/'bin/cloudstick-link-mcp'
        messages = [
            {'id': 1, 'method': 'initialize', 'params': {'protocolVersion': remote.VERSION,
             'capabilities': {}, 'clientInfo': {'name': 'fixture', 'version': '1'}}},
            {'method': 'notifications/initialized'},
            {'id': 2, 'method': 'tools/list'},
            {'id': 3, 'method': 'tools/call', 'params': {'name': remote.HEALTH}},
            {'id': 4, 'method': 'tools/call', 'params': {'name': SITE}},
            {'id': 5, 'method': 'tools/call', 'params': {'name': remote.STATUS}},
        ]
        stream = io.TextIOWrapper(io.BytesIO(b''.join(json.dumps(dict(m, jsonrpc='2.0')).encode()+b'\n'
                                                      for m in messages)))
        output = io.StringIO()
        with patch.object(sys, 'argv', [str(command)]), patch.object(sys, 'stdin', stream), \
             patch.object(sys, 'stdout', output), patch.object(sys, 'path', list(sys.path)), \
             self.assertRaises(SystemExit) as ended:
            runpy.run_path(str(command), run_name='__main__')
        self.assertEqual(ended.exception.code, 0)
        replies = [json.loads(line) for line in output.getvalue().splitlines()]
        self.assertEqual([r['id'] for r in replies], [1, 2, 3, 4, 5])
        self.assertEqual(len(replies[1]['result']['tools']), len(remote.TOOLS) + len(remote.ACTIONS))
        self.assertEqual(replies[2]['result']['structuredContent']['filen'], 'active')
        request, report = [a['result']['structuredContent'] for a in replies[-2:]]
        self.assertEqual(request['request_id'], report['request_id'])
        self.assertEqual(report['status'], 'pending')
        self.assertNotIn(self.profile['token'], output.getvalue())
        self.assertFalse(self.gate.sessions)
        self.perform.assert_not_called()

    def test_first_pair_checks_once_after_confirmation(self):
        self.target.unlink()
        root = tk.Tk()
        self.addCleanup(root.destroy)
        def complete(profile, pin, target):
            start.link.save(target, self.profile)
            return True
        def immediate(root, work, done, failed):
            done(work())
        with patch.object(start.link, 'background', immediate), patch.object(start.link, 'probe',
                return_value=self.profile), patch.object(start.link, 'complete', side_effect=complete) as save, \
             patch.object(start.link, 'confirm_fingerprint', side_effect=[False, True]):
            start.show(root, self.target)
            panel = next(w for w in root.winfo_children() if isinstance(w, start.ttk.Frame))
            ip, code = [w for w in panel.winfo_children() if isinstance(w, start.ttk.Entry)]
            button = next(w for w in panel.winfo_children()
                          if isinstance(w, start.ttk.Button) and w['text'] == 'Pair this laptop')
            ip.insert(0, self.profile['ip'])
            for approved in [False, True]:
                code.insert(0, '0'*8)
                button.invoke()
                root.update()
                if not approved:
                    self.assertEqual(code.get(), '')
                    save.assert_not_called()
                    self.transport.assert_not_called()
            save.assert_called_once()
            self.assertEqual(self.calls.count(remote.HEALTH), 1)
            self.perform.assert_not_called()

    def test_comparison_dialog_exact_rows_and_safe_default(self):
        root = tk.Tk()
        self.addCleanup(root.destroy)
        start.show(root, self.target)
        root.geometry('770x550')
        root.update()
        mark = ' '.join(f'{n:04X}' for n in range(16))
        rows = []

        def choose(action):
            dialog = next(child for child in root.winfo_children() if isinstance(child, tk.Toplevel))
            try:
                body = dialog.winfo_children()[0]
                field = body.children['fingerprint']
                if not field.winfo_ismapped():
                    dialog.wait_visibility(field)
                dialog.update_idletasks()
                buttons = body.winfo_children()[-1]
                rows.append((field['text'], int(field['wraplength']), field.winfo_width() >= field.winfo_reqwidth(),
                             str(buttons.children['no']['default'])))
                if action != 'close':
                    buttons.children[action].invoke()
            finally:
                if dialog.winfo_exists():
                    dialog.destroy()

        for choice in ('no', 'close', 'yes'):
            root.after(1, choose, choice)
            self.assertEqual(start.link.confirm_fingerprint(root, mark), choice == 'yes')
        self.assertEqual(rows, [(mark[:39] + '\n' + mark[40:], 0, True, 'active')] * 3)
        self.assertFalse(start.link.confirm_fingerprint(root, mark[:-1]))
        self.transport.assert_not_called()

    def test_error_blocks_tools_and_recheck(self):
        def malformed(profile, body, sid):
            reply, sid = self.exchange(profile, body, sid)
            if body and json.loads(body)['method'] == 'tools/list':
                reply['id'] = 999
            return reply, sid
        self.transport.side_effect = malformed
        with self.assertRaises(ValueError):
            remote.request(self.target, self.profile, SITE)
        self.assertNotIn(SITE, self.calls)
        self.assertFalse(self.gate.sessions)

    def test_manual_refresh_does_not_accept_different_action(self):
        view = self.view()
        view.sent(remote.Request(SITE, 'a'*24, 'pending'))
        rows, tools, _ = self.read()
        view.checked((rows, tools, remote.Request(UPDATE, 'a'*24, 'current')))
        self.assertIn('unknown', view.outcome['text'])
        self.assertTrue(view.actions[SITE].instate(['disabled']))

    def test_pairing_form_on_top(self):
        self.target.unlink()
        root = tk.Tk()
        self.addCleanup(root.destroy)
        start.show(root, self.target)
        panel = next(w for w in root.winfo_children() if isinstance(w, start.ttk.Frame))
        for dims in ('770x550', '1070x710'):
            root.geometry(dims)
            root.update()
            for widget in panel.winfo_children():
                if isinstance(widget, start.ttk.Entry) or (isinstance(widget, start.ttk.Button)
                                                          and widget['text'] == 'Pair this laptop'):
                    x = widget.winfo_rootx() + widget.winfo_width()//2
                    y = widget.winfo_rooty() + widget.winfo_height()//2
                    self.assertTrue(widget.winfo_ismapped())
                    self.assertIs(root.winfo_containing(x, y), widget)
        self.transport.assert_not_called()

    def test_usb_dashboard_disables_duplicate_clicks_and_forget(self):
        view = self.view()
        pending = []
        disk = object()
        with patch.object(start.link, 'background',
                          side_effect=lambda root, work, done, fail: pending.append((work, done))):
            view.nav['USB drive'].invoke()
            self.assertTrue(view.drive_eject.instate(['disabled']))
            pending.pop()[1]((disk, 'Close files', True))
            for geometry in ('770x550', '1090x720'):
                view.root.geometry(geometry)
                view.root.update()
                for widget in (view.nav['USB drive'], view.drive_check, view.drive_eject):
                    self.assertTrue(widget.winfo_ismapped())
                    self.assertIs(view.root.winfo_containing(widget.winfo_rootx()+8, widget.winfo_rooty()+8), widget)
            view.drive_eject.invoke()
            view.drive_eject.invoke()
            self.assertTrue(view.forget.instate(['disabled']))
            self.assertTrue(view.check.instate(['disabled']))
            view.close()
            self.assertTrue(view.root.winfo_exists())
            self.assertEqual(len(pending), 1)
            work, done = pending.pop()
            with patch.object(start.usb_eject, 'run', return_value=(None, 'Done', True)) as run:
                done(work())
                run.assert_called_once_with(self.target, self.profile, disk)
            self.assertEqual(view.drive_title['text'], 'Ejected')
            self.assertTrue(view.drive_eject.instate(['disabled']))
            self.assertFalse(view.drive_check.instate(['disabled']))
        self.transport.assert_not_called()

    def test_reconnect_shows_only_on_empty_media_and_blocks_replay(self):
        view = self.view()
        pending = []
        with (patch.object(start.link, 'background',
                           side_effect=lambda root, work, done, fail: pending.append((work, done))),
              patch.object(start.delivery.install_session, 'available', return_value=True)):
            view.nav['USB drive'].invoke()
            pending.pop()[1]((None, 'empty', True))
            for geometry in ('770x550', '1090x720'):
                view.root.geometry(geometry)
                view.root.update()
                button = view.drive_reconnect
                self.assertTrue(button.winfo_ismapped())
                self.assertFalse(button.instate(['disabled']))
                self.assertIs(view.root.winfo_containing(button.winfo_rootx()+8, button.winfo_rooty()+8), button)
                self.assertFalse(view.drive_eject.winfo_ismapped())
            with patch.object(start.delivery, 'install_hold', return_value=start.delivery.REVIEW_PAUSE):
                view.enable()
                self.assertTrue(view.drive_reconnect.instate(['disabled']))
            view.enable()
            view.drive_reconnect.invoke()
            view.drive_reconnect.invoke()
            self.assertTrue(view.drive_check.instate(['disabled']))
            view.close()
            self.assertTrue(view.root.winfo_exists())
            self.assertEqual(len(pending), 1)
            work, done = pending.pop()
            with patch.object(start.usb_reconnect, 'run', return_value=(object(), 'Reconnected', True)) as run:
                done(work())
                run.assert_called_once_with(self.target, self.profile)
            view.root.update()
            self.assertEqual(view.drive_title['text'], 'USB reconnected and mounted')
            self.assertFalse(view.drive_reconnect.winfo_ismapped())
            self.assertFalse(view.drive_eject.instate(['disabled']))
        self.transport.assert_not_called()

    def test_mount_problem_does_not_offer_another_reconnect(self):
        view = self.view()
        pending = []
        with (patch.object(start.link, 'background', side_effect=lambda root, work, done, fail: pending.append(done)),
              patch.object(start.delivery.install_session, 'available', return_value=True)):
            view.nav['USB drive'].invoke()
            pending.pop()((None, 'empty', True))
            view.drive_reconnect.invoke()
            pending.pop()((None, start.usb_reconnect.MOUNT_FAILED, False))
            self.assertIn('Check mount', view.drive_title['text'])
            self.assertTrue(view.drive_reconnect.instate(['disabled']))
            self.assertTrue(view.drive_eject.instate(['disabled']))
            self.assertFalse(view.drive_check.instate(['disabled']))

    def test_recovery_view_and_restart_confirmation(self):
        view = self.view()
        view.nav['Remote controls'].invoke()
        view.checked(self.read())
        self.assertTrue(view.restart.instate(['disabled']))
        with patch.dict(SUMMARY, restart_pi='guarded-v1',
                        wifi_recovery=[[1700000000, 'lost'], [1700000600, 'drive']]), \
                patch.object(start.delivery.install_session, 'available', return_value=True), \
                patch.object(start.messagebox, 'askyesno', side_effect=[False, True]) as ask, \
                patch.object(start.link, 'background') as work:
            view.checked(self.read())
            view.root.update()
            self.assertTrue(view.restart.winfo_viewable())
            self.assertEqual(view.recovery_rows, SUMMARY['wifi_recovery'])
            view.timeline.invoke()
            view.root.update()
            dialogs = [w for w in view.root.winfo_children() if isinstance(w, tk.Toplevel)]
            self.assertIn('Recovery history', dialogs[-1].title())
            pane, = dialogs[-1].winfo_children()
            texts = [item for child in pane.winfo_children() for item in child.winfo_children()
                     if isinstance(item, tk.Text)]
            self.assertEqual(len(texts), 1)
            history = texts[0].get('1.0', 'end')
            self.assertLess(history.index('Safely eject'), history.index('Wi-Fi disconnected'))
            dialogs[-1].destroy()
            view.restart.invoke()
            work.assert_not_called()
            view.restart.invoke()
            view.restart.invoke()
            self.assertEqual(ask.call_count, 2)
            self.assertEqual(ask.call_args.kwargs['default'], 'no')
            work.assert_called_once()
            self.assertTrue(view.busy and view.restarting)
            work.call_args.args[2](start.restart_pi.QUEUED)
            self.assertTrue(view.restart.instate(['disabled']))
            self.assertFalse(view.restarting or view.fresh)
            self.assertFalse(view.recovery_rows or view.recovery_checked)
            self.assertTrue(view.timeline.instate(['disabled']))

    def test_first_use_requires_service_capability_not_history(self):
        view = self.view()
        view.nav['Remote controls'].invoke()
        with patch.dict(SUMMARY, wifi_recovery=[], restart_pi='guarded-v1'), \
                patch.object(start.delivery.install_session, 'available', return_value=True), \
                patch.object(start.pi_login, 'enabled', return_value=False):
            view.checked(self.read())
            self.assertEqual(view.recovery_rows, [])
            self.assertFalse(view.restart.instate(['disabled']))
            SUMMARY['wifi_recovery'] = [[1, 'boot']]
            for key in ('held', 'unavailable', 'old', False, [], None):
                SUMMARY['restart_pi'] = key
                view.checked(self.read())
                self.assertTrue(view.restart.instate(['disabled']))
            SUMMARY['restart_pi'] = 'held'
            rows, tools, _ = self.read()
            view.checked((rows, tools, remote.Request(SITE, 'b'*24, 'website_active')))
            self.assertIn('Backups may be paused', view.note['text'])
            self.assertTrue(view.restart.instate(['disabled']))
            del SUMMARY['restart_pi']
            view.checked(self.read())
            self.assertTrue(view.restart.instate(['disabled']))

    def test_old_history_discarded_when_status_expires_or_pairing_changes(self):
        view = self.view()
        view.nav['Remote controls'].invoke()
        with patch.dict(SUMMARY, wifi_recovery=[[1, 'boot']], restart_pi='guarded-v1'):
            for invalidate in (view.failed, view.stale):
                view.checked(self.read())
                view.timeline.invoke()
                win = view.history_window
                self.assertTrue(win.winfo_exists())
                invalidate()
                self.assertFalse(win.winfo_exists())
                self.assertFalse(view.recovery_rows or view.recovery_checked or view.restart_capability)
                self.assertTrue(view.timeline.instate(['disabled']))
                self.assertTrue(view.restart.instate(['disabled']))
            view.checked(self.read())
            with patch.object(start.link, 'read', return_value={}):
                view.timeline.invoke()
            self.assertFalse(view.history_window or view.recovery_rows or view.fresh)

    def test_history_unavailable_is_not_an_empty_log(self):
        view = self.view()
        view.nav['Remote controls'].invoke()
        with patch.object(start.messagebox, 'showinfo') as info, \
                patch.object(start.messagebox, 'showwarning') as warning:
            with patch.dict(SUMMARY, wifi_recovery=[]):
                view.checked(self.read())
                view.timeline.invoke()
                info.assert_called_once()
                warning.assert_not_called()
            for values in ({}, {'wifi_recovery': None}, {'wifi_recovery': [[1, 'private detail']]}):
                with patch.dict(SUMMARY, values):
                    view.checked(self.read())
                    view.timeline.invoke()
                    self.assertIn('unavailable', warning.call_args.args[1])
                    self.assertNotIn('private detail', warning.call_args.args[1])
                    self.assertTrue(view.restart.instate(['disabled']))
            self.assertEqual(warning.call_count, 3)
            info.assert_called_once()

    def test_recovery_history_rejects_private_text(self):
        for rows in (None, [[1, 'unexpected name']], [[1, 'lost']] * 25, [[True, 'lost']], 'raw'):
            with patch.dict(SUMMARY, wifi_recovery=rows):
                self.assertNotIn('recovery', self.read()[0])

    def test_saved_restart_only_after_pinned_recheck(self):
        app = start.restart_pi
        with patch.dict(SUMMARY, wifi_recovery=[], restart_pi='guarded-v1'), \
                patch.object(app.pi_login, 'enabled', return_value=True), \
                patch.object(app.delivery, 'destination', return_value=('alias', 'key')), \
                patch.object(app.saved_session, 'connect') as connect:
            transport = connect.return_value.__enter__.return_value
            transport.admin.return_value = (None, 0)
            self.assertEqual(app.run(self.target, self.profile), app.QUEUED)
            transport.admin.assert_called_once_with(app.COMMAND)
            self.assertEqual(shlex.split(app.COMMAND)[-4:],
                             ['/usr/bin/systemctl', '--no-block', 'start', 'cloudstick-restart-pi.service'])
            transport.admin.reset_mock()
            with patch.object(app.delivery, 'destination',
                              side_effect=[('alias', 'key')] * 3 + [('alias', 'changed')]):
                self.assertEqual(app.run(self.target, self.profile), app.BLOCKED)
            transport.admin.assert_not_called()
            first = self.read()
            with patch.dict(SUMMARY, restart_pi='unavailable'):
                second = self.read()
            with patch.object(app.remote, 'inspect', side_effect=[first, second]):
                self.assertEqual(app.run(self.target, self.profile), app.BLOCKED)
            transport.admin.assert_not_called()

    def test_navigation_and_badges(self):
        view = self.view()
        view.checked(self.read())
        view.root.update()
        self.assertIs(view.rows['Guardian schedule'].badge, view.root.art['good'])
        self.assertIs(view.rows['Guardian last result'].badge, view.root.art['bad'])
        self.assertIs(view.rows['Local website'].badge, view.root.art['unknown'])
        before = list(self.calls)
        for name in ('Remote controls', 'Orca', 'Overview'):
            view.nav[name].invoke()
            view.root.update()
            self.assertEqual(view.title['text'], name)
            self.assertEqual([k for k, p in view.pages.items() if p.winfo_ismapped()], [name])
        self.assertEqual(before, self.calls)

    def delivery_case(self):
        send = start.delivery
        blob = b'signed test bytes'
        digest = send.release.digest(blob)
        self.enterContext(patch.object(start.link, 'fingerprint', return_value='ABCD ' * 16))
        self.enterContext(patch.object(send.bundle, 'publisher', return_value='fixture'))
        self.enterContext(patch.object(send.bundle, 'verify', return_value=({'revision': 17}, {})))
        alias = 'cloudstick-' + 'abcd' * 16
        host = (alias + ' ssh-ed25519 ' + 'A' * 68).encode()
        hosts = self.enterContext(patch.object(send.bundle, 'read_file', return_value=host))
        socket = self.enterContext(patch.object(send, 'transmit'))
        socket.return_value.returncode = 0
        socket.return_value.stdout = digest.encode() + b'\n'
        return (blob, 17, digest), hosts, socket

    def test_private_send_checks_pairing_and_receipt(self):
        selected, _, socket = self.delivery_case()
        sent, text = start.delivery.send(self.target, self.profile, selected)
        self.assertTrue(sent, text)
        socket.assert_called_once_with(self.profile['ip'], 'cloudstick-' + 'abcd' * 16, selected[0])
        self.assertIn('approval', text)
        self.perform.assert_not_called()

    def test_private_send_rejects_changed_pin_replacement_or_busy_pi(self):
        selected, hosts, socket = self.delivery_case()
        entry = hosts.return_value
        for value in [entry.replace(b'abcd', b'ffff'), entry + b'\n' + entry, b'* ssh-ed25519 ' + b'A' * 68]:
            hosts.return_value = value
            self.assertFalse(start.delivery.send(self.target, self.profile, selected)[0])
        hosts.return_value = entry
        with patch.object(remote, 'call', return_value={'status': 'review_required'}):
            self.assertFalse(start.delivery.send(self.target, self.profile, selected)[0])
        start.link.save(self.target, dict(self.profile, token='b' * 64))
        self.assertFalse(start.delivery.send(self.target, self.profile, selected)[0])
        socket.assert_not_called()

    def test_private_send_never_replays_uncertain_delivery(self):
        selected, _, socket = self.delivery_case()
        socket.return_value.stdout = b'wrong digest'
        self.assertFalse(start.delivery.send(self.target, self.profile, selected)[0])
        socket.assert_called_once()
        socket.reset_mock()
        socket.side_effect = OSError('disconnected')
        self.assertFalse(start.delivery.send(self.target, self.profile, selected)[0])
        socket.assert_not_called()
        self.assertFalse(self.run_install(selected)[0])
        self.assertEqual(start.delivery.install_hold(self.target), start.delivery.REVIEW_TRANSFER)

    def test_private_login_guidance_before_send_and_after_uncertain_delivery(self):
        selected, _, socket = self.delivery_case()
        view = self.view()
        view.nav['Private update'].invoke()
        guide = view.update_status['text']
        for phrase in ('default SSH key', 'SSH agent', 'password', 'custom SSH configuration'):
            self.assertIn(phrase, guide)
        socket.side_effect = OSError('offline')
        ok, text = start.delivery.send(self.target, self.profile, selected)
        self.assertFalse(ok)
        self.assertIn(guide, text)
        self.assertIn('inbox', text)
        socket.assert_called_once()

    def test_private_transfer_only_uses_fixed_destination_and_command(self):
        send = start.delivery
        with patch.object(send.subprocess, 'run') as run:
            send.transmit(self.profile['ip'], 'test-alias', b'file')
            args = run.call_args.args[0]
            self.assertEqual(args[args.index('-F') + 1], '/dev/null')
            self.assertIn('-oPreferredAuthentications=publickey', args)
            self.assertIn('-oStrictHostKeyChecking=yes', args)
            self.assertIn('-oBatchMode=yes', args)
            self.assertIn('-oHostKeyAlias=test-alias', args)
            self.assertIn('-oConnectionAttempts=1', args)
            self.assertEqual(args[-2:], ['pi@' + self.profile['ip'], send.RECEIVER])
            self.assertEqual(run.call_args.kwargs['input'], b'file')
            self.assertFalse(run.call_args.kwargs.get('shell'))
            self.assertNotIn(self.profile['token'], str(run.call_args))

    def test_private_update_requires_confirmation(self):
        selected, _, socket = self.delivery_case()
        view = self.view()
        view.nav['Private update'].invoke()
        view.root.update()
        with (patch.object(start.filedialog, 'askopenfilename', return_value='test.csupdate'),
              patch.object(start.delivery, 'check_file', return_value=(selected, '')),
              patch.object(start.link, 'background', side_effect=lambda root, work, done, fail: done(work())),
              patch.object(start.messagebox, 'askyesno', return_value=False) as confirm):
            view.pick_update.invoke()
            self.assertTrue(view.send_update.instate(['disabled']))
            view.checked(self.read())
            view.send_update.invoke()
            self.assertEqual(confirm.call_args.kwargs['default'], 'no')
            socket.assert_not_called()
            confirm.return_value = True
            view.send_update.invoke()
            self.assertIn(start.delivery.LOGIN_GUIDE, confirm.call_args.args[1])
            self.assertIn('File received', view.update_status['text'])
            self.assertTrue(view.send_update.instate(['disabled']))
            socket.assert_called_once()

    def test_update_after_interruption_needs_one_review_for_that_request(self):
        selected, _, transport = self.delivery_case()
        with patch.object(maintenance, 'boot', return_value='before') as boot:
            remote.request(self.target, self.profile, SITE)
            self.perform.side_effect = SystemExit
            with self.assertRaises(SystemExit):
                maintenance.decide(self.grant, maintenance.current(self.grant), True)
            boot.return_value = 'after'
            view = self.view()
            view.nav['Private update'].invoke()
            view.selected_update = selected
            view.checked(self.read())
            self.assertTrue(view.send_update.instate(['disabled']))
            self.assertIn('AI access', view.update_hold['text'])
            maintenance.acknowledge(self.grant, maintenance.current(self.grant))
            view.checked(self.read())
            self.assertTrue(view.send_update.instate(['disabled']))
            self.assertIn('last task', view.update_hold['text'])
            with (patch.object(start.messagebox, 'askyesno', return_value=False) as confirm,
                  patch.object(start.link, 'background', side_effect=lambda root, work, done, fail: done(work()))):
                view.review_task.invoke()
                self.assertTrue(view.send_update.instate(['disabled']))
                self.assertEqual(confirm.call_args.kwargs['default'], 'no')
                confirm.return_value = True
                view.review_task.invoke()
                transport.assert_not_called()
                self.assertFalse(view.send_update.instate(['disabled']))
                view.checked(self.read())
                self.assertTrue(view.send_update.instate(['disabled']))
                view.review_task.invoke()
                view.send_update.invoke()
            transport.assert_called_once()
            self.assertIsNone(view.reviewed_task)
            self.assertFalse(view.update_hold.winfo_manager())
            self.assertFalse(view.review_task.winfo_manager())
            self.assertFalse(view.fresh)
            self.assertIn('File received', view.update_status['text'])
            self.perform.assert_called_once_with(SITE)

    def test_transfer_eligibility_and_changed_status(self):
        selected, _, transport = self.delivery_case()
        send = start.delivery
        reviewed = remote.Request(SITE, 'a' * 24, 'unconfirmed')
        with patch.object(remote, 'call') as current:
            for status in ('pending', 'running', 'review_required', 'interrupted', 'unconfirmed', 'declined'):
                raw = {'status': status, 'action': SITE, 'request_id': 'b' * 24}
                current.return_value = raw if status != 'review_required' else {'status': status}
                ok, message = send.send(self.target, self.profile, selected, reviewed=reviewed)
                self.assertFalse(ok)
                self.assertIn('No transfer started', message)
                self.assertNotIn('SSH', message)
            current.return_value = {'status': 'unconfirmed', 'action': SITE, 'request_id': reviewed.identifier}
            self.assertFalse(send.send(self.target, self.profile, selected)[0])
            transport.assert_not_called()
            self.assertTrue(send.send(self.target, self.profile, selected, reviewed=reviewed)[0])
            transport.assert_called_once()

    def test_transfer_receipt_only_for_current_pairing_and_no_secrets(self):
        selected, _, transport = self.delivery_case()
        delivery = start.delivery
        self.assertEqual(delivery.last_transfer(self.target), '')
        self.assertTrue(delivery.send(self.target, self.profile, selected)[0])
        self.assertIn('Pi received', delivery.last_transfer(self.target))
        receipt = self.target.with_name('last-delivery.json')
        self.assertEqual(receipt.stat().st_mode & 0o077, 0)
        self.assertEqual(set(start.link.read(receipt)), {'pairing', 'id', 'received'})
        transport.side_effect = OSError('offline')
        self.assertFalse(delivery.send(self.target, self.profile, selected)[0])
        self.assertIn('inbox', delivery.last_transfer(self.target))
        view = self.view()
        self.assertIn(selected[2][:16], view.update_status['text'])
        self.assertNotIn('Pi received', view.update_status['text'])
        start.link.save(self.target, dict(self.profile, token='b' * 64))
        self.assertEqual(delivery.last_transfer(self.target), '')

    def test_close_during_send_keeps_the_result_window_open(self):
        selected, _, transport = self.delivery_case()
        view = self.view()
        view.selected_update = selected
        view.checked(self.read())
        with (patch.object(start.messagebox, 'askyesno', return_value=True),
              patch.object(start.link, 'background') as background):
            view.send_update.invoke()
            _, work, complete, _ = background.call_args.args
            view.root.tk.call(view.root.protocol('WM_DELETE_WINDOW'))
            self.assertTrue(view.root.winfo_exists())
            self.assertIn('wait', view.update_status['text'])
            self.assertTrue(view.send_update.instate(['disabled']))
            complete(work())
            self.assertIn('File received', view.update_status['text'])
            transport.assert_called_once()
            with patch.object(view.root, 'destroy') as close:
                view.close()
                close.assert_called_once()

    def test_receipt_write_failure_prevents_transfer(self):
        selected, _, transport = self.delivery_case()
        with patch.object(start.link, 'save', side_effect=OSError):
            ok, message = start.delivery.send(self.target, self.profile, selected)
        self.assertFalse(ok)
        self.assertIn('No transfer started', message)
        transport.assert_not_called()

    def supervised_case(self):
        selected, hosts, send = self.delivery_case()
        self.enterContext(patch.object(start.delivery.install_session, 'available', return_value=True))
        terminal = self.enterContext(patch.object(start.delivery.install_session, 'terminal'))
        session = terminal.return_value.__enter__.return_value
        session.transfer.return_value = send.return_value
        session.install.return_value = 'confirmed'
        return selected, hosts, terminal, session

    def run_install(self, selected):
        return start.delivery.install(self.target, self.profile, selected, reviewed=None, progress=lambda _: None)

    def test_saved_login_for_send_install_and_result_only_check(self):
        selected, _, terminal, session = self.supervised_case()
        with (patch.object(start.pi_login, 'enabled', return_value=True),
              patch.object(start.delivery.install_session, 'available', return_value=False),
              patch.object(start.delivery.saved_session, 'connect') as connect):
            connect.return_value.__enter__.return_value = session
            self.assertTrue(start.delivery.send(self.target, self.profile, selected)[0])
            session.install.assert_not_called()
            session.install.return_value = 'recovery-required'
            self.assertFalse(self.run_install(selected)[0])
            receipt = start.link.read(self.target.with_name('last-delivery.json'))
            session.check.return_value = 'recovered'
            self.assertTrue(start.delivery.reconcile(self.target, self.profile, receipt)[0])
            self.assertEqual(connect.call_count, 3)
            self.assertEqual(session.transfer.call_count, 2)
            session.install.assert_called_once()
            session.check.assert_called_once()
            terminal.assert_not_called()

    def test_saved_login_dialog_masks_and_forgets(self):
        self.delivery_case()
        view = self.view()
        root = view.root
        root.geometry('770x550')
        root.update()
        self.assertTrue(view.login.winfo_ismapped() and all(b.winfo_ismapped() for b in view.nav.values()))

        def controls(widget):
            for child in widget.winfo_children():
                if child.winfo_class() == 'TButton':
                    yield child.cget('text'), child
                if child.winfo_class() == 'TEntry':
                    yield 'entry', child
                yield from controls(child)

        with patch.object(start.pi_login, 'store') as vault:
            view.login.invoke()
            fields = dict(controls(root.grab_current()))
            self.assertTrue(fields['entry'].cget('show'))
            fields['entry'].insert(0, 'temporary')
            fields['Save Pi login'].invoke()
            self.assertTrue(start.pi_login.ready(self.target))
            view.login.invoke()
            fields = dict(controls(root.grab_current()))
            self.assertEqual(fields['entry'].get(), '')
            fields['Forget saved login'].invoke()
            self.assertFalse(start.pi_login.enabled(self.target))
            self.assertEqual([c.args[0] for c in vault.call_args_list], ['save', 'forget'])

    def test_missing_terminal_only_blocks_supervised_actions_and_send_clears_services(self):
        selected, _, send = self.delivery_case()
        view = self.view()
        view.selected_update = selected
        with (patch.object(start.delivery.install_session, 'TERMINAL', '/absent/terminal'),
              patch.object(start.messagebox, 'askyesno', return_value=True) as consent,
              patch.object(start.link, 'background', side_effect=lambda root, work, done, fail: done(work()))):
            view.checked(self.read())
            self.assertTrue(view.install_update.instate(['disabled']))
            self.assertIn('x-terminal-emulator', view.update_hold['text'])
            view.install_update.invoke()
            consent.assert_not_called()
            self.assertFalse(self.run_install(selected)[0])
            self.assertFalse(view.send_update.instate(['disabled']))
            self.assertEqual(view.rows['Guardian schedule']['text'], 'Scheduled')
            view.send_update.invoke()
            send.assert_called_once()
            self.assertFalse(view.fresh)
            self.assertTrue(all(item['text'] == '—' for item in view.rows.values()))
            self.assertIn('File received', view.update_status['text'])

    def test_install_check_is_explicit_paired_and_never_replays(self):
        selected, _, terminal, session = self.supervised_case()
        session.install.return_value = 'recovery-required'
        self.assertFalse(self.run_install(selected)[0])
        view = self.view()
        view.checked(self.read())
        session.check.return_value = 'recovered'
        with (patch.object(start.messagebox, 'askyesno', return_value=False) as consent,
              patch.object(start.link, 'background', side_effect=lambda root, work, done, fail: done(work()))):
            view.check_install.invoke()
            session.check.assert_not_called()
            self.assertEqual(consent.call_args.kwargs['default'], 'no')
            consent.return_value = True
            view.check_install.invoke()
        session.check.assert_called_once()
        self.assertEqual(terminal.call_args.kwargs, {'revision': selected[1]})
        self.assertEqual(terminal.call_args.args[-1], selected[2])
        self.assertIn('restored', view.update_status['text'])
        self.assertFalse(start.delivery.install_hold(self.target))
        self.assertFalse(view.fresh)
        self.assertIsNone(view.selected_update)
        session.install.assert_called_once()
        session.transfer.assert_called_once()

    def test_install_check_keeps_hold_on_uncertainty_or_changed_identity(self):
        selected, hosts, terminal, session = self.supervised_case()
        session.install.side_effect = ConnectionError
        self.assertFalse(self.run_install(selected)[0])
        path = self.target.with_name('last-delivery.json')
        saved = start.link.read(path)
        check = start.delivery.reconcile
        for tag in ('unconfirmed', 'current', 'waiting', 'busy', 'recovery-required', 'replay'):
            session.check.return_value = tag
            self.assertFalse(check(self.target, self.profile, saved)[0])
            self.assertEqual(start.link.read(path), saved)
        checks = terminal.call_count
        for bad in (dict(saved, revision=True), dict(saved, digest=saved['id']), dict(saved, id='f'*16)):
            start.link.save(path, bad)
            self.assertFalse(check(self.target, self.profile, bad)[0])
            self.assertEqual(start.delivery.install_hold(self.target), start.delivery.INVALID_RECEIPT)
        start.link.save(path, saved)
        host = hosts.return_value
        hosts.return_value = host.replace(b'A'*68, b'B'*68)
        self.assertFalse(check(self.target, self.profile, saved)[0])
        self.assertEqual(terminal.call_count, checks)
        hosts.return_value = host
        session.check.side_effect = lambda: start.link.save(self.target, self.profile) or 'confirmed'
        self.assertFalse(check(self.target, self.profile, saved)[0])
        self.assertEqual(start.link.read(path), saved)
        session.install.assert_called_once()
        session.transfer.assert_called_once()

    def selected_check(self, command, status, code=0):
        # Run the exact isolated selector with a synthetic package database.
        # Only Debian's version comparison runs. Intercept exec before sudo.
        args = shlex.split(command)
        self.assertEqual(args[:3], ['/usr/bin/python3', '-ISB', '-c'])
        selector = self.target.with_name('selector.py')
        selector.write_text(args[3])
        subprocess = start.delivery.install_session.subprocess
        compare = subprocess.run

        def query(argv, **kwargs):
            self.assertEqual(kwargs['stdin'], subprocess.DEVNULL)
            if argv[:2] == ['/usr/bin/dpkg', '--compare-versions']:
                self.assertEqual(argv[3:], ['ge', '0.7.1~rc42.16~dev20'])
                return compare(argv, **kwargs)
            self.assertEqual(argv, ['/usr/bin/dpkg-query', '-W', '-f=${Status} ${Version}', 'cloudstick-updater'])
            return subprocess.CompletedProcess(argv, code, stdout=status)

        with (patch.object(sys, 'argv', [str(selector), *args[4:]]),
              patch.object(subprocess, 'run', side_effect=query), patch('os.execv') as execute):
            try:
                runpy.run_path(str(selector))
            except SystemExit as exc:
                self.assertEqual(exc.code, 2)
                execute.assert_not_called()
                return None
            execute.assert_called_once()
            self.assertEqual(execute.call_args.args[0], '/usr/bin/sudo')
            return execute.call_args.args[1]

    def test_check_selects_only_installed_result_readers(self):
        protocol = start.delivery.protocol
        digest = 'a' * 64
        command = protocol.check_command(digest, 17)
        legacy = shlex.split(protocol.CHECK)
        prefix = b'install ok installed 0.7.1~rc42.16~dev'
        for version in (b'18.1', b'19'):
            self.assertEqual(self.selected_check(command, prefix + version), legacy)
        for version in (b'20', b'20.1', b'100'):
            self.assertEqual(self.selected_check(command, prefix + version), [*legacy[:-1], digest, '17'])
        for status in (b'', b'bad', b'install ok unpacked 0.7.1~rc42.16~dev19', prefix + b'18',
                       prefix + b'19 extra', prefix + b'20\n' + prefix + b'19', prefix + b'20;false'):
            self.assertIsNone(self.selected_check(command, status))
        self.assertIsNone(self.selected_check(command, prefix + b'19', code=1))
        for identity, revision in ((digest[:16], 17), (digest + ';', 17), (digest, True),
                                   (digest, '17'), (digest, 0), (digest, 2**53)):
            with self.assertRaises(ValueError):
                protocol.check_command(identity, revision)

    def test_refused_removal_still_allows_an_installed_reader_to_check(self):
        protocol = start.delivery.protocol
        digest = 'c' * 64
        command = protocol.check_command(digest, 9)
        legacy = shlex.split(protocol.CHECK)
        for selection in (b'hold', b'deinstall', b'purge'):
            prefix = selection + b' ok installed 0.7.1~rc42.16~dev'
            self.assertEqual(self.selected_check(command, prefix + b'18.1'), legacy)
            self.assertEqual(self.selected_check(command, prefix + b'20.1'), [*legacy[:-1], digest, '9'])
            for package_state in (b'ok config-files', b'ok not-installed', b'ok half-installed', b'reinstreq installed'):
                status = selection + b' ' + package_state + b' 0.7.1~rc42.16~dev20.1'
                self.assertIsNone(self.selected_check(command, status))

    def test_legacy_check_reconciles_only_exact_receipt_without_redelivery(self):
        (_, revision, digest), _, terminal, session = self.supervised_case()
        path = self.target.with_name('last-delivery.json')
        saved = {
            'pairing': list(start.link.revision(self.target)),
            'id': digest[:16],
            'received': True,
            'digest': digest,
            'revision': revision,
            'install': 'unconfirmed',
        }
        manager = start.delivery.install_session
        session.check.side_effect = lambda: manager.administer('ctl', self.profile['ip'], digest, revision)
        for identity, number, tag, code in (
            (digest, 17, 'confirmed', 0),
            (digest, 17, 'recovered', 0),
            (digest, 18, 'confirmed', 0),
            (digest[:16] + 'a' * 48, 17, 'recovered', 0),
            (digest, 17, 'confirmed', 1),
            (digest, 17, 'current', 0),
        ):
            start.link.save(path, saved)
            terminal.reset_mock()
            with patch.object(manager.subprocess, 'Popen') as popen:
                proc = popen.return_value.__enter__.return_value
                proc.wait.return_value = code
                proc.stdout = io.BytesIO(f'CLOUDSTICK CHECK {identity} {number} {tag}\r\n'.encode())
                ok, _ = start.delivery.reconcile(self.target, self.profile, saved)
            popen.assert_called_once()
            terminal.assert_called_once()
            session.check.assert_called_once()
            session.transfer.assert_not_called()
            session.install.assert_not_called()
            args = self.selected_check(
                popen.call_args.args[0][-1], b'install ok installed 0.7.1~rc42.16~dev18.1'
            )
            self.assertEqual(args, shlex.split(start.delivery.protocol.CHECK))
            matches = (
                identity == digest and number == revision and tag in ('confirmed', 'recovered') and code == 0
            )
            self.assertEqual(ok, matches)
            self.assertEqual(start.link.read(path), dict(saved, install=tag) if matches else saved)

    def test_check_protocol_requires_full_digest_revision_and_final_result(self):
        session = start.delivery.install_session
        digest = 'a'*64
        with patch.object(session.subprocess, 'Popen') as popen:
            proc = popen.return_value.__enter__.return_value
            proc.wait.return_value = 0
            for identity, tag in ((digest + ' 17', 'confirmed'), (digest + ' 17', 'recovered'),
                                  (digest + ' 18', 'confirmed'), (digest[:16] + 'b'*48 + ' 17', 'recovered'),
                                  (digest + ' 17', 'current')):
                proc.stdout = io.BytesIO(f'CLOUDSTICK CHECK {identity} {tag}\r\n'.encode())
                expected = tag if identity == digest + ' 17' and tag != 'current' else 'unconfirmed'
                self.assertEqual(session.administer('ctl', self.profile['ip'], digest, 17), expected)
                self.assertEqual(popen.call_args.args[0][-1], session.protocol.check_command(digest, 17))
            proc.stdout = io.BytesIO(f'CLOUDSTICK CHECK {digest} 17 recovered\r\n'.encode())
            proc.wait.return_value = 1
            self.assertEqual(session.administer('ctl', self.profile['ip'], digest, 17), 'unconfirmed')

    def test_install_requires_separate_consent_and_fresh_status(self):
        selected, _, terminal, session = self.supervised_case()
        view = self.view()
        view.select('Private update')
        view.selected_update = selected
        view.enable()
        self.assertTrue(view.install_update.instate(['disabled']))
        view.checked(self.read())
        with (patch.object(start.messagebox, 'askyesno', return_value=False) as confirm,
              patch.object(start.link, 'background') as worker):
            view.install_update.invoke()
            self.assertEqual(confirm.call_args.kwargs['default'], 'no')
            for item in ('42.16 dev19, revision 17', self.profile['ip'], selected[2][:16], 'SSH',
                         'safely eject', 'Wait for backups', 'Keep power connected', 'Pi updater dev19',
                         'older or unknown, choose No', 'may reappear after the update or rollback'):
                self.assertIn(item, confirm.call_args.args[1])
            worker.assert_not_called()
            confirm.return_value = True
            view.install_update.invoke()
            view.install_update.invoke()
            view.send_update.invoke()
            view.close()
            self.assertTrue(view.root.winfo_exists())
            self.assertTrue(view.pick_update.instate(['disabled']))
            worker.assert_called_once()
            _, work, finish, _ = worker.call_args.args
            finish(work())
            self.assertIn('verified', view.update_status['text'])
            self.assertTrue(view.install_update.instate(['disabled']))
        session.install.assert_called_once_with()
        session.transfer.assert_called_once_with(selected[0])
        terminal.assert_called_once()
        self.assertIn('verified', start.delivery.last_transfer(self.target))
        self.assertNotIn(self.profile['token'], str(terminal.call_args))
        self.perform.assert_not_called()

    def test_install_never_reuses_consent_for_another_selection(self):
        selected, _, terminal, _ = self.supervised_case()
        view = self.view()
        view.selected_update = selected
        view.checked(self.read())

        def change(*args, **kwargs):
            view.selected_update = None
            return True
        with patch.object(start.messagebox, 'askyesno', side_effect=change):
            view.install_update.invoke()
        terminal.assert_not_called()

    def test_verified_install_automatically_reads_status_once_without_repeating_install(self):
        selected, _, terminal, session = self.supervised_case()
        view = self.view()
        view.selected_update = selected
        view.checked(self.read())
        with (patch.object(start.messagebox, 'askyesno', return_value=True),
              patch.object(start.link, 'background') as worker,
              patch.object(view.root, 'after') as schedule):
            view.install_update.invoke()
            _, work, finish, _ = worker.call_args.args
            finish(work())
            self.assertFalse(view.fresh)
            self.assertTrue(view.check.instate(['disabled']))
            self.assertEqual([c.args for c in schedule.call_args_list if c.args[1] == view.after_install],
                             [(2500, view.after_install)])
            self.calls.clear()
            view.after_install()
            _, inspect, checked, _ = worker.call_args.args
            checked(inspect())
            self.assertTrue(view.fresh)
            self.assertEqual(self.calls.count(remote.SUMMARY), 1)
            self.assertIn('verified', view.update_status['text'])
            self.assertIsNone(view.selected_update)
        terminal.assert_called_once()
        session.install.assert_called_once_with()
        session.transfer.assert_called_once_with(selected[0])
        self.perform.assert_not_called()

    def test_no_auto_check_on_unknown_outcome_and_no_stale_data_on_read_failure(self):
        selected, _, _, _ = self.supervised_case()
        view = self.view()
        with (patch.object(start.messagebox, 'askyesno', return_value=True),
              patch.object(start.link, 'background') as worker,
              patch.object(view.root, 'after') as schedule):
            for success in (False, True):
                view.selected_update = selected
                view.checked(self.read())
                view.install_update.invoke()
                worker.call_args.args[2]((success, 'Verified' if success else 'Unconfirmed'))
                self.assertEqual(any(c.args[1] == view.after_install for c in schedule.call_args_list), success)
                if success:
                    view.after_install()
                    worker.call_args.args[3]()
                    self.assertIn('verified', view.note['text'])
                    self.assertEqual(view.update_status['text'], 'Verified')
                self.assertFalse(view.fresh)
                self.assertFalse(view.busy)
                self.assertEqual(view.rows['Guardian last result']['text'], '—')
                self.assertTrue(view.install_update.instate(['disabled']))

    def test_install_status_read_handles_one_port_handoff_but_never_retries_bad_identity(self):
        view = self.view()
        reading = self.read()
        with (patch.object(start.link, 'background') as worker,
              patch.object(view.root, 'after') as schedule,
              patch.object(remote, 'inspect', side_effect=[ConnectionRefusedError, reading,
                                                          ConnectionRefusedError, ValueError]) as inspect):
            view.begin('Checking services')
            view.after_install()
            _, work, finish, _ = worker.call_args.args
            finish(work())
            self.assertFalse(view.fresh)
            schedule.assert_called_once_with(3000, view.after_install, False)
            view.after_install(False)
            _, work, finish, _ = worker.call_args.args
            finish(work())
            self.assertTrue(view.fresh)
            schedule.reset_mock()
            with self.assertRaises(ConnectionRefusedError):
                work()
            view.after_install()
            with self.assertRaises(ValueError):
                worker.call_args.args[1]()
            schedule.assert_not_called()
            self.assertEqual(inspect.call_count, 4)

    def test_install_rejects_unverified_or_changed_transfer(self):
        selected, _, terminal, session = self.supervised_case()
        self.assertFalse(self.run_install((b'wrong', *selected[1:]))[0])
        self.assertFalse(self.run_install((selected[0], 1, selected[2]))[0])
        terminal.assert_not_called()
        for code, receipt in ((1, selected[2].encode() + b'\n'), (0, b'yes'), (0, b'0' * 64 + b'\n')):
            receipt_path = self.target.with_name('last-delivery.json')
            if receipt_path.exists():
                start.delivery.acknowledge_transfer(self.target, self.profile, start.link.read(receipt_path))
            session.transfer.return_value.returncode = code
            session.transfer.return_value.stdout = receipt
            self.assertFalse(self.run_install(selected)[0])
        session.install.assert_not_called()

    def test_install_rechecks_status_after_login_and_after_receipt(self):
        selected, _, _, session = self.supervised_case()
        for release_after in (1, 2):
            with patch.object(remote, 'call', side_effect=[{'status': 'idle'}] * release_after
                              + [{'status': 'review_required'}]):
                self.assertFalse(self.run_install(selected)[0])
        session.transfer.assert_called_once()
        session.install.assert_not_called()

    def test_install_stops_if_pin_changes_after_receipt(self):
        selected, hosts, _, session = self.supervised_case()

        def change(blob):
            hosts.return_value = hosts.return_value.replace(b'A' * 68, b'B' * 68)
            return session.transfer.return_value
        session.transfer.side_effect = change
        self.assertFalse(self.run_install(selected)[0])
        session.install.assert_not_called()

    def test_install_does_not_launch_if_intent_cannot_be_saved(self):
        selected, _, _, session = self.supervised_case()
        save = start.link.save

        def fail(path, record):
            if 'install' in record:
                raise OSError
            save(path, record)
        with patch.object(start.link, 'save', side_effect=fail):
            self.assertFalse(self.run_install(selected)[0])
        session.install.assert_not_called()

    def test_install_disconnect_is_durable_and_blocks_both_buttons(self):
        selected, _, terminal, session = self.supervised_case()
        session.install.side_effect = ConnectionError
        ok, message = self.run_install(selected)
        self.assertFalse(ok)
        self.assertIn('unknown', message)
        self.assertIn('unknown', start.delivery.last_transfer(self.target))
        self.assertFalse(self.run_install(selected)[0])
        self.assertFalse(start.delivery.send(self.target, self.profile, selected)[0])
        terminal.assert_called_once()
        view = self.view()
        view.selected_update = selected
        view.checked(self.read())
        for button in (view.send_update, view.install_update):
            self.assertTrue(button.instate(['disabled']))
        self.assertIn('unknown', view.update_hold['text'])

    def test_install_result_distinguishes_recovery_from_success(self):
        selected, _, _, session = self.supervised_case()
        for tag in ('current', 'recovered', 'replay', 'busy', 'blocked', 'waiting',
                    'recovery-disabled', 'recovery-required'):
            session.install.return_value = tag
            ok, text = self.run_install(selected)
            self.assertEqual(ok, tag == 'current')
            self.assertEqual(text, start.delivery.protocol.RESULTS[tag])
            self.assertIn(text, start.delivery.last_transfer(self.target))
        self.assertIn('Recovery', start.delivery.install_hold(self.target))
        messages = start.delivery.protocol.RESULTS
        self.assertIn('Safely eject', messages['waiting'])
        self.assertIn('Pi updater dev19', messages['waiting'])
        for tag in ('confirmed', 'recovered'):
            self.assertIn('may reappear', messages[tag])
        for tag in ('recovery-required', 'unconfirmed'):
            self.assertIn('Keep power connected', messages[tag])
            self.assertNotIn('unplug', messages[tag])

    def test_low_space_direct_or_checked_never_installs_automatically(self):
        selected, _, _, session = self.supervised_case()
        session.install.side_effect = ['low-space', ConnectionError(), 'confirmed']
        ok, text = self.run_install(selected)
        self.assertFalse(ok)
        self.assertIn('did not start', text)
        self.assertFalse(start.delivery.install_hold(self.target))
        self.assertFalse(self.run_install(selected)[0])
        path = self.target.with_name('last-delivery.json')
        saved = start.link.read(path)
        self.assertEqual(saved['install'], 'unconfirmed')
        session.check.return_value = 'low-space'
        found, text = start.delivery.reconcile(self.target, self.profile, saved)
        self.assertTrue(found)
        self.assertIn('Free space', text)
        self.assertFalse(start.delivery.install_hold(self.target))
        self.assertEqual(session.install.call_count, 2)
        self.assertEqual(session.transfer.call_count, 2)
        self.assertTrue(self.run_install(selected)[0])
        self.assertEqual(session.install.call_count, 3)

    def test_partial_install_requires_explicit_review_before_another_transfer(self):
        selected, _, terminal, session = self.supervised_case()
        session.install.return_value = 'partial-12'
        ok, text = self.run_install(selected)
        self.assertFalse(ok)
        self.assertIn('revision 12', text)
        path = self.target.with_name('last-delivery.json')
        saved = start.link.read(path)
        self.assertEqual(saved['digest'], selected[2])
        self.assertEqual(start.delivery.install_hold(self.target), start.delivery.REVIEW_PAUSE)
        self.assertFalse(start.delivery.send(self.target, self.profile, selected)[0])
        self.assertFalse(self.run_install(selected)[0])
        self.assertEqual(start.link.read(path), saved)
        view = self.view()
        view.checked(self.read())
        self.assertTrue(view.pick_update.instate(['disabled']))
        self.assertIn('Review pause', view.review_transfer['text'])
        with patch.object(start.messagebox, 'askyesno', return_value=False) as consent:
            view.review_transfer.invoke()
            self.assertIn('revision 12', consent.call_args.args[1])
            self.assertEqual(consent.call_args.kwargs['default'], 'no')
            self.assertEqual(start.link.read(path), saved)
            consent.return_value = True
            view.review_transfer.invoke()
        self.assertFalse(view.pick_update.instate(['disabled']))
        self.assertEqual(start.link.read(path), dict(saved, pause_reviewed=True))
        self.assertIsNone(view.selected_update)
        terminal.assert_called_once()
        session.install.assert_called_once()
        session.transfer.assert_called_once()

    def test_lost_partial_reply_only_resolves_exact_progress_and_checks_pin_on_review(self):
        selected, hosts, _, session = self.supervised_case()
        session.install.side_effect = ConnectionError
        self.assertFalse(self.run_install(selected)[0])
        path = self.target.with_name('last-delivery.json')
        saved = start.link.read(path)
        for tag in ('partial-0', 'partial-017', 'partial-17', 'partial-18', 'partial-1\n'):
            session.check.return_value = tag
            self.assertFalse(start.delivery.reconcile(self.target, self.profile, saved)[0])
            self.assertEqual(start.link.read(path), saved)
        session.check.return_value = 'partial-13'
        found, text = start.delivery.reconcile(self.target, self.profile, saved)
        self.assertTrue(found)
        self.assertIn('revision 13', text)
        paused = start.link.read(path)
        self.assertEqual(paused['install'], 'partial-13')
        self.assertEqual(start.delivery.install_hold(self.target), start.delivery.REVIEW_PAUSE)
        with self.assertRaises(ValueError):
            start.delivery.acknowledge_pause(self.target, self.profile, saved)
        hosts.return_value = hosts.return_value.replace(b'A'*68, b'B'*68)
        with self.assertRaises(ValueError):
            start.delivery.acknowledge_pause(self.target, self.profile, paused)
        self.assertEqual(start.link.read(path), paused)
        session.install.assert_called_once()
        session.transfer.assert_called_once()

    def test_partial_protocol_requires_exact_revision_and_never_signals_completion(self):
        proto = start.delivery.protocol
        digest = 'a'*64
        for tag in ('low-space', 'partial-8'):
            self.assertNotIn(tag, proto.SUCCESS)
            line = f'CLOUDSTICK {digest} {tag}'.encode()
            self.assertEqual(proto.result(line, 1, digest), tag)
            self.assertEqual(proto.result(line, 0, digest), 'unconfirmed')
            line = f'CLOUDSTICK CHECK {digest} 9 {tag}'.encode()
            self.assertEqual(proto.result(line, 0, digest, 9), tag)
            self.assertEqual(proto.result(line, 0, digest, 10), 'unconfirmed')
            self.assertEqual(proto.result(line, 0, 'b'*64, 9), 'unconfirmed')
        for tag in ('partial-9', 'partial-00', 'partial-' + '9'*18, 'partial-8 extra', 'partial-8\n'):
            line = f'CLOUDSTICK CHECK {digest} 9 {tag}'.encode()
            self.assertEqual(proto.result(line, 0, digest, 9), 'unconfirmed')

    def test_install_session_uses_one_pinned_connection_without_reconnect(self):
        session = start.delivery.install_session
        alias = 'cloudstick-' + 'e' * 64
        args = session.connection('ctl', self.profile['ip'], alias)
        for opt in ('-M', '-N', '-oControlPersist=no', '-oConnectionAttempts=1', '-oStrictHostKeyChecking=yes',
                    '-oHostKeyAlias=' + alias, '-oForwardAgent=no', '-oClearAllForwardings=yes',
                    '-oHostKeyAlgorithms=ssh-ed25519', '-oUpdateHostKeys=no'):
            self.assertIn(opt, args)
        with self.assertRaises(ValueError):
            session.connection('ctl', '8.8.8.8', alias)
        with self.assertRaises(ValueError):
            session.connection('ctl', self.profile['ip'], '*')
        child = session.channel('ctl', self.profile['ip'])
        self.assertIn('-oProxyCommand=/usr/bin/false', child)
        self.assertIn('-oBatchMode=yes', child)
        self.assertNotIn(self.profile['token'], str(args + child))

    def test_install_reply_requires_exact_file_and_exit_status(self):
        proto = start.delivery.protocol
        digest = 'a' * 64
        line = f'CLOUDSTICK {digest} confirmed'.encode()
        self.assertEqual(proto.result(line, 0, digest), 'confirmed')
        for code, data in ((1, line), (255, line), (0, b'ok'), (0, line + b'!'), (0, None)):
            self.assertEqual(proto.result(data, code, digest), 'unconfirmed')
        self.assertEqual(proto.result(line, 0, 'b' * 64), 'unconfirmed')
        with self.assertRaises(ValueError):
            proto.install_command('unexpected')

    def test_terminal_rejects_oversized_duplicate_and_truncated_results(self):
        session = start.delivery.install_session
        digest = 'a' * 64
        ok = f'CLOUDSTICK {digest} confirmed\r\n'.encode()
        with patch.object(session.subprocess, 'Popen') as popen:
            proc = popen.return_value.__enter__.return_value
            proc.wait.return_value = 0
            for data in (ok + ok, b'x' * 500 + ok, ok[:-1], ok + b'extra', b'bad' * 100 + b'\n' + ok):
                proc.stdout = io.BytesIO(data)
                self.assertEqual(session.administer('ctl', self.profile['ip'], digest), 'unconfirmed')
            proc.stdout = io.BytesIO(ok)
            self.assertEqual(session.administer('ctl', self.profile['ip'], digest), 'confirmed')

    def test_transfer_review_is_local_explicit_and_does_not_repeat(self):
        selected, _, transport = self.delivery_case()
        transport.side_effect = ConnectionError
        self.assertFalse(start.delivery.send(self.target, self.profile, selected)[0])
        view = self.view()
        view.select('Private update')
        view.checked(self.read())
        with patch.object(start.messagebox, 'askyesno', return_value=False) as confirm:
            view.review_transfer.invoke()
            self.assertEqual(confirm.call_args.kwargs['default'], 'no')
            self.assertIn(selected[2][:16], confirm.call_args.args[1])
            self.assertTrue(view.pick_update.instate(['disabled']))
            confirm.return_value = True
            view.review_transfer.invoke()
            self.assertFalse(view.pick_update.instate(['disabled']))
            self.assertTrue(view.install_update.instate(['disabled']))
            self.assertIn('reviewed', view.update_status['text'])
            self.assertFalse(start.link.read(self.target.with_name('last-delivery.json'))['received'])
        transport.assert_called_once()

    def test_transfer_review_cannot_clear_an_install_or_different_receipt(self):
        selected, _, _, session = self.supervised_case()
        session.install.return_value = 'unconfirmed'
        self.assertFalse(self.run_install(selected)[0])
        path = self.target.with_name('last-delivery.json')
        current = start.link.read(path)
        with self.assertRaises(ValueError):
            start.delivery.acknowledge_transfer(self.target, self.profile, current)
        self.assertEqual(start.link.read(path), current)
        previous = {'pairing': current['pairing'], 'id': current['id'], 'received': False}
        start.link.save(path, dict(previous, id='f'*16))
        with self.assertRaises(ValueError):
            start.delivery.acknowledge_transfer(self.target, self.profile, previous)
        self.assertEqual(start.delivery.install_hold(self.target), start.delivery.REVIEW_TRANSFER)
