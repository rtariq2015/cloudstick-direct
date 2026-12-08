"""Bounded observed-schema admission; synthetic metadata only."""
import json
import time
import unittest
from test_manual_filen_integration import maintenance

UUID = '00000000-0000-0000-0000-000000000001'


def row(name='a', kind='file', size=628):
    return dict(name=name, type=kind, size=size, uuid=UUID)


class Runtime(unittest.TestCase):
    def setUp(self):
        self.m = maintenance()
        self.config = {'destination': 'Known/Backup'}
        self.calls = []
        self.rows = []
        def process(config, operation, path, deadline, **kwargs):
            self.calls.append((operation, path, kwargs))
            return json.dumps(self.rows).encode()
        self.m['manual_process'] = process

    def listing(self):
        return self.m['manual_listing'](self.config, 'Known/Backup', time.monotonic()+5)

    def test_observed_schema_and_absence(self):
        self.rows = [row(), row('Archive', 'directory')]
        self.assertEqual(len(self.listing()), 2)
        self.m['manual_parent_check'](self.config, 'Known/Backup/new/probe.pdf', time.monotonic()+5)
        self.assertEqual(self.calls[-1][1], 'Known/Backup')

    def test_schema_guards(self):
        for rows in ([row(), row()], [row('A'), row('a')], [row(size=-1)],
                     [row(size=True)], [row(size=2**40)], [row(kind='link')],
                     [dict(row(), uuid='invalid')], [row('../x')], [row('-flag')],
                     [row()] * 257, {}, [None]):
            with self.subTest(rows=str(rows)[:100]), self.assertRaises((ValueError, TypeError)):
                self.rows = rows
                self.listing()

    def test_duplicate_json_keys_and_malformed(self):
        for raw in (b'[{"name":"a","name":"b"}]', b'{', b'null'):
            self.m['manual_process'] = lambda *a, **k: raw
            with self.assertRaises(ValueError):
                self.listing()

    def test_failure_is_never_absence(self):
        def fail(*a, **k):
            raise ValueError('native-failed')
        self.m['manual_process'] = fail
        with self.assertRaisesRegex(ValueError, 'native-failed'):
            self.m['manual_parent_check'](self.config, 'Known/Backup/new/a', time.monotonic()+5)

    def test_postchecks_exact_name_type_size(self):
        for rows in ([], [row('A')], [row('a', 'directory')], [row(size=627)]):
            self.rows = rows
            with self.assertRaises(ValueError):
                self.m['manual_parent_check'](self.config, 'Known/Backup/a', time.monotonic()+5, 628)
        self.rows = [row()]
        self.m['manual_parent_check'](self.config, 'Known/Backup/a', time.monotonic()+5, 628)

    def test_runtime_policy_admission(self):
        import hashlib
        import sys
        from pathlib import Path
        from unittest.mock import patch
        m = maintenance()
        m['MANUAL_BINARY'] = Path(sys.executable).resolve()
        digest = hashlib.sha256(m['MANUAL_BINARY'].read_bytes()).hexdigest()
        config = dict(schema_version=1, enabled=True, binary_sha256=digest, destination='Known/Backup')
        policy = dict(schema_version=1, binary_sha256=digest, environment='local-qualified',
                      qualification_id='fixture-only', max_job_bytes=628,
                      machine_id_sha256=hashlib.sha256(Path('/etc/machine-id').read_bytes()).hexdigest())
        reads = []
        def private(path, **kw):
            if kw.get('read'):
                reads.append(path)
                return json.dumps(config if path == m['MANUAL_CONFIG'] else policy).encode()
        m['manual_private'] = private
        self.assertEqual(m['manual_configuration']()['max_job_bytes'], 628)
        self.assertNotIn(m['MANUAL_AUTH'], reads)
        for key, value in [('machine_id_sha256', '0'*64), ('environment', 'browser'),
                           ('max_job_bytes', True), ('binary_sha256', '0'*64)]:
            old = policy[key]
            policy[key] = value
            with self.assertRaises(ValueError):
                m['manual_configuration']()
            policy[key] = old
        config['enabled'] = False
        with self.assertRaisesRegex(ValueError, 'disabled'):
            m['manual_configuration']()

    def test_root_and_call_bounds(self):
        with self.assertRaises(ValueError):
            self.m['manual_listing'](self.config, 'Known', time.monotonic()+5)
        self.config['_calls'] = 640
        with self.assertRaises(ValueError):
            self.listing()


if __name__ == '__main__':
    unittest.main(verbosity=2)
