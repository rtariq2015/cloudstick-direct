"""Memory-only interruption fixtures; no host/device I/O during executor calls."""
import contextlib
import copy
import io
import json
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from test_backup_ownership import e


class ReceiptOrder(unittest.TestCase):
    def run_backup(self, failure=None, main=False):
        self.durable = None
        self.published = None
        self.events = []
        self.restored = []
        def noop(*a, **kw):
            pass
        def unexpected(*a, **kw):
            raise AssertionError('unexpected host I/O: ' + repr(a))
        def write(_, rec):
            self.events.append(('write', copy.deepcopy(rec)))
            if rec['state'] == 'BACKUP_VERIFIED' and failure == 'journal':
                raise RuntimeError('journal failure')
            self.durable = copy.deepcopy(rec)
        def publish(path, data, mode):
            self.events.append(('receipt', copy.deepcopy(self.durable)))
            self.assertEqual(path.name, 'receipt.json')
            self.assertEqual(mode, 0o600)
            if failure == 'receipt':
                raise RuntimeError('receipt failure')
            self.published = json.loads(data)
            if failure == 'directory-sync':
                raise RuntimeError('receipt directory sync failure')
        def run(*args):
            expected = {('findmnt', '-rn', '-o', 'TARGET'): '',
                        ('findmnt', '-rn', '-M', '/memory/ops/' + 'a'*32 + '/source-mount', '-o', 'SOURCE,FSTYPE,OPTIONS'): '/dev/loop99 vfat ro',
                        ('losetup', '-n', '-O', 'BACK-FILE', '/dev/loop99'): '/memory/image',
                        ('losetup', '-n', '-O', 'RO', '/dev/loop99'): '1'}
            if args not in expected:
                unexpected(*args)
            return expected[args]
        def core_run(*args):
            self.assertEqual(args, ('fsck.fat', '-n', '/memory/image'))
        c = dict(require_idle=noop, write_transaction=write,
                 verify_services_restored=lambda: {'verified': True},
                 operation_lock=lambda _: contextlib.nullcontext())
        m = dict(guard=noop, mount_ok=noop, detached_controller=noop,
                 stop_before_mask=noop, run=run, physical_console=noop)
        safety = SimpleNamespace(existing_locks=lambda: contextlib.nullcontext(noop),
                                 offline_gate=noop, MASK_REQUIRED=['synthetic'], masked_inactive=lambda _: True)
        recovery = SimpleNamespace(UNITS=[], START=[], BASE=Path('/memory/units'),
            syncdir=noop, image_id=lambda: {'synthetic': True},
            snapshot=lambda *a: {'image': {'synthetic': True}}, install_masks=noop,
            reload=noop, load=lambda *a: {}, journal=noop, atomic_bytes=publish)
        core = dict(run=core_run, image_identity=lambda _: (1, 2, 3),
            mounted=lambda *a: contextlib.nullcontext(), digest=lambda _: 'wrong' if failure == 'hash' else 'synthetic-hash')
        def archive(*a, checkpoint):
            checkpoint(True)
            return dict(result='FAILED' if failure == 'verify' else 'BACKUP_VERIFIED', archive_sha256='synthetic-hash')
        backup = {'_create_archive': archive}
        with contextlib.ExitStack() as stack:
            for name, value in dict(STATE=Path('/memory/state'), OPS=Path('/memory/ops'), BACKUPS=Path('/memory/backups'), LIVE=Path('/memory/image')).items():
                stack.enter_context(patch.object(e, name, value))
            for name in ('mkdir',):
                stack.enter_context(patch.object(Path, name, noop))
            stack.enter_context(patch.object(Path, 'exists', return_value=False))
            for name in ('open', 'read_bytes', 'read_text', 'lstat', 'stat', 'glob'):
                stack.enter_context(patch.object(Path, name, unexpected))
            stack.enter_context(patch('builtins.open', unexpected))
            stack.enter_context(patch.object(e.os, 'open', unexpected))
            stack.enter_context(patch.object(e.os.path, 'lexists', return_value=False))
            stack.enter_context(patch.object(e.uuid, 'uuid4', return_value=SimpleNamespace(hex='a'*32)))
            self.stdout = io.StringIO()
            stack.enter_context(contextlib.redirect_stdout(self.stdout))
            stack.enter_context(contextlib.redirect_stderr(io.StringIO()))
            if main:
                stack.enter_context(patch.object(e, 'private', noop))
                stack.enter_context(patch.object(e, 'load_modules', return_value=(c,m,safety,recovery,core,backup)))
                stack.enter_context(patch.object(e.os, 'geteuid', return_value=0))
                stack.enter_context(patch('builtins.input', return_value='LOCAL-BACKUP-MAINTENANCE'))
                stack.enter_context(patch('sys.argv', ['executor', 'backup']))
                stack.enter_context(patch.object(e, 'read_transaction', side_effect=lambda _: copy.deepcopy(self.durable)))
                stack.enter_context(patch.object(e, 'restore_services', side_effect=lambda *a: self.restored.append(copy.deepcopy(a[-1]))))
                e.main()
            else:
                return e.perform_backup(c,m,safety,recovery,core,backup,{})

    def test_journal_failure_no_receipt(self):
        with self.assertRaisesRegex(RuntimeError, 'journal failure'):
            self.run_backup('journal', main=True)
        self.assertIsNone(self.published)
        self.assertEqual(self.durable['state'], 'OFFLINE')
        self.assertFalse(self.durable['backup_verified'])
        self.assertEqual(self.restored, [self.durable])
        self.assertNotIn('BACKUP_COMPLETE', self.stdout.getvalue())

    def test_receipt_only_after_durable_verification(self):
        rec = self.run_backup()
        at_publish = next(v for k,v in self.events if k == 'receipt')
        self.assertEqual(at_publish['state'], 'BACKUP_VERIFIED')
        self.assertTrue(at_publish['backup_verified'])
        self.assertEqual(rec, self.durable)
        self.assertEqual(self.published['result'], 'BACKUP_VERIFIED')
        self.assertFalse(self.published['production_enabled'])
        self.assertNotIn('services_restored', rec)

    def test_receipt_failure_truthful_archive_record_and_owned_recovery(self):
        with self.assertRaisesRegex(RuntimeError, 'receipt failure'):
            self.run_backup('receipt', main=True)
        self.assertIsNone(self.published)
        self.assertEqual(self.durable['state'], 'BACKUP_VERIFIED')
        self.assertTrue(self.durable['backup_verified'])
        self.assertNotIn('services_restored', self.durable)
        self.assertEqual(self.restored, [self.durable])
        self.assertNotIn('BACKUP_COMPLETE', self.stdout.getvalue())

    def test_failed_archive_verification_no_success(self):
        for failure in ('verify', 'hash'):
            with self.subTest(failure=failure):
                with self.assertRaises(RuntimeError):
                    self.run_backup(failure)
                self.assertIsNone(self.published)
                self.assertEqual(self.durable['state'], 'OFFLINE')
                self.assertFalse(self.durable['backup_verified'])

    def test_normal_main_restores_only_after_publication(self):
        self.run_backup(main=True)
        self.assertIsNotNone(self.published)
        self.assertEqual(self.restored, [self.durable])
        self.assertIn('BACKUP_COMPLETE:', self.stdout.getvalue())

    def test_visible_receipt_then_sync_failure_still_raises_and_recovers(self):
        with self.assertRaisesRegex(RuntimeError, 'receipt directory sync failure'):
            self.run_backup('directory-sync', main=True)
        at_publish = next(v for k, v in self.events if k == 'receipt')
        self.assertEqual(at_publish['state'], 'BACKUP_VERIFIED')
        self.assertTrue(at_publish['backup_verified'])
        self.assertIsNotNone(self.published)
        self.assertEqual(self.restored, [self.durable])
        self.assertNotIn('BACKUP_COMPLETE', self.stdout.getvalue())

    def test_explicit_recover_labels_archive_verification_without_receipt_claim(self):
        for verified in (True, False):
            with self.subTest(verified=verified), contextlib.ExitStack() as stack:
                def unexpected(*a, **kw):
                    raise AssertionError('unexpected host I/O: ' + repr(a))
                rec = dict(state='BACKUP_VERIFIED' if verified else 'OFFLINE',
                           backup_verified=verified)
                c = dict(operation_lock=lambda _: contextlib.nullcontext())
                m = dict(physical_console=lambda: None)
                # No receipt exists in this model; any attempted inspection fails.
                for name in ('open', 'read_bytes', 'read_text', 'exists', 'stat', 'lstat', 'glob'):
                    stack.enter_context(patch.object(Path, name, unexpected))
                stack.enter_context(patch('builtins.open', unexpected))
                stack.enter_context(patch.object(e.os, 'open', unexpected))
                stack.enter_context(patch.object(e, 'private', return_value=None))
                stack.enter_context(patch.object(e, 'load_modules', return_value=(c, m, None, None, None, None)))
                stack.enter_context(patch.object(e.os, 'geteuid', return_value=0))
                stack.enter_context(patch('builtins.input', return_value='LOCAL-BACKUP-MAINTENANCE'))
                stack.enter_context(patch('sys.argv', ['executor', 'recover']))
                stack.enter_context(patch.object(e, 'read_transaction', return_value=rec))
                restored = stack.enter_context(patch.object(e, 'restore_services'))
                output = stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
                e.main()
                restored.assert_called_once_with(c, m, None, None, rec)
                self.assertIn('RECOVERY_COMPLETE; archive verification recorded: ' + str(verified), output.getvalue())
                self.assertIn('receipt publication not checked', output.getvalue())
                self.assertNotIn('backup publication status', output.getvalue())
                self.assertNotIn('BACKUP_COMPLETE', output.getvalue())


if __name__ == '__main__':
    unittest.main()
