"""Local synthetic regressions; imports do not start application listeners."""
import base64
import io
import json
import os
import runpy
import tempfile
import unittest
from email.message import Message
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
PAYLOAD = ROOT / 'installer/payload'
WEB = PAYLOAD / 'home/pi/cloudstick-direct-v2/server.py'

class Baseline(unittest.TestCase):
    def test_maintenance_allowlist_and_session(self):
        # Load only definitions; never read real auth state or adopt socket fd 3.
        import ast
        source = PAYLOAD / 'opt/cloudstick-maintenance/server.py'
        tree = ast.parse(source.read_text())
        nodes = [node for node in tree.body if isinstance(node, (ast.Import, ast.ImportFrom, ast.FunctionDef))]
        ns = {}
        exec(compile(ast.Module(body=nodes, type_ignores=[]), str(source), 'exec'), ns)
        ns.update(active_job=None, ALLOWED={'refresh': 'cloudstick-direct-refresh.timer'}, START_ALLOWED={'clock': 'cloudstick-clock.service'}, valid_session=lambda *args, **kw: False)
        self.assertEqual(ns['request']({'action': 'restart', 'service': 'refresh'})[0], 401)
        ns['valid_session'] = lambda *args, **kw: True
        self.assertEqual(ns['request']({'action': 'restart', 'service': 'arbitrary.service'})[0], 400)
        ns['BOOT'] = 'synthetic-boot'
        ns['load_job'] = dict
        saved = []
        ns['save_job'] = saved.append
        code, result, job = ns['request']({'action': 'restart', 'service': 'refresh'})
        self.assertEqual(code, 202)
        self.assertEqual(job['unit'], 'cloudstick-direct-refresh.timer')
        self.assertEqual(result, job)
        self.assertEqual(saved, [job])
        self.assertEqual(job['boot'], 'synthetic-boot')
        self.assertEqual(job['state'], 'pending')

    def test_shared_folder_configuration(self):
        with patch.dict(os.environ, {'CLOUDSTICK_SHARED_FOLDER': 'synthetic'}):
            self.assertEqual(runpy.run_path(str(WEB))['SHARED_FOLDER'], 'synthetic')
        for value in ('../escape', '', '.', 'nested/path', 'back\\slash'):
            with patch.dict(os.environ, {'CLOUDSTICK_SHARED_FOLDER': value}), self.assertRaises(ValueError):
                runpy.run_path(str(WEB))

    def handler(self, namespace, path):
        h = namespace['Handler'].__new__(namespace['Handler'])
        h.path = path
        h.headers = Message()
        h.wfile = io.BytesIO()
        h.rfile = io.BytesIO()
        h.send_error = lambda code, *args: setattr(h, 'code', code)
        h.send_response = lambda code: setattr(h, 'code', code)
        h.send_header = lambda *args: None
        h.end_headers = lambda: None
        return h

    def test_get_retry_has_bounded_failure(self):
        web = runpy.run_path(str(WEB))
        h = self.handler(web, '/')
        with patch('os.open', side_effect=FileNotFoundError), patch('time.monotonic', side_effect=[0, 0, 3]), patch('time.sleep') as sleep:
            h.do_GET()
        self.assertEqual(h.code, 503)
        sleep.assert_called_once_with(0.1)

    def test_get_traversal_and_symlink(self):
        web = runpy.run_path(str(WEB))
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            shared = root / web['SHARED_FOLDER']; shared.mkdir()
            outside = root / 'outside'; outside.write_bytes(b'synthetic')
            (shared / 'link').symlink_to(outside)
            web['Handler'].do_GET.__globals__['MOUNT'] = td
            real_stat = os.stat
            def mounted(path, *args, **kwargs):
                if path == '/mnt': return type('Mount', (), {'st_dev': -1})()
                return real_stat(path, *args, **kwargs)
            with patch('os.stat', side_effect=mounted):
                h = self.handler(web, '/%2e%2e/outside'); h.do_GET(); self.assertEqual(h.code, 403)
                h = self.handler(web, '/link'); h.do_GET(); self.assertEqual(h.code, 503)
                h = self.handler(web, '/outside'); h.do_GET(); self.assertEqual(h.code, 503)

    def test_bulk_remains_without_mount_retry(self):
        web = runpy.run_path(str(WEB))
        import inspect
        self.assertNotIn('mount_time', inspect.getsource(web['Handler'].bulk_download))

    def test_individual_download_failure_integrity(self):
        from contextlib import ExitStack
        from http.client import HTTPResponse, IncompleteRead
        from http.server import BaseHTTPRequestHandler
        web = runpy.run_path(str(WEB))
        data = b'synthetic file content\n' * 7000
        class Socket:
            def makefile(self, *args):
                return io.BytesIO(self.data)
        class FailingSource(io.BytesIO):
            def read(self, size=-1):
                if self.tell():
                    raise OSError('synthetic mid-stream failure')
                return super().read(size)
        with tempfile.TemporaryDirectory() as td:
            shared = Path(td) / web['SHARED_FOLDER']; shared.mkdir()
            (shared / 'fixture.pdf').write_bytes(data)
            (shared / 'fixture.bin').write_bytes(data)
            web['Handler'].do_GET.__globals__['MOUNT'] = td
            real_stat = os.stat
            def mounted(path, *args, **kwargs):
                if path == '/mnt': return type('Mount', (), {'st_dev': -1})()
                return real_stat(path, *args, **kwargs)
            for mode in ('normal', 'binary', 'attachment', 'open', 'dup', 'fdopen', 'read', 'headers'):
                with self.subTest(mode=mode), ExitStack() as stack:
                    h = self.handler(web, '/fixture.pdf' + ('?download=1' if mode == 'attachment' else ''))
                    if mode == 'binary': h.path = '/fixture.bin'
                    h.request_version = 'HTTP/1.1'; h.requestline = 'GET /fixture.pdf HTTP/1.1'
                    h.command = 'GET'; h.close_connection = False
                    h.log_request = h.log_error = lambda *args: None
                    for name in ('send_response', 'send_header', 'end_headers', 'send_error'):
                        setattr(h, name, getattr(BaseHTTPRequestHandler, name).__get__(h))
                    stack.enter_context(patch('os.stat', side_effect=mounted))
                    if mode == 'open': stack.enter_context(patch('os.open', side_effect=PermissionError))
                    if mode == 'dup': stack.enter_context(patch('os.dup', side_effect=OSError))
                    if mode == 'fdopen': stack.enter_context(patch('os.fdopen', side_effect=ValueError))
                    if mode == 'read':
                        def failing_source(fd, *args):
                            os.close(fd)
                            return FailingSource(data)
                        stack.enter_context(patch('os.fdopen', side_effect=failing_source))
                    if mode == 'headers':
                        def partial_headers(h=h):
                            h.wfile.write(b'HTTP/1.0 200 OK\r\n')
                            raise OSError('synthetic header-write failure')
                        h.end_headers = partial_headers
                    h.do_GET()
                    wire = h.wfile.getvalue()
                    if mode == 'headers':
                        self.assertEqual(wire, b'HTTP/1.0 200 OK\r\n')
                        self.assertTrue(h.close_connection)
                        continue
                    sock = Socket(); sock.data = wire
                    response = HTTPResponse(sock); response.begin()
                    if mode in ('open', 'dup', 'fdopen'):
                        self.assertEqual(response.status, 503)
                    else:
                        self.assertEqual(response.status, 200)
                        self.assertEqual(response.getheader('Content-Length'), str(len(data)))
                        self.assertEqual(response.getheader('Content-Type'), 'application/octet-stream' if mode == 'binary' else 'application/pdf')
                        self.assertTrue(response.getheader('Content-Disposition').startswith('attachment' if mode in ('binary', 'attachment') else 'inline'))
                        if mode == 'read':
                            with self.assertRaises(IncompleteRead) as error: response.read()
                            self.assertEqual(error.exception.partial, data[:65536])
                            self.assertTrue(h.close_connection)
                        else:
                            self.assertEqual(response.read(), data)

    def test_auth_missing_and_valid_and_changed_config(self):
        auth = runpy.run_path(str(PAYLOAD / 'opt/cloudstick-guardian/web_auth.py'))['authorized']
        provision = runpy.run_path(str(ROOT / 'installer/provision.py'))
        config, _ = provision['credentials']('fixture', 'synthetic-password-1', 'synthetic-password-2')
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / 'credentials.json'; p.write_text(json.dumps(config))
            auth.__globals__['CREDENTIALS'] = p
            h = self.handler(runpy.run_path(str(WEB)), '/')
            self.assertFalse(auth(h)); self.assertEqual(h.code, 401)
            h.headers['Authorization'] = 'Basic ' + base64.b64encode(b'fixture:synthetic-password-1').decode()
            self.assertTrue(auth(h))
            p.write_text('{}'); self.assertFalse(auth(h))

    def test_probe_status_and_permissions(self):
        tmpfiles = (PAYLOAD / 'etc/tmpfiles.d/cloudstick-direct.conf').read_text()
        self.assertIn('d /var/lib/cloudstick-public-probe 0700 pi pi -', tmpfiles)
        installer = (ROOT / 'installer/provision.py').read_text()
        self.assertIn('os.chown(probe,1000,1000); os.chmod(probe,0o700)', installer)
        g = runpy.run_path(str(PAYLOAD / 'opt/cloudstick-guardian/guardian.py'))['publish_public_probe']
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            private = root / 'private'; private.mkdir(mode=0o700)
            boot = root / 'boot'; boot.write_text('synthetic-boot')
            def location(name):
                return {'/var/lib/cloudstick-public-probe': private, '/proc/sys/kernel/random/boot_id': boot}[name]
            with patch.dict(g.__globals__, Path=location, report=lambda msg: None):
                with patch.dict(g.__globals__, run=lambda *a, **kw: self.fail('Private mode ran a probe')):
                    g()
                skipped = json.loads((private / 'status.json').read_text())
                self.assertTrue(skipped['skipped'])
                self.assertFalse(skipped['ok'])
                self.assertIsNone(skipped['http_code'])
                with patch.dict(g.__globals__, PUBLIC='https://fixture.example.ts.net',
                                run=lambda *args, **kw: (0, '401')):
                    g()
            result = json.loads((private / 'status.json').read_text())
            self.assertTrue(result['ok']); self.assertEqual(result['boot_id'], 'synthetic-boot')
            self.assertEqual((private.stat().st_mode & 0o777), 0o700)
            self.assertEqual(((private / 'status.json').stat().st_mode & 0o777), 0o600)
        source = WEB.read_text()
        self.assertIn('0 <= age <= 360', source)
        self.assertIn('probe["boot_id"] == boot', source)

if __name__ == '__main__': unittest.main(verbosity=2)
