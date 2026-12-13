"""Real inert installed-layout checks for the public checksum workflow."""
import hashlib
import importlib.util
import json
import os
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    'simple_package_layout', ROOT / 'installer/packaging/verify_deb.py')
LAYOUT = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(LAYOUT)


class SimpleInstallerPackageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory(prefix='simple-package-')
        cls.directory = Path(cls.temporary.name)
        cls.layout = cls.directory / 'layout'
        LAYOUT.stage(cls.layout)
        cls.app = cls.layout / LAYOUT.APP

    @classmethod
    def tearDownClass(cls):
        cls.temporary.cleanup()

    def invoke(self, *arguments):
        return subprocess.run(
            ['/usr/bin/python3', '-I', '-B', str(self.app / 'setup_entry.py'), *arguments],
            stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=20,
            check=False)

    def fixture(self, directory):
        package = directory / 'cloudstick-installer_1.0_all.deb'
        data = b'synthetic inert qualification bytes; never execute'
        package.write_bytes(data)
        package.chmod(0o600)
        manifest = directory / 'release.manifest.json'
        document = dict(schema=1, product='cloudstick-installer', version='1.0',
                        architecture='all', filename=package.name, source_commit='a' * 40,
                        sha256=hashlib.sha256(data).hexdigest(), size=len(data))
        manifest.write_text(json.dumps(document, sort_keys=True, separators=(',', ':')) + '\n')
        return package, manifest, document

    def test_checksum_adapters_are_shipped_without_private_signing_state(self):
        for relative in ('agent/release_checksum.py', 'agent/github_release.py'):
            self.assertEqual((self.app / relative).read_bytes(),
                             (ROOT / 'installer' / relative).read_bytes())
        selected = LAYOUT.source_inventory()
        self.assertFalse(any('publisher-v1' in str(p) or 'publisher-v2' in str(p)
                             or p.suffix in ('.key', '.sig') for p in selected))

    def test_installed_password_helper_preflight_and_exact_executable_modes(self):
        helper = self.app / 'manager/ssh_askpass.py'
        self.assertEqual(stat.S_IMODE(helper.stat().st_mode), 0o755)
        self.assertTrue(os.access(helper, os.X_OK))
        for name in ('setup', 'manager'):
            launcher = self.layout / f'usr/bin/cloudstick-{name}'
            self.assertEqual(stat.S_IMODE(launcher.stat().st_mode), 0o755)
        for source in LAYOUT.source_inventory():
            if source.is_relative_to('installer/payload'):
                continue
            installed = self.layout / LAYOUT.installed_path(source)
            if installed == self.app / 'setup/account_askpass.py':
                self.assertEqual(stat.S_IMODE(installed.stat().st_mode), 0o755)
            elif installed != helper:
                self.assertEqual(stat.S_IMODE(installed.stat().st_mode), 0o644, str(source))
        spec = importlib.util.spec_from_file_location(
            'packaged_ssh_auth', self.app / 'manager/ssh_auth.py')
        auth = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(auth)
        with patch.dict(os.environ, {'DISPLAY': ':123.0',
                                     'XAUTHORITY': '/synthetic/display-authority'}, clear=True):
            env = auth.password_environment()
        self.assertEqual(auth.HELPER, helper)
        self.assertEqual(env['SSH_ASKPASS'], str(helper))
        self.assertEqual(env['SSH_ASKPASS_REQUIRE'], 'force')
        self.assertEqual(env['DISPLAY'], ':123.0')
        self.assertEqual(env['XAUTHORITY'], '/synthetic/display-authority')

    def test_exact_mode_verifier_rejects_missing_helper_execute_and_unsafe_modes(self):
        manifest = LAYOUT.package_manifest()
        LAYOUT.verify_modes(self.layout, manifest)
        cases = [('manager/ssh_askpass.py', mode) for mode in
                 (0o644, 0o775, 0o757, 0o4755, 0o2755)]
        cases.append(('manager/ssh_auth.py', 0o755))
        for relative, mode in cases:
            with self.subTest(relative=relative, mode=oct(mode)):
                target = self.app / relative
                original = stat.S_IMODE(target.stat().st_mode)
                try:
                    target.chmod(mode)
                    with self.assertRaisesRegex(RuntimeError, 'Unexpected mode: .*' + relative):
                        LAYOUT.verify_modes(self.layout, manifest)
                finally:
                    target.chmod(original)
        # Even a file placed next to the generated launchers is not implicitly executable.
        unexpected = self.layout / 'usr/bin/unlisted-helper'
        try:
            unexpected.write_text('synthetic inert bytes')
            unexpected.chmod(0o755)
            with self.assertRaisesRegex(RuntimeError, 'Unexpected mode: usr/bin/unlisted-helper'):
                LAYOUT.verify_modes(self.layout, manifest)
        finally:
            unexpected.unlink()

    def test_installed_help_exposes_normal_and_advanced_paths_without_network(self):
        for command in ('list-github-releases', 'resolve-github-release',
                        'fetch-stage-github-release', 'verify-checksum-release',
                        'stage-checksum-release', 'verify-release', 'stage-release'):
            with self.subTest(command=command):
                result = self.invoke(command, '--help')
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn('usage:', result.stdout)

    def test_installed_checksum_stage_is_real_and_never_publisher_authentication(self):
        with tempfile.TemporaryDirectory(prefix='simple-stage-') as directory:
            folder = Path(directory)
            package, manifest, expected = self.fixture(folder)
            result = self.invoke('stage-checksum-release', '--package', str(package),
                                 '--manifest', str(manifest), '--staging-dir', str(folder / 'cache'))
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            receipt = json.loads(result.stdout)
            self.assertTrue(receipt['checksum_verified'])
            self.assertFalse(receipt['publisher_authenticated'])
            self.assertFalse(receipt['installation_authorized'])
            self.assertFalse(receipt['installation_performed'])
            self.assertFalse(receipt['package_executed'])
            self.assertNotIn('authenticated_release', receipt)
            artifact = Path(receipt['artifact']['path'])
            self.assertEqual(artifact.read_bytes(), package.read_bytes())
            self.assertEqual(artifact.stat().st_mode & 0o777, 0o400)
            self.assertEqual(receipt['artifact']['sha256'], expected['sha256'])

    def test_installed_checksum_rejects_modified_package_before_staging(self):
        with tempfile.TemporaryDirectory(prefix='simple-mismatch-') as directory:
            folder = Path(directory)
            package, manifest, _ = self.fixture(folder)
            package.write_bytes(b'X' * package.stat().st_size)
            cache = folder / 'cache'
            result = self.invoke('stage-checksum-release', '--package', str(package),
                                 '--manifest', str(manifest), '--staging-dir', str(cache))
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse(json.loads(result.stdout)['installation_performed'])
            self.assertFalse(list(cache.glob('*.deb')))

    def test_signed_cli_never_falls_back_to_checksum_when_key_is_missing(self):
        with tempfile.TemporaryDirectory(prefix='simple-signed-') as directory:
            package, manifest, _ = self.fixture(Path(directory))
            result = self.invoke('stage-release', '--package', str(package),
                                 '--manifest', str(manifest), '--staging-dir', directory)
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse(json.loads(result.stdout)['installation_performed'])
            self.assertNotIn('CHECKSUM_PACKAGE_STAGED', result.stdout)


if __name__ == '__main__':
    unittest.main(verbosity=2)
