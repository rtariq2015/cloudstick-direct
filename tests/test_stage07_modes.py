"""Disposable unit admission/recovery fixtures; no service or device operations."""
import contextlib
import importlib.util
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'installer/payload/opt/cloudstick-storage/CloudStick_Storage_Stage07.py'
spec = importlib.util.spec_from_file_location('stage07', SOURCE)
s = importlib.util.module_from_spec(spec)
spec.loader.exec_module(s)

class Modes(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.base = self.root / 'units'
        self.base.mkdir()
        self.owner = os.geteuid()
        self.units = ('fixture.service',)
        self.unit = self.base / self.units[0]
        self.unit.write_bytes(b'synthetic unit')
        self.unit.chmod(0o644)

    def work(self):
        w = self.root / ('work' + str(len(list(self.root.iterdir()))))
        w.mkdir(mode=0o700)
        return w

    def test_supported_recovery(self):
        for mode in (0o600, 0o644, 0o640, 0o444):
            with self.subTest(mode=oct(mode)):
                self.unit.chmod(mode)
                w = self.work()
                j = s.snapshot(w, self.base, self.units, self.owner)
                self.assertEqual(s.load(w, self.units, self.owner), j)
                s.install_masks(w, self.base, self.units, self.owner)
                s.restore_files(w, self.base, self.units, self.owner)
                self.assertTrue(s.known(self.unit, j['units'][self.units[0]], self.owner))

    def test_unsupported_refusal(self):
        for mode in (0o400, 0o440, 0o500):
            with self.subTest(mode=oct(mode)):
                self.unit.chmod(mode)
                before = self.unit.lstat()
                w = self.work()
                with self.assertRaisesRegex(RuntimeError, 'Unexpected unit mode'):
                    s.snapshot(w, self.base, self.units, self.owner)
                self.assertFalse((w / 'journal.json').exists())
                self.assertEqual(list((w / 'saved').iterdir()), [])
                self.assertEqual(self.unit.lstat(), before)

    def test_existing_guards(self):
        for kind in ('symlink', 'directory', 'groupwrite', 'owner', 'hardlink'):
            with self.subTest(kind=kind):
                with tempfile.TemporaryDirectory() as t:
                    base = Path(t)
                    p = base / self.units[0]
                    if kind == 'symlink': p.symlink_to(self.unit)
                    elif kind == 'directory': p.mkdir()
                    else:
                        p.write_bytes(b'fixture')
                        p.chmod(0o664 if kind == 'groupwrite' else 0o644)
                        if kind == 'hardlink': os.link(p, base / 'alias')
                    w = self.work()
                    owner = self.owner
                    if kind == 'owner':
                        with self.assertRaisesRegex(RuntimeError, 'Unsafe file'): s.regular(p, self.owner + 1)
                        continue
                    with self.assertRaisesRegex(RuntimeError, 'Unsafe file'):
                        s.snapshot(w, base, self.units, owner)
                    self.assertFalse((w / 'journal.json').exists())

    def test_group_guard(self):
        w = self.work()
        before = self.unit.lstat()
        with patch.object(s.os, 'getegid', return_value=before.st_gid + 1):
            with self.assertRaisesRegex(RuntimeError, 'Unexpected unit group'):
                s.snapshot(w, self.base, self.units, self.owner)
        self.assertEqual(self.unit.lstat(), before)
        self.assertFalse((w / 'journal.json').exists())

    def test_rehearsal_refuses_before_mutation(self):
        self.unit.chmod(0o400)
        w = self.root / 'rehearsal'
        safety = Mock()
        safety.existing_locks.return_value = contextlib.nullcontext(lambda: None)
        snapshot = s.snapshot
        def local_snapshot(w, base, units, owner, *args):
            return snapshot(w, base, units, self.owner, *args)
        props = dict(LoadState='loaded', FragmentPath=str(self.unit), ActiveState='active')
        with patch.multiple(s, BASE=self.base, ROOT=self.root, WORK=w, UNITS=self.units, START=self.units), patch.object(s, 'local_gate'), patch.object(s, 'snapshot', side_effect=local_snapshot), patch.object(s, 'load04', return_value=safety), patch.object(s, 'props', return_value=props), patch.object(s, 'image_id', return_value=['synthetic']), patch.object(s, 'install_masks') as masks, patch.object(s, 'run') as run, patch.object(s, 'reload') as reload, patch.object(s, 'restore_live') as restore:
            with self.assertRaisesRegex(RuntimeError, 'Unexpected unit mode'): s.rehearse()
            for callback in (masks, run, reload, restore, safety.offline_gate): callback.assert_not_called()
        self.assertFalse((w / 'journal.json').exists())

    def test_backup_refuses_before_mutation(self):
        import runpy
        import sys
        sources = SOURCE.parent
        with patch.object(sys, 'argv', ['fixture', str(sources)]):
            ns = runpy.run_path(str(sources / 'backup-release-v1/test_integration.py'))
        fixture = ns['Test']()
        with tempfile.TemporaryDirectory() as t:
            state, ops, backups, live, base, c, m, safety, recovery, core, backup, events = fixture.fixture(Path(t))
            (base / recovery.UNITS[0]).chmod(0o440)
            m['stop_before_mask'] = Mock()
            recovery.install_masks = Mock()
            recovery.reload = Mock()
            safety.offline_gate = Mock()
            with patch.multiple(ns['e'], STATE=state, OPS=ops, BACKUPS=backups, LIVE=live, private=lambda p: None):
                with self.assertRaisesRegex(RuntimeError, 'Unexpected unit mode'):
                    ns['e'].perform_backup(c, m, safety, recovery, core, backup)
            for callback in (m['stop_before_mask'], recovery.install_masks, recovery.reload, safety.offline_gate):
                callback.assert_not_called()
            self.assertEqual(events, [])
            self.assertFalse((state / 'transaction.json').exists())

if __name__ == '__main__': unittest.main(verbosity=2)
