"""Filen target selection and safe retry checks using a synthetic hierarchy."""

import contextlib
import hashlib
import tempfile
import unittest
from pathlib import Path

from protection import Deferred
from test_protection import Fixture


class AppearingDirectory(Fixture):
    """Insert a directory after the last listing, just before the write."""

    @contextlib.contextmanager
    def _client(self, *args, **kwargs):
        if args[0] in ("cp", "--quiet"):
            self.mkdir(self.collision)
            self.store[self.collision + "/Report"] = b"preserved"
        with super()._client(*args, **kwargs) as stream:
            yield stream


class Conflicts(unittest.TestCase):
    def test_folder_appears_during_upload(self):
        cloud = AppearingDirectory()
        cloud.collision = "/Trial/Current/Report"
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "Report").write_bytes(b"new")
            with self.assertRaises(IsADirectoryError):
                cloud.upload(root, "Current", 3)
        self.assertEqual(cloud.store, {cloud.collision + "/Report": b"preserved"})

    def test_folder_appears_during_history_copy(self):
        cloud = AppearingDirectory()
        digest = hashlib.sha256(b"old").hexdigest()
        cloud.collision = "/Trial/History/" + digest + "/Report"
        cloud.mkdir("/Trial/Current")
        cloud.store["/Trial/Current/Report"] = b"old"
        with self.assertRaises(IsADirectoryError):
            cloud.archive(digest, "Report", 3)
        self.assertEqual(cloud.store[cloud.collision + "/Report"], b"preserved")
        self.assertEqual(cloud.store["/Trial/Current/Report"], b"old")

    def test_archive_refuses_directory_source(self):
        cloud = Fixture()
        cloud.mkdir("/Trial/Current/Report")
        with self.assertRaises(Deferred):
            cloud.archive("a" * 64, "Report", 3)
        self.assertFalse(cloud.writes)

    def test_file_blocks_creation_of_folder(self):
        cloud = Fixture()
        cloud.mkdir("/Trial/Current")
        cloud.store["/Trial/Current/Report"] = b"previous"
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "Report").mkdir()
            (root / "Report/Item").write_bytes(b"new")
            with self.assertRaises(NotADirectoryError):
                cloud.upload(root, "Current", 3)
        self.assertFalse(cloud.writes)
        self.assertEqual(cloud.store, {"/Trial/Current/Report": b"previous"})
