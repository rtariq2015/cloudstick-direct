"""Exercise bounded dispatch with local socket pairs, no listener or credentials."""
import importlib.util
import socket
import threading
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from test_http_input_deadlines import load


class WebsiteWorkers(unittest.TestCase):
    def setUp(self):
        self.ns = load()

    def server(self, handler, public=True):
        server = self.ns['PublicHTTPServer' if public else 'BoundedHTTPServer'](
            ('127.0.0.1', 0), handler, bind_and_activate=False)
        self.addCleanup(server.server_close)
        return server

    def accept(self, server):
        client, accepted = socket.socketpair()
        self.addCleanup(client.close)
        self.addCleanup(accepted.close)
        client.settimeout(3)
        with patch.object(self.ns['HTTPServer'], 'get_request',
                          return_value=(accepted, ('synthetic', 1))):
            server.process_request(*server.get_request())
        return client

    def test_long_download_does_not_block_second_request(self):
        for public in (True, False):
            with self.subTest(public=public):
                gate = threading.Event()
                self.addCleanup(gate.set)
                started = threading.Event()
                budgets = []

                def serve(request, address, server):
                    if public:
                        budgets.append(server.request_budget)
                    if not started.is_set():
                        started.set()
                        gate.wait(6)
                        if public:
                            budgets.append(server.request_budget)
                    request.sendall(b'answered')

                server = self.server(serve, public)
                slow = self.accept(server)
                self.assertTrue(started.wait(3))
                self.assertEqual(self.accept(server).recv(16), b'answered')
                gate.set()
                self.assertEqual(slow.recv(16), b'answered')
                if public:
                    self.assertIs(budgets[0], budgets[2])
                    self.assertIsNot(budgets[0], budgets[1])

    def test_slots_and_start_failure(self):
        with patch('threading.Thread.start', side_effect=RuntimeError):
            server = self.server(Mock())
            with self.assertRaises(RuntimeError):
                self.accept(server)
        gate = threading.Event()
        self.addCleanup(gate.set)
        server.RequestHandlerClass = lambda *args: gate.wait(6)
        busy = [self.accept(server) for _ in range(3)]
        self.assertEqual(self.accept(server).recv(1), b'')
        gate.set()
        for client in busy:
            self.assertEqual(client.recv(1), b'')
        for _ in range(3):
            self.assertTrue(server._slots.acquire(timeout=3))
        self.assertFalse(server._slots.acquire(blocking=False))

    def test_staging_is_exclusive_and_released_on_error(self):
        handler = self.ns['Handler'].__new__(self.ns['Handler'])
        handler.send_error = Mock()
        handler._bulk_download = Mock(side_effect=OSError)
        with handler._export:
            handler.bulk_download()
            handler.send_error.assert_called_once()
            self.assertEqual(handler.send_error.call_args.args[0], 503)
            handler._bulk_download.assert_not_called()
        with self.assertRaises(OSError):
            handler.bulk_download()
        self.assertFalse(handler._export.locked())

    def test_guardian_requires_an_actual_response(self):
        for base in ('installer', 'installer/guardian-r3'):
            path = Path(__file__).resolve().parents[1] / base / 'payload/opt/cloudstick-guardian/guardian.py'
            spec = importlib.util.spec_from_file_location('guardian', path)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            for code, response, tag in [(0, '401', 'OK'), (0, '200', 'WARNING'),
                                        (28, '000', 'BUSY'), (0, '503', 'BUSY'),
                                        (7, '000', 'UNAVAILABLE')]:
                messages = []
                module.check_auth(lambda *a: (code, response), messages.append)
                self.assertEqual(messages[0].split(':')[0], 'PUBLIC_AUTH_' + tag)
