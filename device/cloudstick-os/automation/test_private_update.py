"""Isolated private delivery checks. No root, network, real keys or installed services."""
import io
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import device_update as device
import private_bundle as bundle
import private_install
import private_review
import release
import sign_release


class Transition(unittest.TestCase):
    def test_transition_identities(self):
        pairs = bundle.PACKAGES
        self.assertEqual(bundle.label('old'), '42.16 dev16')
        self.assertEqual(bundle.label('new'), '42.16 dev17')
        self.assertEqual(pairs['old-helper.deb'][0], device.companions.OLD)
        self.assertEqual(pairs['new-helper.deb'][0], device.companions.NEW)
        self.assertEqual(release.UPDATER, release.PRIVATE_UPDATER)
        self.assertEqual(release.PRIVATE_UPDATER, '0.7.1~rc42.16~dev17')


class SignedTransfer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = Path(cls.enterClassContext(tempfile.TemporaryDirectory()))
        cls.key = cls.root / 'lab'
        subprocess.run(['/usr/bin/ssh-keygen', '-q', '-t', 'ed25519', '-N', '', '-C', 'offline-test',
                        '-f', cls.key], check=True)
        cls.public = ' '.join(cls.key.with_suffix('.pub').read_text().split()[:2])
        cls.assets = {name: ('test-' + name).encode() for name in release.NAMES}
        for n, raw in cls.assets.items():
            (cls.root / n).write_bytes(raw)
        cls.enterClassContext(patch.object(bundle, 'PACKAGES',
                                           {n: ('1', release.digest(v)) for n, v in cls.assets.items()}))
        with patch.object(subprocess, 'check_output', return_value='1'):
            sign_release.sign(cls.root, cls.key, 42, private=True)
            sign_release.sign(cls.root, cls.key, 42)
        cls.blob = (cls.root / 'CloudStick.csupdate').read_bytes()
        cls.envelope = cls.blob[bundle.HEADER:-sum(map(len, cls.assets.values()))]

    def test_exact_transfer(self):
        offer, assets = bundle.verify(self.blob, self.public)
        self.assertEqual(assets, self.assets)
        self.assertEqual(offer['requires_updater'], release.PRIVATE_UPDATER)
        self.assertEqual(offer['revision'], 42)

    def test_domains_do_not_cross(self):
        public = (self.root / release.ENVELOPE).read_bytes()
        self.assertEqual(release.verify(public, self.public)['channel'], release.CHANNEL)
        with self.assertRaises(subprocess.CalledProcessError):
            bundle.verify(bundle.pack(public, self.assets), self.public)
        with self.assertRaises(subprocess.CalledProcessError):
            release.verify(self.envelope, self.public)

    def test_publisher_must_match(self):
        other = self.root / 'different'
        subprocess.run(['/usr/bin/ssh-keygen', '-q', '-t', 'ed25519', '-N', '', '-C', 'other',
                        '-f', other], check=True)
        with self.assertRaises(subprocess.CalledProcessError):
            bundle.verify(self.blob, ' '.join(other.with_suffix('.pub').read_text().split()[:2]))

    def test_trailing_missing_or_changed_data_refused(self):
        for data in [b'', self.blob[:bundle.HEADER], self.blob[:-1], self.blob + b'0',
                     self.blob.replace(b'test-old-helper', b'test-old-other!'),
                     self.blob.replace(b'"revision":42', b'"revision":43'),
                     bundle.MAGIC + (16385).to_bytes(4, 'big') + self.blob]:
            with self.assertRaises(bundle.ERRORS):
                bundle.verify(data, self.public)

    def test_wrong_metadata_types_are_normal_validation_errors(self):
        for signature in (None, False, 23, [], {}):
            raw = release.canonical({'body': {}, 'signature': signature})
            with self.subTest(signature=signature), self.assertRaises(ValueError):
                bundle.verify(bundle.pack(raw, self.assets), self.public)
        for obj in (['signature', 'body'], {'body': [], 'signature': 'bad'}):
            with self.assertRaises(ValueError):
                release.verify(release.canonical(obj), self.public)

    def test_outside_validity_period(self):
        offer, _ = bundle.verify(self.blob, self.public)
        for moment in [offer['expires'], offer['issued'] - 1]:
            with patch.object(time, 'time', return_value=moment), self.assertRaises(ValueError):
                bundle.verify(self.blob, self.public)

    def test_only_qualified_versions(self):
        with patch.dict(bundle.PACKAGES, {'old-helper.deb': ('2', '0' * 64)}), self.assertRaises(ValueError):
            bundle.verify(self.blob, self.public)

    def test_receiver_never_installs_or_overwrites(self):
        with (patch.object(bundle, 'publisher', return_value=self.public),
              patch.object(private_review, 'inbox', return_value=self.root),
              patch.object(private_review, 'install') as install):
            digest = private_review.receive(io.BytesIO(self.blob))
            self.assertEqual(private_review.receive(io.BytesIO(self.blob)), digest)
            f = self.root / (digest + '.csupdate')
            self.assertEqual(private_review.inspect_file(f), (self.blob, 42, digest))
            self.assertEqual(f.stat().st_mode & 0o077, 0)
            f.write_bytes(b'unrelated')
            with self.assertRaises(ValueError):
                private_review.receive(io.BytesIO(self.blob))
            self.assertEqual(f.read_bytes(), b'unrelated')
            install.assert_not_called()

    def test_reject_symlink_and_wrong_size(self):
        link = self.root / 'indirect'
        link.symlink_to(self.root / release.NAMES[0])
        with self.assertRaises(OSError):
            bundle.read_file(link)
        with self.assertRaises(ValueError):
            bundle.read_file(self.root / release.NAMES[0], 3)
        with self.assertRaises(ValueError):
            bundle.read_file(self.root / release.NAMES[0], trusted=True)

    def test_review_binds_bytes_and_checks_status(self):
        with (patch.object(bundle, 'publisher', return_value=self.public),
              patch.object(bundle, 'verify'), patch.object(subprocess, 'run') as run):
            with self.assertRaises(ValueError):
                private_review.install(self.blob, '0' * 64)
            run.assert_not_called()
            for code, stdout, expected in [(0, b'confirmed', 'confirmed'), (1, b'confirmed', 'unconfirmed'),
                                           (1, b'recovered', 'recovered'), (0, b'error', 'unconfirmed'),
                                           (127, b'', 'cancelled'), (0, b'confirmed\nwaiting', 'unconfirmed')]:
                run.return_value = subprocess.CompletedProcess([], code, stdout)
                self.assertEqual(private_review.install(self.blob, release.digest(self.blob)), expected)
                self.assertEqual(run.call_args.kwargs['input'], self.blob)


class Transaction(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        for name, value in [('ROOT', root), ('PUBLIC', root), ('HOLD', root / 'hold'), ('STATE', root / 'state')]:
            self.enterContext(patch.object(device, name, value))
        self.enterContext(patch.object(device, 'trusted'))
        # Journal fixture files belong to this test user. The ARM guest verifies root ownership.
        self.enterContext(patch.object(device, 'raw', side_effect=lambda p, *_: p.read_bytes()))
        self.enterContext(patch.object(bundle, 'publisher', return_value='test'))
        self.enterContext(patch.object(bundle, 'verify', return_value=({'revision': 8}, {})))
        self.boot = self.enterContext(patch.object(private_install, 'require_recovery'))
        self.apply = self.enterContext(patch.object(device, 'apply_offer', return_value='confirmed'))
        self.fetch = self.enterContext(patch.object(device, 'fetch', side_effect=AssertionError))
        self.real_report = device.report
        self.report = self.enterContext(patch.object(device, 'report'))
        self.blob = b'synthetic'

    def attempt(self):
        return private_install.apply(self.blob, release.digest(self.blob))

    def test_recover_or_resume_publishes_completed_restore_without_reinstalling(self):
        import sys

        for action in ('--recover', '--resume'):
            for outcome in ('recovered', 'confirmed', 'waiting'):
                previous = {'phase': 'ready', 'revision': 1}
                state = {'outcome': outcome, 'running': [], 'revision': 8, 'previous_state': previous}
                with (self.subTest(action=action, outcome=outcome), patch.object(device, 'release_hold'),
                      patch.object(device, 'system', return_value='success'),
                      patch.object(device, 'start_required'), patch.object(sys, 'argv', ['test', action]),
                      patch.object(device, 'install', side_effect=AssertionError),
                      patch.object(device, 'recover', side_effect=AssertionError)):
                    self.report.side_effect = OSError('temporary history error')
                    with self.assertRaises(OSError):
                        device.resume(state, False)
                    saved = device.read_state()
                    self.assertEqual(saved['pending_report'], outcome)
                    self.assertEqual(saved['phase'], 'ready' if outcome == 'waiting' else outcome)
                    self.report.side_effect = None
                    self.report.reset_mock()
                    device.main(True)
                    device.main(True)
                    self.report.assert_called_once_with(outcome)
                    self.assertNotIn('pending_report', device.read_state())
                    if outcome == 'waiting':
                        self.assertEqual(device.read_state(), previous)
        self.apply.assert_not_called()

    def test_replay_repairs_history_but_never_installs_twice(self):
        marker = {'revision': 8, 'pending_report': 'recovered'}
        device.journal(marker, 'recovered')
        self.assertEqual(self.attempt(), 'replay')
        self.assertEqual(self.attempt(), 'replay')
        self.assertEqual(device.read_state(), {'phase': 'recovered', 'revision': 8})
        self.report.assert_called_once_with('recovered')
        self.apply.assert_not_called()

    def test_duplicate_history_write_after_interrupt_is_idempotent(self):
        import json

        with (patch.object(device, 'REPORT', device.ROOT / 'history'),
              patch.object(device, 'report', self.real_report)):
            device.report('recovery-required')
            state = {'phase': 'recovered', 'revision': 8, 'pending_report': 'recovered'}
            device.journal(state, 'recovered')
            with patch.object(device, 'journal', side_effect=OSError), self.assertRaises(OSError):
                device.publish_pending(state)
            device.cycle(True)
            self.assertEqual([r[1] for r in json.loads(device.REPORT.read_bytes())],
                             ['recovery-required', 'recovered'])
            self.assertNotIn('pending_report', device.read_state())

    def test_visible_history_requires_directory_sync_before_acknowledgment(self):
        with (patch.object(device, 'REPORT', device.ROOT / 'history'),
              patch.object(device, 'report', self.real_report)):
            device.report('recovered')
            history = device.REPORT.read_bytes()
            state = {'phase': 'recovered', 'revision': 8, 'pending_report': 'recovered'}
            device.journal(state, 'recovered')
            with patch.object(device, 'sync_directory', side_effect=OSError) as sync, self.assertRaises(OSError):
                device.cycle(True)
            sync.assert_called_once_with(device.REPORT.parent)
            self.assertEqual(device.read_state(), state)
            with patch.object(device, 'sync_directory', wraps=device.sync_directory) as sync:
                device.cycle(True)
            sync.assert_called_once_with(device.REPORT.parent)
            self.assertEqual(device.REPORT.read_bytes(), history)
            self.assertNotIn('pending_report', device.read_state())

    def test_pending_report_never_clears_an_active_hold_or_a_real_warning(self):
        device.journal({'revision': 8, 'pending_report': 'recovered'}, 'recovered')
        device.HOLD.write_bytes(b'held')
        self.assertEqual(self.attempt(), 'recovery-required')
        device.HOLD.unlink()
        device.journal({'revision': 8, 'pending_report': 'recovered'}, 'attention')
        self.assertEqual(self.attempt(), 'recovery-required')
        self.report.assert_not_called()
        self.apply.assert_not_called()

    def test_failed_restore_reports_while_locked_and_preserves_hold(self):
        import fcntl

        def failed(*args):
            device.HOLD.write_bytes(b'held')
            device.journal({'revision': 8, 'restore_attempts': 1}, 'restoring')
            raise OSError('test restore failure')

        def publish(event):
            with (device.ROOT / 'lock').open('a') as lock, self.assertRaises(BlockingIOError):
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)

        self.report.side_effect = publish
        self.apply.side_effect = failed
        self.assertEqual(self.attempt(), 'recovery-required')
        self.report.assert_called_once_with('recovery-required')
        self.assertEqual(self.attempt(), 'recovery-required')
        self.apply.assert_called_once()
        self.assertEqual(device.read_state(), {'phase': 'restoring', 'revision': 8, 'restore_attempts': 1})
        self.assertEqual(device.HOLD.read_bytes(), b'held')

    def test_incomplete_phases_warn_even_when_history_cannot_be_written(self):
        self.report.side_effect = OSError('test history unavailable')
        for phase in ('preparing', 'trial', 'restoring', 'resuming', 'attention'):
            def incomplete(*args, saved=phase):
                device.journal({'revision': 8}, saved)
                raise ValueError('test interruption')

            with self.subTest(phase=phase):
                device.journal({'revision': 2}, 'ready')
                self.apply.side_effect = incomplete
                self.assertEqual(self.attempt(), 'recovery-required')
                self.assertEqual(device.read_state()['phase'], phase)
        self.assertEqual(self.report.call_count, 5)

    def test_preflight_failure_does_not_claim_recovery(self):
        self.apply.side_effect = ValueError('test preflight')
        self.assertEqual(self.attempt(), 'unconfirmed')
        self.report.assert_not_called()

    def test_requires_prior_boot_registration(self):
        self.boot.side_effect = SystemExit(1)
        self.assertEqual(self.attempt(), 'recovery-disabled')
        self.apply.assert_not_called()

    def test_unfinished_or_replayed_offer_never_activates(self):
        for phase in ('preparing', 'updater-install', 'trial', 'restoring', 'resuming', 'attention'):
            device.journal({'revision': 1}, phase)
            self.assertEqual(self.attempt(), 'recovery-required')
        for phase in ('recovered', 'confirmed'):
            device.journal({'revision': 8}, phase)
            self.assertEqual(self.attempt(), 'replay')
        device.journal({'revision': 1}, 'ready')
        device.HOLD.touch()
        self.assertEqual(self.attempt(), 'recovery-required')
        self.apply.assert_not_called()
        self.fetch.assert_not_called()

    def test_read_only_check_requires_complete_private_receipt_and_free_lock(self):
        import fcntl
        digest = release.digest(self.blob)
        self.assertEqual(self.attempt(), 'confirmed')
        self.assertEqual(self.apply.call_args.args[1]['private_digest'], digest)
        state = {'revision': 8, 'private_delivery': True, 'private_digest': digest}
        for phase in ('confirmed', 'recovered'):
            device.journal(state, phase)
            self.assertEqual(private_install.completed_install(), f'CLOUDSTICK CHECK {digest} 8 {phase}')
        with (device.ROOT / 'lock').open('a') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            with self.assertRaises(BlockingIOError):
                private_install.completed_install()
        device.HOLD.touch()
        with self.assertRaises(ValueError):
            private_install.completed_install()
        device.HOLD.unlink()
        for phase in ('ready', 'resuming', 'attention', 'trial', 'restoring'):
            device.journal(state, phase)
            with self.assertRaises(ValueError):
                private_install.completed_install()
        for bad in ({'revision': 8, 'private_delivery': True}, dict(state, private_delivery=False),
                    dict(state, private_digest=digest[:16]), dict(state, pending_report='recovered'),
                    dict(state, revision=True)):
            device.journal(bad, 'recovered')
            before = device.STATE.read_bytes()
            with self.assertRaises(device.ERRORS):
                private_install.completed_install()
            self.assertEqual(before, device.STATE.read_bytes())
        self.apply.assert_called_once()
        self.report.assert_not_called()

    def test_no_concurrent_install(self):
        import fcntl
        with (device.ROOT / 'lock').open('a') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            self.assertEqual(self.attempt(), 'busy')
        self.apply.assert_not_called()
        with patch.object(device, 'installer_lock', side_effect=AssertionError):
            self.assertEqual(self.attempt(), 'confirmed')
        self.apply.assert_called_once()

    def test_final_check_precedes_success_and_is_retried_only_twice(self):
        state = {'outcome': 'confirmed', 'running': [], 'files': {}, 'revision': 8, 'private_delivery': True}
        for name in ('release_hold', 'start_required', 'verify_packages'):
            self.enterContext(patch.object(device, name))
        self.enterContext(patch.object(device, 'system', return_value='success'))
        verify = self.enterContext(patch.object(device, 'verify_migration', side_effect=ValueError))
        for phase in ('resuming', 'attention'):
            device.resume(state, False)
            state = device.read_state()
            self.assertEqual(state['phase'], phase)
        self.assertEqual(verify.call_count, 2)
        device.cycle()
        self.assertEqual(verify.call_count, 2)
        self.assertEqual(self.report.call_args_list, [unittest.mock.call('recovery-required')] * 3)


class ReviewWindow(unittest.TestCase):
    def test_failed_check_allows_reselection_and_close(self):
        import os
        if not os.environ.get('DISPLAY'):
            self.skipTest('Run the review screen test under Xvfb.')
        import tkinter as tk
        from tkinter import filedialog, ttk

        def buttons(node):
            for child in node.winfo_children():
                if isinstance(child, ttk.Button):
                    yield child
                yield from buttons(child)

        def drive(root):
            try:
                choose, apply = buttons(root)
                for usable in (True, False, True):
                    choose.invoke()
                    deadline = time.monotonic() + 5
                    while choose.instate(['disabled']) and time.monotonic() < deadline:
                        root.update()
                        time.sleep(0.01)
                    self.assertFalse(choose.instate(['disabled']))
                    self.assertEqual(apply.instate(['!disabled']), usable)
                root.tk.call(root.protocol('WM_DELETE_WINDOW'))
                self.assertIsNot(tk._default_root, root)
            finally:
                if tk._default_root is root:
                    root.destroy()

        ready = (b'fixture', 12, 'a' * 64)
        with (patch.object(private_review, 'inbox', return_value=Path.home()),
              patch.object(filedialog, 'askopenfilename', return_value='fixture'),
              patch.object(private_review, 'inspect_file', side_effect=[ready, AttributeError, ready]),
              patch.object(private_review, 'install') as install, patch.object(tk.Tk, 'mainloop', drive)):
            private_review.review()
            install.assert_not_called()
