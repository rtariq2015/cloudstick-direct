"""Paired laptop UI and command flow. No external host, keyring or device."""
import shlex
import tempfile
import time
import unittest
from pathlib import Path
from threading import Event
from unittest.mock import MagicMock, patch

import cloudstick_link as link
import delivery
import hub_client as client
import hub_protocol as protocol
import test_link_app
import update_center as ui

V = '0.7.0~rc42.16~dev22.1'
H = '0.7.1~rc42.16~dev22'
T = '0.7.0~rc42.16~dev23'
TOKEN = '1' * 64
OFFER = protocol.Reply('available', V, H, T, TOKEN)
JOB = 'a' * 32


class Client(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.target = root / 'client/profile.json'
        self.profile = dict(ip='100.64.0.7', cert='sample', token='x' * 64)
        self.pin = ('cloudstick-' + 'a' * 64, 'fixture')
        link.save(self.target, self.profile)
        self.enterContext(patch.object(link, 'other_link_window', return_value=False))
        self.host = self.enterContext(patch.object(delivery, 'destination', return_value=self.pin))
        self.ready = self.enterContext(patch.object(delivery, 'check_ready', return_value=''))
        self.enterContext(patch.object(client.pi_login, 'enabled', return_value=True))
        self.login = self.enterContext(patch.object(client.saved_session, 'connect'))
        self.transport = self.login.return_value.__enter__.return_value
        self.transport.admin.return_value = OFFER.wire(), 0
        self.enterContext(patch.object(client.secrets, 'token_hex', return_value=JOB))
        self.stop, self.messages = Event(), []
        self.enterContext(patch.object(self.stop, 'wait', return_value=False))
        self.watch = self.enterContext(patch.object(client, 'observe'))

    def call(self, offer=None):
        return client.run(self.target, self.profile, offer, self.messages.append, self.stop)

    def test_check_only_and_single_confirmation(self):
        offer = self.call()
        self.assertEqual(offer.reply, OFFER)
        self.transport.admin.assert_called_once_with(client.command(['check']))
        self.assertIsNone(client.pending(self.target))
        self.transport.admin.return_value = protocol.Reply('queued', key=JOB).wire(), 0
        self.watch.side_effect = [protocol.Reply('testing', key=JOB), protocol.Reply('confirmed', T, H, key=JOB)]
        self.assertEqual(self.call(offer).reply.state, 'confirmed')
        self.assertEqual(self.transport.admin.call_args.args, (client.command(['start', JOB, TOKEN]),))
        self.assertEqual([m.state for m in self.messages], ['queued', 'testing'])
        self.assertFalse(delivery.install_hold(self.target))
        self.assertNotIn(TOKEN, self.target.with_name('online-update.json').read_text())

    def test_lost_ack_reopens_as_result_only(self):
        offer = self.call()
        self.transport.admin.side_effect = OSError
        with self.assertRaises(OSError):
            self.call(offer)
        self.assertEqual(delivery.install_hold(self.target), delivery.ONLINE_HOLD)
        with self.assertRaises(ValueError):
            self.call(offer)
        self.transport.admin.side_effect = None
        self.transport.admin.return_value = protocol.Reply('recovered', V, H, key=JOB).wire(), 0
        self.assertEqual(self.call().reply.state, 'recovered')
        self.assertEqual(self.transport.admin.call_args.args, (client.command(['result', JOB]),))
        self.assertFalse(delivery.install_hold(self.target))

    def test_connection_lost_while_observing(self):
        offer = self.call()
        self.transport.admin.return_value = protocol.Reply('queued', key=JOB).wire(), 0
        self.watch.side_effect = OSError
        with self.assertRaises(OSError):
            self.call(offer)
        self.assertEqual(client.pending(self.target)['job'], JOB)
        self.transport.admin.return_value = protocol.Reply('confirmed', V, H, key=JOB).wire(), 0
        with self.assertRaises(ValueError):
            self.call()
        self.assertTrue(client.pending(self.target))
        self.assertEqual(self.login.call_count, 3)

    def test_replaced_pairing_even_same_address(self):
        offer = self.call()
        link.save(self.target, self.profile)
        with self.assertRaises(ValueError):
            self.call(offer)
        self.assertEqual(self.login.call_count, 1)

    def test_wrong_pin_after_login_and_expiry(self):
        offer = self.call()
        self.host.side_effect = [self.pin, self.pin, (self.pin[0], 'changed')]
        with self.assertRaises(ValueError):
            self.call(offer)
        self.host.side_effect = None
        with patch.object(client.time, 'monotonic', return_value=offer.expires + 1), self.assertRaises(ValueError):
            self.call(offer)
        self.assertEqual(self.transport.admin.call_count, 1)

    def test_bad_receipt_does_not_crash_or_allow_another_request(self):
        for broken in (42, protocol.Reply('confirmed', V, H, key=JOB).wire().decode()):
            link.save(self.target.with_name('online-update.json'), {
                'pairing': list(link.revision(self.target)), 'job': JOB,
                'host': 'b' * 64, 'target': T, 'result': broken})
            self.assertEqual(delivery.install_hold(self.target), delivery.INVALID_RECEIPT)
            with self.assertRaises(ValueError):
                self.call()
        self.login.assert_not_called()

    def test_no_success_without_installed_versions(self):
        self.transport.admin.return_value = protocol.Reply('current').wire(), 0
        with self.assertRaises(ValueError):
            self.call()

    def test_manual_terminal_only_sends_fixed_request(self):
        with patch.object(client.pi_login, 'enabled', return_value=False), patch.object(client.session, 'terminal_peer') as terminal:
            peer = MagicMock()
            terminal.return_value.__enter__.return_value = (peer, '/run/mock')
            peer.recv.side_effect = [b'ready', OFFER.wire()]
            self.assertEqual(self.call().reply, OFFER)
            self.assertEqual(peer.sendall.call_args.args, (b'check',))
            self.login.assert_not_called()

    def test_terminal_asks_before_offering_keys_but_saved_login_is_password_only(self):
        ip, alias = self.profile['ip'], self.pin[0]
        for saved in (False, True):
            path = Path('/fixture/trusted') if saved else None
            args = client.session.connection('ctl', ip, alias, saved_hosts=path)
            auth = [opt for opt in args if opt.startswith('-oPreferredAuthentications=')]
            self.assertEqual(auth, ['-oPreferredAuthentications=' + ('password' if saved else 'password,publickey')])
            for opt in ('-oConnectionAttempts=1', '-oNumberOfPasswordPrompts=1', '-oStrictHostKeyChecking=yes',
                        '-oForwardAgent=no', '-oHostKeyAlias=' + alias, '-oUpdateHostKeys=no',
                        '-oUserKnownHostsFile=' + str(path or client.session.HOSTS)):
                self.assertIn(opt, args)
            for opt in ('-oPubkeyAuthentication=no', '-oIdentityAgent=none', '-oIdentityFile=none'):
                self.assertEqual(opt in args, saved)

    def test_missing_identity_stops_before_any_login(self):
        self.host.side_effect = ValueError
        with patch.object(client.session, 'terminal_peer') as terminal, self.assertRaises(client.IdentityUnavailable):
            self.call()
        terminal.assert_not_called()
        self.login.assert_not_called()
        self.assertIsNone(client.pending(self.target))

    def test_early_terminal_failure_does_not_submit_or_reconnect(self):
        for stage in ('launch', 'accept', 'send', 'timeout', 'closed'):
            with self.subTest(stage=stage), patch.object(client.pi_login, 'enabled', return_value=False), \
                    patch.object(client.session, 'terminal_peer') as terminal:
                peer = MagicMock()
                terminal.return_value.__enter__.return_value = (peer, '/run/mock')
                if stage == 'launch':
                    terminal.side_effect = FileNotFoundError
                elif stage == 'accept':
                    terminal.return_value.__enter__.side_effect = TimeoutError
                elif stage == 'send':
                    peer.sendall.side_effect = BrokenPipeError
                elif stage == 'timeout':
                    peer.recv.side_effect = TimeoutError
                else:
                    peer.recv.return_value = b''
                with self.assertRaises(client.SignInStopped):
                    self.call()
                terminal.assert_called_once()
                self.assertLessEqual(peer.sendall.call_count, 1)
                self.assertIsNone(client.pending(self.target))
                self.login.assert_not_called()

    def test_terminal_disconnect_after_submission_keeps_receipt(self):
        offer = self.call()
        with patch.object(client.pi_login, 'enabled', return_value=False), \
                patch.object(client.session, 'terminal_peer') as terminal:
            peer = MagicMock()
            terminal.return_value.__enter__.return_value = (peer, '/run/mock')
            peer.recv.side_effect = [b'ready', ConnectionResetError]
            with self.assertRaises(ConnectionResetError):
                self.call(offer)
            terminal.assert_called_once()
            self.assertEqual(client.pending(self.target)['job'], JOB)
            self.assertTrue(peer.sendall.call_args.args[0].startswith(b'start '))
            self.assertEqual(peer.sendall.call_count, 2)

    def test_maintenance_or_private_receipt_holds_block(self):
        self.ready.return_value = 'busy'
        with self.assertRaises(ValueError):
            self.call()
        with patch.object(delivery, 'install_hold', return_value='pending'), self.assertRaises(ValueError):
            self.call()
        self.login.assert_not_called()

    def test_no_arbitrary_commands_or_results(self):
        for parts in (['worker'], ['start', JOB, TOKEN + ' '], ['result', '../'], ['start', JOB], ['check', 'more']):
            with self.subTest(parts=parts), self.assertRaises(ValueError):
                client.command(parts)
        self.assertEqual(shlex.split(client.command(['result', JOB]))[-3:], [protocol.SCRIPT, 'result', JOB])
        for wire in (OFFER.wire() + b'\n', b'CLOUDSTICK HUB1 current - - - x', b'x' * 251,
                     OFFER.wire().replace(b'dev23', b'../')):
            with self.assertRaises(ValueError):
                protocol.Reply.parse(wire)
        with self.assertRaises(ValueError):
            protocol.Reply.parse(protocol.Reply('queued', key=JOB).wire(), job='f' * 32)

    def test_observation_cannot_open_a_fresh_login(self):
        args = client.session.channel('/run/mock', self.profile['ip'])
        with patch.object(client, 'observe', ORIGINAL_OBSERVE), \
             patch.object(client.subprocess, 'run') as call:
            call.return_value.stdout = protocol.Reply('testing', key=JOB).wire() + b'\n'
            self.assertEqual(client.observe(args, JOB).state, 'testing')
            fixed = call.call_args.args[0]
            self.assertIn('-oProxyCommand=/usr/bin/false', fixed)
            self.assertNotIn('sudo', fixed[-1])
            self.assertEqual(shlex.split(fixed[-1])[-2:], ['observe', JOB])


ORIGINAL_OBSERVE = client.observe


class Window(unittest.TestCase):
    def setUp(self):
        fixture = test_link_app.Companion()
        self.addCleanup(fixture.doCleanups)
        fixture.setUp()
        self.view = fixture.view()
        self.view.root.geometry('770x550')
        self.view.root.update()
        self.view.link_updates.invoke()
        self.window = self.view.root.link_update
        self.panel = self.window.pi
        self.enterContext(patch.object(link, 'background', side_effect=lambda root, work, done, failed: done(work())))
        self.request = self.enterContext(patch.object(client, 'run', return_value=client.Offer(
            OFFER, (), '', time.monotonic() + 300)))
        self.confirm = self.enterContext(patch.object(ui.messagebox, 'askyesno', return_value=False))

    def test_actionable_sign_in_failures_leave_check_available(self):
        for error, text in ((client.IdentityUnavailable, 'SSH identity'),
                            (client.SignInStopped, 'Sign-in stopped'),
                            (client.pi_login.Unavailable, 'Open Pi login')):
            with self.subTest(error=error):
                self.request.side_effect = error('private details')
                self.panel.action.invoke()
                self.window.win.update()
                self.assertIn(text, self.panel.detail['text'])
                self.assertNotIn('private details', self.panel.detail['text'])
                self.assertTrue(self.panel.action.instate(['!disabled']))
                self.assertFalse(self.panel.install.winfo_ismapped())
                self.assertIsNone(self.panel.offer)
                self.assertFalse(self.panel.running)

    def test_no_compatible_release_has_a_plain_label(self):
        self.request.return_value = client.Offer(protocol.Reply('unsupported', T, H), (), '', 0)
        self.panel.action.invoke()
        self.assertIn('dev23', self.panel.versions['text'])
        self.assertIn('None offered', self.panel.versions['text'])
        self.assertIn('no update', self.panel.detail['text'])
        self.assertIsNone(self.panel.offer)

    def test_no_auto_login_or_install_on_open_or_cancel(self):
        self.request.assert_not_called()
        self.panel.action.invoke()
        self.window.win.update()
        self.assertTrue(self.panel.install.winfo_ismapped())
        self.assertIn('dev23', self.panel.versions['text'])
        self.assertIn('dev22.1', self.panel.versions['text'])
        self.assertLessEqual(self.window.win.winfo_reqheight(), 550)
        self.panel.install.invoke()
        self.confirm.assert_called_once()
        self.assertEqual(self.request.call_count, 1)
        self.assertIsNone(self.request.call_args.args[2])

    def test_confirmation_and_finish(self):
        self.view.fresh = True
        self.view.timer = self.view.root.after(90000, self.view.stale)
        self.panel.action.invoke()
        self.confirm.return_value = True
        self.request.return_value = client.Offer(protocol.Reply('confirmed', T, H, key=JOB), (), '', 0)
        self.panel.install.invoke()
        self.assertEqual(self.request.call_count, 2)
        self.assertEqual(self.request.call_args.args[2].reply, OFFER)
        self.assertIn('verified', self.panel.detail['text'])
        self.assertFalse(self.panel.install.winfo_ismapped())
        self.window.close()
        self.assertFalse(self.view.fresh)
        self.assertTrue(self.view.busy)
        self.assertIsNone(self.view.timer)
        self.assertTrue(self.view.restart.instate(['disabled']))
        self.assertIn('Checking services', self.view.heading['text'])

    def test_prevent_parallel_install_and_leave_after_acceptance(self):
        self.view.fresh = True
        self.panel.action.invoke()
        self.confirm.return_value = True
        with patch.object(link, 'background'):
            self.panel.install.invoke()
            self.window.action.invoke()
            self.window.close()
            self.assertTrue(self.window.win.winfo_exists())
            self.panel.events.put(protocol.Reply('queued', key=JOB))
            self.panel.poll()
            self.window.close()
            self.assertTrue(self.panel.stop.is_set())
            self.assertFalse(self.view.fresh)
            self.assertTrue(self.view.restart.instate(['disabled']))
            self.panel.finish(None)
            self.assertIsNone(self.view.root.link_update)

    def test_offline_or_older_pi_never_offers_install(self):
        for state in ('offline', 'missing', 'unsupported', 'current', 'rejected'):
            self.request.return_value = client.Offer(protocol.Reply(state, V, H), (), '', 0)
            self.panel.action.invoke()
            self.assertIsNone(self.panel.offer)
            self.assertFalse(self.panel.install.winfo_ismapped())
