"""Offline adversarial checks; never import collected application code."""
import hashlib
import importlib.util
import json
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch


def load(name):
    spec = importlib.util.spec_from_file_location(
        name, Path(__file__).resolve().parents[1] / 'tools' / (name + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


metadata = load('deployed_metadata')
snapshot = load('deployed_snapshot')


DEADLINE_PHASES = ('root-open', 'component-open', 'root-stat-before', 'root-stat-after',
                   'scandir-open', 'scandir-enter', 'scandir-iteration', 'scandir-exit',
                   'entry-stat', 'entry-second-stat')


def capture_collection(module, phase=None, entry_problem=None):
    """Run actual collector/main with deterministic synthetic filesystem metadata.

    Parent identity stays unchanged. No real alarm, file content or socket access.
    """
    parent = types.SimpleNamespace(st_dev=1, st_ino=1, st_mode=0o40700, st_size=0,
                                   st_mtime_ns=1, st_ctime_ns=1)
    first = types.SimpleNamespace(st_dev=1, st_ino=2, st_mode=0o100600, st_size=1,
                                  st_mtime_ns=1, st_ctime_ns=1)
    second = types.SimpleNamespace(**vars(first))
    if entry_problem == 'changed':
        second.st_ino = 3
    calls = {'open': 0, 'fstat': 0, 'deadline': 0}
    output, alarms = [], []

    def at(current):
        if current == phase and calls['deadline'] == 0:
            calls['deadline'] += 1
            module.deadline(None, None)

    class Entry:
        name = 'synthetic.log'

        def stat(self, **_kwargs):
            at('entry-stat')
            if entry_problem == 'unavailable':
                raise PermissionError('synthetic unavailable metadata')
            return first

    class Entries:
        def __enter__(self):
            at('scandir-enter')
            return self

        def __exit__(self, *_args):
            at('scandir-exit')

        def __iter__(self):
            at('scandir-iteration')
            yield Entry()

    def opened(*_args, **_kwargs):
        calls['open'] += 1
        at('root-open' if calls['open'] == 1 else 'component-open')
        return 100

    def fstat(_fd):
        calls['fstat'] += 1
        at('root-stat-before' if calls['fstat'] % 2 else 'root-stat-after')
        return parent

    def scandir(_fd):
        at('scandir-open')
        return Entries()

    def second_stat(*_args, **_kwargs):
        at('entry-second-stat')
        return second

    fake_os = types.SimpleNamespace(**vars(module.os))
    fake_os.open, fake_os.close = opened, lambda _fd: None
    fake_os.fstat, fake_os.scandir, fake_os.stat = fstat, scandir, second_stat
    fake_os.write = lambda _fd, raw: output.append(raw) or len(raw)
    fake_signal = types.SimpleNamespace(SIGALRM=14, signal=lambda *_args: None,
                                        alarm=alarms.append)
    with patch.object(module, 'os', fake_os), patch.object(module, 'signal', fake_signal):
        code = module.main()
    return code, b''.join(output), alarms, calls


class CollectorPropagationTests(unittest.TestCase):
    def test_deadline_all_entry_and_root_phases_reach_main_failure(self):
        for phase in DEADLINE_PHASES:
            with self.subTest(phase=phase):
                code, raw, alarms, calls = capture_collection(metadata, phase)
                self.assertEqual(code, 1)
                self.assertEqual(json.loads(raw), {'status': 'failed-no-replay'})
                self.assertEqual(alarms, [10, 0])
                self.assertEqual(calls['deadline'], 1)

    def test_entry_change_survives_unchanged_parent_and_finalization(self):
        code, raw, _, _ = capture_collection(metadata, entry_problem='changed')
        self.assertEqual(code, 0)  # Partial metadata serializes for adapter evaluation.
        report = json.loads(raw)
        self.assertTrue(all(row['status'] == 'changed' for row in report['roots']))
        self.assertTrue(all(row['entries'][0]['category'] == 'changed-excluded'
                            for row in report['roots']))

    def test_entry_unavailable_survives_finalization(self):
        _, raw, _, _ = capture_collection(metadata, entry_problem='unavailable')
        self.assertTrue(all(row['status'] == 'unavailable' for row in json.loads(raw)['roots']))


class MetadataTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        for root in metadata.ROOTS:
            (self.base / root).mkdir(parents=True)
        self.root = self.base / metadata.ROOTS[0]

    def test_names_contents_and_symlink_targets_excluded(self):
        (self.root / 'SECRET_patient.py').write_text('SECRET_password')
        (self.root / 'link').symlink_to('/etc/passwd')
        (self.root / 'folder').mkdir()
        (self.root / 'folder' / 'nested').write_text('private')
        result = metadata.collect(self.base)
        raw = json.dumps(result)
        for secret in ('SECRET', '/etc/passwd', 'nested', 'folder', 'link'):
            self.assertNotIn(secret, raw.replace('symlink', ''))
        self.assertEqual(len(result['roots'][0]['entries']), 3)

    def test_parent_symlink_rejected(self):
        (self.base / 'home' / 'pi').rename(self.base / 'saved')
        (self.base / 'home' / 'pi').symlink_to(self.base / 'saved')
        self.assertEqual(metadata.collect(self.base)['roots'][0]['status'], 'unavailable')

    def test_entry_cap(self):
        for n in range(130):
            (self.root / str(n)).touch()
        result = metadata.collect(self.base)['roots'][0]
        self.assertEqual(result['status'], 'capped')
        self.assertEqual(len(result['entries']), 128)

    def test_oversize_no_content_read(self):
        with (self.root / 'large').open('wb') as stream:
            stream.truncate(metadata.MAX_FILE + 1)
        self.assertEqual(metadata.collect(self.base)['roots'][0]['entries'][0]
                         ['category'], 'oversize-excluded')

    def test_change_detection(self):
        original = metadata.identity
        count = [0]

        def changing(value):
            count[0] += 1
            return original(value) + (count[0],)

        with patch.object(metadata, 'identity', changing):
            self.assertEqual(metadata.collect(self.base)['roots'][0]['status'], 'changed')

    def test_fixed_patterns_tentative_only(self):
        cases = [('__pycache__', 'directory', 'cache'), ('module.pyc', 'regular', 'compiled-code'),
                 ('module.bak', 'regular', 'backup'), ('tests', 'directory', 'test'),
                 ('requirements.txt', 'regular', 'packaging'), ('worker.pid', 'regular', 'runtime'),
                 ('status.json', 'regular', 'state'), ('settings.json', 'regular', 'config'),
                 ('worker.log', 'regular', 'log'), ('data', 'directory', 'data')]
        for name, kind, expected in cases:
            with self.subTest(category=expected):
                self.assertEqual(metadata.categorize(name, kind),
                                 (expected, 'tentative-name-pattern'))

    def test_misleading_sensitive_alias_and_long_names(self):
        for name in ('credentials.py', 'patient_123.py', 'Patient123.log', 'unknown.py',
                     'Server.py', 'server.py.bogus', 'a' * 129, 'password.bak'):
            with self.subTest(name_length=len(name)):
                self.assertEqual(metadata.categorize(name, 'regular')[0], 'unknown-excluded')
        self.assertEqual(metadata.categorize('backup_executor.py', 'regular'),
                         ('backup-component', 'fixed-public-basename'))
        self.assertEqual(metadata.categorize('backup_executor.py', 'symlink')[0], 'symlink-excluded')

    def test_known49_excluded_only_by_exact_path(self):
        (self.root / 'server.py').write_text('not executed')
        (self.root / 'Server.py').write_text('not executed')
        row = metadata.collect(self.base)['roots'][0]
        self.assertEqual((row['scanned'], row['known_excluded'], len(row['entries'])), (2, 1, 1))
        self.assertEqual(row['entries'][0]['category'], 'unknown-excluded')
        self.assertEqual(len(metadata.KNOWN_PATHS), 49)

    def test_changed_entry_and_unavailable_root(self):
        (self.root / 'worker.log').touch()
        original = metadata.identity
        count = [0]

        def changing(value):
            count[0] += 1
            return original(value) + (count[0],)

        with patch.object(metadata, 'identity', changing):
            row = metadata.collect(self.base)['roots'][0]['entries'][0]
            self.assertEqual((row['category'], row['basis']), ('changed-excluded', 'identity-change'))
        (self.base / metadata.ROOTS[1]).rmdir()
        self.assertEqual(metadata.collect(self.base)['roots'][1]['status'], 'unavailable')


class SnapshotTests(unittest.TestCase):
    def test_blob_hash_and_mapping(self):
        data = b'def fixture():\n    return 1\n'
        row = {'path': 'installer/payload/fixture.py',
               'sha256': hashlib.sha256(data).hexdigest(),
               'evidence_class': 'historical-public-equal'}
        manifest = {'public_commit': 'a' * 40, 'files': [row]}
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / 'out'
            with patch.object(snapshot.subprocess, 'check_output', side_effect=[
                    b'100644 blob abc\tinstaller/payload/fixture.py', str(len(data)).encode(), data]):
                self.assertEqual(snapshot.reconstruct('/nonexistent/repo', target, manifest), 1)
            self.assertEqual((target / row['path']).read_bytes(), data)
            self.assertEqual(json.loads((target / 'SOURCE-MAP.json').read_text()), manifest)

    def test_reject_hash_mismatch_and_symlink_blob(self):
        row = {'path': 'installer/payload/fixture.py', 'sha256': '0' * 64,
               'evidence_class': 'dated-public-equal'}
        for outputs in ([b'120000 blob abc', b'1', b'x'],
                        [b'100644 blob abc', b'1', b'x']):
            with tempfile.TemporaryDirectory() as directory:
                target = Path(directory) / 'out'
                with patch.object(snapshot.subprocess, 'check_output', side_effect=outputs):
                    with self.assertRaises(ValueError):
                        snapshot.reconstruct('/nonexistent/repo', target,
                                             {'public_commit': 'a' * 40, 'files': [row]})
                self.assertFalse(target.exists())

    def test_reject_untrusted_path_and_class(self):
        for path, kind in [('installer/payload/../secret', 'dated-public-equal'),
                           ('installer/payload/a.py', 'unknown'),
                           ('/absolute', 'dated-public-equal')]:
            with tempfile.TemporaryDirectory() as directory:
                manifest = {'public_commit': 'a' * 40, 'files': [
                    {'path': path, 'evidence_class': kind, 'sha256': '0' * 64}]}
                with self.assertRaises(ValueError):
                    snapshot.reconstruct('/nonexistent/repo', Path(directory) / 'out', manifest)

    def test_reject_revision_and_checkout_output(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(ValueError):
                snapshot.reconstruct(directory, Path(directory) / 'out', {})
            with self.assertRaises(ValueError):
                snapshot.reconstruct('/nonexistent/repo', Path(directory) / 'out',
                                     {'public_commit': 'main'})


if __name__ == '__main__':
    unittest.main()
