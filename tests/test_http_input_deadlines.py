"""Deterministic public parse/dispatch tests; no listeners, auth files or devices."""
import ast
import io
import os
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

WEB = Path(__file__).resolve().parents[1] / 'installer/payload/home/pi/cloudstick-direct-v2/server.py'


def load():
    source = Path(os.environ.get('HTTP_INPUT_SOURCE', WEB)).read_text()
    tree = ast.parse(source)
    main = next(n for n in tree.body if isinstance(n, ast.If) and isinstance(n.test, ast.Compare))
    classes = [n for n in main.body if isinstance(n, ast.ClassDef)]
    ns = {'__name__': 'synthetic', 'auth': lambda h: True}
    exec(compile(ast.Module(body=[n for n in tree.body if n is not main], type_ignores=[]), str(WEB), 'exec'), ns)
    exec(compile(ast.Module(body=classes, type_ignores=[]), str(WEB), 'exec'), ns)
    return ns


class Raw(io.RawIOBase):
    def __init__(self, sock):
        self.sock = sock
        self.closes = 0
    def readable(self):
        return True
    def readinto(self, b):
        if not self.sock.chunks:
            return 0
        delay, data = self.sock.chunks.pop(0)
        if delay >= self.sock.timeout:
            self.sock.clock[0] += self.sock.timeout
            raise TimeoutError('synthetic socket timeout')
        self.sock.clock[0] += delay
        n = min(len(b), len(data))
        b[:n] = data[:n]
        if n < len(data):
            self.sock.chunks.insert(0, (0, data[n:]))
        return n
    def close(self):
        if not self.closed:
            self.closes += 1
        super().close()


class Socket:
    def __init__(self, chunks, clock):
        self.chunks = list(chunks)
        self.clock = clock
        self.timeout = None
        self.output = bytearray()
        self.raw = Raw(self)
    def settimeout(self, value):
        self.timeout = value
    def gettimeout(self):
        return self.timeout
    def makefile(self, mode, buffering=-1):
        assert mode == 'rb'
        return self.raw if buffering == 0 else io.BufferedReader(self.raw)
    def sendall(self, data):
        self.output.extend(data)


class InputDeadlines(unittest.TestCase):
    def setUp(self):
        self.ns = load()
        self.clock = [0.0]
        self.timer = patch.object(self.ns['time'], 'monotonic', side_effect=lambda: self.clock[0])
        self.timer.start()
        self.addCleanup(self.timer.stop)

    def request(self, chunks, method=None):
        sock = Socket(chunks, self.clock)
        cls = self.ns['ProtectedPublicHandler']
        h = cls.__new__(cls)
        h.request = sock
        h.client_address = ('synthetic', 1)
        h.server = SimpleNamespace(server_port=8091, request_budget=self.ns["RequestBudget"]())
        h.setup()
        self.addCleanup(h.finish)
        if method:
            h.do_GET = lambda: method(h)
        h.handle_one_request()
        return h, sock

    def assert_idle(self, h, sock):
        self.assertEqual(sock.timeout, 15)
        if hasattr(h, '_input'):
            self.assertIsNone(h._input.deadline)

    def test_slow_requestline(self):
        h, sock = self.request([(6, b'HEAD '), (6, b'/ '), (6, b'HTTP/1.0\r\n\r\n')])
        self.assertTrue(h.close_connection)
        self.assertEqual(sock.output, b'')
        self.assertLessEqual(self.clock[0], 15)
        self.assert_idle(h, sock)

    def test_slow_headers_share_requestline_clock(self):
        h, sock = self.request([(6, b'HEAD / HTTP/1.0\r\n'), (6, b'Host: test\r\n'), (6, b'\r\n')])
        self.assertEqual(sock.output, b'')
        self.assertLessEqual(self.clock[0], 15)
        self.assert_idle(h, sock)

    def test_exact_boundary(self):
        h, sock = self.request([(7, b'HEAD / HTTP/1.0\r\n'), (8, b'\r\n')])
        self.assertEqual(sock.output, b'')
        self.assertEqual(self.clock[0], 15)
        self.assert_idle(h, sock)

    def bulk(self, body, chunks=None, length=None):
        headers = (b'POST /api/bulk-download HTTP/1.0\r\nOrigin: https://cloudstick.invalid\r\n'
                   b'Content-Type: application/x-www-form-urlencoded\r\nContent-Length: ' +
                   str(len(body) if length is None else length).encode() + b'\r\n\r\n')
        return self.request([(0, headers)] + (chunks if chunks is not None else [(0, body)]))

    def test_slow_body(self):
        h, sock = self.bulk(b'path=bad', [(6, b'pa'), (6, b'th='), (6, b'bad')])
        self.assertTrue(h.close_connection)
        self.assertIn(b' 503 ', sock.output)
        self.assertEqual(sock.output.count(b'HTTP/1.0'), 1)
        self.assertLessEqual(self.clock[0], 15)
        self.assert_idle(h, sock)

    def test_body_normal_and_early_eof_and_oversize(self):
        for body, length, code in [(b'path=bad', None, 409), (b'pa', 8, 409), (b'', 65537, 409)]:
            with self.subTest(length=length):
                h, sock = self.bulk(body, length=length)
                self.assertIn((' %s ' % code).encode(), sock.output)
                self.assert_idle(h, sock)

    def test_prefetched_body_survives_long_auth(self):
        def auth(h):
            self.assert_idle(h, h.connection)
            self.clock[0] += 100
            return True
        self.ns['auth'] = auth
        data = (b'POST /api/bulk-download HTTP/1.0\r\nOrigin: https://cloudstick.invalid\r\n'
                b'Content-Type: application/x-www-form-urlencoded\r\nContent-Length: 8\r\n\r\npath=bad')
        h, sock = self.request([(1, data)])
        self.assertIn(b' 409 ', sock.output)
        self.assert_idle(h, sock)

    def test_total_expiry_in_handler_prevents_response(self):
        def auth(h):
            self.assert_idle(h, h.connection)
            self.clock[0] += 100
            return True
        self.ns['auth'] = auth
        def work(h):
            self.assert_idle(h, h.connection)
            self.clock[0] += 1000  # modeled file/search/ZIP/diagnostics work
            h.send_response(200)
            h.end_headers()
            self.clock[0] += 1000
            h.wfile.write(b'synthetic response')
        with patch.object(self.ns['Handler'], 'do_GET', work):
            h, sock = self.request([(1, b'GET / HTTP/1.0\r\n\r\n')])
        self.assertEqual(sock.output, b'')
        self.assertTrue(h.close_connection)
        self.assert_idle(h, sock)

    def test_body_disarmed_before_processing(self):
        def parse(*args, **kwargs):
            self.clock[0] += 100
            self.assertEqual(current[0].connection.gettimeout(), 15)
            if hasattr(current[0], '_input'):
                self.assertIsNone(current[0]._input.deadline)
            raise ValueError('synthetic invalid selection')
        current = []
        self.ns['auth'] = lambda h: current.append(h) or True
        with patch.dict(self.ns, parse_qs=parse):
            h, sock = self.bulk(b'path=bad')
        self.assertIn(b' 503 ', sock.output)
        self.assert_idle(h, sock)

    def test_next_request_fresh_window(self):
        h, sock = self.request([(10, b'HEAD / HTTP/1.1\r\n\r\n')])
        self.clock[0] += 100
        sock.chunks.append((10, b'HEAD / HTTP/1.1\r\n\r\n'))
        h.handle_one_request()
        self.assertEqual(sock.output.count(b' 405 '), 1)
        fresh, next_sock = self.request([(10, b'HEAD / HTTP/1.1\r\n\r\n')])
        self.assertEqual(next_sock.output.count(b' 405 '), 1)
        self.assertIsNot(h._budget, fresh._budget)
        self.assert_idle(h, sock)

    def test_parser_failure_eof_and_cleanup(self):
        for data in (b'', b'bad request syntax here\r\n', b'GET / HTTP/9.9\r\n\r\n'):
            h, sock = self.request([(0, data)])
            self.assert_idle(h, sock)
            h.finish()
            self.assertTrue(sock.raw.closed)
            self.assertEqual(sock.raw.closes, 1)

    def test_auth_rejection_and_remote_maintenance(self):
        self.ns['auth'] = lambda h: False
        h, sock = self.request([(0, b'POST /api/bulk-download HTTP/1.0\r\n\r\n')])
        self.assertEqual(sock.output, b'')
        self.ns['auth'] = lambda h: True
        h, sock = self.request([(0, b'POST /api/maintenance HTTP/1.0\r\n\r\n')])
        self.assertIn(b' 403 ', sock.output)
        self.assert_idle(h, sock)

    def test_valid_bulk_zip_response_and_fresh_body_window(self):
        import stat
        info = SimpleNamespace(st_mode=stat.S_IFREG, st_size=4,
                               st_mtime_ns=1, st_ctime_ns=1)
        def auth(h):
            self.assert_idle(h, h.connection)
            self.clock[0] += 100
            return True
        self.ns['auth'] = auth
        body = b'path=%2Ffile.txt'
        with patch('os.open', side_effect=[10, 11, 12]), patch('os.close'), patch('os.dup', return_value=13), patch('os.fdopen', return_value=io.BytesIO(b'data')), patch('os.stat', return_value=SimpleNamespace(st_dev=1)), patch('os.fstat', side_effect=[SimpleNamespace(st_dev=2), info, info]), patch('shutil.disk_usage', return_value=SimpleNamespace(free=2**30)), patch('tempfile.TemporaryFile', return_value=io.BytesIO()):
            h, sock = self.bulk(body, [(10, body)])
        self.assertIn(b' 200 ', sock.output)
        self.assertIn(b'application/zip', sock.output)
        self.assertIn(b'file.txt', sock.output)
        self.assert_idle(h, sock)

    def test_ordinary_read_exception_cleanup(self):
        sock = Socket([], self.clock)
        cls = self.ns['ProtectedPublicHandler']
        h = cls.__new__(cls)
        h.request = sock
        h.client_address = ('synthetic', 1)
        h.server = SimpleNamespace(server_port=8091, request_budget=self.ns["RequestBudget"]())
        h.setup()
        with patch.object(sock.raw, 'readinto', side_effect=OSError('synthetic read failure')):
            try:
                with self.assertRaises(OSError):
                    h.handle_one_request()
            finally:
                h.finish()
        self.assert_idle(h, sock)
        self.assertEqual(sock.raw.closes, 1)

    def test_local_reader_unchanged(self):
        cls = self.ns['LocalControlHandler']
        h = cls.__new__(cls)
        h.request = Socket([], self.clock)
        h.setup()
        self.assertFalse(hasattr(h, '_input'))
        self.assertIsInstance(h.rfile, io.BufferedReader)
        h.finish()


if __name__ == '__main__':
    unittest.main()
