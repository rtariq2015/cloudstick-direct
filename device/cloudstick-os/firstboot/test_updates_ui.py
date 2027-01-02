"""Exercise the serialized Home updater without a display, network or real state."""
import importlib
import queue
import sys
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import Mock, patch

import home_updates as updates


class UpdateControls(unittest.TestCase):
    def setUp(self):
        loop = Mock()
        self.events = queue.Queue()
        loop.GLib.idle_add.side_effect = lambda callback, future: self.events.put((callback, future))
        with patch.dict(sys.modules, {'gi.repository': loop}):
            # The GTK integration suite may already have loaded the real GLib.
            sys.modules.pop("updates_ui", None)
            module = importlib.import_module('updates_ui')
        self.controls = module.Controls.__new__(module.Controls)
        controls = self.controls
        controls.app = Mock(finished=True)
        controls.busy = controls.closed = controls.syncing = False
        controls.timer = controls.offer = None
        controls.pool = ThreadPoolExecutor(max_workers=1)
        self.addCleanup(controls.close)
        for name in ('info', 'status', 'version', 'auto', 'check', 'install', 'restore'):
            setattr(controls, name, Mock())
        self.state = updates.initial()
        self.calls = []
        self.main = threading.get_ident()

        def load():
            self.calls.append(threading.get_ident())
            return self.state.copy()

        def save(state):
            self.calls.append(threading.get_ident())
            self.state = state.copy()

        overrides = patch.multiple(updates, observed=Mock(return_value=True), TRUST=Mock(), load=load, save=save,
                                   verify=Mock(return_value={'revision': 1}), fetch=Mock(return_value='offer'))
        overrides.start()
        self.addCleanup(overrides.stop)

    def finish(self):
        callback, future = self.events.get(timeout=5)
        self.assertTrue(self.controls.busy)
        self.assertTrue(future.done())
        callback(future)
        self.assertFalse(self.controls.busy)

    def test_check_distinguishes_installed_and_held(self):
        self.state.update(active='offer', event='installed', highest=1)
        self.controls.search()
        self.finish()
        self.controls.info.set_text.assert_called_with('Home matches the signed release.')
        self.state.update(event='restored', highest=2)
        self.controls.search()
        self.finish()
        self.controls.status.set_text.assert_called_with('Previous version restored')
        self.assertIn('will not be installed automatically', self.controls.info.set_text.call_args.args[0])

    def test_missing_or_lost_live_proof_clears_confirmation(self):
        self.state.update(active='offer', event='installed', highest=1)
        self.controls.search()
        self.finish()
        for sequence in ([False], [True, False], [True, True, False]):
            with patch.object(updates, 'observed', side_effect=sequence):
                self.controls.search()
                self.finish()
                self.controls.version.set_text.assert_called_with('Version unconfirmed')
                self.controls.install.set_sensitive.assert_called_with(False)
                self.assertIsNone(self.controls.offer)

    def test_one_worker_for_checks_and_mutations(self):
        controls = self.controls
        controls.refresh()
        self.finish()
        controls.submit('toggle', True)
        self.finish()
        controls.search()
        self.finish()
        self.assertEqual(self.state['pending'], 'offer')
        self.assertEqual(len(set(self.calls)), 1)
        self.assertNotIn(self.main, self.calls)

    def test_slow_verification_leaves_ui_free_and_blocks_second_action(self):
        entered = threading.Event()
        release = threading.Event()
        controls = self.controls
        self.state['active'] = 'signed'

        def slow(raw):
            entered.set()
            release.wait(5)
            return {'revision': 1}

        with patch.object(updates, 'verify', side_effect=slow):
            try:
                controls.refresh()
                self.assertTrue(entered.wait(3))
                self.assertTrue(self.events.empty())
                controls.submit('toggle', True)
                controls.auto.set_sensitive.assert_called_with(False)
            finally:
                release.set()
            self.finish()
        self.assertFalse(self.state['automatic'])
        self.assertEqual(len(self.calls), 2)

    def test_close_drains_save_without_late_widget_changes(self):
        controls = self.controls
        controls.submit('toggle', True)
        controls.close()
        self.assertTrue(self.state['automatic'])
        callback, future = self.events.get(timeout=2)
        self.assertFalse(callback(future))
        controls.auto.set_active.assert_not_called()

    def test_rollback_and_queue_run_off_the_main_thread(self):
        controls = self.controls
        controls.search()
        self.finish()
        controls.queue()
        self.finish()
        self.assertEqual(self.state['pending'], 'offer')
        self.state.update(pending=None, previous='', active='offer')
        controls.rollback()
        self.finish()
        self.assertEqual(self.state['pending'], '')
        self.assertEqual(self.state['event'], 'restore')
        self.assertNotIn(self.main, self.calls)
