"""Synthetic negative controls for the local launcher checks."""
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import verify_profile as profile


class ProfileCheck(unittest.TestCase):
    def setUp(self):
        self.command = 'exec guest -no-user-config ' + ' '.join(
            f'{key} {value}' for key, value in profile.FLAGS.items()
        ) + " -append 'cloudstickqa=isolated systemd.unit=lab.target'"

    def test_unexpected_device_or_second_network(self):
        profile.check_command(self.command, 'lab.target')
        for suffix in (' -device extra', ' -nic user', ' -netdev user', ' -drive another'):
            with self.subTest(suffix=suffix), self.assertRaises(ValueError):
                profile.check_command(self.command + suffix, 'lab.target')

    def test_changed_resources_or_boot_target(self):
        for original in ('512M', 'cortex-a53', 'isolated', 'lab.target', 'zero.dtb', '-sandbox', '-no-user-config'):
            with self.subTest(original=original), self.assertRaises(ValueError):
                profile.check_command(self.command.replace(original, 'other'), 'lab.target')

    def test_selected_launch_script_matches_verified_script(self):
        with TemporaryDirectory() as folder:
            path = Path(folder)
            normal = self.command.replace('lab.target', 'multi-user.target')
            (path / 'boot.qa').write_text(self.command)
            (path / 'boot.normal').write_text(normal)
            active = path / 'boot'
            for script in (self.command, normal):
                active.write_text(script)
                profile.check_launchers(path)
            active.write_text(normal.replace('512M', '1G'))
            with self.assertRaisesRegex(ValueError, 'active launch script'):
                profile.check_launchers(path)
            active.unlink()
            active.symlink_to('boot.qa')
            with self.assertRaisesRegex(ValueError, 'active launch script'):
                profile.check_launchers(path)

    def test_ramdisk_preserves_hardlinks(self):
        with TemporaryDirectory() as folder:
            path = Path(folder)
            source = path / 'payload'
            with source.open('wb') as file:
                file.truncate(55 * 1024**2)
            alias = path / 'alias'
            alias.hardlink_to(source)
            self.assertEqual(profile.check_ramdisk(path), source.stat().st_size)
            alias.unlink()
            with alias.open('wb') as file:
                file.truncate(source.stat().st_size)
            with self.assertRaisesRegex(ValueError, 'hard links'):
                profile.check_ramdisk(path)

    def test_wrong_kernel(self):
        with TemporaryDirectory() as folder:
            path = Path(folder)
            (path / 'kernel8.img').write_bytes(profile.gzip.compress(b'card'))
            (path / 'Image').write_bytes(b'other')
            with self.assertRaisesRegex(ValueError, 'kernels differ'):
                profile.verify(path, path)

    def test_unknown_tree(self):
        with TemporaryDirectory() as folder:
            path = Path(folder)
            (path / 'kernel8.img').write_bytes(profile.gzip.compress(b'card'))
            (path / 'Image').write_bytes(b'card')
            (path / 'bcm2710-rpi-zero-2-w.dtb').write_bytes(b'unreviewed')
            with self.assertRaisesRegex(ValueError, 'tree differences'):
                profile.verify(path, path)


if __name__ == '__main__':
    unittest.main()
