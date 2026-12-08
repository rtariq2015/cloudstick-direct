"""Exact state-root-only source and integrity contracts; no device/native access."""
import ast
import hashlib
import json
from pathlib import Path
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = 'installer/payload/opt/cloudstick-maintenance/server.py'
UNIT = 'installer/payload/etc/systemd/system/cloudstick-maintenance.service'
ACCEPTED = '39a960afa003217c92f02268a0bb48366cae9b0e'


def original(path, commit=ACCEPTED):
    return subprocess.check_output(['git', 'show', f'{commit}:{path}'], cwd=ROOT)


class Isolation(unittest.TestCase):
    def test_only_four_state_constants_changed(self):
        before = ast.parse(original(SOURCE))
        after = ast.parse((ROOT / SOURCE).read_bytes())
        expected = {'MANUAL_CONFIG', 'MANUAL_NATIVE_CONFIG', 'MANUAL_CWD', 'CLOUD_BACKUP'}
        observed = set()
        for node in after.body:
            if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name):
                if node.targets[0].id in expected:
                    self.assertIsInstance(node.value, ast.Call)
                    value = node.value.args[0]
                    self.assertTrue(value.value.startswith('/var/lib/cloudstick-filen/'))
                    value.value = value.value.replace('/var/lib/cloudstick-filen/',
                                                      '/var/lib/cloudstick-maintenance/')
                    observed.add(node.targets[0].id)
        self.assertEqual(observed, expected)
        self.assertEqual(ast.dump(before), ast.dump(after))

    def test_unit_only_state_directory_name_changed(self):
        expected = original(UNIT).replace(b'StateDirectory=cloudstick-maintenance\n',
                                          b'StateDirectory=cloudstick-filen\n')
        self.assertEqual((ROOT / UNIT).read_bytes(), expected)

    def test_two_candidate_integrity_rows_original_provenance_retained(self):
        rows = json.loads((ROOT / 'docs/SOURCE-INVENTORY.json').read_text())
        old = json.loads(original('docs/SOURCE-INVENTORY.json'))
        manifest = json.loads((ROOT / 'installer/manifest.json').read_text())
        for rel in (SOURCE.removeprefix('installer/payload/'), UNIT.removeprefix('installer/payload/')):
            row = next(x for x in rows if x['path'] == rel)
            previous = next(x for x in old if x['path'] == rel)
            digest = hashlib.sha256((ROOT / 'installer/payload' / rel).read_bytes()).hexdigest()
            self.assertEqual(row['sha256'], digest)
            self.assertEqual(manifest[rel]['sha256'], digest)
            row = dict(row)
            row['sha256'] = previous['sha256']
            self.assertEqual(row, previous)

    def test_website_byte_identical(self):
        path = 'installer/payload/home/pi/cloudstick-direct-v2/server.py'
        self.assertEqual((ROOT / path).read_bytes(), original(path))


if __name__ == '__main__':
    unittest.main()
