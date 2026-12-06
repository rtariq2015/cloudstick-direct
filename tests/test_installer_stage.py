"""Disposable staging only; never provision or touch the actual home directory."""
import importlib.util
import os
from pathlib import Path
import re
import tempfile
import unittest
from unittest.mock import patch
from urllib.parse import urlsplit, unquote

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('baseline_installer', ROOT / 'installer/install.py')
installer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(installer)


class Staging(unittest.TestCase):
    def check_links(self, document, boundary, allow_public=False):
        links = re.findall(r'!?\[[^\]]*\]\(([^)]+)\)', document.read_text())
        self.assertTrue(links)
        for link in links:
            with self.subTest(document=document.name, link=link):
                url = urlsplit(link)
                if url.scheme or url.netloc:
                    self.assertTrue(allow_public)
                    self.assertEqual(url.scheme, 'https')
                    self.assertEqual(url.netloc, 'github.com')
                    self.assertTrue(url.path.startswith('/rtariq2015/cloudstick-direct/blob/'))
                    continue
                target = (document.parent / unquote(url.path)).resolve()
                self.assertTrue(target.is_relative_to(boundary.resolve()))
                self.assertTrue(target.is_file())
                if target.suffix == '.md':
                    self.check_links(target, boundary, allow_public)

    def test_staged_guidance_and_payload(self):
        manifest = installer.verify()
        with tempfile.TemporaryDirectory() as td:
            home = Path(td)
            dest = home / 'CloudStick-Baseline-test'
            with patch.object(Path, 'home', return_value=home), patch.object(os, 'geteuid', return_value=1000):
                installer.stage(manifest, dest)
            self.check_links(dest / 'README.md', dest, allow_public=True)
            self.assertEqual(dest.stat().st_mode & 0o777, 0o700)
            self.assertEqual({p.relative_to(dest).as_posix() for p in dest.rglob('*') if p.is_file()},
                             {'README.md', 'install.py', 'manifest.json'} | {'payload/' + name for name in manifest})
            with patch.object(installer, 'BASE', dest), patch.object(installer, 'PAYLOAD', dest / 'payload'):
                self.assertEqual(installer.verify(), manifest)

    def test_source_guidance_links(self):
        # Source README's two local guidance links must remain useful.
        readme = ROOT / 'installer/README.md'
        for link in re.findall(r'\[[^\]]*\]\(([^)]+)\)', readme.read_text()):
            self.assertTrue((readme.parent / link).resolve().is_file())

    def test_destination_guards(self):
        with tempfile.TemporaryDirectory() as td:
            home = Path(td)
            existing = home / 'CloudStick-Baseline-existing'
            existing.mkdir()
            link = home / 'CloudStick-Baseline-link'
            link.symlink_to(home / 'missing')
            with patch.object(Path, 'home', return_value=home), patch.object(os, 'geteuid', return_value=1000):
                for dest in (existing, link, home / 'unsafe', home / 'nested/CloudStick-Baseline-test', home / '../CloudStick-Baseline-test'):
                    with self.subTest(dest=dest), self.assertRaises(RuntimeError):
                        installer.stage({}, dest)
            with patch.object(Path, 'home', return_value=home), patch.object(os, 'geteuid', return_value=0):
                with self.assertRaisesRegex(RuntimeError, 'without sudo'):
                    installer.stage({}, home / 'CloudStick-Baseline-root')
            self.assertEqual(set(home.iterdir()), {existing, link})


if __name__ == '__main__':
    unittest.main()
