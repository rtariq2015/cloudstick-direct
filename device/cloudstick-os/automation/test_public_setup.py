"""The packaged GitHub verifier never reads or replaces an owner's existing keys."""
import hashlib
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import build
import github_release as gh
import updater_hooks as hooks


class Build(unittest.TestCase):
    def test_unprivileged_hook_stops_before_touching_state(self):
        with (patch.object(hooks.os, 'getuid', return_value=1000),
              patch.object(hooks, 'ROOT') as root, self.assertRaises(SystemExit)):
            hooks.main('preinst', 'upgrade', hooks.VERSIONS[-2])
        root.mkdir.assert_not_called()

    def test_upgrade_preserves_old_keys_and_history(self):
        with tempfile.TemporaryDirectory() as path:
            root = Path(path)
            (root / 'etc').mkdir()
            paths = [root / 'etc' / ('cloudstick-' + name + '.pub') for name in
                     ('release', 'approval', 'private-release', 'private-approval')]
            for key in paths:
                key.write_bytes(b'unrelated')
            before = [(k.stat(), k.read_bytes()) for k in paths]
            journal = root / 'transaction.json'
            original = b'{"phase":"confirmed","revision":77}\n'
            journal.write_bytes(original)
            with (patch.object(hooks, 'SYSTEM', root), patch.object(hooks, 'ROOT', root),
                  patch.object(hooks, 'register'), patch.object(hooks, 'check_layout')):
                hooks.transition('upgrade')
                hooks.transition('configure')
            self.assertEqual(journal.read_bytes(), original)
            self.assertEqual([(k.stat(), k.read_bytes()) for k in paths], before)

    def test_package_contains_exact_authority_and_startup_rules(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            build.build(root / 'test.deb')
            subprocess.run(['/usr/bin/dpkg-deb', '-R', root / 'test.deb', root / 'payload'], check=True)
            package = root / 'payload'
            app = package / 'usr/lib/cloudstick-updater'
            helper = (app / 'updater_hooks.py').read_bytes()
            self.assertTrue((app / 'github_release.py').is_file())
            self.assertTrue((app / 'github_fetch.py').is_file())
            self.assertEqual(hashlib.sha256((app / gh.AUTHORITY.name).read_bytes()).hexdigest(), gh.CA_SHA256)
            self.assertFalse(list(package.rglob('*.pub')))
            for hook in ('preinst', 'postinst', 'prerm', 'postrm'):
                self.assertEqual((package / 'DEBIAN' / hook).read_bytes(), helper)
            for name in hooks.INVENTORY_RULES:
                self.assertTrue((package / 'usr/lib/systemd/system' / name).is_file())
            timer, service = [(package / 'usr/lib/systemd/system' / rule).read_text()
                              for rule in hooks.INVENTORY_RULES]
            self.assertIn('OnBootSec=\nOnActiveSec=2min\nOnUnitInactiveSec=5min', timer)
            self.assertIn('TimeoutStartSec=180', service)

    def test_build_refuses_substituted_authority(self):
        with tempfile.TemporaryDirectory() as path, patch.object(build, 'HERE', Path(path)):
            ca = Path(path) / gh.AUTHORITY.name
            ca.write_bytes(b'unknown')
            with self.assertRaises(ValueError):
                build.check_authority()
            ca.unlink()
            ca.symlink_to(gh.AUTHORITY)
            with self.assertRaises(ValueError):
                build.check_authority()
