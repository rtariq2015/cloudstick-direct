"""Offline tests: owned temporary sockets and mocked manager responses only."""
import importlib.util
import os
from pathlib import Path
import socket
import subprocess
import tempfile
import unittest
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location(
    'ssh_context', Path(__file__).resolve().parents[1] / 'tools/ssh_context.py')
context = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(context)


class ContextTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = str(Path(self.temp.name) / 'agent')
        self.sock = socket.socket(socket.AF_UNIX)
        self.addCleanup(self.sock.close)
        self.sock.bind(self.path)
        self.sock.listen(20)

    def test_inherited_preferred(self):
        with patch.object(context, 'manager_socket', side_effect=AssertionError):
            self.assertEqual(context.resolve_context({'SSH_AUTH_SOCK': self.path}),
                             (self.path, 'inherited'))

    def test_missing_inherited(self):
        with patch.object(context, 'manager_socket', return_value=self.path):
            self.assertEqual(context.resolve_context({}), (self.path, 'user_manager'))

    def test_invalid_inherited_never_falls_back(self):
        with patch.object(context, 'manager_socket', side_effect=AssertionError):
            with self.assertRaises(context.ContextError):
                context.resolve_context({'SSH_AUTH_SOCK': ''})

    def test_invalid_socket_types(self):
        regular = Path(self.temp.name) / 'regular'
        regular.touch()
        link = Path(self.temp.name) / 'link'
        link.symlink_to(self.path)
        for value in ('relative', self.path + '-absent', str(regular), str(link)):
            with self.subTest(value=value), self.assertRaises(context.ContextError):
                context.validate_socket(value)

    def test_stale(self):
        self.sock.close()
        with self.assertRaises(context.ContextError):
            context.validate_socket(self.path)

    def test_wrong_owner(self):
        with patch.object(context.os, 'getuid', return_value=os.getuid() + 1):
            with self.assertRaises(context.ContextError):
                context.validate_socket(self.path)

    def test_public_parent(self):
        Path(self.temp.name).chmod(0o755)
        with self.assertRaises(context.ContextError):
            context.validate_socket(self.path)

    def test_manager_parser(self):
        for raw, code, ok in ((b'SSH_AUTH_SOCK=/private\nOTHER=secret\n', 0, True),
                              (b'', 0, False), (b'SSH_AUTH_SOCK=a\nSSH_AUTH_SOCK=b', 0, False),
                              (b'secret', 1, False)):
            with self.subTest(raw=raw), patch.object(context, 'validate_socket',
                    side_effect=lambda value: value), patch.object(context.subprocess, 'run',
                    return_value=subprocess.CompletedProcess([], code, raw, b'sentinel')) as run:
                if ok:
                    self.assertEqual(context.manager_socket(), '/private')
                    self.assertEqual(run.call_args.args[0],
                                     ['/usr/bin/systemctl', '--user', 'show-environment'])
                else:
                    with self.assertRaises(context.ContextError):
                        context.manager_socket()

    def test_redacted_cli(self):
        for code in (0, 1):
            with (patch.object(context, 'resolve_context', return_value=('RAW_SENTINEL', 'inherited')),
                 patch.object(context.subprocess, 'run', return_value=subprocess.CompletedProcess(
                     [], code, b'RAW_SENTINEL identity\n', b'RAW_SENTINEL'))):
                result = context.check_context()
                self.assertNotIn('RAW_SENTINEL', str(result))
                self.assertEqual(result['status'], 'ready' if code == 0 else 'unavailable')

    def test_manager_quoted_owned_sockets(self):
        for name, suffix in [('agent space', "'agent space'"),
                             ('agent space', "$'agent\\x20space'"),
                             ('agent\tquote\'', "$'agent\\tquote\\\''")]:
            with self.subTest(suffix=suffix):
                path = str(Path(self.temp.name) / name)
                with socket.socket(socket.AF_UNIX) as server:
                    server.bind(path)
                    server.listen(2)
                    raw = ('SSH_AUTH_SOCK=' + ("$'" + self.temp.name + '/' + suffix[2:]
                           if suffix.startswith("$'") else "'" + self.temp.name + '/' + name + "'") + '\n').encode()
                    real_validate = context.validate_socket
                    with patch.object(context, 'validate_socket', side_effect=lambda value:
                            value if value.endswith('/bus') else real_validate(value)), \
                            patch.object(context.subprocess, 'run', return_value=
                                subprocess.CompletedProcess([], 0, raw, b'')):
                        self.assertEqual(context.manager_socket(), path)
                Path(path).unlink()

    def test_bad_manager_quoting(self):
        for value in ("$'/bad", "'/bad", "$'/bad\\q'", "$'/bad\\x00'", "$'/bad'junk'", '/two paths'):
            with self.subTest(value=value), self.assertRaises(context.ContextError):
                context.decode_manager_value(value)


if __name__ == '__main__':
    unittest.main()
