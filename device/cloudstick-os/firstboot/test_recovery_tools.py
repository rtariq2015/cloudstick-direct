"""Synthetic disk, Wi-Fi and desktop timing checks. Never reach NetworkManager."""
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock, patch

import home
import recovery_tools as tools

GIB = tools.GIB


class Calculator(unittest.TestCase):
    def test_fresh_boundary(self):
        for size in tools.SIZES:
            needed = size * GIB + tools.RESERVE
            free, required, result = tools.estimate((needed, 0), size)
            self.assertEqual(free, required)
            self.assertEqual(required, f'{size + 10.25:.2f} GiB')
            self.assertIn('0.00 GiB left', result)
            self.assertIn('more free space', tools.estimate((needed - 1, 0), size)[2])

    def test_existing_drive(self):
        for size in (8, 24, 32):
            needed = (16 + size) * GIB + tools.RESERVE
            _, required, result = tools.estimate((needed, 16 * GIB), size)
            self.assertEqual(required, f'{size + 26.25:.2f} GiB')
            self.assertIn('fit still needs checking', result)
            self.assertIn('more free space', tools.estimate((needed - 1, 16 * GIB), size)[2])
        self.assertEqual(tools.estimate((0, 16 * GIB), 16)[1], 'No change')

    def test_unconfirmed_and_bad_input(self):
        self.assertEqual(tools.estimate(None, 16)[0], 'Unavailable')
        for target in ('16', True, -1, 0, 17, 64):
            with self.assertRaises(ValueError):
                tools.estimate((10 * GIB, 0), target)

    def test_fresh_and_symlink(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertEqual(tools.capacity('new', root)[1], 0)
            for setup in ['ready', 'pending', 'check']:
                self.assertIsNone(tools.capacity(setup, root))
            (root / 'piusb.img').symlink_to('absent')
            self.assertIsNone(tools.capacity('new', root))
            self.assertIsNone(tools.capacity('ready', root))

    def test_metadata_only(self):
        image = SimpleNamespace(st_uid=0, st_mode=stat.S_IFREG | 0o600, st_nlink=1,
                                st_dev=4, st_size=16 * GIB)
        root = Mock()
        root.__truediv__ = Mock(return_value=root)
        root.lstat.return_value = image
        root.stat.return_value.st_dev = 4
        fs = SimpleNamespace(f_flag=0, f_frsize=4096, f_bavail=1024)
        with patch.object(os, 'statvfs', return_value=fs):
            self.assertEqual(tools.capacity('ready', root), (4194304, 16 * GIB))
            self.assertIsNone(tools.capacity('new', root))
            for key, value in [('st_uid', 1000), ('st_mode', stat.S_IFREG | 0o666),
                               ('st_nlink', 2), ('st_dev', 5), ('st_size', 15 * GIB)]:
                with patch.object(image, key, value):
                    self.assertIsNone(tools.capacity('ready', root))
            fs.f_flag = os.ST_RDONLY
            self.assertIsNone(tools.capacity('ready', root))
            root.open.assert_not_called()

    def test_io_error(self):
        with patch.object(os, 'statvfs', side_effect=OSError):
            self.assertIsNone(tools.capacity('ready'))


class Recovery(unittest.TestCase):
    def test_discovery_only(self):
        read = Mock(side_effect=['enabled', '30 (disconnected)\nyes', ''])
        self.assertEqual(tools.retry_scan(read), tools.SCAN_OK)
        self.assertEqual(read.call_count, 3)
        read.assert_called_with('device', 'wifi', 'rescan', 'ifname', 'wlan0')

    def test_disabled_or_busy(self):
        for steps in [['disabled'], ['unknown'], ['enabled', '30\nno'], ['enabled', '100\nyes'],
                      ['enabled', '30'], ['enabled', '40\nyes'], ['enabled', '30\nyes\nextra']]:
            read = Mock(side_effect=steps)
            self.assertNotEqual(tools.retry_scan(read), tools.SCAN_OK)
            self.assertEqual(read.call_count, len(steps))

    def test_failures(self):
        for exc in [OSError(), subprocess.TimeoutExpired('nmcli', 12),
                    subprocess.CalledProcessError(1, 'nmcli')]:
            read = Mock(side_effect=['enabled', '30\nyes', exc])
            self.assertEqual(tools.retry_scan(read), tools.SCAN_ERROR)

    def test_guidance(self):
        self.assertIn('terms', tools.guidance('Connected', 'Sign-in needed'))
        self.assertIn('Retry', tools.guidance('Disconnected', 'Wi-Fi offline'))
        self.assertIn('No changes', tools.guidance('Unknown', 'Unknown'))
        self.assertIn('Check internet', tools.guidance('Connected', 'Limited access'))

    def test_retry_cooldown(self):
        ui = Mock()
        image = MagicMock()
        clock = Mock(return_value=0)
        executor = Mock()
        future = Mock()
        future.done.side_effect = [False, True]
        executor.return_value.submit.side_effect = lambda fn: future if fn is tools.retry_scan else Mock(done=Mock(return_value=False))
        future.result.return_value = tools.SCAN_OK

        def simulate(action, tick, auto):
            action('retry')
            action('retry')
            tick()
            clock.return_value = 2
            tick()
            ui.Home.return_value.scanning.assert_called_with(tools.SCAN_OK, False)
            clock.return_value = 31
            action('retry')
            clock.return_value = 32
            tick()
            ui.Home.return_value.scanning.assert_called_with('', True)
            action('retry')
            scans = [c for c in executor.return_value.submit.call_args_list if c.args[0] is tools.retry_scan]
            self.assertEqual(len(scans), 2)

        ui.Home.return_value.start.side_effect = simulate
        with tempfile.TemporaryDirectory() as tmp, patch.dict(sys.modules, dashboard_ui=ui), \
                patch.object(home, 'HERE', image), patch.object(home.os, 'umask'), \
                patch.object(home.Path, 'home', return_value=Path(tmp)), \
                patch.object(home, 'preferences', return_value=('Lab', True)), \
                patch.object(home, 'ThreadPoolExecutor', executor), patch.object(home.time, 'monotonic', clock):
            home.run(False)
