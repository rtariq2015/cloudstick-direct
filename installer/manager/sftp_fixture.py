"""TEST ONLY: disposable localhost SSH/SFTP, keys and agent; no real context.

Paths on the wire are virtual /home/pi, backed exclusively by server_root. Fault
hooks run before each request: hooks[command](fixture, request_number, message).
Recorded request bytes and hook messages contain only the unread operation payload;
the request number is separate. Hooks cannot consume the original server message.
Returning True suppresses normal processing. Built-in faults are deny, close-error,
corrupt-readback, short-ack, stall-read, lost-commit and no-posix-rename.
"""
import os
import posixpath
import socket
import tempfile
import threading
import time
from pathlib import Path

import paramiko
from paramiko import (
    Message,
    SFTPAttributes,
    SFTPHandle,
    SFTPServer,
    SFTPServerInterface,
)
from paramiko.sftp import (
    CMD_CLOSE,
    CMD_EXTENDED,
    CMD_INIT,
    CMD_NAMES,
    CMD_OPEN,
    CMD_READ,
    CMD_VERSION,
    SFTP_FAILURE,
    SFTP_OK,
    SFTP_PERMISSION_DENIED,
)
from sftp_session import FileSession
from ssh_auth import KEY
from terminal_test_fixture import DisposableAgent, generated_key, routes_at


def wait_ready(owner, timeout=10):
    deadline = time.monotonic() + min(timeout, 10)
    while time.monotonic() < deadline:
        state = owner.status()['state']
        if state == 'ready':
            return True
        if state in ('error', 'disconnected'):
            return False
        time.sleep(0.01)
    return False


class SFTPFixture:
    def __init__(self, *, password='fixture-only', faults=(), hooks=None):
        self.password, self.faults, self.hooks = password, set(faults), hooks or {}
        self.requests, self.effects, self.auths, self.errors = [], [], [], []
        self.stop = threading.Event()
        self.transport = None
        self.sessions = []
        self.agent = None
        self.listener = None
        self.thread = None
        self.temp = tempfile.TemporaryDirectory(prefix='.sf-', dir=Path(__file__).resolve().parents[2])
        self.root = Path(self.temp.name)
        self.root.chmod(0o700)
        self.local_temp = tempfile.TemporaryDirectory(prefix='.sfl-')
        self.local_root = Path(self.local_temp.name) / 'local'
        self.server_root = self.root / 'server'
        self.remote_home = '/home/pi'
        self.name = 'Fixture'
        self.local_root.mkdir(mode=0o700)
        (self.server_root / 'home' / 'pi').mkdir(mode=0o700, parents=True)
        self.key, _ = generated_key()
        self.client, private = generated_key()
        try:
            # Fail with the real socket denial before attempting an agent.
            self.listener = socket.socket()
            self.listener.bind(('127.0.0.1', 0))
            self.listener.listen(1)
            self.listener.settimeout(0.2)
            agent_dir = self.root / 'a'
            agent_dir.mkdir(mode=0o700)
            self.agent = DisposableAgent(agent_dir, private)
            self.agent_resolver = self.agent.resolve
            self.port = self.listener.getsockname()[1]
            self.routes = routes_at(self.root, self.key.get_name() + ' ' + self.key.get_base64(), self.port)
            self._serve()
        except BaseException:
            self.close()
            raise

    def session(self, authentication=KEY, theme='Light'):
        owner = FileSession.create(self.routes, self.name, mode='local', approved=True,
                                   authentication=authentication, agent_resolver=self.agent_resolver,
                                   theme=theme)
        self.sessions.append(owner)
        return owner

    def _path(self, path):
        if path == '.':
            path = self.remote_home
        if not path.startswith('/') or '..' in path.split('/'):
            raise PermissionError('Fixture traversal')
        result = self.server_root / path.lstrip('/')
        # Fixture implementation refuses links, including intermediate paths.
        current = self.server_root
        for part in path.split('/')[1:]:
            current /= part
            if current.is_symlink():
                raise PermissionError('Fixture symlink')
        return result

    def _serve(self):
        fixture = self

        class Server(paramiko.ServerInterface):
            def get_allowed_auths(self, username):
                return 'publickey,password'

            def check_auth_publickey(self, username, key):
                fixture.auths.append('publickey')
                return paramiko.AUTH_SUCCESSFUL if username == 'pi' and key == fixture.client else paramiko.AUTH_FAILED

            def check_auth_password(self, username, response):
                fixture.auths.append('password')
                return paramiko.AUTH_SUCCESSFUL if username == 'pi' and response == fixture.password else paramiko.AUTH_FAILED

            def check_channel_request(self, kind, channel_id):
                fixture.requests.append(('channel', kind))
                return paramiko.OPEN_SUCCEEDED if kind == 'session' else paramiko.OPEN_FAILED_ADMINISTRATIVELY_PROHIBITED

            def check_channel_subsystem_request(self, channel, subsystem):
                fixture.requests.append(('subsystem', subsystem))
                return subsystem == 'sftp' and super().check_channel_subsystem_request(channel, subsystem)

            def check_channel_exec_request(self, channel, command):
                fixture.requests.append(('forbidden', 'exec'))
                return False

            def check_channel_shell_request(self, channel):
                fixture.requests.append(('forbidden', 'shell'))
                return False

            def check_channel_pty_request(self, *args):
                fixture.requests.append(('forbidden', 'pty'))
                return False

        class Handle(SFTPHandle):
            def stat(self):
                return SFTPAttributes.from_stat(os.fstat(self.readfile.fileno()))

            def read(self, offset, length):
                data = super().read(offset, length)
                if 'corrupt-readback' in fixture.faults and isinstance(data, bytes) and data and self.filename.startswith('.cloudstick-part-'):
                    data = bytes([data[0] ^ 1]) + data[1:]
                return data

            def write(self, offset, data):
                if 'short-ack' in fixture.faults:
                    data = data[:-1]
                result = super().write(offset, data)
                fixture.effects.append(('write', self.filename, offset, len(data)))
                return result

        class Files(SFTPServerInterface):
            def canonicalize(self, path):
                return fixture.remote_home if path == '.' else posixpath.normpath(path)

            def lstat(self, path):
                try:
                    info = SFTPAttributes.from_stat(fixture._path(path).lstat())
                    if path in ('/', '/home'):
                        info.st_uid = 0
                        info.st_mode = 0o40755
                    return info
                except OSError as error:
                    return SFTPServer.convert_errno(error.errno)

            stat = lstat

            def list_folder(self, path):
                try:
                    result = []
                    for child in fixture._path(path).iterdir():
                        info = SFTPAttributes.from_stat(child.lstat())
                        info.filename = child.name
                        result.append(info)
                    return result
                except OSError as error:
                    return SFTPServer.convert_errno(error.errno)

            def open(self, path, flags, attrs):
                try:
                    fd = os.open(fixture._path(path), flags | os.O_NOFOLLOW, attrs.st_mode or 0o600)
                    handle = Handle(flags)
                    handle.filename = posixpath.basename(path)
                    handle.readfile = os.fdopen(fd, 'r+b' if flags & os.O_WRONLY else 'rb', buffering=0)
                    handle.writefile = handle.readfile
                    return handle
                except OSError as error:
                    return SFTPServer.convert_errno(error.errno)

            def mkdir(self, path, attrs):
                try:
                    fixture._path(path).mkdir(mode=attrs.st_mode or 0o700)
                    fixture.effects.append(('mkdir', path))
                    return SFTP_OK
                except OSError as error:
                    return SFTPServer.convert_errno(error.errno)

            def remove(self, path):
                try:
                    fixture._path(path).unlink()
                    fixture.effects.append(('remove', path))
                    return SFTP_OK
                except OSError as error:
                    return SFTPServer.convert_errno(error.errno)

            def rmdir(self, path):
                try:
                    fixture._path(path).rmdir()
                    fixture.effects.append(('rmdir', path))
                    return SFTP_OK
                except OSError as error:
                    return SFTPServer.convert_errno(error.errno)

            def rename(self, source, destination):
                try:
                    old, new = fixture._path(source), fixture._path(destination)
                    if new.exists():
                        return SFTP_FAILURE
                    old.rename(new)
                    fixture.effects.append(('rename', source, destination))
                    if 'lost-commit' in fixture.faults:
                        fixture.transport.close()
                    return SFTP_OK
                except OSError as error:
                    return SFTPServer.convert_errno(error.errno)

            def posix_rename(self, source, destination):
                try:
                    fixture._path(source).replace(fixture._path(destination))
                    fixture.effects.append(('posix-rename', source, destination))
                    if 'lost-commit' in fixture.faults:
                        fixture.transport.close()
                    return SFTP_OK
                except OSError as error:
                    return SFTPServer.convert_errno(error.errno)

        class Wire(SFTPServer):
            def _send_server_version(self):
                command, _ = self._read_packet()
                if command != CMD_INIT:
                    raise paramiko.SFTPError('Expected INIT')
                reply = Message()
                reply.add_int(3)
                if 'no-posix-rename' not in fixture.faults:
                    reply.add_string('posix-rename@openssh.com')
                    reply.add_string('1')
                self._send_packet(CMD_VERSION, reply)
                return 3

            def _process(self, command, number, message):
                label = CMD_NAMES[command]
                payload = message.get_remainder()
                fixture.requests.append((label, payload))
                hook = fixture.hooks.get(label)
                if hook and hook(fixture, number, Message(payload)):
                    return
                if command == CMD_READ and 'stall-read' in fixture.faults:
                    fixture.stop.wait(10)
                if 'deny' in fixture.faults and command in (CMD_OPEN, CMD_EXTENDED):
                    self._send_status(number, SFTP_PERMISSION_DENIED)
                    return
                if command == CMD_CLOSE and 'close-error' in fixture.faults:
                    self._send_status(number, SFTP_FAILURE)
                    return
                super()._process(command, number, message)

        def serve():
            try:
                while not fixture.stop.is_set():
                    try:
                        connection, _ = fixture.listener.accept()
                        break
                    except TimeoutError:
                        continue
                else:
                    return
                fixture.transport = paramiko.Transport(connection)
                fixture.transport.add_server_key(fixture.key)
                fixture.transport.set_subsystem_handler('sftp', Wire, Files)
                fixture.transport.start_server(server=Server())
                while fixture.transport.is_active() and not fixture.stop.wait(0.02):
                    pass
            except (OSError, EOFError, paramiko.SSHException) as error:
                if not fixture.stop.is_set():
                    fixture.errors.append(type(error).__name__)
            finally:
                if fixture.transport:
                    fixture.transport.close()

        self.thread = threading.Thread(target=serve, name='synthetic-sftp', daemon=False)
        self.thread.start()

    def __enter__(self):
        return self

    def close(self):
        for owner in self.sessions:
            owner.close()
        self.stop.set()
        if self.transport:
            self.transport.close()
        if self.listener:
            self.listener.close()
        for owner in self.sessions:
            if not owner.wait(5):
                raise AssertionError('SFTP owner cleanup not verified')
        if self.thread:
            self.thread.join(3)
            if self.thread.is_alive():
                raise AssertionError('Fixture did not stop')
        if self.agent:
            self.agent.close()
        self.local_temp.cleanup()
        self.temp.cleanup()

    def __exit__(self, *args):
        self.close()
