"""No live services, network, GTK session or device configuration."""
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

import home


class HomeTests(unittest.TestCase):
    def test_first_login_finished_and_invalid(self):
        with patch.object(home.wizard, 'read') as read:
            read.return_value = home.wizard.initial()
            self.assertEqual(home.preferences(), ('CloudStick', False))
            read.return_value = {'name': 'Office', 'finished': True}
            self.assertEqual(home.preferences(), ('Office', True))
            read.side_effect = ValueError()
            self.assertEqual(home.preferences(), ('CloudStick', None))

    def test_mixed_boot_and_missing_state(self):
        with patch.object(home.readings, 'service_status', return_value={'cloudstick-direct-ui.service': 'active'}), \
                patch.object(home.readings, 'readonly_mount', return_value=True), \
                patch.object(home.desktop_wifi, 'read_nm', return_value='wifi:connected'), \
                patch.object(home.cloudstick_status, 'boot_id', side_effect=['a', 'a', 'a', 'b', None]):
            self.assertEqual(home.measure(), ('Connected', 'Read-only', 'Running'))
            for _ in range(2):
                self.assertEqual(home.measure(), ('Unknown', 'Unconfirmed', 'Unknown'))

    def test_no_evidence_of_drive_or_network(self):
        with patch.object(home.readings, 'service_status', return_value={}), \
                patch.object(home.readings, 'readonly_mount', return_value=None), \
                patch.object(home.desktop_wifi, 'read_nm', side_effect=OSError), \
                patch.object(home.cloudstick_status, 'boot_id', return_value='a'):
            self.assertEqual(home.measure(), ('Unknown', 'Unconfirmed', 'Unknown'))

    def test_without_card_panel_only_unfinished_autostart_dispatches_wizard(self):
        for finished, auto in [(False, True), (True, True), (None, True), (False, False)]:
            ui = Mock()
            ui.Home.return_value.start.side_effect = lambda op, tick, start: tick()
            with tempfile.TemporaryDirectory() as folder, patch.dict(sys.modules, shell_ui=ui, dashboard_ui=ui), \
                    patch.object(home.Path, 'home', return_value=home.Path(folder)), \
                    patch.object(home, 'PANEL', home.Path(folder) / 'missing.py'), \
                    patch.object(home, 'ThreadPoolExecutor'), \
                    patch.object(home, 'preferences', return_value=('Office', finished)), \
                    patch.object(home.os, 'umask'), patch.object(home.subprocess, 'Popen') as launch:
                home.run(auto)
                self.assertEqual(launch.call_count, int(auto and finished is False))
                if launch.called:
                    self.assertEqual(launch.call_args.args[0][-1], str(home.HERE / 'graphical.py'))

    def test_failed_reading_invalidates_status_then_recovers(self):
        from concurrent.futures import Future
        ui = Mock()
        jobs = [Future() for _ in range(3)]
        jobs[0].set_result(('Connected', 'Read-only', 'Running'))
        jobs[1].set_exception(OSError('fixture'))
        jobs[2].set_result(('Disconnected', 'Unconfirmed', 'Stopped'))

        def simulate(open_app, tick, autostart):
            for second in (0, 1, 15, 16, 30, 31):
                clock.return_value = second
                tick()
                if second == 16:
                    ui.Home.return_value.values.assert_called_with(('Unavailable',) * 3)
            ui.Home.return_value.values.assert_called_with(jobs[2].result())

        ui.Home.return_value.start.side_effect = simulate
        with tempfile.TemporaryDirectory() as folder, patch.dict(sys.modules, shell_ui=ui, dashboard_ui=ui), \
                patch.object(home.Path, 'home', return_value=home.Path(folder)), \
                patch.object(home, 'ThreadPoolExecutor') as pool, \
                patch.object(home, 'preferences', return_value=('Office', True)), \
                patch.object(home.os, 'umask'), patch.object(home.time, 'monotonic') as clock:
            pool.return_value.submit.side_effect = jobs
            home.run(True)

    def test_slow_refresh_does_not_extend_old_reading(self):
        ui = Mock()
        first, slow, expired = Mock(), Mock(), Mock()
        first.exception.return_value = slow.exception.return_value = None
        first.result.return_value = ('Connected', 'Read-only', 'Running')
        slow.done.side_effect = [False, False, True]
        slow.result.return_value = ('Disconnected', 'Unconfirmed', 'Stopped')

        def simulate(open_app, tick, autostart):
            for second in (0, 1, 15, 19, 20, 26, 30, 62):
                clock.return_value = second
                tick()
                if second in (1, 15, 19):
                    expected = first.result.return_value
                elif second in (26, 30):
                    expected = slow.result.return_value
                else:
                    expected = ('Checking…',) * 3
                ui.Home.return_value.values.assert_called_with(expected)
            expired.result.assert_not_called()

        ui.Home.return_value.start.side_effect = simulate
        with tempfile.TemporaryDirectory() as folder, patch.dict(sys.modules, shell_ui=ui, dashboard_ui=ui), \
                patch.object(home.Path, 'home', return_value=home.Path(folder)), \
                patch.object(home, 'ThreadPoolExecutor') as pool, \
                patch.object(home, 'preferences', return_value=('Office', True)), \
                patch.object(home.os, 'umask'), patch.object(home.time, 'monotonic') as clock:
            pool.return_value.submit.side_effect = [first, slow, expired, Mock()]
            home.run(True)
