"""Temporary release identities and file fixtures only. No live connections."""
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import home_updates as updates


def healthy(data, autostart, commit):
    commit()


def broken(data, autostart, commit):
    raise ValueError('simulated startup failure')


class HomeUpdates(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.key = Path(temp.name) / 'ephemeral'
        subprocess.run(['/usr/bin/ssh-keygen', '-q', '-t', 'ed25519', '-N', '', '-C', 'test',
                        '-f', cls.key], check=True)
        cls.public = ' '.join(cls.key.with_suffix('.pub').read_text().split()[:2])

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        patches = patch.multiple(updates, STATE=self.folder / 'state', LOCAL=self.folder / 'feed',
                                 TRUST=self.folder / 'publisher')
        patches.start()
        self.addCleanup(patches.stop)
        updates.TRUST.write_text(self.public)
        self.package = self.sign(1)

    def sign(self, rev, **changes):
        data = json.loads(updates.payload(updates.HERE, rev))
        data.update(changes)
        body = updates.canonical(data)
        result = subprocess.run(['/usr/bin/ssh-keygen', '-Y', 'sign', '-f', self.key, '-n', updates.CHANNEL],
                                check=True, text=True, input=body, capture_output=True)
        return updates.canonical({'body': body, 'signature': result.stdout})

    def test_signed_failure_and_original_restore_never_report_current(self):
        updates.LOCAL.write_text(self.package)
        updates.stage(self.package)
        self.assertFalse(updates.activate(False, broken))
        active = updates.load()['active']
        with updates.live_home(updates.verify(active) if active else None):
            self.assertEqual(updates.offer_report(), {'status': 'home_held', 'home_revision': 0, 'home_outcome': 'failed'})
        with self.assertRaises(ValueError):
            updates.stage(self.package)
        second = self.sign(2)
        updates.LOCAL.write_text(second)
        active = updates.load()['active']
        with updates.live_home(updates.verify(active) if active else None):
            self.assertEqual(updates.inspect_offer(), 'update_available')
        updates.stage(second)
        self.assertTrue(updates.activate(False, healthy))
        active = updates.load()['active']
        with updates.live_home(updates.verify(active) if active else None):
            self.assertEqual(updates.offer_report(), {'status': 'home_current', 'home_revision': 2, 'home_outcome': 'installed'})
        updates.rollback()
        self.assertEqual(updates.inspect_offer(), 'update_already_queued')
        self.assertFalse(updates.activate(False, healthy))
        active = updates.load()['active']
        with updates.live_home(updates.verify(active) if active else None):
            self.assertEqual(updates.offer_report(), {'status': 'home_held', 'home_revision': 0, 'home_outcome': 'restored'})
        with self.assertRaises(ValueError):
            updates.stage(second)

    def test_signed_rollback_checks_selected_content_and_keeps_highest(self):
        second = self.sign(2)
        for raw in (self.package, second):
            updates.stage(raw)
            self.assertTrue(updates.activate(False, healthy))
        updates.LOCAL.write_text(self.sign(2, files=dict.fromkeys(updates.MODULES, 'other')))
        active = updates.load()['active']
        with updates.live_home(updates.verify(active) if active else None):
            self.assertEqual(updates.inspect_offer(), 'home_held')
        updates.LOCAL.write_text(second)
        updates.rollback()
        self.assertTrue(updates.activate(False, healthy))
        initial = updates.STATE.read_bytes()
        active = updates.load()['active']
        with updates.live_home(updates.verify(active) if active else None):
            self.assertEqual(updates.offer_report(), {'status': 'home_held', 'home_revision': 1, 'home_outcome': 'restored'})
        self.assertEqual(updates.load()['highest'], 2)
        self.assertEqual(initial, updates.STATE.read_bytes())

    def test_offer_does_not_confirm_a_changed_or_damaged_active_release(self):
        updates.LOCAL.write_text(self.package)
        updates.stage(self.package)
        updates.activate(False, healthy)
        initial = updates.load()
        changed = dict(initial, event='interrupted')
        with patch.object(updates, 'load', side_effect=[initial, changed]), self.assertRaises(ValueError):
            updates.inspect_offer()
        updates.save(dict(initial, active='damaged'))
        with self.assertRaises(ValueError):
            updates.inspect_offer()

    def test_original_after_lost_fallback_save_never_confirms_install(self):
        import sys
        updates.LOCAL.write_text(self.package)
        updates.stage(self.package)
        updates.activate(False, healthy)
        before = updates.STATE.read_bytes()
        home = Mock()
        home.preferences.return_value = (None, True)
        run = updates.activate

        def late(data, auto, commit):
            commit()
            self.assertEqual(updates.offer_report()['status'], 'home_current')
            raise ValueError('Synthetic late exit')

        def original(auto):
            self.assertTrue(updates.observed(None))
            self.assertEqual(updates.offer_report(), 'check_unconfirmed')

        home.run.side_effect = original
        with (patch.dict(sys.modules, home=home), patch.object(Path, 'home', return_value=self.folder),
              patch.object(updates, 'activate', side_effect=lambda flag: run(flag, late)),
              patch.object(updates, 'save', side_effect=OSError) as save):
            updates.launch(False)
        self.assertEqual(save.call_args.args[0]['event'], 'late')
        home.run.assert_called_once_with(False)
        self.assertEqual(before, updates.STATE.read_bytes())
        self.assertEqual(updates.offer_report(), 'check_unconfirmed')
        with self.assertRaises(ValueError):
            updates.stage(self.package)

    def test_proof_is_live_and_bound_to_content(self):
        one = updates.verify(self.package)
        different = updates.verify(self.sign(1, files=dict.fromkeys(updates.MODULES, 'different')))
        with updates.live_home(one):
            self.assertTrue(updates.observed(one))
            self.assertFalse(updates.observed(different))
            self.assertFalse(updates.observed(None))
        updates._live_path(one).touch()
        self.assertFalse(updates.observed(one))

    def test_manual_queue_and_original_restore(self):
        updates.stage(self.package)
        self.assertEqual(updates.load()['active'], '')
        self.assertTrue(updates.activate(True, healthy))
        self.assertEqual(updates.load()['active'], self.package)
        updates.rollback()
        self.assertFalse(updates.activate(False, healthy))
        self.assertEqual(updates.load()['active'], '')
        self.assertEqual(updates.load()['event'], 'restored')
        with self.assertRaises(ValueError):
            updates.stage(self.package)

    def test_automatic_requires_opt_in(self):
        with self.assertRaises(ValueError):
            updates.stage(self.package, automatic=True)
        updates.save(dict(updates.initial(), automatic=True))
        updates.stage(self.package, automatic=True)
        updates.activate(True, healthy)
        self.assertTrue(updates.load()['automatic'])
        self.assertEqual(updates.STATE.stat().st_mode & 0o777, 0o600)

    def test_restore_prior_update(self):
        updates.stage(self.package)
        updates.activate(False, healthy)
        updates.stage(self.sign(2))
        updates.activate(False, healthy)
        updates.rollback()
        updates.activate(False, healthy)
        self.assertEqual(updates.load()['active'], self.package)
        self.assertEqual(updates.load()['highest'], 2)

    def test_bad_start_keeps_previous(self):
        updates.stage(self.package)
        updates.activate(False, healthy)
        updates.stage(self.sign(2))
        attempts = []

        def runner(data, autostart, commit):
            attempts.append(data['revision'])
            if len(attempts) == 1:
                raise TimeoutError
            commit()

        updates.activate(False, runner)
        self.assertEqual(attempts, [2, 1])
        self.assertEqual(updates.load()['active'], self.package)
        self.assertEqual(updates.load()['event'], 'failed')

    def test_consumed_trial_is_not_replayed(self):
        updates.stage(self.package)
        with self.assertRaises(SystemExit):
            updates.activate(False, Mock(side_effect=SystemExit))
        self.assertEqual(updates.load()['event'], 'interrupted')
        self.assertFalse(updates.activate(False, broken))
        with self.assertRaises(ValueError):
            updates.stage(self.package)

    def test_corrupt_active_falls_back(self):
        updates.save(dict(updates.initial(), active='corrupt', highest=1))
        runner = Mock()
        self.assertFalse(updates.activate(False, runner))
        runner.assert_not_called()
        self.assertEqual(updates.load()['event'], 'fallback')

    def test_recheck_after_queuing(self):
        updates.stage(self.package)
        updates.TRUST.unlink()
        runner = Mock()
        self.assertFalse(updates.activate(False, runner))
        runner.assert_not_called()
        self.assertEqual(updates.load()['event'], 'failed')

    def test_invalid_signed_inputs(self):
        for bad in [self.sign(0), self.sign(True), self.sign(1, channel='other'),
                    self.sign(1, files={'../unexpected.py': 'bad'}), self.sign(1, extra=1),
                    self.package.replace('dashboard.py', 'different.py'), self.package + ' ',
                    'a' * (updates.LIMIT + 1), '{}']:
            with self.assertRaises(updates.ERRORS):
                updates.stage(bad)
            self.assertFalse(updates.STATE.exists())

    def test_pending_cannot_be_overwritten(self):
        updates.stage(self.package)
        with self.assertRaises(ValueError):
            updates.stage(self.sign(2))
        with self.assertRaises(ValueError):
            updates.rollback()
        self.assertEqual(updates.load()['pending'], self.package)

    def test_storage_failure_preserves_state(self):
        updates.save(updates.initial())
        with patch.object(os, 'replace', side_effect=OSError), self.assertRaises(OSError):
            updates.stage(self.package)
        self.assertEqual(updates.load(), updates.initial())

    def test_corrupt_state_cannot_install(self):
        for bad in ('[]', '{}', 'null', 'malformed'):
            updates.STATE.write_text(bad)
            with self.assertRaises(ValueError):
                updates.stage(self.package)
            self.assertEqual(updates.STATE.read_text(), bad)

    def test_offline_and_unprovisioned(self):
        with patch.object(updates.http.client, 'HTTPSConnection') as connect:
            updates.LOCAL.write_text(self.package)
            self.assertEqual(updates.fetch(), self.package)
            updates.TRUST.unlink()
            with self.assertRaises(ValueError):
                updates.fetch()
            connect.assert_not_called()

    def test_https_size_and_redirect(self):
        with patch.object(updates.http.client, 'HTTPSConnection') as connect:
            response = connect.return_value.getresponse.return_value
            response.status = 302
            with self.assertRaises(ValueError):
                updates.download()
            response.status = 200
            response.read.return_value = b'x' * (updates.LIMIT + 1)
            with self.assertRaises(ValueError):
                updates.download()
            response.read.return_value = self.package.encode()
            self.assertEqual(updates.download(), self.package)
            connect.assert_called_with('raw.githubusercontent.com', timeout=10)
            self.assertEqual(connect.return_value.close.call_count, 3)

    def test_committed_trial_with_new_queue_then_failure(self):
        second = self.sign(2)
        updates.stage(self.package)

        def late(data, autostart, commit):
            commit()
            updates.stage(second)
            raise OSError('after queue')

        self.assertTrue(updates.activate(False, late))
        state = updates.load()
        self.assertEqual(state['active'], self.package)
        self.assertEqual(state['pending'], second)
        self.assertEqual(state['highest'], 2)
        self.assertEqual(state['event'], 'queued')
        self.assertTrue(updates.activate(False, healthy))
        self.assertEqual(updates.load()['active'], second)
        with self.assertRaises(ValueError):
            updates.stage(self.package)

    def test_committed_trial_with_rollback_to_base_then_failure(self):
        updates.stage(self.package)

        def late(data, autostart, commit):
            commit()
            updates.rollback()
            raise ValueError('after rollback choice')

        self.assertTrue(updates.activate(False, late))
        state = updates.load()
        self.assertEqual(state['pending'], updates.BASE)
        self.assertEqual(state['event'], 'restore')
        self.assertFalse(updates.activate(False, healthy))
        self.assertEqual(updates.load()['event'], 'restored')
        self.assertEqual(updates.load()['highest'], 1)

    def test_active_release_with_queued_rollback_then_failure(self):
        updates.stage(self.package)
        updates.activate(False, healthy)
        second = self.sign(2)
        updates.stage(second)
        updates.activate(False, healthy)

        def late(data, autostart, commit):
            commit()
            updates.rollback()
            raise TimeoutError

        self.assertTrue(updates.activate(False, late))
        self.assertEqual(updates.load()['pending'], self.package)
        self.assertEqual(updates.load()['previous'], self.package)
        self.assertTrue(updates.activate(False, healthy))
        self.assertEqual(updates.load()['active'], self.package)
        self.assertEqual(updates.load()['highest'], 2)
        with self.assertRaises(ValueError):
            updates.stage(second)

    def test_active_release_with_new_automatic_queue_then_failure(self):
        updates.save(dict(updates.initial(), automatic=True))
        updates.stage(self.package, automatic=True)
        updates.activate(False, healthy)
        second = self.sign(2)

        def late(data, autostart, commit):
            commit()
            updates.stage(second, automatic=True)
            raise OSError

        self.assertTrue(updates.activate(False, late))
        self.assertTrue(updates.load()['automatic'])
        self.assertEqual(updates.load()['pending'], second)
        self.assertEqual(updates.load()['highest'], 2)

    def test_late_failure_without_pending_keeps_highest(self):
        updates.stage(self.package)

        def late(data, autostart, commit):
            commit()
            raise ValueError

        self.assertFalse(updates.activate(False, late))
        state = updates.load()
        self.assertEqual(state['active'], updates.BASE)
        self.assertEqual(state['event'], 'late')
        self.assertEqual(state['highest'], 1)

    def test_ambiguous_late_state_is_never_overwritten(self):
        updates.stage(self.package)

        def late(data, autostart, commit):
            commit()
            updates.STATE.write_text('unreadable')
            raise ValueError

        self.assertFalse(updates.activate(False, late))
        self.assertEqual(updates.STATE.read_text(), 'unreadable')

    def test_fallback_keeps_signed_predecessor_for_explicit_restore_only(self):
        second = self.sign(2)

        def late(data, autostart, commit):
            commit()
            raise ValueError

        for failure in (broken, late):
            updates.save(updates.initial())
            updates.stage(self.package)
            updates.activate(False, healthy)
            updates.stage(second)
            if failure is broken:
                updates.activate(False, healthy)
            self.assertFalse(updates.activate(False, failure))
            state = updates.load()
            self.assertEqual(state['active'], updates.BASE)
            self.assertEqual(state['previous'], self.package)
            self.assertIsNone(state['pending'])
            self.assertFalse(state['automatic'])
            self.assertEqual(state['highest'], 2)
            self.assertFalse(updates.activate(False, self.fail))
            updates.rollback()
            self.assertTrue(updates.activate(False, healthy))
            self.assertEqual(updates.load()['active'], self.package)
            with self.assertRaises(ValueError):
                updates.stage(second)

    def test_fallback_does_not_offer_invalid_or_failed_release(self):
        for previous in (updates.BASE, self.package, 'invalid'):
            updates.save(dict(updates.initial(), active=self.package, previous=previous, highest=1))
            self.assertFalse(updates.activate(False, broken))
            self.assertIsNone(updates.load()['previous'])
