"""Executor ownership regressions: disposable journals, all device effects mocked."""
import contextlib
import importlib.util
import io
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

SOURCE = Path(__file__).resolve().parents[1] / 'installer/payload/opt/cloudstick-storage/backup-release-v1/backup_executor.py'
spec = importlib.util.spec_from_file_location('executor', SOURCE)
e = importlib.util.module_from_spec(spec)
spec.loader.exec_module(e)


class Ownership(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.rec = dict(kind='compressed-backup-v1', operation_id='a' * 32,
                        image={'synthetic': True}, state='PREPARING')
        self.journal = self.root / 'transaction.json'
        self.journal.write_text(json.dumps(self.rec))
        self.c = dict(operation_lock=lambda _: contextlib.nullcontext(),
                      require_idle=Mock(side_effect=RuntimeError('admission rejected')),
                      transaction_status=Mock(return_value={'state': 'PREPARING'}),
                      verify_services_restored=lambda: {'verified': True},
                      write_transaction=Mock())
        self.m = {k: Mock() for k in ('physical_console', 'guard', 'mount_ok', 'detached_controller', 'stop_before_mask')}
        self.safety = SimpleNamespace(existing_locks=lambda: contextlib.nullcontext(lambda: None))
        self.recovery = SimpleNamespace(UNITS=[], START=[], BASE=self.root, syncdir=Mock(),
                                        image_id=lambda: {'synthetic': True},
                                        snapshot=lambda *a: {'image': {'synthetic': True}})
        for name in ('STATE', 'OPS', 'BACKUPS'):
            target = self.root if name == 'STATE' else self.root / name
            target.mkdir(exist_ok=True)
            p = patch.object(e, name, target)
            p.start()
            self.addCleanup(p.stop)

    def invoke(self, action='backup'):
        with patch.object(e, 'private'), patch.object(e, 'load_modules', return_value=(self.c, self.m, self.safety, self.recovery, {}, {})), patch.object(e.os, 'geteuid', return_value=0), patch('builtins.input', return_value='LOCAL-BACKUP-MAINTENANCE'), patch('sys.argv', ['executor', action]), contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            e.main()

    def test_rejected_prior_transaction_untouched(self):
        before = self.journal.read_bytes()
        with patch.object(e, 'restore_services') as restore:
            with self.assertRaisesRegex(RuntimeError, 'admission rejected'):
                self.invoke()
        restore.assert_not_called()
        self.c['transaction_status'].assert_not_called()
        self.c['write_transaction'].assert_not_called()
        self.m['guard'].assert_not_called()
        self.assertEqual(before, self.journal.read_bytes())

    def prepare(self):
        self.c['require_idle'].side_effect = None
        self.m['stop_before_mask'].side_effect = RuntimeError('owned failure')
        def write(_, rec):
            self.journal.write_text(json.dumps(rec))
        self.c['write_transaction'].side_effect = write

    def test_failed_durable_claim_does_not_recover(self):
        self.prepare()
        before = self.journal.read_bytes()
        self.c['write_transaction'].side_effect = RuntimeError('durable write failed')
        with patch.object(e, 'restore_services') as restore:
            with self.assertRaisesRegex(RuntimeError, 'durable write failed'):
                self.invoke()
        restore.assert_not_called()
        self.c['transaction_status'].assert_not_called()
        self.m['stop_before_mask'].assert_not_called()
        self.assertEqual(before, self.journal.read_bytes())

    def test_owned_failure_recovers_current(self):
        self.prepare()
        with patch.object(e, 'restore_services') as restore:
            with self.assertRaisesRegex(RuntimeError, 'owned failure'):
                self.invoke()
        restored = restore.call_args.args[-1]
        self.assertNotEqual(restored['operation_id'], self.rec['operation_id'])
        self.assertEqual(restored, json.loads(self.journal.read_text()))

    def test_replaced_identity_never_recovers(self):
        for field, value in (('operation_id', 'b' * 32), ('image', {'other': True}), ('kind', 'foreign')):
            with self.subTest(field=field):
                self.prepare()
                def replace(*a, **kw):
                    rec = json.loads(self.journal.read_text())
                    rec[field] = value
                    self.journal.write_text(json.dumps(rec))
                    raise RuntimeError('owned failure')
                self.m['stop_before_mask'].side_effect = replace
                with patch.object(e, 'restore_services') as restore:
                    with self.assertRaisesRegex(RuntimeError, 'owned failure'):
                        self.invoke()
                restore.assert_not_called()

    def test_explicit_recover(self):
        with patch.object(e, 'restore_services') as restore:
            self.invoke('recover')
        self.assertEqual(restore.call_args.args[-1], self.rec)

    def test_success_dispatch(self):
        with patch.object(e, 'perform_backup', return_value=self.rec), patch.object(e, 'restore_services') as restore:
            self.invoke()
        self.assertEqual(restore.call_args.args[-1], self.rec)


if __name__ == '__main__':
    unittest.main()
