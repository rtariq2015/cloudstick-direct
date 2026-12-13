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
        retired = ['opt/cloudstick-storage/backup_manager.py', 'opt/cloudstick-storage/compressed_recovery.py']
        modified = {'opt/cloudstick/desktop_mode.py': '8b32ee432fd654cfe5f1a00d9e996524b9a2b4f315d9d6725d248ddb8c8484ff'}
        modified.update({
            'opt/cloudstick-guardian/guardian.py': '00352ba684515c93f4681d61ad2838fb0e4c7f8e3120272918add9255c181ca9',
            'opt/cloudstick-guardian/wifi_selection.py': '53568d4143c6d3f24875b2a7a899adcd2f38d3e05ddf035f9e9cc7c0378192e4',
            'opt/cloudstick-guardian/wifi_controller.py': 'c71c9c992dc7e2069d8f49cadec07d5e7817b5ca88d2c4d98f180809b9ed40e9',
        })
        self.assertEqual(set(manifest), {r['path'] for r in rows} - set(retired))
        for name in retired:
            self.assertFalse((ROOT / 'installer/payload' / name).exists())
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
                if r is not provision and r['path'] in retired:
                    continue
                expected = modified.get(r['path'], r['sha256']) if r is not provision else r['sha256']
                self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), expected)
                if r is not provision:
                    self.assertEqual(r['source_archive'], r['source'] + '.tar.gz')
                    self.assertTrue(r['source_member_path'] == r['path'] or r['source_member_path'].endswith('/' + r['path']))
                    self.assertEqual(manifest[r['path']]['sha256'], expected)

if __name__ == '__main__': unittest.main(verbosity=2)
