"""Policy tests use only disposable local files and serialized SFTP fixtures."""
import os
import tempfile
import unittest
from pathlib import Path

from sftp_policy import (
    Refused,
    WorkspacePolicy,
    absolute,
    local_stat,
    manifest,
    name,
    remote_read_source,
    safe_content,
)
from sftp_session import local_listing
from test_sftp_transfer import ROOT, WireFS


class Policy(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='.sp-', dir=ROOT)
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / 'home/pi').mkdir(parents=True, mode=0o700)
        self.wire = WireFS(self.root)
        self.addCleanup(self.wire.close)

    def test_absolute_and_names_refuse_traversal_and_invalid_utf8(self):
        for path in ('relative', '/a/../b', '/a/./b', '//a', '/a/', '/a\\b', '/a\x00b'):
            with self.subTest(path=path), self.assertRaises((Refused, UnicodeError)):
                absolute(path)
        for value in ('..', '.', 'a/b', 'a\\b', '\udcff'):
            with self.subTest(value=repr(value)), self.assertRaises((Refused, UnicodeError)):
                name(value)
        self.assertEqual(name('spaces ☃'), 'spaces ☃')

    def test_protected_content(self):
        for path in ('/etc/passwd', '/dev/sda', '/mnt/usb/a', '/home/pi/.ssh/config',
                     '/home/pi/CloudStick-Transfers/disk.img', '/home/pi/CloudStick-Transfers/patient.dcm',
                     '/home/pi/CloudStick-Transfers/credentials/a'):
            with self.subTest(path=path), self.assertRaises(Refused):
                safe_content(path)

    def test_read_source_exception_is_exact_and_preserves_protected_names(self):
        for path in ('/mnt/cloudstick_ro', '/mnt/cloudstick_ro/folder/file ☃'):
            self.assertEqual(remote_read_source(path), path)
            with self.assertRaises(Refused):
                safe_content(path)
        for path in ('/mnt/other/file', '/mnt/cloudstick_ro-other/file', '/media/file',
                     '/mnt/cloudstick_ro/.ssh/a', '/mnt/cloudstick_ro/x.img',
                     '/mnt/cloudstick_ro/id_ed25519', '/mnt/cloudstick_ro/patients/a',
                     '/mnt/cloudstick_ro/../other/a'):
            with self.subTest(path=path), self.assertRaises(Refused):
                remote_read_source(path)

    def test_workspace_fixed_and_private_and_owner_bound(self):
        policy = WorkspacePolicy(self.wire.client)
        self.assertEqual(policy.workspace, '/home/pi/CloudStick-Transfers')
        policy.target(policy.workspace, workspace_required=False)
        with self.assertRaises(Refused):
            policy.target('/home/pi/custom')
        path = self.wire.path(policy.workspace)
        path.mkdir(mode=0o700)
        policy.target(policy.workspace)
        path.chmod(0o755)
        with self.assertRaises(Refused):
            policy.target(policy.workspace)

    def test_unsafe_home_and_symlink_ancestor(self):
        self.wire.path('/home/pi').chmod(0o777)
        with self.assertRaises(Refused):
            WorkspacePolicy(self.wire.client)
        self.wire.path('/home/pi').chmod(0o700)
        path = self.wire.path('/home/pi/CloudStick-Transfers')
        path.symlink_to(self.wire.path('/home/pi'), target_is_directory=True)
        with self.assertRaises(Refused):
            WorkspacePolicy(self.wire.client).target('/home/pi/CloudStick-Transfers/a')

    def test_recursive_manifest_empty_directories_and_symlinks(self):
        tree = self.root / 'tree'
        (tree / 'empty').mkdir(parents=True)
        (tree / 'unicode ☃').write_bytes(b'123')
        items, total = manifest([str(tree)], local_stat,
                                lambda p: [e['name'] for e in local_listing(p)['entries']])
        self.assertEqual(total, 3)
        self.assertEqual({i.relative for i in items}, {'tree', 'tree/empty', 'tree/unicode ☃'})
        (tree / 'link').symlink_to(tree / 'unicode ☃')
        listing = local_listing(str(tree))
        self.assertFalse(next(e for e in listing['entries'] if e['name'] == 'link')['selectable'])
        with self.assertRaises(Refused):
            manifest([str(tree)], local_stat, os.listdir)

    def test_nofollow_local_ancestor(self):
        (self.root / 'real').mkdir()
        (self.root / 'real/a').write_bytes(b'data')
        (self.root / 'link').symlink_to(self.root / 'real', target_is_directory=True)
        with self.assertRaises(OSError):
            local_stat(str(self.root / 'link/a'))

    def test_manifest_duplicate_and_depth_bounds(self):
        (self.root / 'a').write_bytes(b'a')
        with self.assertRaises(Refused):
            manifest([str(self.root / 'a')] * 2, local_stat, os.listdir)
        directory = self.root / 'deep'
        directory.mkdir()
        for _ in range(18):
            directory /= 'x'
            directory.mkdir()
        with self.assertRaises(Refused):
            manifest([str(self.root / 'deep')], local_stat, os.listdir)

    def test_invalid_local_filename_is_explicit_error(self):
        fd = os.open(os.fsencode(self.root) + b'/bad-\xff', os.O_CREAT | os.O_WRONLY, 0o600)
        os.close(fd)
        with self.assertRaises((UnicodeError, Refused)):
            local_listing(str(self.root))


if __name__ == '__main__':
    unittest.main()
