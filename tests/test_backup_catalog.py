"""Synthetic catalog verification; no device or backup inventory access."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import stat
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

SOURCE = Path(__file__).resolve().parents[1] / 'installer/payload/opt/cloudstick-storage/backup_catalog.py'
spec = importlib.util.spec_from_file_location('backup_catalog', SOURCE)
catalog = importlib.util.module_from_spec(spec)
spec.loader.exec_module(catalog)


class CatalogVerification(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name) / ('a' * 32)
        self.folder.mkdir()
        self.archive = self.folder / 'backup.verified.zip'
        self.archive.write_bytes(b'synthetic archive bytes')
        self.receipt = self.folder / 'receipt.json'
        self.data = dict(operation_id=self.folder.name, result='BACKUP_VERIFIED',
                         type='file-level', archive=self.archive.name,
                         archive_sha256=hashlib.sha256(self.archive.read_bytes()).hexdigest(),
                         archive_bytes=self.archive.stat().st_size,
                         source_capacity_bytes=1024, files=1, directories=0)
        self.receipt.write_text(json.dumps(self.data))

    def changed_stat(self, **changes):
        before = self.archive.stat()
        names = (
            "st_mode", "st_ino", "st_dev",
            "st_nlink", "st_uid", "st_gid",
            "st_size", "st_atime", "st_mtime",
            "st_ctime",
        )

        values = list(before)

        extra = {
            "st_atime_ns": before.st_atime_ns,
            "st_mtime_ns": before.st_mtime_ns,
            "st_ctime_ns": before.st_ctime_ns,
        }

        for name, value in changes.items():
            if name in names:
                values[names.index(name)] = value

            elif name in extra:
                extra[name] = value

            else:
                raise ValueError(
                    "Unsupported synthetic stat field"
                )

        return before, os.stat_result(
            values, extra
        )

    def test_atime_only_change(self):
        before = self.archive.stat()
        # Real stat_result preserves tuple semantics and separate nanosecond fields.
        values = list(before)
        values[7] += 1
        after = os.stat_result(values, {'st_atime_ns': before.st_atime_ns + 1000000000,
                                       'st_mtime_ns': before.st_mtime_ns,
                                       'st_ctime_ns': before.st_ctime_ns})
        with patch.object(catalog.os, 'fstat', side_effect=[before, after]):
            self.assertEqual(catalog.inspect_backup(self.folder, True)['status'], 'checksum_verified')

    def test_metadata_changes_invalid(self):
        before = self.archive.stat()
        for field in ('st_dev', 'st_ino', 'st_mode', 'st_nlink', 'st_uid', 'st_gid',
                      'st_size', 'st_mtime_ns', 'st_ctime_ns'):
            with self.subTest(field=field):
                with patch.object(catalog.os, 'fstat', side_effect=self.changed_stat(**{field: getattr(before, field) + 1})):
                    self.assertEqual(catalog.inspect_backup(self.folder, True)['status'], 'invalid')

    def test_wrong_checksum(self):
        self.data['archive_sha256'] = '0' * 64
        self.receipt.write_text(json.dumps(self.data))
        self.assertEqual(catalog.inspect_backup(self.folder, True)['status'], 'checksum_mismatch')

    def test_guards(self):
        for target in (self.archive, self.receipt):
            with self.subTest(target=target.name):
                saved = target.read_bytes()
                target.unlink()
                target.symlink_to(Path(self.temp.name) / 'missing')
                self.assertEqual(catalog.inspect_backup(self.folder, True)['status'], 'invalid')
                target.unlink()
                target.write_bytes(saved)
        with patch.object(catalog.os, 'fstat', return_value=SimpleNamespace(st_mode=stat.S_IFDIR)):
            self.assertEqual(catalog.inspect_backup(self.folder, True)['status'], 'invalid')
        alias = Path(self.temp.name) / ('b' * 32)
        alias.symlink_to(self.folder, target_is_directory=True)
        self.assertEqual(catalog.inspect_backup(alias, True)['status'], 'invalid')
        self.assertEqual(catalog.inspect_backup(Path(self.temp.name) / '../bad', True)['status'], 'invalid')


if __name__ == '__main__':
    unittest.main(verbosity=2)
