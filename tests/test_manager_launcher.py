"""Offline launcher qualification; manager/readiness/exec are explicitly mocked.

Only disposable local sockets are contacted. No actual manager bus, saved agent,
keys, GUI, registry or remote target is read or launched, including subprocess proof.
"""
import contextlib
import errno
import importlib.util
import io
import json
import os
import socket
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('ssh_context', ROOT / 'tools/ssh_context.py')
context = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(context)
ORIGINAL_MANAGER_SOCKET = context.manager_socket
SPEC = importlib.util.spec_from_file_location('launch_manager', ROOT / 'tools/launch_manager.py')
launcher = importlib.util.module_from_spec(SPEC)
with patch.dict(sys.modules, ssh_context=context):
    SPEC.loader.exec_module(launcher)

READY = b'{"status":"ready","source":"inherited","identity_count":2}'
SENTINEL = 'PRIVATE_DIAGNOSTIC_SENTINEL'


class LauncherFixture(unittest.TestCase):
    real_sockets = False

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.directory = Path(temp.name)
        self.path = str(self.directory / 'agent')
        if self.real_sockets:
            self.sock = self.new_socket(self.path)
        else:
            Path(self.path).touch()  # Synthetic identity; validation is mocked.
        # Module-local OS mock leaves the original resolver's ownership checks real.
        self.os = self.enterContext(patch.object(launcher, 'os', wraps=os))
        self.os.getuid.return_value = 1000
        self.os.geteuid.return_value = 1000
        self.env = {'DISPLAY': ':synthetic', 'WAYLAND_DISPLAY': 'synthetic-wayland',
                    'QT_QPA_PLATFORM': 'offscreen', 'LANG': 'C',
                    'SSH_AUTH_SOCK': str(self.directory / 'stale-inherited')}
        self.os.environ = self.env.copy()
        self.exec = self.os.execve
        self.exec.return_value = None
        self.manager = self.enterContext(patch.object(
            context, 'manager_socket', side_effect=(lambda: context.validate_socket(self.path))
            if self.real_sockets else lambda: self.path))
        self.run = self.enterContext(patch.object(launcher.subprocess, 'run', return_value=
            subprocess.CompletedProcess([], 0, READY, SENTINEL.encode())))
        self.stderr = io.StringIO()
        self.stdout = io.StringIO()
        self.enterContext(contextlib.redirect_stderr(self.stderr))
        self.enterContext(contextlib.redirect_stdout(self.stdout))

    def new_socket(self, path):
        server = socket.socket(socket.AF_UNIX)
        self.addCleanup(server.close)
        try:
            server.bind(path)
            server.listen(32)
        except OSError as exc:
            if exc.errno in (errno.EACCES, errno.EPERM, errno.EAFNOSUPPORT):
                self.skipTest('Disposable AF_UNIX socket capability denied; not a pass')
            raise
        return server

    def assert_stopped(self, argv=None):
        self.assertEqual(launcher.main([] if argv is None else argv), 1)
        self.exec.assert_not_called()
        self.assertLessEqual(self.run.call_count, 1)
        self.assertLessEqual(self.manager.call_count, 2)
        self.assertEqual(self.stdout.getvalue(), '')
        message = self.stderr.getvalue()
        self.assertNotIn(SENTINEL, message)
        self.assertNotIn(str(self.directory), message)
        self.assertNotIn('Traceback', message)
        self.assertIn('Manager launch unavailable.', message)


class MockedLauncherTests(LauncherFixture):
    """Mocked registration only; no socket-validation acceptance claimed."""

    def test_stale_inherited_uses_registered_environment_and_fixed_argv(self):
        original = self.os.environ.copy()
        self.assertIsNone(launcher.main([]))  # exec is mocked and returns only in tests
        self.assertEqual(self.os.environ, original)
        self.assertEqual(self.manager.call_count, 2)
        self.run.assert_called_once()
        call = self.run.call_args
        self.assertEqual(call.args[0], [sys.executable, '-B',
                                       str(ROOT / 'tools/ssh_context.py'), '--check'])
        self.assertEqual(call.kwargs, {'env': {**self.env, 'SSH_AUTH_SOCK': self.path},
            'stdin': subprocess.DEVNULL, 'capture_output': True, 'timeout': 10, 'check': False})
        self.exec.assert_called_once_with(sys.executable,
            [sys.executable, '-B', str(ROOT / 'installer/manager/dashboard.py')],
            call.kwargs['env'])
        self.assertIs(call.kwargs['env'], self.exec.call_args.args[2])


    def test_absent_inherited_uses_registered(self):
        self.os.environ.pop('SSH_AUTH_SOCK')
        launcher.main([])
        self.assertEqual(self.exec.call_args.args[2]['SSH_AUTH_SOCK'], self.path)

    def test_legacy_option_preserved(self):
        launcher.main(['--legacy-tk'])
        self.assertEqual(self.exec.call_args.args[1][-1], '--legacy-tk')

    def test_help_never_resolves_or_launches(self):
        with self.assertRaises(SystemExit) as result:
            launcher.main(['--help'])
        self.assertEqual(result.exception.code, 0)
        self.manager.assert_not_called()
        self.run.assert_not_called()
        self.exec.assert_not_called()

    def test_arbitrary_arguments_rejected_before_context(self):
        for argv in (['other.py'], ['--python', '/bin/false'], ['--command', 'ssh'], ['--check']):
            with self.subTest(argv=argv), self.assertRaises(SystemExit) as result:
                launcher.main(argv)
            self.assertEqual(result.exception.code, 2)
        self.manager.assert_not_called()
        self.run.assert_not_called()
        self.exec.assert_not_called()

    def test_real_or_effective_root_refused(self):
        for uid, euid in ((0, 1000), (1000, 0), (0, 0)):
            self.os.getuid.return_value = uid
            self.os.geteuid.return_value = euid
            self.assertEqual(launcher.main([]), 1)
        self.manager.assert_not_called()
        self.run.assert_not_called()
        self.exec.assert_not_called()

    def test_missing_registration_stops(self):
        self.manager.side_effect = context.ContextError(SENTINEL)
        self.assert_stopped()
        self.run.assert_not_called()

    def test_ambiguous_registration_original_parser_stops(self):
        # Mock bus validation and systemctl result; use the unchanged parser.
        self.manager.side_effect = ORIGINAL_MANAGER_SOCKET
        with patch.object(context, 'validate_socket', return_value=self.path):
            self.run.return_value = subprocess.CompletedProcess(
                [], 0, b'SSH_AUTH_SOCK=/one\nSSH_AUTH_SOCK=/two\n', b'')
            self.assert_stopped()
        self.assertEqual(self.run.call_count, 1)  # mocked registration, no readiness


    def test_malformed_readiness(self):
        for raw in (b'not-json ' + SENTINEL.encode(), b'[]', b'null', b'\xff', b'{}'):
            with self.subTest(raw=raw):
                self.run.reset_mock()
                self.manager.reset_mock()
                self.run.return_value = subprocess.CompletedProcess([], 0, raw, b'')
                self.assert_stopped()
                self.run.assert_called_once()

    def test_readiness_requires_positive_real_int_and_exact_source(self):
        ready = json.loads(READY)
        for change in ({'identity_count': True}, {'identity_count': 0},
                       {'identity_count': -1}, {'identity_count': '2'},
                       {'identity_count': 1.5}, {'identity_count': None},
                       {'source': 'user_manager'}, {'source': None}, {'status': 'unavailable'}):
            with self.subTest(change=change):
                self.run.reset_mock()
                self.manager.reset_mock()
                self.run.return_value = subprocess.CompletedProcess(
                    [], 0, json.dumps({**ready, **change}).encode(), b'')
                self.assert_stopped()
                self.run.assert_called_once()

    def test_failed_readiness_stops_without_retry(self):
        self.run.return_value = subprocess.CompletedProcess([], 1, READY, SENTINEL.encode())
        self.assert_stopped()
        self.run.assert_called_once()
        self.assertEqual(self.manager.call_count, 1)

    def test_timeout_stops_without_retry_or_diagnostics(self):
        self.run.side_effect = subprocess.TimeoutExpired(SENTINEL, 10,
                                                       SENTINEL.encode(), SENTINEL.encode())
        self.assert_stopped()
        self.run.assert_called_once()

    def test_readiness_startup_error_is_redacted(self):
        self.run.side_effect = OSError(SENTINEL)
        self.assert_stopped()

    def test_registration_changes_after_readiness(self):
        other = str(self.directory / 'other-agent')
        self.manager.side_effect = [self.path, other]
        self.assert_stopped()
        self.run.assert_called_once()


    def test_registration_disappears_after_readiness(self):
        self.manager.side_effect = [self.path, context.ContextError(SENTINEL)]
        self.assert_stopped()


    def test_unexpected_resolver_source_stops(self):
        with patch.object(context, 'resolve_context', return_value=(self.path, 'inherited')):
            self.assert_stopped()
        self.run.assert_not_called()

    def test_exec_startup_failure_is_redacted(self):
        self.exec.side_effect = OSError(SENTINEL)
        self.assertEqual(launcher.main([]), 1)
        self.exec.assert_called_once()
        self.assertNotIn(SENTINEL, self.stderr.getvalue())
        self.assertNotIn(str(self.directory), self.stderr.getvalue())


class DisposableSocketTests(LauncherFixture):
    real_sockets = True

    def test_valid_different_inherited_is_ignored(self):
        other = str(self.directory / 'other-agent')
        self.new_socket(other)
        self.os.environ['SSH_AUTH_SOCK'] = other
        real = context.resolve_context
        with patch.object(context, 'resolve_context', wraps=real) as resolve:
            launcher.main([])
        self.assertEqual(resolve.call_args_list, [unittest.mock.call({})] * 2)
        self.assertEqual(self.exec.call_args.args[2]['SSH_AUTH_SOCK'], self.path)


    def test_absent_registered_socket(self):
        Path(self.path).unlink()
        self.assert_stopped()
        self.run.assert_not_called()


    def test_regular_file_registered_socket(self):
        Path(self.path).unlink()
        Path(self.path).write_text('synthetic')
        self.assert_stopped()


    def test_stale_registered_socket(self):
        self.sock.close()
        self.assert_stopped()


    def test_symlink_registered_socket(self):
        link = self.directory / 'link'
        link.symlink_to(self.path)
        self.path = str(link)
        self.assert_stopped()


    def test_symlink_parent_registered_socket(self):
        link = self.directory / 'link-parent'
        link.symlink_to(self.directory, target_is_directory=True)
        self.path = str(link / 'agent')
        self.assert_stopped()


    def test_wrong_owner_registered_socket(self):
        actual_uid = os.getuid()
        with patch.object(context.os, 'getuid', return_value=actual_uid + 1):
            self.assert_stopped()


    def test_public_parent_registered_socket(self):
        self.directory.chmod(0o755)
        self.assert_stopped()


    def test_same_path_socket_replacement_after_readiness(self):
        def readiness(*args, **kwargs):
            Path(self.path).unlink()
            self.new_socket(self.path)
            return subprocess.CompletedProcess([], 0, READY, b'')
        self.run.side_effect = readiness
        self.assert_stopped()


    def test_socket_stale_after_readiness(self):
        def readiness(*args, **kwargs):
            self.sock.close()
            return subprocess.CompletedProcess([], 0, READY, b'')
        self.run.side_effect = readiness
        self.assert_stopped()


class FreshProcessTests(unittest.TestCase):
    def test_disposable_fresh_process_mocked_control_flow(self):
        self.prove_fresh_process(real_socket=True)

    def test_fully_mocked_fresh_process_control_flow(self):
        self.prove_fresh_process(real_socket=False)

    def prove_fresh_process(self, *, real_socket):
        # A new Python imports the real modules; all external process/exec effects
        # are mocked in that process. It contacts only its own disposable socket.
        program = r'''
import contextlib, errno, io, json, os, pathlib, socket, subprocess, sys, tempfile
from unittest.mock import patch
sys.path.insert(0, sys.argv[1])
import launch_manager as launcher
import ssh_context as context
with tempfile.TemporaryDirectory() as directory:
    path = str(pathlib.Path(directory) / 'agent')
    with socket.socket(socket.AF_UNIX) as server:
        try:
            if sys.argv[2] == "socket":
                server.bind(path)
                server.listen(8)
            else:
                pathlib.Path(path).touch()  # Synthetic lstat identity only
        except OSError as exc:
            if exc.errno in (errno.EPERM, errno.EACCES, errno.EAFNOSUPPORT):
                print('SOCKET_CAPABILITY_SKIP')
                sys.exit(77)
            raise
        synthetic = {'DISPLAY': ':synthetic', 'SSH_AUTH_SOCK': '/synthetic/stale'}
        with patch.object(launcher, 'os', wraps=os) as local_os, \
             patch.object(context, 'manager_socket', side_effect=lambda:
                 context.validate_socket(path) if sys.argv[2] == 'socket' else path), \
             patch.object(launcher.subprocess, 'run', return_value=subprocess.CompletedProcess(
                 [], 0, b'{"status":"ready","source":"inherited","identity_count":1}', b'')) as run:
            local_os.getuid.return_value = local_os.geteuid.return_value = 1000
            local_os.environ = synthetic.copy()
            local_os.execve.return_value = None
            launcher.main([])
            assert local_os.environ == synthetic
            assert run.call_count == local_os.execve.call_count == 1
            assert run.call_args.kwargs['env'] is local_os.execve.call_args.args[2]
            assert local_os.execve.call_args.args[:2] == (sys.executable,
                [sys.executable, '-B', str(launcher.DASHBOARD)])
            assert run.call_args.kwargs['env'] == {**synthetic, 'SSH_AUTH_SOCK': path}
            print('MOCKED_DISPOSABLE_CONTROL_FLOW_PASS')
'''
        result = subprocess.run([sys.executable, '-I', '-B', '-c', program, str(ROOT / 'tools'),
                                 'socket' if real_socket else 'mock'],
            env={'PATH': '/usr/bin:/bin', 'LC_ALL': 'C'}, stdin=subprocess.DEVNULL,
            capture_output=True, timeout=15, check=False)
        if result.returncode == 77:
            self.skipTest('Fresh process disposable socket denied; not a pass')
        self.assertEqual(result.returncode, 0, 'Synthetic fresh process control flow failed')
        self.assertEqual(result.stdout, b'MOCKED_DISPOSABLE_CONTROL_FLOW_PASS\n')
        self.assertEqual(result.stderr, b'')


if __name__ == '__main__':
    unittest.main()
