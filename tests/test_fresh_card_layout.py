"""The offline updater must not resemble a previous installation during card admission."""
import hashlib
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
with patch.object(sys, 'path', [str(ROOT / 'tools'), str(ROOT / 'installer/setup'), *sys.path]):
    import build_candidate as build
    import sd_install


class CardAdmission(unittest.TestCase):
    def test_staged_updater_passes_and_premature_install_still_stops(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            assets = work / 'assets'
            assets.mkdir()
            root = work / 'cloudstick-updater'
            root.mkdir()
            (root / 'reader').write_bytes(b'sample')
            desktop, updater = 'desktop.deb', 'updater.deb'
            for name in (desktop, updater):
                (assets / name).write_bytes(name.encode())
            sums = {name: hashlib.sha256(name.encode()).hexdigest() for name in (desktop, updater)}
            authority = root / 'usr/lib/cloudstick-updater/github-release-ca.pem'
            authority.parent.mkdir(parents=True)
            authority.write_bytes((build.OS / 'automation/github-release-ca.pem').read_bytes())
            card = build.first_boot(work, assets, sums, desktop, updater)
            self.assertFalse(list(card.rglob('*.pub')))
            self.assertEqual((card / 'usr/share/cloudstick-first-update' / updater).read_bytes(), updater.encode())
            # The desktop stage is removed before storage preparation.
            stage = card / 'opt/cloudstick-image'
            (stage / desktop).unlink()
            stage.rmdir()
            wants = card / 'etc/systemd/system/multi-user.target.wants'
            wants.mkdir(parents=True)
            subprocess.run(['/usr/bin/systemctl', '--root=' + str(card), 'enable', 'pi-updater-setup.path'],
                           check=True, timeout=20, capture_output=True)
            link = wants / 'pi-updater-setup.path'
            self.assertEqual(link.readlink(), Path('/usr/lib/systemd/system/pi-updater-setup.path'))
            # Match the image builder's directory modes regardless of the test runner umask.
            for folder in (card, *card.rglob('*')):
                if not folder.is_symlink() and folder.is_dir():
                    folder.chmod(0o755)
            tree = sd_install.Tree(card, lambda: None)
            self.addCleanup(tree.close)

            def check(directory):
                parent, _ = tree.parent(directory + '/unused')
                try:
                    sd_install.check_namespace(tree, directory, parent, set())
                finally:
                    os.close(parent)

            for directory in ('opt', 'etc', 'usr/lib', 'usr/lib/systemd/system', 'etc/systemd/system',
                              'etc/systemd/system/multi-user.target.wants'):
                check(directory)
            (card / 'etc/cloudstick-release.pub').touch()
            with self.assertRaisesRegex(sd_install.SDRejected, 'Existing CloudStick state'):
                check('etc')
            (card / 'usr/lib/systemd/system/cloudstick-update.service').touch()
            with self.assertRaisesRegex(sd_install.SDRejected, 'Existing CloudStick state'):
                check('usr/lib/systemd/system')


if __name__ == '__main__':
    unittest.main()
