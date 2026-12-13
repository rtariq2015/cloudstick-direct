"""Actual local OpenSSH -> server PTY -> Bash/less, synthetic state only.

Run: /usr/bin/python3 -B installer/manager/test_terminal_apps.py
Socket denial is a class skip, never successful application qualification.
"""
import os
import socket
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import terminal_session as terminal
from terminal_app_fixture import ShellFixture
from terminal_test_fixture import DisposableAgent, paramiko, routes_at


@unittest.skipIf(paramiko is None, 'Preinstalled system Paramiko unavailable')
class TerminalApps(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        for executable in ('/usr/bin/bash', '/usr/bin/less'):
            if not os.access(executable, os.X_OK):
                raise unittest.SkipTest(f'Required installed application unavailable: {executable}')
        listener = None
        try:
            listener = socket.socket()
            listener.bind(('127.0.0.1', 0))
        except OSError as error:
            raise unittest.SkipTest(f'Loopback denied: {type(error).__name__} errno={error.errno}; root must run actual sockets') from error
        finally:
            if listener is not None:
                listener.close()

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='terminal-app-test-')
        self.addCleanup(self.temp.cleanup)
        self.fixture = ShellFixture()
        self.addCleanup(self.fixture.close)
        directory = Path(self.temp.name)
        self.agent = DisposableAgent(directory, self.fixture.client_private)
        self.addCleanup(self.agent.close)
        self.routes = routes_at(directory, self.fixture.public, self.fixture.port)
        self.trust = []
        inspect = self.routes.registry.inspect_with_endpoint

        def observing(name, callback, **kwargs):
            def inside(device, known_hosts):
                self.trust.append(Path(known_hosts))
                return callback(device, known_hosts)
            return inspect(name, inside, **kwargs)

        self.enterContext(patch.object(self.routes.registry, 'inspect_with_endpoint', observing))
        self.session = terminal.TerminalSession.create(
            self.routes, 'Fixture', mode='local', approved=True, agent_resolver=self.agent.resolve)
        self.addCleanup(self.close_session)
        self.ssh = []
        spawn = subprocess.Popen

        def observing_spawn(*args, **kwargs):
            process = spawn(*args, **kwargs)
            self.ssh.append(process)
            return process

        self.enterContext(patch.object(terminal.subprocess, 'Popen', observing_spawn))
        self.sentinel = spawn(['/usr/bin/sleep', '60'], stdin=subprocess.DEVNULL,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.addCleanup(self.close_sentinel)
        self.assertTrue(self.session.start())
        self.read_until(self.fixture.prompt)
        self.assertTrue(self.fixture.shell_ready.is_set())

    def close_sentinel(self):
        self.sentinel.terminate()
        self.sentinel.wait(2)

    def close_session(self):
        self.session.close()
        self.assertTrue(self.session.wait(5))

    def until(self, predicate, seconds=8):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            if predicate():
                return
            time.sleep(0.01)
        self.fail('Bounded real application condition not reached')

    def read_until(self, marker, *required_markers):
        data = bytearray()

        def read():
            chunk = self.session.output()
            if chunk:
                data.extend(chunk.data)
                self.assertTrue(self.session.acknowledge(chunk.sequence))
            self.assertLessEqual(len(data), 262144)
            return marker in data and all(required in data for required in required_markers)

        self.until(read)
        return bytes(data)

    def send(self, keystrokes):
        # Explicit test actions emulate a user; product connection injects none.
        self.assertTrue(self.session.send(keystrokes))

    def assert_clean(self):
        self.close_session()
        self.fixture.close()
        self.agent.close()
        self.assertFalse(self.fixture.thread.is_alive())
        self.assertFalse(self.fixture.transport.is_alive())
        self.assertEqual(self.fixture.session_members(), [])
        self.assertIsNotNone(self.fixture.process.returncode)
        self.assertIsNone(self.fixture.master)
        self.assertIsNone(self.fixture.slave)
        self.assertFalse(Path(self.fixture.pty_name).exists())
        self.assertTrue(self.ssh)
        # Includes the SSH Popen and server shell, both owned and reaped.
        self.assertTrue(all(p.poll() is not None for p in self.ssh))
        self.assertIsNotNone(self.agent.process.poll())
        self.assertFalse(Path(self.agent.socket).exists())
        self.assertTrue(self.trust)
        self.assertTrue(all(not path.exists() and not path.parent.exists() for path in self.trust))
        self.assertEqual(self.fixture.requests, ['connection', 'session', 'pty', 'shell'])
        self.assertEqual(self.fixture.errors, [])
        self.assertIsNone(self.sentinel.poll())
        self.assertEqual(self.session.status().authentication, 'unconfirmed')

    def test_real_bash_edit_unicode_resize_interrupt_less_and_return(self):
        # Ctrl+A/Ctrl+E, left arrow and DEL edit a Unicode command before Enter.
        self.send("printf 'EDIT-%s\\n' 'snow☃Z'".encode() + b'\x01\x05\x1b[D\x7f\r')
        data = self.read_until(self.fixture.prompt, 'EDIT-snow☃\r\n'.encode())
        # Bash may insert bracketed-paste CSI plus CR before command output.
        # Match the unique rendered result, not a particular preceding escape.
        self.assertIn('EDIT-snow☃\r\n'.encode(), data)
        self.send(b'/usr/bin/stty size\r')
        self.assertIn(b'\r24 80\r\n', self.read_until(self.fixture.prompt, b'\r24 80\r\n'))
        self.assertTrue(self.session.resize(113, 37))
        self.until(lambda: (113, 37) in self.fixture.windows)
        self.send(b'/usr/bin/stty size\r')
        # SIGWINCH can redraw a prompt before the submitted command completes.
        self.assertIn(b'\r37 113\r\n', self.read_until(self.fixture.prompt, b'\r37 113\r\n'))
        self.send(b'/usr/bin/sleep 30\r')
        self.until(lambda: len(self.fixture.session_members()) >= 2)
        self.send(b'\x03')
        self.read_until(self.fixture.prompt)
        self.until(lambda: self.fixture.session_members() == [self.fixture.shell_pid])
        self.send(b'/usr/bin/less many-lines.txt\r')
        self.read_until(b'SYNTHETIC-PAGER-0000')
        self.send(b' ')
        self.read_until(b'SYNTHETIC-PAGER-0040')
        self.send(b'q')
        self.read_until(self.fixture.prompt)
        self.send(b"printf 'BACK-TO-SHELL\\n'\r")
        self.assertIn(b'\rBACK-TO-SHELL\r\n', self.read_until(self.fixture.prompt, b'\rBACK-TO-SHELL\r\n'))
        self.send(b'exit\r')
        self.until(lambda: self.session.wait(0))
        self.assertEqual(self.session.status().returncode, 0)
        self.assert_clean()

    def test_close_with_live_pager_cleans_owned_session_only(self):
        self.send(b'/usr/bin/less many-lines.txt\r')
        self.read_until(b'SYNTHETIC-PAGER-0000')
        self.until(lambda: len(self.fixture.session_members()) >= 2)
        self.assert_clean()


if __name__ == '__main__':
    unittest.main(verbosity=2)
