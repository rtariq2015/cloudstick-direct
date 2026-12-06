"""Virtual clocks, owned synthetic files and finite fake children; no listeners."""
import base64
import io
import json
import os
from pathlib import Path
import runpy
import stat
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from contextlib import contextmanager, ExitStack

from test_http_input_deadlines import load, Socket


class CooperativeDeadline(unittest.TestCase):
    def setUp(self):
        self.ns = load()
        self.clock = [0.0]
        timer = patch.object(self.ns['time'], 'monotonic', side_effect=lambda: self.clock[0])
        timer.start()
        self.addCleanup(timer.stop)

    def handler(self):
        cls = self.ns['ProtectedPublicHandler']
        h = cls.__new__(cls)
        h.server = SimpleNamespace(server_port=8091, request_budget=self.ns['RequestBudget']())
        h.request = Socket([], self.clock)
        h.client_address = ('synthetic', 1)
        h.setup()
        h.requestline = "GET / HTTP/1.0"
        h.request_version = "HTTP/1.0"
        h.command = "GET"
        self.addCleanup(h.finish)
        return h

    def request(self, data=b'GET / HTTP/1.0\r\n\r\n', work=None):
        h = self.handler()
        h.request.chunks.append((0, data))
        if work:
            h.do_GET = lambda: work(h)
        h.handle_one_request()
        return h

    def test_cumulative_progress_original_reproduction(self):
        # Original input-only implementation writes all 61 chunks over 610s.
        def work(h):
            h.send_response(200)
            h.end_headers()
            for _ in range(61):
                self.clock[0] += 10
                h.wfile.write(b'x')
        h = self.request(work=work)
        body = bytes(h.request.output).split(b'\r\n\r\n')[1]
        self.assertEqual(len(body), 59)
        self.assertEqual(self.clock[0], 600)
        self.assertTrue(h.close_connection)

    def test_accept_admission_precedes_handler_setup(self):
        sock = object()
        server = self.ns['PublicHTTPServer'].__new__(self.ns['PublicHTTPServer'])
        with patch.object(self.ns['HTTPServer'], 'get_request', return_value=(sock, ('synthetic', 1))):
            self.assertIs(server.get_request()[0], sock)
        self.clock[0] = 599
        self.assertEqual(server.request_budget.remaining(), 1)
        self.clock[0] = 600
        with self.assertRaises(self.ns['DeadlineExpired']):
            server.request_budget.remaining()

    def test_total_clips_slow_headers(self):
        h = self.handler()
        self.clock[0] = 590
        h.request.chunks = [(6, b'HEAD / HTTP/1.0\r\n'), (6, b'\r\n')]
        h.handle_one_request()
        self.assertEqual(self.clock[0], 600)
        self.assertEqual(h.request.output, b'')

    def test_buffered_body_expiry_after_auth(self):
        def auth(h):
            self.clock[0] = 600
            return True
        self.ns['auth'] = auth
        h = self.request(b'POST /api/bulk-download HTTP/1.0\r\nContent-Length: 8\r\n\r\npath=bad')
        self.assertEqual(h.request.output, b'')

    def test_body_total_is_not_reset(self):
        h = self.handler()
        self.clock[0] = 590
        h.request.chunks = [(6, b'pa'), (6, b'th=x')]
        with self.assertRaises((self.ns['DeadlineExpired'], TimeoutError)):
            h._read_bulk_body(6)
        self.assertEqual(self.clock[0], 600)

    def test_output_chunks_and_remaining_timeout(self):
        h = self.handler()
        sizes = []
        def send(data):
            sizes.append(len(data))
            self.assertLessEqual(h.request.timeout, 15)
            self.clock[0] += 1
        h.request.sendall = send
        h.wfile.write(b'x' * 150000)
        self.assertEqual(sizes, [65536, 65536, 18928])

    def test_output_expiry_during_write_stops_next_chunk(self):
        h = self.handler()
        sizes = []
        def send(data):
            sizes.append(len(data))
            self.clock[0] = 600
        h.request.sendall = send
        with self.assertRaises(self.ns['DeadlineExpired']):
            h.wfile.write(b'x' * 150000)
        self.assertEqual(sizes, [65536])

    def test_no_second_error_after_headers(self):
        def work(h):
            h.send_response(200)
            h.end_headers()
            h.send_error(503)
        h = self.request(work=work)
        self.assertEqual(h.request.output.count(b'HTTP/1.0'), 1)
        self.assertNotIn(b'503', h.request.output)

    def test_expiry_during_headers_has_no_error_body(self):
        h = self.handler()
        def send(data):
            h.request.output.extend(data[:12])
            self.clock[0] = 600
        h.request.sendall = send
        h.request.chunks = [(0, b'HEAD / HTTP/1.0\r\n\r\n')]
        h.handle_one_request()
        self.assertEqual(len(h.request.output), 12)
        self.assertTrue(h.close_connection)

    def test_unsupported_and_parser_errors_are_wrapped(self):
        for data in (b'PUT / HTTP/1.0\r\n\r\n', b'bad request syntax here\r\n'):
            with self.subTest(data=data):
                h = self.request(data)
                self.assertTrue(h.request.output)
                self.assertLessEqual(h.request.output.count(b'HTTP/1.0'), 1)
                self.assertTrue(h.close_connection)

    def test_cleanup_after_total_expiry_close_once(self):
        h = self.handler()
        self.clock[0] = 600
        h.request.chunks = [(0, b'HEAD / HTTP/1.0\r\n\r\n')]
        h.handle_one_request()
        h.finish()
        h.finish()
        self.assertEqual(h.request.raw.closes, 1)

    def test_fresh_connection_only(self):
        h = self.request(b'HEAD / HTTP/1.1\r\n\r\n')
        self.clock[0] = 600
        h.handle_one_request()
        self.assertEqual(h.request.output.count(b'HTTP/1.0'), 1)
        fresh = self.request(b'HEAD / HTTP/1.1\r\n\r\n')
        self.assertEqual(fresh._budget.remaining(), 600)
        self.assertEqual(fresh.request.output.count(b' 405 '), 1)

    def test_hidden_listing_limit_is_not_partial_success(self):
        h = self.handler()
        class Entries:
            closed = False
            def __enter__(self): return iter(SimpleNamespace(name='.hidden') for _ in range(2001))
            def __exit__(self, *args): self.closed = True
        entries = Entries()
        with patch('os.scandir', return_value=entries):
            with self.assertRaisesRegex(ValueError, 'Listing'):
                h._listing_names(123)
        self.assertTrue(entries.closed)

    def test_search_hidden_entries_have_work_limit(self):
        h = self.handler()
        entries = unittest.mock.MagicMock()
        entries.__enter__.return_value = iter(SimpleNamespace(name='.hidden') for _ in range(10000))
        with patch('os.scandir', return_value=entries):
            result = h._search(123, 'recent', '')
        self.assertEqual(result, {'files': [], 'limited': True})
        entries.__exit__.assert_called_once()

    def test_search_directory_only_deadline_and_close(self):
        h = self.handler()
        entries = unittest.mock.MagicMock()
        def stream():
            for _ in range(3):
                self.clock[0] += 1
                yield SimpleNamespace(name='.hidden')
        entries.__enter__.return_value = stream()
        with patch('os.scandir', return_value=entries):
            self.assertTrue(h._search(123, 'search', '')['limited'])
        entries.__exit__.assert_called_once()

    def test_search_owned_child_on_total_expiry(self):
        h = self.handler()
        entry = SimpleNamespace(name='folder', stat=lambda **kw: SimpleNamespace(st_mode=stat.S_IFDIR))
        entries = unittest.mock.MagicMock()
        entries.__enter__.return_value = iter([entry])
        def opened(*args, **kwargs):
            self.clock[0] = 600
            return 99
        with patch('os.scandir', return_value=entries), patch('os.open', side_effect=opened), patch('os.close') as closed:
            with self.assertRaises(self.ns['DeadlineExpired']):
                h._search(123, 'recent', '')
        closed.assert_called_once_with(99)
        entries.__exit__.assert_called_once()

    def test_status_and_scalar_limits(self):
        h = self.handler()
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / 'synthetic'
            for limit in (4096, 65536):
                path.write_bytes(b'x' * limit)
                self.assertEqual(len(h._text(path, limit)), limit)
                path.write_bytes(b'x' * (limit + 1))
                with self.assertRaises(ValueError): h._text(path, limit)

    def child(self, output=b'', advance=0, timeout=False):
        child = unittest.mock.MagicMock()
        child.__enter__.return_value = child
        child.returncode = 0
        child.poll.return_value = None if timeout else 0
        def create(*args, **kwargs):
            kwargs['stdout'].write(output)
            self.clock[0] += advance
            return child
        if timeout:
            child.wait.side_effect = [self.ns['subprocess'].TimeoutExpired('synthetic', 1), 0]
        return child, create

    def test_command_processing_limits(self):
        h = self.handler()
        for limit in (65536, 1024 * 1024):
            child, create = self.child(b'x' * (limit + 1))
            with patch('subprocess.Popen', side_effect=create):
                with self.assertRaises(ValueError): h._command(['synthetic'], 3, limit)
            child.__exit__.assert_called_once()

    def test_child_timeout_kills_and_reaps(self):
        h = self.handler()
        child, create = self.child(timeout=True)
        with patch('subprocess.Popen', side_effect=create):
            with self.assertRaises(self.ns['subprocess'].TimeoutExpired):
                h._command(['synthetic'], 3, 65536)
        child.kill.assert_called_once()
        self.assertEqual(child.wait.call_count, 2)
        child.__exit__.assert_called_once()

    def test_child_owned_before_post_creation_expiry(self):
        h = self.handler()
        child, create = self.child(advance=600)
        child.poll.return_value = None
        with patch('subprocess.Popen', side_effect=create):
            with self.assertRaises(self.ns['DeadlineExpired']):
                h._command(['synthetic'], 90, 1024 * 1024)
        child.kill.assert_called_once()
        child.wait.assert_called_once_with()

    def test_command_timeout_clipped_after_creation(self):
        h = self.handler()
        child, create = self.child(b'ok', advance=599)
        with patch('subprocess.Popen', side_effect=create):
            self.assertEqual(h._command(['synthetic'], 90, 65536).stdout, 'ok')
        self.assertEqual(child.wait.call_args_list[0].kwargs, {'timeout': 1})

    def auth_fixture(self):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        path = Path(root.name) / 'synthetic.json'
        auth = runpy.run_path(str(Path(self.ns['__file__']).parents[3] / 'opt/cloudstick-guardian/web_auth.py'))['authorized'] if '__file__' in self.ns else None
        if auth is None:
            from test_http_input_deadlines import WEB
            auth = runpy.run_path(str(WEB.parents[3] / 'opt/cloudstick-guardian/web_auth.py'))['authorized']
        config = {'username': 'fixture', 'iterations': 600000, 'salt': 'ab' * 16, 'password_hash': 'cd' * 32}
        path.write_text(json.dumps(config))
        auth.__globals__['CREDENTIALS'] = path
        h = self.handler()
        from email.message import Message
        h.headers = Message()
        h.headers['Authorization'] = 'Basic ' + base64.b64encode(b'fixture:synthetic').decode()
        return auth, path, h, config

    def test_oversize_credentials_fail_closed(self):
        auth, path, h, config = self.auth_fixture()
        path.write_bytes(b'x' * 16385)
        with patch('hashlib.pbkdf2_hmac', side_effect=AssertionError('must not hash')):
            self.assertFalse(auth(h))
        self.assertIn(b' 401 ', h.request.output)

    def test_nonregular_credentials_fail_closed(self):
        auth, path, h, config = self.auth_fixture()
        with patch('os.fstat', return_value=SimpleNamespace(st_mode=stat.S_IFIFO)):
            self.assertFalse(auth(h))

    def test_config_types_and_hex_bounds(self):
        auth, path, h, config = self.auth_fixture()
        for field, value in [('iterations', '600000'), ('username', []), ('salt', 'aa' * 65), ('salt', 'zz'), ('password_hash', 'a' * 65)]:
            with self.subTest(field=field, value=value):
                path.write_text(json.dumps(dict(config, **{field: value})))
                h._response_started = False
                with patch('hashlib.pbkdf2_hmac', side_effect=AssertionError('invalid config')):
                    self.assertFalse(auth(h))

    def test_authorization_limit_before_hash_or_decode(self):
        auth, path, h, config = self.auth_fixture()
        h.headers.replace_header('Authorization', 'Basic ' + 'x' * 2048)
        real_hash = auth.__globals__['hashlib'].sha256
        sizes = []
        def hashed(data):
            sizes.append(len(data))
            return real_hash(data)
        with patch('hashlib.sha256', side_effect=hashed), patch('base64.b64decode', side_effect=AssertionError('oversize')):
            self.assertFalse(auth(h))
        self.assertLess(max(sizes), 2048)

    def test_late_pbkdf_does_not_publish_cache(self):
        auth, path, h, config = self.auth_fixture()
        def pbkdf(*args):
            self.assertEqual(args[0], 'sha256')
            self.assertEqual(args[3], 600000)
            self.clock[0] = 600
            return bytes.fromhex(config['password_hash'])
        with patch('hashlib.pbkdf2_hmac', side_effect=pbkdf):
            with self.assertRaises(self.ns['DeadlineExpired']): auth(h)
        self.assertIsNone(auth.__globals__['verified_key'])
        self.assertEqual(auth.__globals__['failures'], 0)
        self.assertEqual(h.request.output, b'')

    def test_auth_cache_invalidation_lifetime_and_lockout(self):
        auth, path, h, config = self.auth_fixture()
        with patch('hashlib.pbkdf2_hmac', return_value=bytes.fromhex(config['password_hash'])) as pbkdf:
            self.assertTrue(auth(h))
            self.clock[0] = 299
            self.assertTrue(auth(h))
            self.assertEqual(pbkdf.call_count, 1)
            self.clock[0] = 300
            self.assertTrue(auth(h))
            self.assertEqual(pbkdf.call_count, 2)
            path.write_text(json.dumps(dict(config, username='changed')))
            for _ in range(5):
                h._response_started = False
                self.assertFalse(auth(h))
            h._response_started = False
            self.assertFalse(auth(h))
            self.assertIn(b' 429 ', h.request.output)
        self.assertGreater(auth.__globals__['blocked_until'], 300)

    @contextmanager
    def filesystem(self, data=b'x' * 70000):
        with tempfile.TemporaryDirectory() as td, ExitStack() as stack:
            shared = Path(td) / self.ns['SHARED_FOLDER']
            shared.mkdir()
            (shared / 'file').write_bytes(data)
            self.ns['MOUNT'] = td
            real_stat = os.stat
            stack.enter_context(patch('os.stat', side_effect=lambda p, *a, **kw:
                SimpleNamespace(st_dev=-1) if p == '/mnt' else real_stat(p, *a, **kw)))
            stack.enter_context(patch('time.sleep', return_value=None))
            yield shared

    def test_path_component_cap_before_filesystem(self):
        with patch('os.open', side_effect=AssertionError('over-limit path must not open')):
            h = self.request(b'GET /' + b'/'.join([b'x'] * 129) + b' HTTP/1.0\r\n\r\n')
        self.assertIn(b' 414 ', h.request.output)

    def test_listing_cap_is_http_failure(self):
        with self.filesystem() as shared:
            entries = unittest.mock.MagicMock()
            entries.__enter__.return_value = iter(SimpleNamespace(name='.hidden') for _ in range(2001))
            with patch('os.scandir', return_value=entries):
                h = self.request()
        self.assertIn(b' 503 ', h.request.output)
        self.assertNotIn(b' 200 ', h.request.output)

    def test_html_cap_before_success_headers(self):
        with self.filesystem(), patch.dict(self.ns, SCRIPT='x' * (8 * 1024 * 1024)):
            h = self.request()
        self.assertIn(b' 503 ', h.request.output)
        self.assertNotIn(b' 200 ', h.request.output)

    def test_individual_expiry_withholds_final_chunk_and_closes_source(self):
        handles = []
        real_fdopen = os.fdopen
        def opened(fd, *args):
            source = real_fdopen(fd, *args)
            handles.append(source)
            read = source.read
            def fetch(n=-1):
                data = read(n)
                if source.tell() > 65536:
                    self.clock[0] = 600
                return data
            source.read = fetch
            return source
        with self.filesystem(), patch('os.fdopen', side_effect=opened):
            h = self.request(b'GET /file HTTP/1.0\r\n\r\n')
        wire = bytes(h.request.output)
        self.assertEqual(len(wire.split(b'\r\n\r\n')[1]), 65536)
        self.assertEqual(wire.count(b'HTTP/1.0'), 1)
        self.assertTrue(all(source.closed for source in handles))
        self.assertTrue(h.close_connection)

    def bulk_request(self):
        body = b'path=%2Ffile'
        return self.request(b'POST /api/bulk-download HTTP/1.0\r\n'
            b'Origin: https://cloudstick.invalid\r\n'
            b'Content-Type: application/x-www-form-urlencoded\r\n'
            b'Content-Length: ' + str(len(body)).encode() + b'\r\n\r\n' + body)

    def test_zip_preparation_and_crc_expiry_close_staging(self):
        import zipfile
        for phase in ('preparation', 'crc'):
            with self.subTest(phase=phase), self.filesystem(), ExitStack() as stack:
                self.clock[0] = 0
                staged = []
                real_temp, real_fdopen = tempfile.TemporaryFile, os.fdopen
                def temporary(*a, **kw):
                    source = real_temp()
                    staged.append(source)
                    return source
                stack.enter_context(patch('tempfile.TemporaryFile', side_effect=temporary))
                stack.enter_context(patch('shutil.disk_usage', return_value=SimpleNamespace(free=10**9)))
                if phase == 'preparation':
                    def opened(fd, *a):
                        source = real_fdopen(fd, *a)
                        read = source.read
                        def fetch(n=-1):
                            result = read(n)
                            self.clock[0] = 600
                            return result
                        source.read = fetch
                        return source
                    stack.enter_context(patch('os.fdopen', side_effect=opened))
                else:
                    read = zipfile.ZipExtFile.read
                    def fetch(source, n=-1):
                        result = read(source, n)
                        self.clock[0] = 600
                        return result
                    stack.enter_context(patch.object(zipfile.ZipExtFile, 'read', fetch))
                h = self.bulk_request()
                self.assertEqual(h.request.output, b'')
                self.assertTrue(staged)
                self.assertTrue(all(source.closed for source in staged))

    def test_zip_finalization_expiry_sends_no_success(self):
        import zipfile
        close = zipfile.ZipFile.close
        def finalize(archive):
            was_open = archive.fp is not None
            result = close(archive)
            if was_open and archive.mode == 'w':
                self.clock[0] = 600
            return result
        with self.filesystem(), patch.object(zipfile.ZipFile, 'close', finalize), patch('shutil.disk_usage', return_value=SimpleNamespace(free=10**9)):
            h = self.bulk_request()
        self.assertEqual(h.request.output, b'')

    def test_zip_stream_expiry_cannot_complete_advertised_length(self):
        with self.filesystem(), patch('shutil.disk_usage', return_value=SimpleNamespace(free=10**9)):
            h = self.handler()
            sent = []
            def send(data):
                h.request.output.extend(data)
                sent.append(len(data))
                if len(sent) == 2: self.clock[0] = 600
            h.request.sendall = send
            body = b'path=%2Ffile'
            h.request.chunks = [(0, b'POST /api/bulk-download HTTP/1.0\r\nOrigin: https://cloudstick.invalid\r\nContent-Type: application/x-www-form-urlencoded\r\nContent-Length: 12\r\n\r\n' + body)]
            h.handle_one_request()
        wire = bytes(h.request.output)
        self.assertEqual(wire.count(b'HTTP/1.0'), 1)
        self.assertEqual(len(wire.split(b'\r\n\r\n')[1]), 65536)
        self.assertTrue(h.close_connection)

    def test_setup_expiry_is_silent_and_server_returns(self):
        server = self.ns['PublicHTTPServer'].__new__(self.ns['PublicHTTPServer'])
        with patch.object(self.ns['HTTPServer'], 'finish_request', side_effect=self.ns['DeadlineExpired']):
            server.finish_request(object(), ('synthetic', 1))

    def test_credential_fdopen_failure_closes_fd_once(self):
        auth, path, h, config = self.auth_fixture()
        with patch('os.open', return_value=99), patch('os.fdopen', side_effect=ValueError), patch('os.close') as closed:
            self.assertFalse(auth(h))
        closed.assert_called_once_with(99)

    def test_diagnostic_expiry_propagates_without_response(self):
        def expired(*args):
            self.clock[0] = 600
            raise self.ns['DeadlineExpired']()
        with patch.object(self.ns['Handler'], '_command', side_effect=expired), patch('os.open', side_effect=AssertionError('diagnostics must bypass USB')):
            h = self.request(b'GET /?cs4=diagnostics HTTP/1.0\r\n\r\n')
        self.assertEqual(h.request.output, b'')

    def test_storage_expiry_not_masked_by_broad_exception(self):
        def expired(*args):
            self.clock[0] = 600
            raise self.ns['DeadlineExpired']()
        with self.filesystem(), patch.object(self.ns['Handler'], '_command', side_effect=expired):
            h = self.request(b'GET /?cs4=storage-manager HTTP/1.0\r\n\r\n')
        self.assertEqual(h.request.output, b'')

    def test_command_disk_full_failure_releases_owned_output(self):
        h = self.handler()
        output = io.BytesIO()
        with patch('tempfile.TemporaryFile', return_value=output), patch('subprocess.Popen', side_effect=OSError('synthetic disk full')):
            with self.assertRaises(OSError): h._command(['synthetic'], 3, 65536)
        self.assertTrue(output.closed)


if __name__ == '__main__':
    unittest.main()
