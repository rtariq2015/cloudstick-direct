"""Disposable real Bash PTY behind synthetic loopback SSH; test support only.

No commands are injected into the shell. Callers explicitly send user keystrokes
through TerminalSession. The fixed shell service has a synthetic HOME/cwd/env.
"""
import errno
import fcntl
import os
import select
import signal
import socket
import struct
import subprocess
import tempfile
import termios
import threading
import time
from pathlib import Path

from terminal_test_fixture import generated_key, paramiko


class ShellFixture:
    """One SSH connection/session/PTY/shell; close() owns all server resources."""
    def __init__(self, *, prompt='[fixture]$ '):
        if not isinstance(prompt, str) or not 1 <= len(prompt) <= 80 or any(
                ord(c) < 32 or ord(c) > 126 for c in prompt):
            raise ValueError('Synthetic prompt must be bounded printable ASCII')
        self.key, _ = generated_key()
        self.client, self.client_private = generated_key()
        self.requests, self.windows, self.errors = [], [], []
        self.shell_ready = threading.Event()
        self.shell = self.shell_ready
        self.stop = threading.Event()
        self.transport = self.process = None
        self.master = self.slave = None
        self.shell_pid = self.pty_name = None
        self.prompt = prompt.encode('ascii')
        self._size = (80, 24)
        self._lock = threading.Lock()
        self._temp = tempfile.TemporaryDirectory(prefix='terminal-app-')
        self.directory = Path(self._temp.name)
        (self.directory / 'many-lines.txt').write_text(''.join(
            f'SYNTHETIC-PAGER-{i:04d} disposable text\n' for i in range(400)))
        self.listener = None
        try:
            self.listener = socket.socket()
            self.listener.bind(('127.0.0.1', 0))
            self.listener.listen(1)
            self.listener.settimeout(0.2)
            self.port = self.listener.getsockname()[1]
            self.thread = threading.Thread(target=self._serve, name='synthetic-shell-ssh')
            self.thread.start()
        except BaseException:
            if self.listener is not None:
                self.listener.close()
            self._temp.cleanup()
            raise

    @property
    def public(self):
        return self.key.get_name() + ' ' + self.key.get_base64()

    def _resize(self, width, height):
        if not 1 <= width <= 1000 or not 1 <= height <= 1000:
            return False
        with self._lock:
            self.windows.append((width, height))
            self._size = width, height
            if self.master is not None:
                fcntl.ioctl(self.master, termios.TIOCSWINSZ,
                            struct.pack('HHHH', height, width, 0, 0))
        return True

    def _server(self):
        fixture = self

        class Server(paramiko.ServerInterface):
            def get_allowed_auths(self, username):
                return 'publickey'

            def check_auth_publickey(self, username, key):
                return (paramiko.AUTH_SUCCESSFUL if username == 'pi' and key == fixture.client
                        else paramiko.AUTH_FAILED)

            def check_channel_request(self, kind, chanid):
                fixture.requests.append(kind)
                return (paramiko.OPEN_SUCCEEDED if kind == 'session'
                        else paramiko.OPEN_FAILED_ADMINISTRATIVELY_PROHIBITED)

            def check_channel_pty_request(self, channel, term, width, height, pw, ph, modes):
                fixture.requests.append('pty')
                return fixture._resize(width, height)

            def check_channel_shell_request(self, channel):
                fixture.requests.append('shell')
                fixture._requested_shell.set()
                return True

            def check_channel_window_change_request(self, channel, width, height, pw, ph):
                return fixture._resize(width, height)

            def check_channel_exec_request(self, channel, command):
                fixture.requests.append('exec')
                return False

            def check_port_forward_request(self, address, port):
                fixture.requests.append('forward')
                return False

            def check_channel_forward_agent_request(self, channel):
                fixture.requests.append('agent')
                return False

            def check_channel_x11_request(self, *args):
                fixture.requests.append('x11')
                return False

            def check_channel_subsystem_request(self, channel, name):
                fixture.requests.append('subsystem')
                return False

        return Server()

    def _launch(self):
        with self._lock:
            self.master, self.slave = os.openpty()
            self.pty_name = os.ttyname(self.slave)
            width, height = self._size
            fcntl.ioctl(self.slave, termios.TIOCSWINSZ,
                        struct.pack('HHHH', height, width, 0, 0))
            env = {'PATH': '/usr/bin:/bin', 'LC_ALL': 'C.UTF-8',
                   'TERM': 'xterm-256color', 'HOME': str(self.directory),
                   'TMPDIR': str(self.directory), 'HISTFILE': '/dev/null',
                   'PS1': self.prompt.decode('ascii'), 'PS2': 'fixture-more> ',
                   'LESSSECURE': '1', 'LESSHISTFILE': '-', 'INPUTRC': '/dev/null'}
            self.process = subprocess.Popen(
                ['/usr/bin/setsid', '--ctty', '/usr/bin/bash', '--noprofile', '--norc', '-i'],
                stdin=self.slave, stdout=self.slave, stderr=self.slave,
                cwd=self.directory, env=env, close_fds=True, shell=False)
            self.shell_pid = self.process.pid
            os.close(self.slave)
            self.slave = None
            os.set_blocking(self.master, False)

    def _bridge(self, channel):
        channel.settimeout(0.0)
        to_shell, to_client = bytearray(), bytearray()
        prompt_tail = b''
        deadline = time.monotonic() + 90
        while not self.stop.is_set() and time.monotonic() < deadline:
            if channel.closed:
                return
            if channel.recv_ready() and len(to_shell) < 65536:
                data = channel.recv(min(32768, 65536 - len(to_shell)))
                if not data:
                    return
                to_shell.extend(data)
            if to_client and channel.send_ready():
                count = channel.send(bytes(to_client[:32768]))
                del to_client[:count]
            readable, writable, _ = select.select(
                [self.master] if len(to_client) < 65536 else [],
                [self.master] if to_shell else [], [], 0.01)
            if writable:
                try:
                    count = os.write(self.master, to_shell)
                    del to_shell[:count]
                except BlockingIOError:
                    pass
            if readable:
                try:
                    data = os.read(self.master, min(32768, 65536 - len(to_client)))
                except BlockingIOError:
                    continue
                except OSError as error:
                    if error.errno != errno.EIO:
                        raise
                    data = b''
                if not data:
                    # Final output is bounded; flush before the exit notification.
                    end = time.monotonic() + 1
                    while to_client and time.monotonic() < end and not self.stop.is_set():
                        if channel.send_ready():
                            count = channel.send(bytes(to_client[:32768]))
                            del to_client[:count]
                        else:
                            self.stop.wait(0.01)
                    channel.send_exit_status(0)
                    return
                # Test-only readiness for this fixture's fixed synthetic PS1;
                # no SSH diagnostics or production authentication inference.
                prompt_bytes = prompt_tail + data
                if self.prompt in prompt_bytes:
                    self.shell_ready.set()
                prompt_tail = prompt_bytes[-len(self.prompt):]
                to_client.extend(data)
        if not self.stop.is_set():
            raise TimeoutError('Synthetic shell lifetime exhausted')

    def session_members(self):
        """Only IDs in the reserved fixture shell session, including job groups."""
        if self.shell_pid is None:
            return []
        members = []
        for entry in Path('/proc').iterdir():
            if not entry.name.isdigit():
                continue
            try:
                pid = int(entry.name)
                if os.getsid(pid) != self.shell_pid:
                    continue
                state = (entry / 'stat').read_text().rsplit(')', 1)[1].split()[0]
                if state not in ('Z', 'X'):
                    members.append(pid)
            except (FileNotFoundError, ProcessLookupError):
                continue
        return members

    def _cleanup_shell(self):
        try:
            if self.process is not None:
                # Reserve shell PID until owned jobs in all its groups stop.
                for sig in (signal.SIGTERM, signal.SIGKILL):
                    for pid in set(self.session_members() + [self.process.pid]):
                        try:
                            os.kill(pid, sig)
                        except ProcessLookupError:
                            pass
                    time.sleep(0.1)
                end = time.monotonic() + 2
                while self.session_members() and time.monotonic() < end:
                    time.sleep(0.01)
                if self.session_members():
                    raise AssertionError('Owned shell session remains alive')
                self.process.wait(2)
        finally:
            with self._lock:
                for name in ('master', 'slave'):
                    fd = getattr(self, name)
                    if fd is not None:
                        os.close(fd)
                        setattr(self, name, None)

    def _serve(self):
        self._requested_shell = threading.Event()
        connection = None
        try:
            deadline = time.monotonic() + 15
            while not self.stop.is_set() and time.monotonic() < deadline:
                try:
                    connection, _ = self.listener.accept()
                    break
                except TimeoutError:
                    continue
            if connection is None:
                return
            self.requests.append('connection')
            self.transport = paramiko.Transport(connection)
            self.transport.add_server_key(self.key)
            self.transport.start_server(server=self._server())
            channel = self.transport.accept(5)
            if channel is None or not self._requested_shell.wait(3) or self.stop.is_set():
                return
            self._launch()
            self._bridge(channel)
        except (OSError, EOFError, paramiko.SSHException) as error:
            if not self.stop.is_set():
                self.errors.append(type(error).__name__)
        finally:
            try:
                self._cleanup_shell()
            except (OSError, AssertionError, subprocess.TimeoutExpired) as error:
                self.errors.append(type(error).__name__)
            finally:
                if self.transport is not None:
                    self.transport.close()
                    if self.transport.ident is not None:
                        self.transport.join(2)
                        if self.transport.is_alive():
                            self.errors.append('TransportThreadStillAlive')
                if connection is not None:
                    connection.close()
                self.listener.close()

    def close(self):
        self.stop.set()
        if self.transport is not None:
            self.transport.close()
        self.listener.close()
        self.thread.join(8)
        if self.thread.is_alive():
            raise AssertionError('Synthetic shell server failed to stop')
        self._temp.cleanup()
        if self.errors:
            raise AssertionError('Synthetic shell server errors: ' + ','.join(self.errors))
