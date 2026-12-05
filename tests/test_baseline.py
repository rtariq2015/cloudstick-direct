"""Local synthetic regressions; imports do not start application listeners."""
import base64
import io
import json
import os
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import patch
from email.message import Message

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
        ns.update(ALLOWED={'refresh': 'cloudstick-direct-refresh.timer'}, START_ALLOWED={'clock': 'cloudstick-clock.service'}, valid_session=lambda *args, **kw: False)
        self.assertEqual(ns['request']({'action': 'restart', 'service': 'refresh'})[0], 401)
        ns['valid_session'] = lambda *args, **kw: True
        self.assertEqual(ns['request']({'action': 'restart', 'service': 'arbitrary.service'})[0], 400)
        ns['read_state'] = lambda *args: {}
        saved = []
        ns['save_state'] = lambda *args: saved.append(args)
        code, result, job = ns['request']({'action': 'restart', 'service': 'refresh'})
        self.assertEqual(code, 202)
        self.assertEqual(job['unit'], 'cloudstick-direct-refresh.timer')
        self.assertTrue(saved)

    def test_shared_folder_configuration(self):
        with patch.dict(os.environ, {'CLOUDSTICK_SHARED_FOLDER': 'synthetic'}):
            self.assertEqual(runpy.run_path(str(WEB))['SHARED_FOLDER'], 'synthetic')
        for value in ('../escape', '', '.', 'nested/path', 'back\\slash'):
            with patch.dict(os.environ, {'CLOUDSTICK_SHARED_FOLDER': value}):
                with self.assertRaises(ValueError): runpy.run_path(str(WEB))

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
            with patch.dict(g.__globals__, Path=location, run=lambda *args, **kw: (0, '401'), report=lambda msg: None):
                g()
            result = json.loads((private / 'status.json').read_text())
            self.assertTrue(result['ok']); self.assertEqual(result['boot_id'], 'synthetic-boot')
            self.assertEqual((private.stat().st_mode & 0o777), 0o700)
            self.assertEqual(((private / 'status.json').stat().st_mode & 0o777), 0o600)
        source = WEB.read_text()
        self.assertIn('0 <= age <= 360', source)
        self.assertIn('probe["boot_id"] == boot', source)

if __name__ == '__main__': unittest.main(verbosity=2)
