import hashlib
import tempfile
import unittest
from pathlib import Path

from sd_install import package_records
from sd_target import Tree


class PackageRecordTests(unittest.TestCase):
    def setUp(self):
        temporary=tempfile.TemporaryDirectory();self.addCleanup(temporary.cleanup)
        self.path=Path(temporary.name)
        self.root=Tree(str(self.path),lambda:None);self.addCleanup(self.root.close)
        self.name='usr/lib/example/unit@.service'
        self.root.new(self.name,b'synthetic')
        self.root.new('var/lib/dpkg/info/cloudstick-installer.list',b'/.\n/usr\n/usr/lib\n/usr/lib/example\n/'+self.name.encode()+b'\n',0o644)
        checksum=hashlib.md5(b'synthetic',usedforsecurity=False).hexdigest()
        self.root.new('var/lib/dpkg/info/cloudstick-installer.md5sums',(checksum+'  '+self.name+'\n').encode(),0o644)

    def test_standard_records_including_systemd_at_sign_are_admitted(self):
        self.assertTrue(package_records(self.root,{self.name}))

    def test_existing_maintainer_hook_is_rejected(self):
        self.root.new('var/lib/dpkg/info/cloudstick-installer.postinst',b'exit 0')
        with self.assertRaises(RuntimeError):package_records(self.root,{self.name})

    def test_extra_removal_path_is_rejected(self):
        p=self.path/'var/lib/dpkg/info/cloudstick-installer.list'
        p.write_bytes(p.read_bytes()+b'/unrelated-personal-file\n')
        with self.assertRaises(RuntimeError):package_records(self.root,{self.name})

    def test_changed_metadata_checksum_is_rejected(self):
        p=self.path/'var/lib/dpkg/info/cloudstick-installer.md5sums'
        p.write_text('0'*32+'  '+self.name+'\n')
        with self.assertRaises(RuntimeError):package_records(self.root,{self.name})


if __name__=='__main__':unittest.main()
