"""Local-only protocol, consent and desktop checks. No system changes."""
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

BASE = Path(__file__).resolve().parents[4]
sys.path.extend([str(BASE / 'device/cloudstick-os/firstboot'), str(BASE / 'installer/setup')])
import accounts
import filen_activate
import panel
import stage
from account_events import event

TOKEN = '1' * 32
URL = 'https://login.tailscale.com/a/abcdefgh'


class DesktopTests(unittest.TestCase):
    def test_setup_accepts_only_the_release_helper(self):
        sums = (BASE / 'release/SHA256SUMS').read_text().splitlines()
        (digest, filename), = [line.split() for line in sums if 'cloudstick-installer_0.7.' in line]
        helper = {'filename': filename, 'sha256': digest}
        self.assertTrue(stage.matches_helper(helper))
        for invalid in (None, {}, dict(helper, filename='other.deb'), dict(helper, sha256='0' * 64),
                        dict(helper, sha256='99c26640ed61217e35b7ffdf85e373d203ac0d67949c66b08725de2551440d88')):
            self.assertFalse(stage.matches_helper(invalid))

    def test_drive_selection(self):
        request = {'confirm': 'prepare-current-card', 'credentials': {}, 'folder': 'CloudStick',
                   'filen': False, 'tailscale': True, 'destination': ''}
        for size in (8, 16, 24, 32):
            result = stage.settings(dict(request, capacity_gib=size), {'sha256': 'a' * 64})
            self.assertEqual(result['capacity_gib'], size)
        for value in (0, 12, 64, True, '8', None, 16.0):
            with self.assertRaises(ValueError):
                stage.settings(dict(request, capacity_gib=value), {})

    def test_filen_mfa_folder_review(self):
        replies = iter(('approve', 'test@example.invalid', 'fixture', '000000', 'default', 'approve'))
        prompts = []
        flow = accounts.Conversation('guide-filen', lambda kind, label: prompts.append(label) or next(replies))
        for key, value in [('login', TOKEN + ' new'), ('email', TOKEN), ('password', TOKEN), ('mfa', TOKEN),
                           ('identity', 'test@example.invalid'), ('destination', '/CloudStick'), ('option', 'More'),
                           ('folder', TOKEN), ('destination', '/CloudStick'), ('review', TOKEN + ' enable'),
                           ('running', 'checked'), ('result', 'running')]:
            result = flow.handle(event('filen-' + key, value))
            if value.startswith(TOKEN):
                self.assertTrue(result.startswith(TOKEN.encode() + b' '))
        for term in ('entire USB drive', '/CloudStick', 'outside the website folder', 'saves account access', 'after restarts'):
            self.assertIn(term, prompts[-1])
        self.assertEqual(flow.phase, 'done')

    def test_unexpected_password_and_activation_rejected(self):
        for key, value in [('filen-password', TOKEN), ('filen-review', TOKEN + ' enable'),
                           ('filen-result', 'running'), ('confirm-connect', TOKEN)]:
            with self.assertRaises(ValueError):
                accounts.Conversation('guide-filen', self.fail).handle(event(key, value))

    def test_cancel_login(self):
        with self.assertRaises(InterruptedError):
            accounts.Conversation('guide-filen', lambda *_: None).handle(event('filen-login', TOKEN + ' new'))

    def test_private_requires_verified_connection(self):
        flow = accounts.Conversation('guide-private', lambda *_: 'approve')
        flow.handle(event('confirm-connect', TOKEN))
        flow.handle(event('browser', URL))
        flow.handle(event('helper-finished', 'connected'))
        self.assertFalse(flow.result)
        flow.handle(event('private-verified', 'online'))
        self.assertEqual(flow.phase, 'done')

    def test_qr_only_official_login(self):
        with self.assertRaises(ValueError):
            panel.qr_pixels(URL.replace('login.tailscale.com', 'example.invalid'))
        width, bits = panel.qr_pixels(URL)
        self.assertEqual(len(bits), width*width)
        self.assertEqual(set(bits), {0, 1})

    def test_refuse_arbitrary_disk(self):
        with self.assertRaises(ValueError):
            stage.target_for({'blockdevices':[{'name':'/dev/sda'}]}, self.fail, self.fail)

    def test_pi_wizard_loaded(self):
        self.assertTrue(callable(panel.wizard.read))

    def test_reject_caller_path(self):
        with self.assertRaises(ValueError):
            stage.settings(dict(target='/dev/sda'), {})

    def test_no_implicit_downgrade_to_remote_or_headless(self):
        valid = 'Active=yes\nRemote=no\nUser=1000\nSeat=seat0\nType=wayland\n'
        with patch.object(filen_activate.os, 'geteuid', return_value=0), \
             patch.object(filen_activate.sys, 'flags', SimpleNamespace(isolated=True)), \
             patch.object(filen_activate.subprocess, 'run') as run:
            run.return_value.stdout = valid
            filen_activate.require_local_desktop()
            for field in ('Remote=no', 'Active=yes', 'Type=wayland', 'User=1000', 'Seat=seat0'):
                run.return_value.stdout = valid.replace(field, field + 'bad')
                with self.assertRaises(filen_activate.FilenActivationBlocked):
                    filen_activate.require_local_desktop()

    def test_reject_unreviewed_upload(self):
        with self.assertRaises(filen_activate.FilenActivationBlocked):
            filen_activate.activate_filen_backup(desktop=True)

    def test_expired_login_then_separate_resume(self):
        replies = iter(("approve", "approve", "fixture@example.invalid", "fixture", "approve"))
        flow = accounts.Conversation("guide-filen", lambda *_: next(replies))
        for code, value in (("destination", "/CloudStick"), ("review", TOKEN + " pause-expired"),
                            ("login", TOKEN + " expired"), ("email", TOKEN), ("password", TOKEN),
                            ("identity", "fixture@example.invalid"), ("destination", "/CloudStick"),
                            ("review", TOKEN + " resume"), ("running", "checked"), ("result", "running")):
            flow.handle(event("filen-" + code, value))
        self.assertEqual(flow.phase, "done")

    def test_never_convert_other_pauses_or_new_logins_to_renewal(self):
        for reason, kind in (("pause-offline", "expired"), ("pause-expired", "new")):
            flow = accounts.Conversation("guide-filen", lambda *_: "approve")
            flow.handle(event("filen-destination", "/CloudStick"))
            flow.handle(event("filen-review", TOKEN + " " + reason))
            with self.assertRaises(ValueError):
                flow.handle(event("filen-login", TOKEN + " " + kind))

    def test_inactive_session_precedes_card_access(self):
        import sd_target
        with patch.object(filen_activate, "require_local_desktop", side_effect=RuntimeError("inactive")), \
             patch.object(sd_target, "collect_metadata") as probe:
            with self.assertRaisesRegex(RuntimeError, "inactive"):
                stage.prepare({})
            probe.assert_not_called()
