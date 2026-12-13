"""Data-only GNU/PAX archive admission; no extraction, root or target execution."""
import io
import tarfile
import unittest

import sd_install as sd


def archive(name, data=b'synthetic', *, kind=tarfile.REGTYPE, uid=0, mode=0o644, duplicate=False):
    output=io.BytesIO()
    with tarfile.open(fileobj=output, mode='w', format=tarfile.GNU_FORMAT) as stream:
        item=tarfile.TarInfo(name);item.size=len(data) if kind==tarfile.REGTYPE else 0
        item.type=kind;item.uid=uid;item.gid=0;item.mode=mode
        item.linkname='outside'
        stream.addfile(item, io.BytesIO(data) if item.isfile() else None)
        if duplicate:stream.addfile(item, io.BytesIO(data))
    return output.getvalue()


class HelperArchiveTests(unittest.TestCase):
    def test_standard_gnu_long_filename_is_supported_without_extraction(self):
        name='usr/lib/cloudstick-installer/manager/qml/'+'long-name-'*15+'.qml'
        expected={name:{'mode':0o644,'sha256':sd.sha(b'synthetic')}}
        self.assertEqual(sd.standard_tar(archive(name),expected),{name:b'synthetic'})

    def test_links_traversal_duplicates_ownership_and_permissions_rejected(self):
        expected={'safe':{'mode':0o644,'sha256':sd.sha(b'synthetic')}}
        cases=[archive('safe',kind=tarfile.SYMTYPE),archive('../safe'),archive('/safe'),
               archive('safe',duplicate=True),archive('safe',uid=1000),archive('safe',mode=0o666)]
        for value in cases:
            with self.subTest(size=len(value)),self.assertRaises(RuntimeError):
                sd.standard_tar(value,expected)

    def test_changed_or_missing_member_rejected(self):
        for expected in [{'safe':{'mode':0o644,'sha256':'0'*64}},
                         {'safe':{'mode':0o644,'sha256':sd.sha(b'synthetic')},
                          'missing':{'mode':0o644,'sha256':sd.sha(b'')}}]:
            with self.assertRaises(RuntimeError):sd.standard_tar(archive('safe'),expected)


if __name__=='__main__':unittest.main()
