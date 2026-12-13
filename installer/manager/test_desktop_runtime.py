"""No installation, live network, real packages or administrator privileges."""
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

import desktop_runtime as runtime


class RuntimeTests(unittest.TestCase):
    def test_wrong_artifact_stops_before_extraction(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(runtime.zipfile, 'ZipFile') as archive:
            folder = Path(tmp) / 'libraries'
            with self.assertRaisesRegex(ValueError, 'integrity'):
                runtime.prepare(folder, lambda m: None, threading.Event(),
                                lambda pin, path, stop: path.write_bytes(b'wrong'))
            archive.assert_not_called()
            self.assertEqual(list(folder.iterdir()), [])

    def test_cancel_preserves_other_versions(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            old = folder / 'previous'
            old.touch()
            stop = threading.Event()
            stop.set()
            with patch.object(runtime, 'retrieve') as fetch:
                runtime.prepare(folder, lambda m: None, stop, fetch)
                fetch.assert_not_called()
            self.assertEqual(list(folder.iterdir()), [old])

    def test_redirect_and_unknown_origin_blocked(self):
        with self.assertRaises(ValueError):
            runtime.NoRedirect().redirect_request()
        self.assertEqual(len({pin[3] for pin in runtime.WHEELS}), 9)
