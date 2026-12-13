"""Isolated OpenSSH to a synthetic loopback device. No account or real Pi."""
import os
import socket
import tempfile
import threading
import unittest
from unittest.mock import Mock, patch

import local_website as web
from device_integration import identity_context
from ssh_auth import KEY
from ssh_connection import ConnectionBlocked, Device, ssh_arguments
from terminal_test_fixture import DisposableAgent, generated_key, paramiko, routes_at

PROTECTED = (b'HTTP/1.0 401 Unauthorized\r\nWWW-Authenticate: Basic realm="CloudStick", charset="UTF-8"\r\n'
             b'Content-Length: 0\r\nConnection: close\r\n\r\n')


class FakePi:
    def __init__(self, response):
        self.response = response
        self.requested = []
        self.headers = []
        self.commands = []
        self.finished = threading.Event()
        self.stop = threading.Event()
        self.bound = threading.Event()
        self.key, _ = generated_key()
        self.client, self.private = generated_key()
        self.listener = socket.socket()
        self.listener.bind(('127.0.0.1', 0))
        self.port = self.listener.getsockname()[1]
        self.listener.listen(1)
        self.listener.settimeout(4)
        self.thread = threading.Thread(target=self.serve, daemon=True)
        self.thread.start()

    def serve(self):
        owner = self

        class Server(paramiko.ServerInterface):
            def get_allowed_auths(self, username):
                return 'publickey'

            def check_auth_publickey(self, username, key):
                if username == 'pi' and key == owner.client:
                    return paramiko.AUTH_SUCCESSFUL
                return paramiko.AUTH_FAILED

            def check_channel_request(self, kind, chanid):
                if kind == 'session':
                    return paramiko.OPEN_SUCCEEDED
                return paramiko.OPEN_FAILED_ADMINISTRATIVELY_PROHIBITED

            def check_channel_exec_request(self, channel, command):
                owner.commands.append(command)
                if command == web.HOLD.encode():
                    owner.bound.set()
                    return True
                return False

            def check_channel_direct_tcpip_request(self, chanid, origin, destination):
                owner.requested.append(destination)
                if destination == ('127.0.0.1', 8091):
                    return paramiko.OPEN_SUCCEEDED
                return paramiko.OPEN_FAILED_ADMINISTRATIVELY_PROHIBITED

        try:
            conn, _ = self.listener.accept()
            with conn, paramiko.Transport(conn) as transport:
                transport.add_server_key(self.key)
                transport.start_server(server=Server())
                channel = transport.accept(3)
                if channel is None or not self.bound.wait(2):
                    return
                channel.sendall(web.READY)
                while not self.stop.is_set() and transport.is_active():
                    direct = transport.accept(0.1)
                    if direct is None:
                        continue
                    with direct:
                        direct.settimeout(2)
                        wire = direct.recv(2048)
                        self.headers.append(wire)
                        direct.sendall(self.response)
        except (EOFError, OSError, paramiko.SSHException):
            pass
        finally:
            self.finished.set()

    def close(self):
        self.stop.set()
        self.listener.close()
        self.thread.join(5)


class WebsiteTests(unittest.TestCase):
    def test_bounded_probe_refuses_redirects_unprotected_and_unrelated_challenges(self):
        for invalid in (b'HTTP/1.1 200 OK\r\n\r\n', PROTECTED.replace(b'CloudStick', b'Other'),
                        PROTECTED.replace(b'401', b'302'), PROTECTED.replace(b'Content-Length', b'Location'),
                        PROTECTED[:24], b'X' * 8192, PROTECTED.replace(b'Content-Length', b'WWW-Authenticate')):
            with patch.object(socket, 'create_connection') as connect:
                conn = connect.return_value.__enter__.return_value
                conn.recv.side_effect = [invalid, b'']
                self.assertFalse(web.password_challenge(23456))
                self.assertNotIn(b'Authorization', conn.sendall.call_args.args[0])

    def test_only_dedicated_command_has_one_fixed_local_route(self):
        device = Device('fixture.invalid')
        folder = tempfile.TemporaryDirectory(prefix='cloudstick-trust-')
        self.addCleanup(folder.cleanup)
        path = os.path.join(folder.name, 'known_hosts')
        args = web.website_arguments(device, path, object(), 23456)
        self.assertEqual(args.count('-L'), 1)
        self.assertEqual(args[args.index('-L') + 1], '127.0.0.1:23456:127.0.0.1:8091')
        self.assertIn('ClearAllForwardings=yes', ssh_arguments(device, path))
        for flag in ('StrictHostKeyChecking=yes', 'GatewayPorts=no', 'ExitOnForwardFailure=yes',
                     'ForwardAgent=no', 'ForwardX11=no', 'IdentityAgent=none', 'NumberOfPasswordPrompts=1'):
            self.assertIn(flag, args)
        for port in (True, 22, '2222', 65536):
            with self.assertRaises(ConnectionBlocked):
                web.website_arguments(device, path, None, port)
        with self.assertRaises(ConnectionBlocked):
            web.website_arguments(device, None, None, 23456)

    def test_cancel_before_launch_never_authenticates(self):
        with tempfile.TemporaryDirectory() as temp:
            routes = routes_at(temp)
            resolver = Mock(return_value=('/synthetic/agent', 1))
            site = web.LocalWebsite(routes, identity_context(routes.registry, routes, 'Fixture', 'local'),
                                    KEY, 'Light', resolver)
            site.close()
            with patch.object(web.subprocess, 'Popen') as launch:
                self.assertFalse(site.start()['ready'])
                self.assertTrue(site.finished.wait(2))
                launch.assert_not_called()
            self.assertFalse(site.address())


@unittest.skipUnless(paramiko and os.environ.get('CLOUDSTICK_ISOLATED_WEBSITE') == '1',
                     'Explicit disposable loopback SSH fixture only')
class WebsiteIntegration(unittest.TestCase):
    def session(self, response=PROTECTED, mismatch=False):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        server = FakePi(response)
        self.addCleanup(server.close)
        agent = DisposableAgent(tmp.name, server.private)
        self.addCleanup(agent.close)
        key = None if mismatch else 'ssh-ed25519 ' + server.key.get_base64()
        routes = routes_at(tmp.name, key=key, port=server.port)
        site = web.LocalWebsite(routes, identity_context(routes.registry, routes, 'Fixture', 'automatic'),
                                KEY, 'Light', agent.resolve)
        self.addCleanup(site.close)
        return site, server

    def test_real_client_opens_only_verified_site_and_closes_listener(self):
        site, server = self.session()
        self.assertTrue(site.start()['ready'], site.result)
        self.assertEqual(site.address(), f'http://127.0.0.1:{site.port}/')
        self.assertTrue(web.password_challenge(site.port))
        self.assertEqual(server.requested, [('127.0.0.1', 8091)] * 2)
        self.assertEqual(server.commands, [web.HOLD.encode()])
        self.assertTrue(all(b'Authorization' not in line for line in server.headers))
        site.close()
        self.assertTrue(site.finished.wait(3))
        self.assertFalse(site.address())
        with self.assertRaises(OSError):
            socket.create_connection(('127.0.0.1', site.port), timeout=1).close()

    def test_wrong_device_never_exposes_link(self):
        site, server = self.session(mismatch=True)
        self.assertFalse(site.start()['ready'])
        self.assertTrue(site.finished.wait(3))
        self.assertFalse(server.requested)
        self.assertFalse(server.commands)

    def test_unprotected_page_stops(self):
        site, server = self.session(b'HTTP/1.1 200 OK\r\nContent-Length: 0\r\n\r\n')
        self.assertFalse(site.start()['ready'])
        self.assertTrue(site.finished.wait(3))
        self.assertEqual(len(server.requested), 1)
        self.assertFalse(site.address())

    def test_interrupted_connection_expires_without_automatic_replay(self):
        site, server = self.session()
        self.assertTrue(site.start()['ready'])
        server.stop.set()
        self.assertTrue(site.finished.wait(4))
        self.assertFalse(site.address())
        self.assertEqual(len(server.commands), 1)
