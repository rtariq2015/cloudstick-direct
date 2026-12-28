"""Unit and real local PTY lifecycle tests; no network or user SSH context."""
import os
import subprocess
import tempfile
import threading
import time
import unittest
from dataclasses import FrozenInstanceError
from pathlib import Path
from unittest.mock import patch

import terminal_session as terminal
from ssh_auth import KEY, PASSWORD
from ssh_connection import ConnectionBlocked
from terminal_test_fixture import routes_at


class TerminalTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='terminal-unit-')
        self.addCleanup(self.temp.cleanup)
        self.routes = routes_at(self.temp.name)
        self.sessions = []
        self.addCleanup(self.cleanup_sessions)

    def cleanup_sessions(self):
        for session in self.sessions:
            session.close()
            self.assertTrue(session.wait(5))

    def create(self, **kwargs):
        session = terminal.TerminalSession.create(self.routes, 'Fixture', mode='local',
                                                  approved=True, **kwargs)
        self.sessions.append(session)
        return session

    def until(self, predicate, seconds=4):
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            if predicate():
                return
            time.sleep(0.01)
        self.fail('Bounded synthetic condition not met')

    def consume(self, session, data):
        chunk = session.output()
        if chunk:
            data.extend(chunk.data)
            self.assertTrue(session.acknowledge(chunk.sequence))
        return chunk

    def child(self, script):
        return patch.object(terminal, 'terminal_arguments', return_value=[
            '/usr/bin/setsid', '--ctty', '/usr/bin/python3', '-I', '-c', script])

    def test_arguments_security_contract(self):
        session = self.create()
        for auth in (KEY, PASSWORD):
            args = terminal.terminal_arguments(session.context.endpoint,
                       '/tmp/cloudstick-trust-fixture/known_hosts', auth)
            self.assertEqual(args[:3], ['/usr/bin/setsid', '--ctty', '/usr/bin/ssh'])
            self.assertEqual(args[-2:], ['--', 'pi@127.0.0.1'])
            for option in ('StrictHostKeyChecking=yes', 'HostKeyAlias=cloudstick-enrolled',
                           'HostKeyAlgorithms=ssh-ed25519', 'ForwardAgent=no',
                           'ForwardX11=no', 'ClearAllForwardings=yes', 'ControlMaster=no',
                           'ControlPath=none', 'UpdateHostKeys=no', 'EscapeChar=none',
                           'PermitLocalCommand=no', 'ProxyCommand=none', 'ProxyJump=none',
                           'KbdInteractiveAuthentication=no', 'IdentityFile=none'):
                self.assertIn(option, args)
            self.assertIn('NumberOfPasswordPrompts=1' if auth == PASSWORD else 'NumberOfPasswordPrompts=0', args)
            self.assertIn('PreferredAuthentications=password' if auth == PASSWORD else 'PreferredAuthentications=publickey', args)
        self.assertEqual(terminal.terminal_arguments(session.context.endpoint,
                         '/tmp/cloudstick-trust-fixture/known_hosts', KEY).count('IdentityAgent=none'), 1)

    def test_guided_filen_command_is_fixed_and_identity_pinned(self):
        session = self.create(purpose='filen-signin')
        self.assertEqual(session.context.purpose, 'filen-signin')
        for auth in (KEY, PASSWORD):
            args = terminal.terminal_arguments(session.context.endpoint,
                '/tmp/cloudstick-trust-fixture/known_hosts', auth, purpose='filen-signin')
            self.assertEqual(args[-3:], ['--', 'pi@127.0.0.1', terminal.FILEN_SIGN_IN])
            self.assertIn('StrictHostKeyChecking=yes', args)
            self.assertIn('HostKeyAlias=cloudstick-enrolled', args)
            self.assertNotIn('activate-filen', args[-1])
        backup = terminal.terminal_arguments(session.context.endpoint, '/tmp/cloudstick-trust-fixture/known_hosts', KEY,
                                             purpose='filen-backup')
        self.assertEqual(backup[-1], terminal.FILEN_BACKUP)
        self.assertIn('StrictHostKeyChecking=yes', backup)
        for purpose in ('tailscale-signin', 'filen-folder', 'public-website'):
            with self.subTest(purpose=purpose):
                command = terminal.terminal_arguments(session.context.endpoint,
                    '/tmp/cloudstick-trust-fixture/known_hosts', KEY, purpose=purpose)
                self.assertEqual(command[-1], terminal.GUIDED_COMMANDS[purpose])
                self.assertIn('StrictHostKeyChecking=yes', command)
                self.assertIn('HostKeyAlias=cloudstick-enrolled', command)
        with self.assertRaises(FrozenInstanceError):
            session.context.purpose = 'shell'
        with self.assertRaises(ConnectionBlocked):
            self.create(purpose='rm -rf /')
        with self.assertRaises(ConnectionBlocked):
            terminal.terminal_arguments(session.context.endpoint, '/tmp/known_hosts', KEY,
                                        purpose='arbitrary-command')

    def test_sample_preflight_gates_continuation(self):
        import shlex

        root = Path(self.temp.name) / 'controllers'
        script = terminal.SAMPLE_PREFLIGHT.replace('/sys/class/udc', str(root))
        self.assertNotIn('/sys/class/udc', script)
        command = '/usr/bin/python3 -I -B -c ' + shlex.quote(script) + ' && echo continued'

        def check(ready=False):
            run = subprocess.run(['/bin/sh', '-c', command], capture_output=True, timeout=5, check=False)
            self.assertEqual(run.returncode, 0 if ready else 1)
            self.assertEqual(run.stderr, b'')
            self.assertEqual(run.stdout.strip(), b'continued' if ready else
                             b'CS-ACCOUNT-1 {"code":"account-error","value":"usb-detach"}')

        check()
        root.mkdir()
        check()
        for name in ('first', 'second'):
            controller = root / name
            controller.mkdir()
            check()
            for state in (b'configured', b'suspended', b'unknown', b'', bytes([255])):
                (controller / 'state').write_bytes(state)
                check()
            (controller / 'state').write_text('not attached\n')
            check(True)

    def test_sample_prompt_is_bound_to_session_and_login(self):
        import shlex

        session = self.create(purpose='guide-sample')

        def check_arguments(device, known_hosts):
            for auth in (KEY, PASSWORD):
                args = terminal.terminal_arguments(device, known_hosts, auth,
                                                   purpose='guide-sample', sample_nonce=session._sample_nonce)
                self.assertIn('StrictHostKeyChecking=yes', args)
                self.assertIn('-tt', args)
                parts = shlex.split(args[-1])
                self.assertEqual(parts[:6], ['/usr/bin/python3', '-I', '-B', '-c',
                                             terminal.SAMPLE_PREFLIGHT, '&&'])
                command = parts[6:]
                self.assertEqual(command[:4], ['exec', '/usr/bin/sudo', '-k', '-p'])
                self.assertEqual(command[5:], ['--', '/usr/bin/python3', '-I', '-B',
                                               '/usr/lib/cloudstick-installer/setup/privileged_helper.py',
                                               'guide-sample'])
                prompt = command[4].replace('%p', 'pi').strip().encode()
                self.assertTrue(session.matches_sample_prompt(prompt))
                self.assertFalse(session.matches_sample_prompt(prompt[:-2] + b'root'))
                self.assertFalse(self.create(purpose='guide-sample').matches_sample_prompt(prompt))
            with self.assertRaises(ConnectionBlocked):
                terminal.terminal_arguments(device, known_hosts, KEY,
                                            purpose='guide-sample', sample_nonce='invalid')

        self.routes.registry.inspect_with_endpoint('Fixture', check_arguments)

    def test_sample_terminal_reads_only_password_and_never_echoes(self):
        session = self.create(purpose='guide-sample')
        script = rf"""
import os,termios
settings = termios.tcgetattr(0)
settings[3] &= ~(termios.ECHO | termios.ECHONL)
termios.tcsetattr(0, termios.TCSAFLUSH, settings)
for expected in (b'first fixture', b' second! '):
    print('CS-SAMPLE-ADMIN-1 {session._sample_nonce} pi', flush=True)
    assert os.read(0, 512) == expected + b'\n'
print('DONE', flush=True)
"""
        data = bytearray()
        with self.child(script):
            session.start()
            for value in (b'first fixture', b' second! '):
                self.until(lambda: (self.consume(session, data), b'\n' in data)[1])
                self.assertTrue(session.matches_sample_prompt(bytes(data).rstrip(b'\r\n')))
                data.clear()
                self.assertTrue(session.send(value + b'\n'))
            self.until(lambda: (self.consume(session, data), session.wait(0))[1])
            while self.consume(session, data):
                pass
        self.assertEqual(data.strip(), b'DONE')
        self.assertEqual(session.status().returncode, 0)

    def test_approval_root_route_and_size(self):
        with self.assertRaises(ConnectionBlocked):
            terminal.TerminalSession.create(self.routes, 'Fixture', mode='local')
        with patch.object(terminal.os, 'geteuid', return_value=0), self.assertRaises(ConnectionBlocked):
            self.create()
        for mode in ('automatic', 'public', ''):
            with self.assertRaises(ConnectionBlocked):
                terminal.TerminalSession.create(self.routes, 'Fixture', mode=mode, approved=True)
        with self.assertRaises(ValueError):
            self.create(cols=65536)
        with patch.object(self.routes, 'candidates', return_value=[]), self.assertRaises(ConnectionBlocked):
            self.create()

    def test_context_frozen_and_changed_route_never_spawned(self):
        session = self.create()
        with self.assertRaises(FrozenInstanceError):
            session.context.mode = 'automatic'
        with patch.object(self.routes, 'candidates', return_value=[]), patch.object(terminal.subprocess, 'Popen') as spawn:
            session.start()
            self.assertTrue(session.wait(3))
            spawn.assert_not_called()
        self.assertEqual(session.status().code, 'SESSION_UNAVAILABLE')

    def test_changed_host_key_trust_and_username_rejected(self):
        for mutation in ('key', 'trust', 'username'):
            session = self.create()
            inspect = self.routes.registry.inspect_with_endpoint

            def changed(name, callback, endpoint, mutation=mutation, inspect=inspect):
                def wrap(device, known_hosts):
                    if mutation == 'trust':
                        known_hosts.write_text('untrusted\n')
                    if mutation == 'username':
                        from ssh_connection import Device
                        device = Device(device.host, 'other', device.port)
                    if mutation == 'key':
                        record = self.routes.registry.get(name)
                        with patch.object(self.routes.registry, 'get', return_value={**record, 'public_key': 'changed'}):
                            return callback(device, known_hosts)
                    return callback(device, known_hosts)
                return inspect(name, wrap, endpoint)

            with patch.object(self.routes.registry, 'inspect_with_endpoint', side_effect=changed), patch.object(terminal.subprocess, 'Popen') as spawn:
                session.start()
                self.assertTrue(session.wait(3))
                spawn.assert_not_called()
            self.assertEqual(session.status().state, 'error')

    def test_changed_agent_and_password_context_rejected(self):
        resolver = lambda: ('/tmp/disposable-agent-only', 'fixture')
        session = self.create(agent_resolver=resolver)
        session._resolver = lambda: ('/tmp/different', 'fixture')
        with patch.object(terminal.subprocess, 'Popen') as spawn:
            session.start()
            self.assertTrue(session.wait(3))
            spawn.assert_not_called()
        with patch.object(terminal, 'password_environment', return_value={'SSH_ASKPASS': '/tmp/synthetic-one'}):
            session = self.create(authentication=PASSWORD)
        with patch.object(terminal, 'password_environment', return_value={'SSH_ASKPASS': '/tmp/synthetic-two'}), patch.object(terminal.subprocess, 'Popen') as spawn:
            session.start()
            self.assertTrue(session.wait(3))
            spawn.assert_not_called()

    def test_limits_output_ack_and_byte_splits(self):
        session = self.create()
        self.assertFalse(session.send(b'x'))
        session._state = 'starting'
        self.assertFalse(session.send('text'))
        self.assertFalse(session.send(b'x' * (terminal.CHUNK + 1)))
        self.assertTrue(session.send(b'x' * terminal.CHUNK))
        self.assertTrue(session.send(b'x' * terminal.CHUNK))
        self.assertFalse(session.send(b'x'))
        for dims in ((0, 1), (1, 1001), (True, 80), ('80', 24)):
            self.assertFalse(session.resize(*dims))
        for i in range(1, 500):
            self.assertTrue(session.resize(i, i))
        for seq, data in enumerate((b'\xe2', b'\x98\x83\x1b[?1049h'), 1):
            session._out.append(terminal.Output(seq, data))
            session._queued += len(data)
        self.assertEqual(session.output(), session.output())
        self.assertFalse(session.acknowledge(2))
        self.assertTrue(session.acknowledge(1))
        self.assertFalse(session.acknowledge(1))
        self.assertEqual(session.output().data, b'\x98\x83\x1b[?1049h')

    def test_close_before_start_and_bounded_wait(self):
        session = self.create()
        session.close()
        session.close()
        self.assertFalse(session.start())
        self.assertFalse(session.send(b'x'))
        self.assertEqual(session.status().state, 'disconnected')
        self.assertTrue(session.wait(0))
        for timeout in (-1, 11, float('nan')):
            with self.assertRaises(ValueError):
                session.wait(timeout)

    def test_real_controlling_tty_resize_partial_io_unicode_and_eof(self):
        session = self.create()
        script = """import os,fcntl,termios,struct,time
assert os.getsid(0)==os.getpid()==os.getpgrp()
with open('/dev/tty','rb',buffering=0) as tty: assert os.isatty(tty.fileno())
assert struct.unpack('HHHH',fcntl.ioctl(0,termios.TIOCGWINSZ,b'\\0'*8))[:2]==(24,80)
print('READY',flush=True)
data=os.read(0,100)
time.sleep(.1)
print(repr(data),struct.unpack('HHHH',fcntl.ioctl(0,termios.TIOCGWINSZ,b'\\0'*8))[:2],flush=True)
os.write(1,b'\\xe2'); time.sleep(.03); os.write(1,b'\\x98\\x83\\x1b[?1049hFINAL\\x1b[?1049l')
"""
        data = bytearray()
        original_write = os.write

        def partial(fd, value):
            return original_write(fd, value[:2])

        with self.child(script), patch.object(terminal.os, 'write', side_effect=partial):
            session.start()
            self.until(lambda: (self.consume(session, data), b'READY' in data)[1])
            self.assertTrue(session.resize(111, 42))
            self.assertTrue(session.send(b'hello\n'))
            self.until(lambda: (self.consume(session, data), session.wait(0))[1])
            while self.consume(session, data):
                pass
        self.assertIn(b'(42, 111)', data)
        self.assertIn('☃'.encode(), data)
        self.assertIn(b'\x1b[?1049hFINAL\x1b[?1049l', data)
        self.assertEqual(session.status().state, 'disconnected')
        self.assertEqual(session.status().returncode, 0)
        self.assertFalse(session.status().output_incomplete)

    def test_backpressure_pause_resume_and_no_discard(self):
        session = self.create()
        size = terminal.HIGH_WATER + 50000
        script = f"import os,tty; tty.setraw(0); os.write(1,b'Z'*{size})"
        data = bytearray()
        with self.child(script):
            session.start()
            self.until(lambda: session.status().queued_output == terminal.HIGH_WATER)
            self.assertLessEqual(session.status().queued_output, terminal.HIGH_WATER)
            self.assertFalse(session.wait(0))
            self.until(lambda: (self.consume(session, data), session.wait(0))[1], 6)
            while self.consume(session, data):
                pass
        self.assertEqual(bytes(data), b'Z' * size)
        self.assertFalse(session.status().output_incomplete)

    def test_exit_without_consumer_has_explicit_incomplete_result(self):
        session = self.create()
        # Reduced queue makes the final PTY bytes fit the kernel after process exit.
        with patch.object(terminal, 'HIGH_WATER', 1024), self.child("import os; os.write(1,b'Z'*4000)"):
            session.start()
            self.assertTrue(session.wait(6))
        self.assertEqual(session.status().code, 'OUTPUT_INCOMPLETE')
        self.assertEqual(session.status().queued_output, 1024)
        self.assertTrue(session.status().output_incomplete)

    def test_cancel_start_window_and_repeated_close_sentinel_safe(self):
        session = self.create()
        entered, release = threading.Event(), threading.Event()
        original = session._revalidate

        def slow(*args):
            entered.set()
            release.wait(2)
            original(*args)

        with patch.object(session, '_revalidate', side_effect=slow), patch.object(terminal.subprocess, 'Popen') as spawn:
            session.start()
            self.assertTrue(entered.wait(2))
            session.close()
            release.set()
            self.assertTrue(session.wait(3))
            spawn.assert_not_called()
        self.assertEqual(session.status().state, 'disconnected')

    def test_group_helpers_trust_lifetime_and_sentinel(self):
        session = self.create()
        marker = Path(self.temp.name) / 'helper-pid'
        sentinel = subprocess.Popen(['/usr/bin/sleep', '20'])
        self.addCleanup(lambda: (sentinel.terminate(), sentinel.wait(2)))
        script = ("import os,signal,time; signal.signal(signal.SIGTERM,signal.SIG_IGN); "
                  "pid=os.fork(); "
                  f"open({str(marker)!r},'w').write(str(os.getpid())+' '+str(os.getpgrp())) if pid==0 else None; "
                  "time.sleep(15)")
        paths, cleaned = [], []
        inspect = self.routes.registry.inspect_with_endpoint
        cleanup = session._cleanup

        def inspect_wrap(name, callback, endpoint):
            def run(device, known_hosts):
                paths.append(known_hosts)
                return callback(device, known_hosts)
            return inspect(name, run, endpoint)

        def cleanup_wrap(process):
            self.assertTrue(paths[0].exists())
            cleanup(process)
            self.assertTrue(paths[0].exists())
            cleaned.append(True)

        with self.child(script), patch.object(self.routes.registry, 'inspect_with_endpoint', side_effect=inspect_wrap), patch.object(session, '_cleanup', side_effect=cleanup_wrap):
            session.start()
            self.until(lambda: marker.exists() and marker.stat().st_size > 0)
            helper, group = map(int, marker.read_text().split())
            self.assertNotEqual(group, os.getpgrp())
            session.close()
            session.close()
            self.assertTrue(session.wait(5))
        self.assertEqual(cleaned, [True])
        self.assertFalse(paths[0].exists())
        self.assertIsNone(sentinel.poll())
        self.until(lambda: not Path(f'/proc/{helper}/stat').exists() or Path(f'/proc/{helper}/stat').read_text().split()[2] == 'Z')
        self.assertEqual(session.status().state, 'disconnected')

    def test_forged_banner_never_authenticates(self):
        session = self.create()
        with self.child("print('Authenticated to forged\\nshell request accepted')"):
            session.start()
            self.assertTrue(session.wait(4))
        self.assertEqual(session.status().authentication, 'unconfirmed')
        self.assertTrue(all(event.authentication == 'unconfirmed' for event in session.events()))
        self.assertEqual(session.events(), ())

    def test_cleanup_exception_still_closes_descriptors(self):
        session = self.create()
        cleanup = session._cleanup
        opened = []
        openpty = os.openpty

        def capture():
            fds = openpty()
            opened.extend(fds)
            return fds

        def cleanup_then_raise(process):
            cleanup(process)
            raise OSError('synthetic failure; never expose prose')

        with self.child('pass'), patch.object(terminal.os, 'openpty', side_effect=capture), patch.object(session, '_cleanup', side_effect=cleanup_then_raise):
            session.start()
            self.assertTrue(session.wait(4))
        for fd in opened:
            with self.assertRaises(OSError):
                os.fstat(fd)
        self.assertEqual(session.status().code, 'SESSION_UNAVAILABLE')

    def test_cancel_before_setsid_never_signals_parent_group(self):
        session = self.create()
        sentinel = subprocess.Popen(['/usr/bin/sleep', '20'])
        self.addCleanup(lambda: (sentinel.terminate(), sentinel.wait(2)))
        marker = Path(self.temp.name) / 'before-setsid'
        script = f"import time,os; open({str(marker)!r},'w').close(); time.sleep(1); os.setsid(); time.sleep(20)"
        # Explicitly model the pre-setsid interval with a real reserved child PID.
        with patch.object(terminal, 'terminal_arguments', return_value=['/usr/bin/python3', '-I', '-c', script]):
            session.start()
            self.until(marker.exists)
            session.close()
            self.assertTrue(session.wait(4))
        self.assertIsNone(sentinel.poll())
        self.assertEqual(session.status().state, 'disconnected')

    def test_exited_leader_reserved_until_helper_has_terminated(self):
        session = self.create()
        marker = Path(self.temp.name) / 'orphan'
        script = ("import os,time,signal\nreader,writer=os.pipe()\npid=os.fork()\n"
                  "if pid:\n os.close(writer)\n os.read(reader,1)\n os._exit(0)\n"
                  "signal.signal(signal.SIGHUP,signal.SIG_IGN)\n"
                  "signal.signal(signal.SIGTERM,signal.SIG_IGN)\n"
                  f"with open({str(marker)!r},'w') as f: f.write(str(os.getpid()))\n"
                  "os.write(writer,b'1')\ntime.sleep(20)")
        cleanup = session._cleanup
        checked = []

        def verify_cleanup(process):
            original_wait = process.wait

            def verify_before_reap(*args, **kwargs):
                try:
                    helper = int(marker.read_text())
                    try:
                        state = Path(f'/proc/{helper}/stat').read_text().split()[2]
                        self.assertIn(state, ('Z', 'X'))
                    except FileNotFoundError:
                        pass
                    self.assertTrue(terminal.TerminalSession._exited(process))
                    checked.append(True)
                finally:
                    result = original_wait(*args, **kwargs)
                return result

            with patch.object(process, 'wait', side_effect=verify_before_reap):
                cleanup(process)

        with self.child(script), patch.object(session, '_cleanup', side_effect=verify_cleanup):
            session.start()
            self.assertTrue(session.wait(6))
        self.assertEqual(checked, [True])
        self.assertTrue(session.status().output_incomplete)

    def test_unverified_cleanup_holds_trust_and_reserved_pid(self):
        session = self.create()
        inspect = self.routes.registry.inspect_with_endpoint
        paths = []
        release = threading.Event()
        group_alive = session._group_alive
        def inspect_wrap(name, callback, endpoint):
            def run(device, known_hosts):
                paths.append(known_hosts)
                return callback(device, known_hosts)
            return inspect(name, run, endpoint)
        def temporarily_unverifiable(process):
            if not release.is_set():
                return True
            return group_alive(process)
        try:
            with self.child('pass'), patch.object(self.routes.registry, 'inspect_with_endpoint', side_effect=inspect_wrap), patch.object(session, '_group_alive', side_effect=temporarily_unverifiable):
                session.start()
                self.until(lambda: session.status().code == 'CLEANUP_UNVERIFIED')
                self.assertFalse(session.wait(0))
                self.assertTrue(paths[0].exists())
                release.set()
                self.assertTrue(session.wait(3))
        finally:
            release.set()
        self.assertFalse(paths[0].exists())
        self.assertEqual(session.status().code, 'CLEANUP_UNVERIFIED')

    def test_thread_start_failure_is_fixed_status_and_waitable(self):
        session = self.create()
        with patch.object(threading.Thread, 'start', side_effect=RuntimeError('synthetic')):
            self.assertFalse(session.start())
        self.assertTrue(session.wait(0))
        self.assertEqual(session.status().code, 'SESSION_UNAVAILABLE')
        self.assertFalse(session.start())


ORIGINAL_HELPER_SAFETY = {'owned_ssh_parent': 'f6a9297622d193ca680680f5202c1b46b6c0c078ca525f579e170f86c91dadbb', 'abort_owned_ssh': 'd89ffa7cb45666dbb4b20bf5e226ccef7e4a6e62c9b452df6bb47b7386b708c7', 'valid_response': '87771a5f7f49aca8e44df679a9da5a1e488e06956fa84426eb6d5db001400850', 'check_parent': '7643d003129a783ce0290aee729d1a3daa0e5b8adf0596e3caa18049bd627594', 'submit': 'fff2df61d5c544cd7445ddea621e26f5df5700e15d431543e1a97933389f6646', 'cancel': 'ce756e3d19b2903b4509c97cfaf27dd3d71e206953c5651f884a8d0f6df89832'}


class TerminalPromptTests(unittest.TestCase):
    def test_terminal_default_and_invalid_presentation_context(self):
        import ssh_askpass as helper
        default = "For the device check you just requested."
        self.assertEqual(helper.presentation_text(), default)
        self.assertEqual(helper.presentation_text('server says password', 'Fixture'), default)
        self.assertEqual(helper.presentation_text(None, 'Fixture'), default)
        self.assertEqual(helper.presentation_text('interactive-terminal', 'Fixture_1-2'),
                         'Interactive SSH sign-in to enrolled device Fixture_1-2.')
        for label in ('', 'x' * 65, 'server\npassword', '<b>device</b>', '☃', None, 12):
            with self.subTest(label=label):
                self.assertEqual(helper.presentation_text('interactive-terminal', label),
                                 'Interactive SSH sign-in to the enrolled device.')

    def test_constructor_presents_only_fixed_context_and_retains_defaults(self):
        from unittest.mock import Mock

        import ssh_askpass as helper
        for purpose, device in ((None, None), ('interactive-terminal', 'Fixture'),
                                ('interactive-terminal', 'untrusted\ntext')):
            with self.subTest(purpose=purpose, device=device):
                root = Mock()
                widgets = {name: Mock() for name in ('Style', 'Frame', 'Label', 'Entry', 'Button')}
                with patch.multiple(helper.ttk, **widgets):
                    dialog = helper.PasswordDialog(root, purpose=purpose, device=device)
                description = widgets['Label'].call_args_list[1].kwargs['text']
                self.assertEqual(description, helper.presentation_text(purpose, device)
                                 + "\nNot saved · one attempt · 60-second limit.")
                self.assertEqual(widgets['Entry'].call_args.kwargs['show'], '•')
                root.after.assert_any_call(60000, dialog.cancel)
                root.protocol.assert_called_once_with('WM_DELETE_WINDOW', dialog.cancel)
                root.bind.assert_any_call('<Escape>', dialog.cancel)
                self.assertFalse(dialog.accepted)
                dialog.accepted = True
                dialog.cancel()
                self.assertFalse(dialog.accepted)
                dialog.entry.delete.assert_called_once_with(0, 'end')
                root.quit.assert_called_once_with()

    def test_frozen_terminal_environment_exact_revalidation_and_backend_unchanged(self):
        import ssh_auth
        with tempfile.TemporaryDirectory(prefix='terminal-prompt-') as directory:
            routes = routes_at(directory)
            env = {'DISPLAY': ':9999', 'XAUTHORITY': str(Path(directory) / 'synthetic-authority'),
                   'CLOUDSTICK_ASKPASS_DEVICE': 'inherited-wrong',
                   'CLOUDSTICK_ASKPASS_PURPOSE': 'inherited-wrong'}
            with patch.dict(os.environ, env, clear=True):
                original = ssh_auth.password_environment()
                self.assertNotIn('CLOUDSTICK_ASKPASS_DEVICE', original)
                self.assertNotIn('CLOUDSTICK_ASKPASS_PURPOSE', original)
                session = terminal.TerminalSession.create(routes, 'Fixture', mode='local',
                    approved=True, authentication=PASSWORD)
                expected = dict(original, TERM='xterm-256color',
                    CLOUDSTICK_ASKPASS_DEVICE='Fixture',
                    CLOUDSTICK_ASKPASS_PURPOSE='interactive-terminal')
                self.assertEqual(dict(session.context.environment), expected)
                self.assertEqual(ssh_auth.password_environment(), original)
                def check(device, known_hosts):
                    session._revalidate(device, known_hosts)
                    with patch.dict(os.environ, {'DISPLAY': ':9998'}), self.assertRaises(ConnectionBlocked):
                        session._revalidate(device, known_hosts)
                    self.assertEqual(dict(session.context.environment), expected)
                    from dataclasses import replace
                    frozen = session.context
                    try:
                        for field in ('CLOUDSTICK_ASKPASS_DEVICE', 'CLOUDSTICK_ASKPASS_PURPOSE'):
                            altered = dict(expected, **{field: 'changed'})
                            session._context = replace(frozen, environment=tuple(sorted(altered.items())))
                            with self.assertRaises(ConnectionBlocked):
                                session._revalidate(device, known_hosts)
                    finally:
                        session._context = frozen
                routes.registry.inspect_with_endpoint('Fixture', check,
                                                       endpoint=session.context.endpoint)
                session.close()

    def test_helper_safety_and_cancel_implementation_exactly_preserved(self):
        # Fixed original source fingerprints pin behavior, not just function names.
        import ast
        import hashlib

        import ssh_askpass as helper
        tree = ast.parse(Path(helper.__file__).read_text())
        actual = {}
        wanted = ('owned_ssh_parent', 'abort_owned_ssh', 'valid_response',
                  'check_parent', 'submit', 'cancel')
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef) and node.name in wanted:
                actual[node.name] = hashlib.sha256(ast.dump(node).encode()).hexdigest()
        self.assertEqual(actual, ORIGINAL_HELPER_SAFETY)
        self.assertEqual((helper.MAX_LENGTH, helper.TIMEOUT_MS), (1024, 60000))
        main = next(node for node in tree.body if isinstance(node, ast.FunctionDef)
                    and node.name == 'main')
        for node in ast.walk(main):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == 'PasswordDialog':
                self.assertEqual(len(node.args), 4)
                node.args = node.args[:2]  # Only optional presentation arguments changed.
        self.assertEqual(hashlib.sha256(ast.dump(main).encode()).hexdigest(),
                         '41e972b7ff22aa990ede7e7be447de6d491cb4ac375c3fa074a93ef0891fe90b')



if __name__ == '__main__':
    unittest.main(verbosity=2)
