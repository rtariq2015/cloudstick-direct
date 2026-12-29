"""Isolated trusted import and candidate selection. No SSH, daemon or media access."""
import ipaddress
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import discovery
from connection_routes import ConnectionRoutes
from device_integration import enrollment_connection, finish_enrollment, trusted_pairing_file
from device_registry import Registry, EnrollmentBlocked, fingerprint
from test_device_registry import synthetic_key


class PairingTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)
        self.registry = Registry(self.path / 'registry')
        self.routes = ConnectionRoutes(self.registry)

    def test_private_only_registration_is_one_endpoint(self):
        connection = enrollment_connection('Remote', '', 'pi', '22', '100.64.1.2')
        key = synthetic_key()
        finish_enrollment(self.registry, self.routes, connection, None, fingerprint(key), {'enrollment_key':key})
        self.assertEqual(self.routes.candidates('Remote'), [('tailscale', connection.endpoint)])
        with self.assertRaises(EnrollmentBlocked):
            self.routes.candidates('Remote','local')
        with self.assertRaises(EnrollmentBlocked):
            self.routes.register_tailscale('Remote','100.64.1.3')
        self.assertEqual(self.registry.names(), ['Remote'])

    def test_public_file_admission(self):
        path = self.path / 'CloudStick-pairing.pub'
        path.write_text(synthetic_key() + ' device-comment\n')
        self.assertEqual(trusted_pairing_file(path)['expected'],fingerprint(synthetic_key()))
        link = self.path / 'symlink.pub'
        link.symlink_to(path)
        self.assertFalse(trusted_pairing_file(link))
        for text in ['private', synthetic_key() + '\n' + synthetic_key(2), 'X'*513]:
            path.write_text(text)
            self.assertFalse(trusted_pairing_file(path))

    def test_scoped_local_service(self):
        valid = '=;eth0;IPv4;Test;_cloudstick._tcp;local;fixture.local;192.168.2.20;22;'
        rows = [valid,valid.replace('eth0','wlan1'),valid.replace('.2.20','.3.20'),valid.replace('22;', '23;'),
                valid.replace('_cloudstick','_ssh')]
        with patch.object(discovery,'run_bounded_probe',return_value=SimpleNamespace(returncode=0,stdout='\n'.join(rows))) as probe:
            candidates = discovery.advertised('eth0',[ipaddress.ip_network('192.168.2.0/24')])
        self.assertEqual(len(candidates),1)
        self.assertFalse(candidates[0].verified)
        self.assertEqual(discovery.select_candidate(candidates[0]).host,'192.168.2.20')
        self.assertIn('--domain=local', probe.call_args.args[0])
        self.assertEqual(probe.call_args.args[0][-1], '_cloudstick._tcp')
        self.assertEqual(probe.call_args.kwargs['timeout'],4)
