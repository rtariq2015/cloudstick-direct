"""Offline integration guards; never alter retained native installations."""
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import subprocess
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / ('tools/dev/' + name + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


native = load('native_check')
persistence = load('native_persistence')


class IntegrationGuards(unittest.TestCase):
    def test_temp_binding(self):
        env = native.clean_env()
        self.assertEqual(env['HOME'], str(ROOT / '.devtools/tmp'))
        self.assertEqual(env['TMPDIR'], env['HOME'])
        self.assertEqual(set(env), {'HOME', 'TMPDIR', 'PATH', 'LANG'})

    def test_python_binding(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(persistence, 'ROOT', Path(directory)):
            path = Path(directory) / '.venv-devtools'
            self.assertEqual(persistence.python_binding(), 'absent')
            path.mkdir()
            self.assertEqual(persistence.python_binding(), 'directory')
            path.rmdir()
            path.symlink_to('missing')
            self.assertEqual(persistence.python_binding(), 'symlink')

    def test_inventory_rejects_before_execution(self):
        for mutation in ('valid', 'extra', 'missing', 'changed', 'symlink', 'directory-link', 'unsafe', 'manifest-link', 'corrupt-manifest'):
            with self.subTest(mutation=mutation), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                prefix = root / 'prefix'
                prefix.mkdir()
                entry = prefix / 'libexec/control'
                entry.parent.mkdir()
                entry.write_text('inert fixture, never executed')
                manifest = {'libexec/control': hashlib.sha256(entry.read_bytes()).hexdigest()}
                if mutation == 'unsafe':
                    manifest['../escape'] = '0' * 64
                data = json.dumps(manifest).encode()
                (prefix / 'manifest.json').write_bytes(data)
                lock = root / 'lock.json'
                lock.write_text(json.dumps({'bats-core': {'prefix': 'prefix', 'version': '1',
                    'manifest_sha256': hashlib.sha256(data).hexdigest()}}))
                if mutation == 'extra':
                    (prefix / 'libexec/injected').write_text('inert')
                elif mutation in ('missing', 'symlink', 'changed'):
                    entry.unlink()
                    if mutation == 'symlink':
                        entry.symlink_to('absent')
                    elif mutation == 'changed':
                        entry.write_text('changed')
                elif mutation == 'directory-link':
                    entry.unlink()
                    entry.parent.rmdir()
                    entry.parent.symlink_to(root)
                elif mutation == 'manifest-link':
                    (root / 'manifest').write_bytes(data)
                    (prefix / 'manifest.json').unlink()
                    (prefix / 'manifest.json').symlink_to(root / 'manifest')
                elif mutation == 'corrupt-manifest':
                    (prefix / 'manifest.json').write_text('{}')
                with patch.object(native, 'ROOT', root), patch.object(native, 'LOCK', lock), \
                        patch.object(native.subprocess, 'run', return_value=
                            subprocess.CompletedProcess([], 0, b'1', b'')) as run:
                    if mutation == 'valid':
                        native.tool('bats-core')
                        run.assert_called_once()
                    else:
                        with self.assertRaises((ValueError, OSError)):
                            native.tool('bats-core')
                        run.assert_not_called()

    def test_missing_native_fails_closed(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(native, 'ROOT', Path(directory)):
            with self.assertRaises(OSError):
                native.tool('shellcheck')

    def test_qualified_fixture_links(self):
        for mutation in ('valid', 'target', 'outside', 'added', 'runtime', 'missing', 'dangling', 'directory-swap'):
            with self.subTest(mutation=mutation), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                prefix = root / 'prefix'
                fixture = prefix / 'bats-core-fixed/test/fixtures'
                fixture.mkdir(parents=True)
                target = fixture / 'suite/target'
                target.parent.mkdir()
                target.write_text('inert')
                link = fixture / 'alias'
                link.symlink_to('suite/target')
                directory_link = fixture / 'directory'
                directory_link.symlink_to('suite', target_is_directory=True)
                relative = lambda path: path.relative_to(prefix).as_posix()
                links = {relative(link): 'suite/target', relative(directory_link): 'suite'}
                manifest = {relative(target): hashlib.sha256(target.read_bytes()).hexdigest(),
                            relative(link): hashlib.sha256(target.read_bytes()).hexdigest()}
                data = json.dumps(manifest).encode()
                (prefix / 'manifest.json').write_bytes(data)
                lock = root / 'lock.json'
                lock.write_text(json.dumps({'bats-core': {'prefix': 'prefix', 'version': '1',
                    'commit': 'fixed', 'fixture_symlinks': links,
                    'manifest_sha256': hashlib.sha256(data).hexdigest()}}))
                if mutation in ('target', 'outside', 'missing', 'dangling'):
                    link.unlink()
                    if mutation != 'missing':
                        link.symlink_to({'target': 'suite', 'outside': str(root),
                                         'dangling': 'absent'}[mutation])
                elif mutation == 'added':
                    (fixture / 'extra').symlink_to('suite/target')
                elif mutation == 'runtime':
                    (prefix / 'bin').mkdir()
                    (prefix / 'bin/bats').symlink_to(target)
                elif mutation == 'directory-swap':
                    directory_link.unlink()
                    directory_link.mkdir()
                with patch.object(native, 'ROOT', root), patch.object(native, 'LOCK', lock), \
                        patch.object(native.subprocess, 'run', return_value=
                            subprocess.CompletedProcess([], 0, b'1', b'')) as run:
                    if mutation == 'valid':
                        native.tool('bats-core')
                        run.assert_called_once()
                    else:
                        with self.assertRaises((ValueError, OSError)):
                            native.tool('bats-core')
                        run.assert_not_called()
