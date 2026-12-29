"""Synthetic requests only: no listeners, diagnostic commands or host reads."""
import ast
import io
import json
import runpy
import tempfile
import unittest
from email.message import Message
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

WEB = Path(__file__).resolve().parents[1] / 'installer/payload/home/pi/cloudstick-direct-v2/server.py'


class DiagnosticsMount(unittest.TestCase):
    def handler(self, path, cls=None):
        ns = runpy.run_path(str(WEB))
        cls = cls or ns['Handler']
        h = cls.__new__(cls)
        h.path = path
        h.server = SimpleNamespace(server_port=8092)
        h.wfile = io.BytesIO()
        h.headers = Message()
        h.send_response = lambda code: setattr(h, 'code', code)
        h.send_error = lambda code, *args: setattr(h, 'code', code)
        h.response_headers = {}
        h.send_header = lambda key, value: h.response_headers.update({key: value})
        h.end_headers = lambda: None
        return h

    def test_diagnostics_without_mount_or_shared_folder(self):
        for failure in (FileNotFoundError, PermissionError, 'shared-missing'):
            with self.subTest(failure=str(failure)):
                h = self.handler('/?cs4=diagnostics')
                def unavailable(path, *args, failure=failure, **kwargs):
                    if failure == 'shared-missing' and path == '/mnt/cloudstick_ro':
                        return 123  # synthetic mounted root; shared-folder open fails
                    raise FileNotFoundError
                effect = unavailable if failure == 'shared-missing' else failure
                with patch('os.open', side_effect=effect) as opened, patch('os.stat', return_value=SimpleNamespace(st_dev=1)), patch('os.fstat', return_value=SimpleNamespace(st_dev=2)), patch('os.close'), patch('time.monotonic', side_effect=[0, 0, 3]), patch('time.sleep'), patch('subprocess.run', return_value=SimpleNamespace(returncode=1, stdout='')) as run, patch('urllib.request.urlopen', side_effect=AssertionError('unexpected HTTP')), patch.object(Path, 'read_text', side_effect=FileNotFoundError):
                    h.do_GET()
                self.assertEqual(h.code, 200)
                opened.assert_not_called()
                self.assertTrue(run.called)
                rows = json.loads(h.wfile.getvalue())
                self.assertEqual(len(rows), 17)
                for row in rows:
                    keys = {'name', 'status', 'ok'}
                    if row['name'] in ('Funnel endpoint', 'Public website'):
                        keys.add('skipped')
                    self.assertEqual(set(row), keys)
                self.assertIn({'name': 'Public website', 'ok': None, 'skipped': True,
                               'status': 'No public address set'}, rows)
                self.assertIn({'name': 'Funnel endpoint', 'ok': False, 'skipped': False,
                               'status': 'Check public sharing settings'}, rows)
                self.assertEqual(h.response_headers['Content-Type'], 'application/json')
                self.assertEqual(h.response_headers['Cache-Control'], 'no-store')
                self.assertEqual(int(h.response_headers['Content-Length']), len(h.wfile.getvalue()))

    def test_configured_site_needs_guardian_evidence(self):
        # Simulate provisioning the public origin without running the installer.
        source = WEB.read_text().replace('"https://cloudstick.invalid"', '"https://fixture.example.ts.net"')
        with tempfile.TemporaryDirectory() as folder:
            fixture = Path(folder) / 'server.py'
            fixture.write_text(source)
            ns = runpy.run_path(str(fixture))
        h = self.handler('/?cs4=diagnostics', ns['Handler'])
        with (patch('os.open', side_effect=AssertionError('unexpected mount access')),
              patch('subprocess.run', return_value=SimpleNamespace(returncode=1, stdout='')),
              patch.object(Path, 'read_text', side_effect=FileNotFoundError)):
            h.do_GET()
        self.assertEqual(h.code, 200)
        self.assertIn({'name': 'Public website', 'ok': False, 'status': 'Guardian probe unavailable'},
                      json.loads(h.wfile.getvalue()))

    def test_other_routes_keep_mount_retry(self):
        for path in ('/', '/fixture.pdf', '/folder?cs4=diagnostics', '/.hidden?cs4=diagnostics', '/?cs4=storage-manager', '/?cs4=other&cs4=diagnostics', '/?other=diagnostics'):
            with self.subTest(path=path):
                h = self.handler(path)
                with patch('os.open', side_effect=FileNotFoundError) as opened, patch('time.monotonic', side_effect=[10, 10, 12]) as monotonic, patch('time.sleep') as sleep, patch('subprocess.run', side_effect=AssertionError('unexpected command')):
                    h.do_GET()
                self.assertEqual(h.code, 503)
                self.assertEqual(opened.call_count, 2)
                self.assertEqual(monotonic.call_count, 3)
                sleep.assert_called_once_with(0.1)

    def test_public_auth_and_maintenance_boundary(self):
        # Extract the actual protected class without executing __main__ servers.
        ns = runpy.run_path(str(WEB))
        tree = ast.parse(WEB.read_text())
        main = next(n for n in tree.body if isinstance(n, ast.If) and isinstance(n.test, ast.Compare))
        node = next(n for n in main.body if isinstance(n, ast.ClassDef) and n.name == 'ProtectedPublicHandler')
        auth = runpy.run_path(str(WEB.parents[3] / 'opt/cloudstick-guardian/web_auth.py'))['authorized']
        ns['auth'] = auth
        exec(compile(ast.Module(body=[node], type_ignores=[]), str(WEB), 'exec'), ns)
        h = self.handler('/?cs4=diagnostics', ns['ProtectedPublicHandler'])
        with patch('os.open', side_effect=FileNotFoundError) as credentials, patch('subprocess.run', side_effect=AssertionError('diagnostics ran')):
            h.do_GET()
        self.assertEqual(credentials.call_count, 1)
        self.assertEqual(str(credentials.call_args.args[0]), '/etc/cloudstick-auth/credentials.json')
        self.assertEqual(h.code, 401)
        ns['auth'] = lambda h: True
        h = self.handler('/api/maintenance', ns['ProtectedPublicHandler'])
        h.do_POST()
        self.assertEqual(h.code, 403)


if __name__ == '__main__':
    unittest.main()
