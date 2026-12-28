"""Offline entry point and guest health checks."""
import fcntl
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import device_update as d
import verify_rollback


class Guard(unittest.TestCase):
    def test_previous_modes_and_types_are_preserved(self):
        with (tempfile.TemporaryDirectory() as folder, patch.object(d, 'trusted'),
              patch.object(d, 'raw', side_effect=lambda p: p.read_bytes())):
            a, b = Path(folder) / 'installed', Path(folder) / 'package'
            for path in a, b:
                path.write_bytes(b'same bytes')
                path.chmod(0o644)
            d.compare_member(a, b)
            a.chmod(0o600)
            with self.assertRaises(ValueError):
                d.compare_member(a, b)
            a.unlink()
            a.symlink_to(b)
            with self.assertRaises(ValueError):
                d.compare_member(a, b)
            for path in a, b:
                path.unlink()
                path.mkdir()
            a.chmod(0o700)
            b.chmod(0o755)
            with self.assertRaises(ValueError):
                d.compare_member(a, b)

    def test_blocked_entry_points(self):
        with (tempfile.TemporaryDirectory() as folder, patch.object(d, 'trusted'),
              patch.object(d, 'ROOT', Path(folder)), patch.object(d, 'PUBLIC', Path(folder)),
              patch.object(d, 'STATE', Path(folder) / 'transaction.json'),
              patch.object(d, 'raw', side_effect=lambda p, *_: p.read_bytes()),
              patch.object(d.os, 'umask'), patch.object(d, 'cycle') as cycle,
              patch.object(d, 'resume') as resume, (Path(folder) / 'lock').open('a') as peer):
            for busy in (True, False):
                if busy:
                    fcntl.flock(peer, fcntl.LOCK_EX)
                else:
                    d.STATE.write_text('{"phase":"updater-install"}')
                    fcntl.flock(peer, fcntl.LOCK_UN)
                for args in ([], ['--recover'], ['--resume']):
                    with patch.object(d.sys, 'argv', ['test', *args]), self.assertRaises(SystemExit) as error:
                        d.main(bool(args))
                    self.assertEqual(error.exception.code, 75)
            cycle.assert_not_called()
            resume.assert_not_called()

    def test_rollback_requires_explicit_success(self):
        ok = 'HEALTH_RESULT PASS\n'
        for status, output in ((1, ok), (0, ''), (0, 'HEALTH_RESULT failed\n'), (0, ok + ok)):
            result = subprocess.CompletedProcess([], status, output)
            with (patch.object(subprocess, 'run', return_value=result), patch('builtins.print'),
                  self.assertRaises(SystemExit)):
                verify_rollback.verify()
        with patch.object(subprocess, 'run', return_value=subprocess.CompletedProcess([], 0, ok)):
            verify_rollback.verify()
