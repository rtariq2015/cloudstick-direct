"""Data-only SD admission packaging; no media, root helper or service execution."""
import hashlib
import importlib.util
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('sd_package_builder', ROOT / 'installer/packaging/verify_deb.py')
BUILDER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(BUILDER)


class SDAdmissionPackagingTests(unittest.TestCase):
    def test_native_bootstrap_has_separate_exact_nonrecursive_code_admission(self):
        value = json.loads(BUILDER.sd_bootstrap_admission())
        self.assertEqual(set(value), {'schema', 'files'})
        self.assertEqual(value['schema'], 1)
        self.assertEqual(set(value['files']), {
            'sd_firstboot.py', 'sd_install.py', 'sd_target.py', 'sd_provision.py', 'sd_network.py'})
        for name, record in value['files'].items():
            source = ROOT / 'installer/setup' / name
            self.assertEqual(record, {
                'sha256': hashlib.sha256(source.read_bytes()).hexdigest(), 'mode': 0o644})
        with tempfile.TemporaryDirectory(prefix='cloudstick-native-admission-') as directory:
            stage = Path(directory) / 'stage'
            BUILDER.stage(stage)
            admission = stage / BUILDER.SD_BOOTSTRAP_ADMISSION
            self.assertEqual(json.loads(admission.read_bytes()), value)
            helper = json.loads((stage / BUILDER.SD_ADMISSION).read_bytes())
            self.assertEqual(helper['files']['setup/sd-bootstrap-admission.json'], {
                'sha256': hashlib.sha256(admission.read_bytes()).hexdigest(), 'mode': 0o644})
            self.assertNotIn('admission.json', value['files'])

    def test_recovery_kit_receipt_matches_staged_helper_and_admission(self):
        version = '0.7.1~rc42.16~dev21'
        source = ROOT / 'installer/setup/card_completion.py'
        path = 'setup/card_completion.py'
        with tempfile.TemporaryDirectory() as tmp:
            stage = Path(tmp) / 'stage'
            BUILDER.stage(stage, version)
            reader = (stage / BUILDER.APP / path).read_bytes()
            self.assertIn(f"FRESH_RUNTIME = '{version}'".encode(), reader)
            self.assertEqual(reader, source.read_bytes().replace(b'~dev19', b'~dev21'))
            admission = json.loads((stage / BUILDER.SD_ADMISSION).read_bytes())
            self.assertEqual(admission['files'][path]['sha256'], hashlib.sha256(reader).hexdigest())
            legacy = json.loads(BUILDER.sd_admission('0.7.1~rc42.16~dev19'))
            self.assertEqual(legacy['files'][path]['sha256'], hashlib.sha256(source.read_bytes()).hexdigest())

    def test_identity_has_no_archive_self_reference_and_pins_payload(self):
        raw = BUILDER.sd_admission('0.6.0+candidate4', 'a' * 40)
        value = json.loads(raw)
        self.assertEqual(value['schema'], 2)
        self.assertEqual(set(value['identity']),
                         {'schema', 'product', 'version', 'architecture', 'source_commit'})
        self.assertNotIn('sha256', value['identity'])
        self.assertNotIn('size', value['identity'])
        self.assertNotIn('setup/sd-admission.json', value['files'])
        manifest = BUILDER.package_manifest()
        self.assertEqual({p for p in value['files'] if p.startswith('payload/')},
                         {'payload/' + p for p in manifest})
        for path, record in manifest.items():
            self.assertEqual(value['files']['payload/' + path], record)
        self.assertEqual(raw, json.dumps(value, sort_keys=True, separators=(',', ':'),
                                         ensure_ascii=True, allow_nan=False))

    def test_guardian_edits_do_not_change_any_admitted_core_template(self):
        import runpy
        import sys
        from unittest.mock import patch
        with patch.object(sys, 'path', [str(ROOT / 'installer/setup'), *sys.path]):
            pins = runpy.run_path(str(ROOT / 'installer/setup/sd_install.py'))['CANDIDATE3_FILES']
        admitted = json.loads(BUILDER.sd_admission('0.6.0+candidate4', 'a' * 40))['files']
        payload = {str(BUILDER.APP / path): record for path, record in admitted.items()
                   if path.startswith('payload/') or path == 'manifest.json'}
        self.assertEqual(len(payload), 48)
        self.assertEqual(payload, {path: pins[path] for path in payload})

    def test_synthetic_capture_and_tests_are_not_product_members(self):
        inventory = BUILDER.source_inventory()
        self.assertNotIn(BUILDER.SD_CAPTURE, inventory)
        self.assertFalse(any(part.startswith('test_') for p in inventory
                             if not p.is_relative_to('installer/payload') for part in p.parts))
        self.assertIn(Path('installer/setup/sd_install.py'), inventory)
        self.assertIn(Path('installer/setup/sd_firstboot.py'), inventory)
        self.assertEqual(set(json.loads(BUILDER.sd_admission('0.6.0+candidate4', 'b' * 40))['external_files']),
                         {'usr/bin/cloudstick-setup', 'usr/bin/cloudstick-manager',
                          'usr/share/applications/cloudstick-setup.desktop',
                          'usr/share/applications/cloudstick-manager.desktop'})

    def test_staged_admission_is_inert_and_keeps_password_helper_executable(self):
        with tempfile.TemporaryDirectory(prefix='cloudstick-sd-package-data-') as directory:
            stage = Path(directory) / 'stage'
            BUILDER.stage(stage, '0.6.0+candidate4')
            raw = (stage / BUILDER.SD_ADMISSION).read_text()
            self.assertEqual(raw, BUILDER.sd_admission('0.6.0+candidate4'))
            for active in ('etc/systemd/system', 'lib/systemd/system', 'usr/lib/systemd/system'):
                self.assertFalse((stage / active).exists())
            self.assertEqual({p.name for p in (stage / 'DEBIAN').iterdir()}, {'control'})
            self.assertFalse((stage / BUILDER.APP / 'manager/capture_qt_sd_installation.py').exists())
            self.assertEqual((stage / BUILDER.APP / 'manager/ssh_askpass.py').stat().st_mode & 0o777, 0o755)
            self.assertEqual((stage / BUILDER.SD_ADMISSION).stat().st_mode & 0o777, 0o644)
            entry = stage / BUILDER.APP / 'setup_entry.py'
            for action in ('sd-discover', 'sd-inspect', 'sd-plan', 'sd-apply'):
                result = subprocess.run(['/usr/bin/python3', '-I', '-B', str(entry), action, '--help'],
                                        capture_output=True, text=True, timeout=15, check=False)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn('usage:', result.stdout)
                self.assertNotIn('"installation_performed"', result.stdout)


if __name__ == '__main__':
    unittest.main()
