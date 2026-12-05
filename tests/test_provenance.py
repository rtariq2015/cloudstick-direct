"""Validate public provenance without private exports or device access."""
import hashlib
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]

class Provenance(unittest.TestCase):
    def test_all_selected_members(self):
        exports = json.loads((ROOT / 'docs/EXPORT-INVENTORY.json').read_text())
        rows = json.loads((ROOT / 'docs/SOURCE-INVENTORY.json').read_text())
        self.assertEqual(len(rows), 49)
        self.assertEqual(len({r['path'] for r in rows}), 49)
        manifest = json.loads((ROOT / 'installer/manifest.json').read_text())
        self.assertEqual(set(manifest), {r['path'] for r in rows})
        provision = json.loads((ROOT / 'docs/INSTALLER-PROVENANCE.json').read_text())
        for r in rows + [provision]:
            with self.subTest(path=r['path']):
                matches = [e for e in exports if e['source'] == r['source_archive'] and e['path'] == r['source_member_path']]
                self.assertEqual(len(matches), 1)
                e = matches[0]
                self.assertEqual((r['source_sha256'], r['source_mtime']), (e['sha256'], e['mtime']))
                self.assertEqual(r['source_mtime_units'], 'seconds since Unix epoch (UTC)')
                self.assertEqual(r['source_mtime_origin'], 'original tar archive member mtime')
                path = ROOT / r['path'] if r is provision else ROOT / 'installer/payload' / r['path']
                self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), r['sha256'])
                if r is not provision:
                    self.assertEqual(r['source_archive'], r['source'] + '.tar.gz')
                    self.assertTrue(r['source_member_path'] == r['path'] or r['source_member_path'].endswith('/' + r['path']))
                    self.assertEqual(manifest[r['path']]['sha256'], r['sha256'])

if __name__ == '__main__': unittest.main(verbosity=2)
