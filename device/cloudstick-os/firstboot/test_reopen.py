"""Synthetic same-boot preparation and local account status. No services or network."""
import importlib.util
import json
import stat
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

HERE = Path(__file__).resolve().parent
sys.path.extend([str(HERE.parent / 'image/card'), str(HERE / '../../../installer/setup')])
import setup_progress as progress
import tailscale_activate as ts

spec = importlib.util.spec_from_file_location('offline_setup', HERE / 'setup_ui.py')
ui = importlib.util.module_from_spec(spec)
with patch.dict(sys.modules, dashboard_ui=Mock(CSS=b'')):
    spec.loader.exec_module(ui)


class Restart(unittest.TestCase):
    def setUp(self):
        folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.multiple(progress, BOOT=folder/'boot', PREPARED=folder/'marker',
                                         STATUS=folder/'status', STARTUP=folder/'startup'))
        progress.BOOT.write_text('12345678-1234-1234-1234-123456789abc')
        self.unit = Mock(name='unit')
        self.unit.name = 'cloudstick-sd-finalize.service'
        self.info = SimpleNamespace(st_mode=stat.S_IFREG | 0o644, st_uid=0, st_dev=1,
                                    st_ino=21, st_ctime_ns=22)
        self.unit.lstat.return_value = self.info
        self.command = self.enterContext(patch.object(
            progress, 'command', return_value='Result=success\nActiveState=inactive'))

    def test_later_reopens_without_automatic_restart(self):
        self.assertFalse(progress.restart_available(self.unit))
        self.assertTrue(progress.remember_preparation(self.unit))
        app = Mock(stage='pending', auto_restart=False, busy=False, closed=False)
        app.card.UNIT = self.unit
        app.card.status.return_value = 'pending'
        ui.Setup.installation(app)
        app.show.assert_called_once_with('Restart and continue', app.restart, app.close, 'Later')
        app.countdown.assert_not_called()
        progress.BOOT.write_text('12345678-1234-1234-1234-123456789abd')
        ui.Setup.restart(app)
        app.pool.submit.assert_not_called()
        self.assertFalse(progress.restart_available(self.unit))

    def test_reject_changed_unit_startup_and_uncertain_service(self):
        self.assertTrue(progress.remember_preparation(self.unit))
        self.assertTrue(progress.restart_available(self.unit))
        for path in (progress.STARTUP, progress.STATUS):
            path.touch()
            self.assertFalse(progress.restart_available(self.unit))
            path.unlink()
        self.info.st_ino += 1
        self.assertFalse(progress.restart_available(self.unit))
        self.info.st_ino -= 1
        for result in ('', 'Result=success\nActiveState=activating', 'Result=failed\nActiveState=inactive'):
            self.command.return_value = result
            self.assertFalse(progress.restart_available(self.unit))


class Accounts(unittest.TestCase):
    def setUp(self):
        self.measure = self.enterContext(patch.object(ui.dashboard, 'measure', autospec=True, return_value={
            'setup': 'ready', 'address': 'secret.example', 'filen_service': 'Running', 'tailscale_service': 'Running'}))
        self.command = self.enterContext(patch.object(progress, 'command'))
        self.status = {'BackendState': 'Running', 'Self': {'Online': True, 'DNSName': 'unit.example.ts.net.'}}

    def test_local_readback_without_raw_identity_or_external_success(self):
        host = 'unit.example.ts.net:443'
        route = {'TCP': {'443': {'HTTPS': True}}, 'AllowFunnel': {host: True},
                 'Web': {host: {'Handlers': {'/': {'Proxy': ts.FUNNEL_TARGET}}}}}
        self.command.side_effect = [json.dumps(self.status), json.dumps(route)]
        data = ui.account_readings()
        self.measure.assert_called_once_with(connection_info=False)
        self.assertEqual(data['private'], 'Tailscale is connected.')
        self.assertIn('Public access not checked', data['public'])
        self.assertIn('Cloud sign-in not checked', data['backup'])
        self.assertNotIn('example', str(data))
        self.assertEqual([c.args[0][1:] for c in self.command.call_args_list],
                         [['status', '--json', '--peers=false'], ['funnel', 'status', '--json']])

    def test_lost_status_does_not_reuse_success(self):
        self.command.side_effect = [json.dumps(self.status), '{}', '{"BackendState":"NeedsLogin"}', '']
        first = ui.account_readings()
        self.assertIn('connected', first['private'])
        self.assertNotIn('public', first)
        self.assertEqual(ui.account_readings()['private'], 'Sign-in required.')
        self.assertNotIn('private', ui.account_readings())
        self.measure.return_value = {}
        self.assertEqual(ui.account_readings(), {})
