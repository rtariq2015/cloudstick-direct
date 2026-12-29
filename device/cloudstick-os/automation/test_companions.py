"""Exercise the real file switch using disposable, unprivileged directories."""
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import companions as c
import device_update as d
import release


class CardSwitch(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.api = SimpleNamespace(raw=Path.read_bytes, trusted=Mock(), excluded=Mock(),
                                   HELPER=root / 'helper', atomic=self.write)
        for name in ('CARD', 'MONITOR', 'UNIT', 'PAYLOAD'):
            self.enterContext(patch.object(c, name, root / name.lower()))
        c.UNIT.write_bytes(b'fixed unit')
        self.enterContext(patch.object(c, 'UNIT_DIGEST', release.digest(b'fixed unit')))
        self.state = {'revision': 8}
        self.old, self.new = b'original', b'next'
        self.kits = {}
        original = c.inventory
        self.enterContext(patch.object(c, 'inventory', lambda p, **kw: original(p, os.getuid(), **kw)))
        for folder, version, data in ((c.CARD, c.OLD, self.old), (c.PAYLOAD, c.NEW, self.new)):
            watch = folder / c.WATCH
            watch.parent.mkdir(parents=True)
            watch.write_bytes(data)
            watch.chmod(0o644)
            for path in (folder, watch.parent, watch.parent.parent):
                path.chmod(0o755)
            self.kits[version] = c.inventory(folder)
        self.enterContext(patch.object(c, 'KITS', self.kits))
        self.enterContext(patch.object(c, 'WATCHES', {c.OLD: release.digest(self.old),
                                                     c.NEW: release.digest(self.new)}))
        self.state['kit'] = {'before': self.kits[c.OLD], 'after': self.kits[c.NEW]}
        self.write(c.MONITOR, self.old, 0o644)
        self.helper = self.api.HELPER / 'usb-recovery/usb_watch.py'
        self.helper.parent.mkdir(parents=True)
        self.helper.write_bytes(self.new)

    @staticmethod
    def write(path, data, mode):
        path.write_bytes(data)
        path.chmod(mode)

    def restore(self):
        self.helper.write_bytes(self.old)
        c.switch(self.api, self.state, restore=True)
        self.assertEqual(c.inventory(c.CARD), c.KITS[c.OLD])
        self.assertEqual(c.MONITOR.read_bytes(), self.old)

    def test_rollback_before_and_after_both_swaps(self):
        self.restore()
        self.helper.write_bytes(self.new)
        c.switch(self.api, self.state, restore=False)
        self.assertEqual(c.inventory(c.slot(self.state)), self.kits[c.OLD])
        self.assertEqual(c.MONITOR.read_bytes(), self.new)
        self.restore()
        self.restore()

    def test_interrupted_after_card_exchange(self):
        with patch.object(self.api, 'atomic', side_effect=InterruptedError), self.assertRaises(InterruptedError):
            c.switch(self.api, self.state, restore=False)
        self.assertEqual(c.inventory(c.CARD), c.KITS[c.NEW])
        self.assertEqual(c.MONITOR.read_bytes(), self.old)
        self.restore()

    def test_interrupted_during_reverse_exchange(self):
        c.switch(self.api, self.state, restore=False)
        with patch.object(self.api, 'atomic', side_effect=InterruptedError), self.assertRaises(InterruptedError):
            self.restore()
        self.assertEqual(c.inventory(c.CARD), c.KITS[c.OLD])
        self.assertEqual(c.MONITOR.read_bytes(), self.new)
        self.restore()

    def test_preserves_unknown_monitor(self):
        c.MONITOR.write_bytes(b'custom')
        with self.assertRaises(ValueError):
            c.switch(self.api, self.state, restore=False)
        self.assertEqual(c.MONITOR.read_bytes(), b'custom')
        self.assertEqual(c.inventory(c.CARD), c.KITS[c.OLD])

    def test_reject_modified_recovery_kit(self):
        c.switch(self.api, self.state, restore=False)
        (c.slot(self.state) / c.WATCH).write_bytes(b'wrong')
        with self.assertRaises(ValueError):
            self.restore()
        self.assertEqual(c.inventory(c.CARD), c.KITS[c.NEW])

    def test_refuse_kit_with_extra_link_or_unknown_file(self):
        extra = c.PAYLOAD / 'extra'
        extra.symlink_to(c.UNIT)
        with self.assertRaises(ValueError):
            c.switch(self.api, self.state, restore=False)
        extra.unlink()
        self.write(extra, b'unknown', 0o644)
        with self.assertRaises(ValueError):
            c.switch(self.api, self.state, restore=False)
        self.assertEqual(c.inventory(c.CARD), c.KITS[c.OLD])

    def test_release_refused_if_unit_changed(self):
        c.UNIT.write_bytes(b'custom')
        with self.assertRaises(ValueError):
            c.switch(self.api, self.state, restore=False)
        self.assertFalse(c.slot(self.state).exists())

    def test_no_swap_if_exclusion_lost(self):
        self.api.excluded.side_effect = [None, ValueError('busy'), None]
        with self.assertRaises(ValueError):
            c.switch(self.api, self.state, restore=False)
        self.assertEqual(c.inventory(c.CARD), c.KITS[c.OLD])
        self.restore()


class WatcherService(unittest.TestCase):
    def test_block_until_stopped(self):
        state = {'gadget': False, 'filen': False, 'running': [d.WATCHER]}
        with (patch.object(d, 'gates'), patch.object(d, 'system') as system,
              patch.object(d, 'active', side_effect=lambda u: u == d.WATCHER),
              patch.object(d, 'phase', side_effect=lambda u: 'deactivating' if u == d.WATCHER else 'inactive'),
              self.assertRaises(ValueError)):
            d.quiesce(state)
        system.assert_called_once_with('stop', d.WATCHER)

    def test_resume_watcher_only_if_running_before(self):
        for running in ([], [d.WATCHER]):
            state = {'outcome': 'recovered', 'running': running, 'gadget': True, 'filen': True}
            with (patch.object(d, 'release_hold'), patch.object(d, 'active', return_value=True),
                  patch.object(d, 'report'), patch.object(d, 'journal'),
                  patch.object(d, 'start_required') as start):
                d.resume(state, False)
            self.assertEqual([x.args[0] for x in start.call_args_list], [d.GADGET, *running, d.FILEN])

    def test_resume_interrupted_restore_once_only(self):
        for count in (1, 2):
            state = {'phase': 'restoring', 'kit': {}, 'restore_attempts': count}
            with (patch.object(d, 'read_state', return_value=state), patch.object(d, 'installer_lock'),
                  patch.object(d, 'report') as report, patch.object(d, 'recover') as recover):
                d.cycle(recovery_only=True)
                if count == 1:
                    recover.assert_called_once_with(state, True)
                else:
                    recover.assert_not_called()
                    report.assert_called_once_with('recovery-required')
