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

    def test_name_approval_is_bound_to_mode_suffix_and_result(self):
        flow = accounts.Conversation('guide-name', lambda kind, detail: 'files' if kind == 'name-public' else 'approve')
        self.assertEqual(flow.handle(event('choose-name', TOKEN+' public '+SITE)), (TOKEN+' files\n').encode())
        for other in (SITE, 'https://files.another.ts.net'):
            with self.assertRaises(ValueError):
                flow.handle(event('approve-name', TOKEN+' '+other))
        url = 'https://files.example.ts.net'
        self.assertEqual(flow.handle(event('approve-name', TOKEN+' '+url)), (TOKEN+' approve\n').encode())
        with self.assertRaises(ValueError):
            flow.handle(event('name-saved', SITE))
        with self.assertRaises(ValueError):
            flow.handle(event('website-verified', url))
        flow.handle(event('name-saved', url))
        self.assertEqual(flow.result, ('public', url))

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

    def test_single_clock_stops_before_readback_and_at_cleanup(self):
        context = self.ui.GLib.MainContext.default()
        ids = []
        for step in ('preparing', 'opening', 'dns', 'https'):
            self.app.website_step(step)
            ids.append(self.app.website_clock)
            self.assertIsNotNone(context.find_source_by_id(ids[-1]))
            self.assertTrue(all(context.find_source_by_id(n) is None for n in ids[:-1]))
        self.app.website_step('verifying')
        self.assertTrue(all(context.find_source_by_id(n) is None for n in ids))
        self.assertIsNone(self.app.website_started)
        self.assertIsNone(self.find(self.app.body, 'Open website'))
        self.app.website_step('opening')
        timer = self.app.website_clock
        self.app.clear()
        self.assertIsNone(context.find_source_by_id(timer))

    def test_late_failure_never_displays_ready(self):
        def fail(action, prompt):
            prompt('website-step', 'https')
            prompt('website-step', 'verifying')
            raise RuntimeError('website-protected')

        with patch.object(accounts, 'connect', side_effect=fail):
            self.app.connect('guide-website')
            self.wait(lambda: not self.app.busy)
        self.assertIsNone(self.app.website_clock)
        self.assertFalse(self.app.results)
        self.assertIsNone(self.find(self.app.body, 'Open website'))
        self.assertIn('password protection', self.app.note.get_text())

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

    def edit_name(self, mode, cancel=False):
        url = 'https://my-files.example.ts.net'

        def simulate(action, prompt):
            self.assertEqual(action, 'guide-name')
            flow = accounts.Conversation(action, prompt)
            self.assertEqual(flow.handle(event('choose-name', TOKEN+' '+mode+' '+SITE)), (TOKEN+' my-files\n').encode())
            self.assertEqual(flow.handle(event('approve-name', TOKEN+' '+url)), (TOKEN+' approve\n').encode())
            flow.handle(event('name-step', 'changing'))
            if mode == 'public':
                flow.handle(event('name-step', 'checking'))
            flow.handle(event('name-saved', url))
            return flow.result

        with patch.object(accounts, 'connect', side_effect=simulate):
            self.find(self.app.body, 'Edit name').clicked()
            self.wait(lambda: self.find(self.app.right, 'Review name'))
            review = self.find(self.app.right, 'Review name')
            entry, = [x for row in self.app.body.get_children() if isinstance(row, self.ui.Gtk.Box)
                      for x in row.get_children() if isinstance(x, self.ui.Gtk.Entry)]
            self.assertEqual(entry.get_text(), 'garden')
            self.assertFalse(review.get_sensitive())
            for value in ('--invalid', '', 'name.invalid', ' ', 'a'*64, 'é', '123'):
                entry.set_text(value)
                self.assertFalse(review.get_sensitive())
            entry.set_text('My-Files')
            self.assertTrue(review.get_sensitive())
            self.assertIn(url, [x.get_text() for x in self.app.body.get_children() if isinstance(x, self.ui.Gtk.Label)])
            review.clicked()
            button = 'Change address' if mode == 'public' else 'Save name'
            self.wait(lambda: self.find(self.app.right, button))
            if cancel:
                self.find(self.app.left, 'Cancel').clicked()
            else:
                self.find(self.app.right, button).clicked()
            self.wait(lambda: not self.app.busy)
            self.assertIsNone(self.app.website_clock)
            if cancel:
                self.assertIn('Cancelled', self.app.note.get_text())
            elif mode == 'public':
                self.assertEqual(self.find(self.app.body, 'Open website').get_uri(), url)
            else:
                self.assertIsNone(self.find(self.app.body, 'Open website'))
                self.assertIn('Website name saved', [x.get_text() for x in self.app.body.get_children() if isinstance(x, self.ui.Gtk.Label)])

    def test_edit_private(self):
        self.edit_name('private')

    def test_edit_public(self):
        self.edit_name('public')

    def test_cancel_public_change(self):
        self.edit_name('public', cancel=True)

    def test_home_shows_verified_address(self):
        from dashboard_ui import Home
        view = Home('CloudStick', True)
        self.addCleanup(view.updates.close)
        view.values({'setup':'ready', 'public_address': SITE})
        self.assertTrue(view.website_bar.get_visible())
        self.assertEqual(view.website_url.get_text(), SITE)
        self.assertEqual(view.open_site.get_uri(), SITE)
        view.copy_website()
        self.assertEqual(view.copy_site.get_label(), 'Copied')
        for value in (SITE + '/private', SITE + '.other.net', None):
            view.values({'setup':'ready', 'public_address': value})
            self.assertFalse(view.website_bar.get_visible())
            self.assertEqual(view.website_url.get_text(), '')
            self.assertEqual(view.open_site.get_uri(), 'about:blank')
        view.window.hide()

    def test_keep_private(self):
        self.find(self.app.body, 'Set up website').clicked()
        self.wait(lambda: self.find(self.app.left, 'Keep private'))
        self.find(self.app.left, 'Keep private').clicked()
        self.wait(lambda: not self.app.busy)
        self.assertNotIn('guide-website', self.app.results)
        self.assertIn('Cancelled', self.app.note.get_text())
