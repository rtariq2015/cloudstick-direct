"""Synthetic native-account operations; no root, network or credentials."""
import os
import select
import stat
import termios
import threading
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import account_setup as setup
import tailscale_activate as tailscale

CONNECTED = {'BackendState': 'Running', 'Self': {'Online': True, 'DNSName': 'test.example.ts.net.'}}
LOGIN = {'BackendState': 'NeedsLogin', 'Self': None}


def metadata(path):
    return SimpleNamespace(st_mode=(stat.S_IFDIR if str(path) in ('/usr','/usr/bin') else stat.S_IFREG) | 0o755, st_uid=0)


class AccountSetupTests(unittest.TestCase):
    def setUp(self):
        self.guards = [patch.object(setup, 'require_context'), patch.object(setup.Path, 'lstat', metadata),
                       patch.object(tailscale, 'require_empty_routes'), patch.object(setup, 'claim'),
                       patch.object(setup.subprocess, 'run')]
        self.context, _, self.routes, self.claim, self.run = [p.start() for p in self.guards]
        for p in self.guards:self.addCleanup(p.stop)

    def test_connected_account_and_existing_routes_are_preserved_without_confirmation(self):
        with patch.object(tailscale, 'read_status', return_value=CONNECTED), patch('builtins.input') as answer:
            setup.connect_tailscale()
        answer.assert_not_called();self.claim.assert_not_called();self.run.assert_not_called();self.routes.assert_not_called()

    def test_connected_without_dns_does_not_reset_private_account(self):
        data = {'BackendState':'Running','Self':{'Online':True,'DNSName':''}}
        with patch.object(tailscale, 'read_status', return_value=data):setup.connect_tailscale()
        self.run.assert_not_called();self.claim.assert_not_called()

    def test_cancelled_login_has_no_claim_or_mutation(self):
        with patch.object(tailscale, 'read_status', return_value=LOGIN), patch('builtins.input', return_value='no'):
            with self.assertRaises(setup.AccountSetupBlocked):setup.connect_tailscale()
        self.claim.assert_not_called();self.run.assert_not_called()

    def test_login_is_fixed_bounded_and_rechecked_after_owner_confirmation(self):
        with patch.object(tailscale, 'read_status', side_effect=[LOGIN, LOGIN, CONNECTED]), patch('builtins.input', return_value='yes'):
            setup.connect_tailscale()
        self.assertEqual(self.context.call_count,2)
        self.claim.assert_called_once_with('tailscale-login-attempt')
        self.run.assert_called_once()
        self.assertEqual(self.run.call_args.args[0],tailscale.login_command())
        self.assertEqual(self.run.call_args.kwargs['timeout'],330)
        self.assertNotIn('--reset',self.run.call_args.args[0])
        self.assertNotIn('--force-reauth',self.run.call_args.args[0])

    def test_changed_state_after_confirmation_blocks_before_claim(self):
        with patch.object(tailscale, 'read_status', side_effect=[LOGIN, CONNECTED]), patch('builtins.input', return_value='yes'):
            with self.assertRaises(setup.AccountSetupBlocked):setup.connect_tailscale()
        self.claim.assert_not_called();self.run.assert_not_called()

    def test_existing_claim_stops_native_login_without_replay(self):
        self.claim.side_effect=FileExistsError('existing attempt')
        with patch.object(tailscale, 'read_status', return_value=LOGIN), patch('builtins.input', return_value='yes'):
            with self.assertRaises(FileExistsError):setup.connect_tailscale()
        self.run.assert_not_called()

    def test_graphical_login_uses_structured_decision_and_independent_status(self):
        with (patch.object(tailscale, 'read_status', side_effect=[LOGIN, LOGIN, CONNECTED]),
              patch.object(setup, 'approve_connection', return_value=True) as approve,
              patch.object(setup, 'run_graphical_login') as start,
              patch.object(setup, 'emit_event') as emit,
              patch('builtins.input', side_effect=AssertionError('Graphical flow must not use input'))):
            setup.connect_tailscale_graphically()
        approve.assert_called_once_with()
        start.assert_called_once()
        self.claim.assert_called_once_with('tailscale-login-attempt')
        emit.assert_called_once_with('helper-finished', 'connected')
        self.assertEqual(self.context.call_count, 2)

    def test_graphical_refusal_blocks_claim_and_login(self):
        with (patch.object(tailscale, 'read_status', return_value=LOGIN),
              patch.object(setup, 'approve_connection', return_value=False),
              patch.object(setup, 'run_graphical_login') as start,
              self.assertRaises(setup.AccountSetupBlocked)):
            setup.connect_tailscale_graphically()
        self.claim.assert_not_called()
        start.assert_not_called()

    def test_unknown_tailscale_state_never_runs_up(self):
        with patch.object(tailscale, 'read_status', return_value={'BackendState':'Stopped'}):
            with self.assertRaises(setup.AccountSetupBlocked):setup.connect_tailscale()
        self.run.assert_not_called()


class FilenFolderTests(unittest.TestCase):
    def setUp(self):
        import filen_install
        import filen_activate
        for guard in (patch.object(filen_install, 'verify_binary'),
                      patch.object(filen_activate, 'check_root_directory'),
                      patch.object(setup.Path, 'lstat', return_value=SimpleNamespace(
                          st_mode=stat.S_IFREG | 0o755, st_uid=0, st_nlink=1))):
            guard.start()
            self.addCleanup(guard.stop)

    def test_native_folder_uses_bound_path_without_uploads_or_credential_arguments(self):
        import filen_auth
        import filen_profile
        with (patch.object(setup.os, 'getuid', return_value=1000),
              patch.object(setup.os, 'geteuid', return_value=1000),
              patch.object(filen_auth, 'verify_auth_file'),
              patch.object(filen_profile, 'check_private_directory'),
              patch.object(setup.subprocess, 'run') as run):
            setup.filen_folder_as_pi('/Synthetic-Test', create=True)
        commands = [call.args[0] for call in run.call_args_list]
        self.assertEqual([command[-1] for command in commands], ['whoami', '/Synthetic-Test', '/Synthetic-Test'])
        self.assertEqual(commands[1][-3:], ['mkdir', '--recursive', '/Synthetic-Test'])
        for call in run.call_args_list:
            self.assertIn('--no-input', call.args[0])
            self.assertIn('--no-log-file', call.args[0])
            self.assertNotIn('--password', call.args[0])
            self.assertNotIn('FILEN_CLI_PASSWORD', call.kwargs['env'])
            self.assertNotIn('sync', call.args[0])

    def test_identity_check_does_not_create_folder(self):
        import filen_auth
        import filen_profile
        with (patch.object(setup.os, 'getuid', return_value=1000),
              patch.object(setup.os, 'geteuid', return_value=1000),
              patch.object(filen_auth, 'verify_auth_file'),
              patch.object(filen_profile, 'check_private_directory'),
              patch.object(setup.subprocess, 'run') as run):
            setup.filen_folder_as_pi('/Synthetic-Test')
        run.assert_called_once()
        self.assertEqual(run.call_args.args[0][-1], 'whoami')

    def test_root_cannot_run_native_cloud_client(self):
        with patch.object(setup.os, 'geteuid', return_value=0), patch.object(setup.subprocess, 'run') as run:
            with self.assertRaises(setup.AccountSetupBlocked):
                setup.filen_folder_as_pi('/Synthetic-Test', create=True)
        run.assert_not_called()


if __name__=='__main__':unittest.main()


class GraphicalAccountProtocolTests(unittest.TestCase):
    def test_private_pty_hides_password_and_restores_echo(self):
        from account_askpass import read_password
        from account_events import PREFIX

        master, slave = os.openpty()
        self.addCleanup(os.close, master)
        self.addCleanup(os.close, slave)
        original = termios.tcgetattr(slave)
        answer = []
        thread = threading.Thread(target=lambda: answer.append(read_password(slave, 'a' * 32)), daemon=True)
        thread.start()
        self.assertTrue(select.select([master], [], [], 2)[0])
        self.assertIn(PREFIX, os.read(master, 4096))
        self.assertFalse(termios.tcgetattr(slave)[3] & termios.ECHO)
        os.write(master, b'a' * 32 + b' synthetic-no-echo\n')
        thread.join(2)
        self.assertEqual(answer, [b'synthetic-no-echo'])
        self.assertEqual(termios.tcgetattr(slave), original)
        self.assertFalse(select.select([master], [], [], 0.05)[0])

    def test_event_rejects_ambiguous_fields_hosts_and_forged_codes(self):
        from account_events import PREFIX, event, parse

        self.assertEqual(parse(event('confirm-connect', 'a' * 32).rstrip()), ('confirm-connect', 'a' * 32))
        for payload in (b'{"code":"browser","code":"confirm-connect","value":"invalid"}',
                        b'{"code":"browser","value":"https://login.tailscale.com.invalid/a/0123456789ab"}',
                        b'{"code":"success","value":"ignored"}',
                        b'{"code":"helper-finished","value":"connected","private":"unexpected"}'):
            with self.subTest(payload=payload), self.assertRaises(ValueError):
                parse(PREFIX + payload)
