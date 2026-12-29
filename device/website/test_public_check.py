"""Offline regression checks using the current fresh core inputs."""
import ast
import json
import runpy
import tempfile
import textwrap
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock


PLACEHOLDER = 'https://cloudstick.invalid'
CONFIGURED = 'https://test.example'


class PublicCheck(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        installer = Path(__file__).resolve().parents[2] / 'installer'
        cls.guardian = (installer / 'guardian-r3/payload/opt/cloudstick-guardian/guardian.py').read_text()
        cls.server = (installer / 'payload/home/pi/cloudstick-direct-v2/server.py').read_text()

    def publish(self, origin, rc=0, code='401'):
        with tempfile.TemporaryDirectory() as temp:
            source = self.guardian.replace(PLACEHOLDER, origin).replace('/var/lib/cloudstick-public-probe', temp)
            script = Path(temp) / 'guardian.py'
            script.write_text(source)
            ns = runpy.run_path(str(script))['publish_public_probe'].__globals__
            ns['run'] = Mock(return_value=(rc, code))
            ns['report'] = Mock()
            ns['publish_public_probe']()
            result = json.loads((Path(temp) / 'status.json').read_text())
            self.assertEqual(ns['run'].call_count, int(origin != PLACEHOLDER))
            if origin != PLACEHOLDER:
                self.assertIn(origin + '/', ns['run'].call_args.args)
            return result

    def rows(self, origin, data=None, rc=0, config='No serve config'):
        src = self.server.replace(PLACEHOLDER, origin)
        first = src[src.index('                    address = '):src.index('                    # CLOUDSTICK_V50_DIAGNOSTICS')]
        second = src[src.index('                    # CLOUDSTICK_PUBLIC_PROBE_V2'):src.index('                    data = json.dumps(results)')]
        rows = []

        def read(path, *args):
            if data is None:
                self.fail('Private mode read a stale probe')
            return data['boot_id'] if path.endswith('boot_id') else json.dumps(data)

        def check(name, ok, status):
            rows.append({'name': name, 'ok': ok, 'status': status})

        ns = {'rc': rc, 'config': config, 'results': rows, 'json': json, 'check': check,
              'self': SimpleNamespace(_text=read, _check=lambda: None)}
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'diagnostics.py'
            path.write_text(textwrap.dedent(first + second))
            runpy.run_path(str(path), init_globals=ns)
        return rows

    def test_private(self):
        result = self.publish(PLACEHOLDER)
        self.assertTrue(result['skipped'])
        self.assertFalse(result['ok'])
        self.assertIsNone(result['http_code'])
        self.assertTrue(all(row['skipped'] and row['ok'] is None for row in self.rows(PLACEHOLDER)))

    def test_unexpected_public_access_or_unknown(self):
        for rc, value in [(1, ''), (0, 'Funnel on'), (0, 'unrecognized')]:
            self.assertIs(self.rows(PLACEHOLDER, rc=rc, config=value)[0]['ok'], False)

    def test_configured(self):
        for rc, code, expected in [(0, '401', True), (0, '200', False), (1, '401', False), (1, '000', False)]:
            result = self.publish(CONFIGURED, rc, code)
            rows = self.rows(CONFIGURED, result, config=CONFIGURED + ' (Funnel on)')
            self.assertTrue(rows[0]['ok'])
            self.assertIs(rows[1]['ok'], expected)

    def test_stale(self):
        result = self.publish(CONFIGURED)
        result['checked_monotonic'] = time.monotonic() - 400
        self.assertFalse(self.rows(CONFIGURED, result)[1]['ok'])

    def test_script(self):
        scripts = [node.value for node in ast.parse(self.server).body
                   if isinstance(node, ast.Assign) and len(node.targets) == 1
                   and isinstance(node.targets[0], ast.Name) and node.targets[0].id == 'SCRIPT']
        self.assertEqual(len(scripts), 1)
        js = ast.literal_eval(scripts[0])
        self.assertIn('subset.filter(x=>!x.skipped)', js)
