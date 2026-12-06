"""Disposable namespace fixtures only; directory fsync is observed/injected."""
import importlib.util
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

CORE = Path(__file__).resolve().parents[1] / 'installer/payload/opt/cloudstick-storage/storage_core.py'
spec = importlib.util.spec_from_file_location('rollback_core', os.environ.get('ROLLBACK_CORE', str(CORE)))
core = importlib.util.module_from_spec(spec)
spec.loader.exec_module(core)

class Durability(unittest.TestCase):
    def fixture(self, root, state, distinct):
        parents = [root / n for n in ('live-dir', 'candidate-dir', 'old-dir')] if distinct else [root] * 3
        for p in set(parents):
            p.mkdir(exist_ok=True)
        live, cand, old = [p / n for p, n in zip(parents, ('live', 'candidate', 'old'))]
        live.write_bytes(b'original'); cand.write_bytes(b'expanded')
        live.chmod(0o600); cand.chmod(0o600)
        j = dict(original=core.identity(live), expanded=core.identity(cand))
        if state != 'BEFORE':
            core.exchange(live, cand)
        if state == 'AFTER':
            os.rename(cand, old)
        return live, cand, old, j

    def test_after_replay_barrier_before_final_checkpoint(self):
        for distinct in (False, True):
            with self.subTest(distinct=distinct), tempfile.TemporaryDirectory() as d:
                live, cand, old, j = self.fixture(Path(d), 'AFTER', distinct)
                events = []
                with patch.object(core, 'syncdir', side_effect=lambda p: events.append(p)), patch.object(core.os, 'rename', side_effect=AssertionError('unexpected rename')), patch.object(core, 'exchange', side_effect=AssertionError('unexpected exchange')):
                    core.switch(live, cand, old, j, lambda: events.append('checkpoint'))
                self.assertEqual(events[-1], 'checkpoint')
                self.assertIn(cand.parent, events[:-1]); self.assertIn(old.parent, events[:-1])

    def test_sync_failure_propagates_and_replay_retries(self):
        for failed_parent in ('candidate', 'old'):
            with self.subTest(parent=failed_parent), tempfile.TemporaryDirectory() as d:
                live, cand, old, j = self.fixture(Path(d), 'EXCHANGED', True)
                events = []
                target = cand.parent if failed_parent == 'candidate' else old.parent
                def sync(p):
                    events.append(p)
                    if p == target:
                        raise OSError('injected directory fsync failure')
                with patch.object(core, 'syncdir', side_effect=sync):
                    with self.assertRaises(OSError):
                        core.switch(live, cand, old, j, lambda: events.append('checkpoint'))
                self.assertNotEqual(events[-1], 'checkpoint')
                self.assertEqual(core.layout(live, cand, old, j), 'AFTER')
                with patch.object(core, 'syncdir') as barrier:
                    core.switch(live, cand, old, j)
                self.assertIn(unittest.mock.call(cand.parent), barrier.call_args_list)
                self.assertIn(unittest.mock.call(old.parent), barrier.call_args_list)

    def test_before_and_exchanged_and_repeated_replay(self):
        for state in ('BEFORE', 'EXCHANGED'):
            for distinct in (False, True):
                with self.subTest(state=state, distinct=distinct), tempfile.TemporaryDirectory() as d:
                    live, cand, old, j = self.fixture(Path(d), state, distinct)
                    for replay in range(2):
                        events = []
                        with patch.object(core, 'syncdir', side_effect=lambda p: events.append(p)):
                            core.switch(live, cand, old, j, lambda: events.append('checkpoint'))
                        self.assertEqual(events[-1], 'checkpoint')
                        self.assertIn(cand.parent, events[:-1]); self.assertIn(old.parent, events[:-1])
                        self.assertEqual(core.layout(live, cand, old, j), 'AFTER')
                        self.assertEqual(live.read_bytes(), b'expanded')
                        self.assertEqual(old.read_bytes(), b'original')

    def test_invalid_layout_fails_without_mutation_or_checkpoint(self):
        for state in ('BEFORE', 'EXCHANGED', 'AFTER'):
            with self.subTest(state=state), tempfile.TemporaryDirectory() as d:
                live, cand, old, j = self.fixture(Path(d), state, True)
                if state == 'AFTER':
                    cand.write_bytes(b'unexpected')
                else:
                    old.write_bytes(b'protected rollback')
                snapshot = {p: p.read_bytes() for p in (live, cand, old) if p.exists()}
                with patch.object(core, 'syncdir') as sync, patch.object(core, 'exchange') as exchange, patch.object(core.os, 'rename') as rename:
                    checkpoint = unittest.mock.MagicMock()
                    with self.assertRaises(RuntimeError):
                        core.switch(live, cand, old, j, checkpoint)
                    sync.assert_not_called(); exchange.assert_not_called(); rename.assert_not_called(); checkpoint.assert_not_called()
                self.assertEqual(snapshot, {p: p.read_bytes() for p in (live, cand, old) if p.exists()})

if __name__ == '__main__':
    unittest.main()
