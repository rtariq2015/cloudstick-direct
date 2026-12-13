"""Real OpenSSH/Paramiko loopback transport; synthetic keys, registry and agent.

Run from repository root:
PYTHONPATH=installer/manager /usr/bin/python3 -B -m unittest -v test_terminal_transport_e2e
A denied localhost/agent socket is a skip, never a passed transport claim.
Dummy ASKPASS validates external password plumbing, not a masked X11 dialog.
"""
import os
import socket
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import ssh_auth
import terminal_session as terminal
from ssh_auth import PASSWORD
from terminal_test_fixture import (
    DisposableAgent,
    SSHFixture,
    generated_key,
    paramiko,
    routes_at,
)


@unittest.skipIf(paramiko is None, 'Preinstalled system Paramiko unavailable; no install permitted')
class LocalTerminalSSH(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        listener = None
        try:
            listener = socket.socket()
            listener.bind(('127.0.0.1', 0))
        except OSError as error:
            raise unittest.SkipTest(f'Localhost socket unavailable: {type(error).__name__} errno={error.errno}; run documented command under coordinator') from error
        finally:
            if listener is not None:
                listener.close()

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='terminal-e2e-')
        self.addCleanup(self.temp.cleanup)
        self.sessions = []
        self.addCleanup(self.close_sessions)

    def close_sessions(self):
        for session in self.sessions:
            session.close()
            self.assertTrue(session.wait(5))

    def fixture(self, **kwargs):
        fixture = SSHFixture(**kwargs)
        self.addCleanup(fixture.close)
        return fixture

    def create(self, fixture, *, name='one', mismatch=False, **kwargs):
        directory = Path(self.temp.name) / name
        directory.mkdir()
        key = fixture.public
        if mismatch:
            other, _ = generated_key()
            key = other.get_name() + ' ' + other.get_base64()
        routes = routes_at(directory, key, fixture.port)
        session = terminal.TerminalSession.create(routes, 'Fixture', mode='local', approved=True, **kwargs)
        self.sessions.append(session)
        return session

    def until(self, predicate, seconds=8):
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            if predicate():
                return
            time.sleep(0.01)
        self.fail('Real local SSH condition did not complete within bound')

    def drain(self, session, data):
        chunk = session.output()
        if chunk:
            data.extend(chunk.data)
            self.assertTrue(session.acknowledge(chunk.sequence))
        return chunk

    def agent(self, fixture, name='agent'):
        directory = Path(self.temp.name) / name
        directory.mkdir(mode=0o700)
        agent = DisposableAgent(directory, fixture.client_private)
        self.addCleanup(agent.close)
        return agent

    def askpass(self, response='fixture-only', delay=0):
        helper = Path(self.temp.name) / 'synthetic-askpass'
        marker = Path(self.temp.name) / 'prompt-count'
        body = ("#!/usr/bin/python3 -I\nimport os,signal,time\nfrom pathlib import Path\n"
                f"with Path({str(marker)!r}).open('a') as f: f.write('prompt\\n')\n"
                "assert os.getpgrp()==os.getppid()\n"
                "assert os.readlink('/proc/'+str(os.getppid())+'/exe')=='/usr/bin/ssh'\n"
                f"time.sleep({delay})\n")
        if response is None:
            body += 'os.killpg(os.getpgrp(),signal.SIGKILL)\n'
        else:
            body += f'print({response!r})\n'
        helper.write_text(body)
        helper.chmod(0o700)
        return helper, marker

    def password_context(self, helper):
        # Existing production environment builder; only test helper/display change.
        self.enterContext(patch.dict(os.environ, {'DISPLAY': ':9999', 'XAUTHORITY': '/tmp/fixture-no-display'}, clear=True))
        self.enterContext(patch.object(ssh_auth, 'HELPER', helper))

    def assert_shell_only(self, fixture):
        self.assertEqual(fixture.requests, ['connection', 'session', 'pty', 'shell'])
        self.assertFalse(fixture.thread.is_alive() and fixture.stop.is_set())

    def test_real_key_shell_input_resize_interrupt_unicode_and_normal_exit(self):
        fixture = self.fixture()
        agent = self.agent(fixture)
        session = self.create(fixture, agent_resolver=agent.resolve)
        data = bytearray()
        session.start()
        self.until(lambda: (self.drain(session, data), b'READY' in data)[1])
        self.assertEqual(session.status().state, 'unconfirmed')
        self.assertEqual(session.status().authentication, 'unconfirmed')
        self.assertIn(b'\x1b[?1049h\xe2\x98\x83\x1b[?1049l', data)
        self.assertTrue(session.resize(113, 37))
        self.until(lambda: (113, 37) in fixture.windows)
        self.assertTrue(session.send('synthetic ☃\n'.encode()))
        self.until(lambda: 'synthetic ☃'.encode() in fixture.received)
        self.assertTrue(session.send(b'\x03'))
        self.until(lambda: b'\x03' in fixture.received)
        self.assertTrue(session.send(b'fixture-exit\n'))
        self.until(lambda: (self.drain(session, data), session.wait(0))[1])
        while self.drain(session, data):
            pass
        self.assertIn(b'FINAL\xe2\x98\x83', data)
        self.assertEqual(session.status().returncode, 0)
        self.assertFalse(session.status().output_incomplete)
        self.assert_shell_only(fixture)
        self.assertTrue(fixture.auths)
        self.assertEqual(set(fixture.auths), {'publickey'})

    def test_real_correct_password_external_helper(self):
        fixture = self.fixture()
        helper, marker = self.askpass()
        self.password_context(helper)
        session = self.create(fixture, authentication=PASSWORD)
        data = bytearray()
        session.start()
        self.until(lambda: (self.drain(session, data), b'READY' in data)[1])
        self.assertEqual(marker.read_text().splitlines(), ['prompt'])
        self.assertEqual(fixture.auths, ['password'])
        self.assertEqual(session.status().authentication, 'unconfirmed')
        session.close()
        self.assertTrue(session.wait(4))
        self.assert_shell_only(fixture)

    def test_wrong_password_single_attempt(self):
        fixture = self.fixture()
        helper, marker = self.askpass('fixture-wrong')
        self.password_context(helper)
        session = self.create(fixture, authentication=PASSWORD)
        session.start()
        self.assertTrue(session.wait(8))
        self.assertEqual(marker.read_text().splitlines(), ['prompt'])
        self.assertEqual(fixture.auths, ['password'])
        self.assertNotIn('shell', fixture.requests)
        self.assertEqual(session.status().code, 'PROCESS_EXIT')

    def test_host_mismatch_before_prompt_or_authentication(self):
        fixture = self.fixture()
        helper, marker = self.askpass()
        self.password_context(helper)
        session = self.create(fixture, mismatch=True, authentication=PASSWORD)
        session.start()
        self.assertTrue(session.wait(8))
        self.assertFalse(marker.exists())
        self.assertEqual(fixture.auths, [])
        self.assertNotIn('shell', fixture.requests)
        self.assertEqual(session.status().code, 'PROCESS_EXIT')

    def test_cancel_prompt_and_close_during_auth(self):
        for response, delay in ((None, 0), ('fixture-only', 10)):
            with self.subTest(helper_cancel=response is None):
                fixture = self.fixture()
                helper, marker = self.askpass(response, delay)
                self.password_context(helper)
                session = self.create(fixture, name='cancel' if response is None else 'close', authentication=PASSWORD)
                session.start()
                self.until(marker.exists)
                if delay:
                    session.close()
                self.assertTrue(session.wait(5))
                self.assertEqual(fixture.auths, [])
                self.assertNotIn('shell', fixture.requests)
                marker.unlink()

    def test_two_devices_stay_separate_and_interruption_does_not_reconnect(self):
        a, b = self.fixture(), self.fixture()
        agent_a, agent_b = self.agent(a, 'agent-a'), self.agent(b, 'agent-b')
        sa = self.create(a, name='a', agent_resolver=agent_a.resolve)
        sb = self.create(b, name='b', agent_resolver=agent_b.resolve)
        sa.start()
        sb.start()
        self.until(lambda: a.shell.is_set() and b.shell.is_set())
        sa.send(b'ONLY-A\n')
        sb.send(b'ONLY-B\n')
        self.until(lambda: b'ONLY-A' in a.received and b'ONLY-B' in b.received)
        self.assertNotIn(b'ONLY-B', a.received)
        self.assertNotIn(b'ONLY-A', b.received)
        a.transport.close()
        self.assertTrue(sa.wait(5))
        self.assertFalse(sa.start())
        self.assertFalse(sb.wait(0))
        self.assertEqual(a.requests.count('connection'), 1)
        sb.close()
        self.assertTrue(sb.wait(4))
        self.assert_shell_only(a)
        self.assert_shell_only(b)

    def test_real_flood_backpressure_and_resume(self):
        fixture = self.fixture(flood=True)
        agent = self.agent(fixture)
        session = self.create(fixture, agent_resolver=agent.resolve)
        session.start()
        self.until(lambda: session.status().queued_output == terminal.HIGH_WATER)
        self.assertFalse(session.wait(0))
        data = bytearray()
        self.until(lambda: (self.drain(session, data), data.count(b'Z') == 3 * 1024 * 1024)[1], 10)
        self.assertLessEqual(session.status().queued_output, terminal.HIGH_WATER)
        session.send(b'fixture-exit\n')
        self.until(lambda: (self.drain(session, data), session.wait(0))[1])
        self.assertFalse(session.status().output_incomplete)
        self.assert_shell_only(fixture)


if __name__ == '__main__':
    unittest.main(verbosity=2)
