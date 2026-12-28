import unittest
from unittest.mock import Mock, patch

import dashboard


class Connection(unittest.TestCase):
    def test_public_fields_only(self):
        mark = 'SHA256:' + 'A' * 43
        with patch.object(dashboard.subprocess, 'run', side_effect=[
                Mock(stdout='2: wlan0 inet 192.0.2.10/24 scope global'),
                Mock(stdout='256 ' + mark + ' comment (ED25519)')]) as run:
            self.assertEqual(dashboard.connection_details('Connected'), ('192.0.2.10', mark))
            self.assertEqual(run.call_args.args[0][-1], '/etc/ssh/ssh_host_ed25519_key.pub')

    def test_disconnected_or_missing(self):
        with patch.object(dashboard.subprocess, 'run', side_effect=OSError) as run:
            self.assertEqual(dashboard.connection_details('Disconnected'), ('Unavailable', 'Unavailable'))
            self.assertEqual(run.call_count, 1)

    def test_invalid_values(self):
        with patch.object(dashboard.subprocess, 'run', side_effect=[
                Mock(stdout='2: wlan0 inet 999.0.1.1/24'), Mock(stdout='256 unexpected (ED25519)')]):
            self.assertEqual(dashboard.connection_details('Connected'), ('Unavailable', 'Unavailable'))

    def test_fixed_ssh_actions_and_verification(self):
        for flag, verb, state, startup in [(False, 'disable', 'inactive', 'disabled'),
                                           (True, 'enable', 'active', 'enabled')]:
            with patch.object(dashboard.subprocess, 'run', side_effect=[
                    Mock(), Mock(stdout=state), Mock(stdout=startup)]) as run:
                self.assertTrue(dashboard.change_ssh(flag))
                self.assertEqual(run.call_args_list[0].args[0], [
                    '/usr/bin/pkexec', '--disable-internal-agent', '/usr/bin/systemctl',
                    verb, '--now', 'ssh.service'])

    def test_cancellation_and_partial_state(self):
        with patch.object(dashboard.subprocess, 'run', side_effect=OSError):
            self.assertFalse(dashboard.change_ssh(False))
        with patch.object(dashboard.subprocess, 'run', side_effect=[
                Mock(), Mock(stdout='inactive'), Mock(stdout='enabled')]):
            self.assertFalse(dashboard.change_ssh(False))
        with self.assertRaises(ValueError):
            dashboard.change_ssh('anything')

class RemoteAddress(unittest.TestCase):
    def test_interface_selection(self):
        with patch('link_state.interfaces', return_value={'100.64.0.3': 'tailscale0', '10.0.0.7': 'wlan0'}):
            self.assertEqual(dashboard.remote_address(), '100.64.0.3')
        with patch('link_state.interfaces', return_value={'10.0.0.7': 'wlan0'}):
            self.assertEqual(dashboard.remote_address(), 'Unavailable')
        with patch('link_state.interfaces', side_effect=OSError):
            self.assertEqual(dashboard.remote_address(), 'Unavailable')
