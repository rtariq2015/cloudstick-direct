"""Exercise the actual desktop and framed protocol with offline Tailscale fixtures."""
import os
import time
import unittest
from unittest.mock import patch

import accounts
import panel
from account_events import event

TOKEN = 'a' * 32
SITE = 'https://garden.example.ts.net'
PERMISSION = 'https://login.tailscale.com/f/funnel?node=fixture1'
LOGIN = 'https://login.tailscale.com/a/abcdefgh'


class WebsiteFlow(unittest.TestCase):
    def setUp(self):
        self.prompts = []
        self.flow = accounts.Conversation('guide-website', self.prompt)

    def prompt(self, kind, detail):
        self.prompts.append((kind, detail))
        return 'approve'

    def send(self, name, value):
        return self.flow.handle(event(name, value))

    def test_login_consent_is_separate_from_publish(self):
        self.assertEqual(self.send('confirm-connect', TOKEN), (TOKEN + ' approve\n').encode())
        self.send('browser', LOGIN)
        self.send('helper-finished', 'connected')
        self.send('private-verified', 'online')
        self.assertEqual(self.flow.result, '')
        self.assertEqual(self.send('confirm-public', TOKEN + ' ' + SITE), (TOKEN + ' approve\n').encode())
        self.send('website-permission', PERMISSION)
        self.send('website-step', 'dns')
        self.send('helper-finished', 'public-configured')
        self.send('website-verified', SITE)
        self.assertEqual([a for a, b in self.prompts], ['confirm', 'browser', 'publish', 'website-permission', 'website-step'])
        self.assertEqual((self.flow.result, self.flow.phase), (SITE, 'done'))

    def test_existing_website_check_does_not_prompt(self):
        self.send('website-verified', SITE)
        self.assertEqual(self.flow.result, SITE)
        self.assertFalse(self.prompts)

    def test_out_of_order_or_substituted_website_fails(self):
        for kind, value in [('website-permission', PERMISSION), ('helper-finished', 'public-configured'),
                            ('website-step', 'dns'), ('filen-email', TOKEN)]:
            with self.assertRaises(ValueError):
                self.send(kind, value)
        self.send('confirm-public', TOKEN + ' ' + SITE)
        with self.assertRaises(ValueError):
            self.send('website-verified', SITE)
        self.send('helper-finished', 'public-configured')
        with self.assertRaises(ValueError):
            self.send('website-verified', 'https://elsewhere.example.ts.net')
        self.assertFalse(self.flow.result)

    def test_cancel_never_returns_approval(self):
        self.flow.prompt = lambda *_: None
        with self.assertRaises(InterruptedError):
            self.send('confirm-public', TOKEN + ' ' + SITE)
        self.assertEqual(self.flow.phase, 'start')

    def test_never_turn_login_url_or_foreign_site_into_public_address(self):
        for link in (LOGIN, SITE, PERMISSION + '&other=1', 'https://login.tailscale.com.fake/f/funnel?node=x'):
            with self.assertRaises(ValueError):
                event('website-permission', link)
        for link in (LOGIN, PERMISSION, SITE + '/other', 'https://garden.example.ts.net.bad'):
            with self.assertRaises(ValueError):
                event('website-verified', link)
        with self.assertRaisesRegex(RuntimeError, 'website-unknown'):
            self.send('website-error', 'unknown')


@unittest.skipUnless(os.environ.get('CLOUDSTICK_OFFLINE_GTK') == '1', 'Use isolated GTK display')
class WebsiteScreen(unittest.TestCase):
    def setUp(self):
        import setup_ui as ui
        self.ui = ui
        self.enterContext(patch.object(panel, 'status', return_value='ready'))
        self.enterContext(patch.object(ui.dashboard, 'measure', return_value={}))
        self.app = ui.Setup(panel)
        self.addCleanup(self.app.close)
        self.enterContext(patch.object(accounts, 'connect', side_effect=self.simulate))

    def simulate(self, action, prompt):
        flow = accounts.Conversation(action, prompt)
        reply = flow.handle(event('confirm-public', TOKEN + ' ' + SITE))
        self.assertEqual(reply, (TOKEN + ' approve\n').encode())
        for kind, value in [('website-step', 'preparing'), ('website-step', 'opening'),
                            ('website-permission', PERMISSION), ('website-step', 'https'),
                            ('website-step', 'dns'), ('website-step', 'verifying'),
                            ('helper-finished', 'public-configured'), ('website-verified', SITE)]:
            flow.handle(event(kind, value))
        return flow.result

    def wait(self, ready):
        deadline = time.monotonic() + 35
        while not ready():
            while self.ui.Gtk.events_pending():
                self.ui.Gtk.main_iteration()
            time.sleep(.02)
            self.assertLess(time.monotonic(), deadline)

    def find(self, widget, title):
        if isinstance(widget, self.ui.Gtk.Button) and widget.get_label() == title:
            return widget
        if isinstance(widget, self.ui.Gtk.Container):
            for sub in widget.get_children():
                match = self.find(sub, title)
                if match is not None:
                    return match
        return None

    def test_publish_then_copy_link(self):
        self.find(self.app.body, 'Set up website').clicked()
        self.wait(lambda: self.find(self.app.right, 'Publish website'))
        self.assertTrue(self.app.busy)
        self.find(self.app.right, 'Publish website').clicked()
        self.wait(lambda: not self.app.busy)
        self.assertEqual(self.app.results.get('guide-website'), SITE, self.app.note.get_text())
        self.assertEqual(self.find(self.app.body, 'Open website').get_uri(), SITE)
        self.find(self.app.body, 'Copy link').clicked()
        self.assertEqual(self.app.note.get_text(), 'Link copied.')
        self.find(self.app.right, 'Back to Accounts').clicked()
        self.assertIsNotNone(self.find(self.app.body, 'Check website'))

    def test_keep_private(self):
        self.find(self.app.body, 'Set up website').clicked()
        self.wait(lambda: self.find(self.app.left, 'Keep private'))
        self.find(self.app.left, 'Keep private').clicked()
        self.wait(lambda: not self.app.busy)
        self.assertNotIn('guide-website', self.app.results)
        self.assertIn('Cancelled', self.app.note.get_text())
