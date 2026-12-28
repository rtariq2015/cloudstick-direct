"""Synthetic test support only; no real registry, agent, key or device reads."""
import base64
import importlib.util
import io
import os
import socket
import struct
import subprocess
import threading
from pathlib import Path

from connection_routes import ConnectionRoutes
from device_registry import Registry, fingerprint
from ssh_connection import Device

try:
    import paramiko
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from cryptography.hazmat.primitives.serialization import (
        Encoding,
        NoEncryption,
        PrivateFormat,
    )
except ImportError:
    paramiko = None


def synthetic_key(value=1):
    raw = struct.pack('>I', 11) + b'ssh-ed25519' + struct.pack('>I', 32) + bytes([value]) * 32
    return 'ssh-ed25519 ' + base64.b64encode(raw).decode('ascii')


def routes_at(directory, key=None, port=2222):
    registry = Registry(Path(directory) / 'registry')
    key = key or synthetic_key()
    registry.enroll('Fixture', Device('127.0.0.1', 'pi', port), key, fingerprint(key))
    return ConnectionRoutes(registry)


def generated_key():
    raw = Ed25519PrivateKey.generate().private_bytes(Encoding.PEM, PrivateFormat.OpenSSH, NoEncryption())
    return paramiko.Ed25519Key.from_private_key(io.StringIO(raw.decode())), raw


class DisposableAgent:
    """New foreground agent at an explicit private fixture socket, never user agent."""
    def __init__(self, directory, private):
        self.socket = str(Path(directory) / 'agent.sock')
        self.environment = {'PATH': '/usr/bin:/bin', 'LC_ALL': 'C', 'SSH_AUTH_SOCK': self.socket}
        keyfile = Path(directory) / 'fixture-key'
        fd = os.open(keyfile, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        with os.fdopen(fd, 'wb') as handle:
            handle.write(private)
        self.process = subprocess.Popen(['/usr/bin/ssh-agent', '-D', '-a', self.socket],
                                        env=self.environment, stdout=subprocess.DEVNULL,
                                        stderr=subprocess.DEVNULL)
        ready = threading.Event()
        for _ in range(100):
            if Path(self.socket).exists():
                break
            ready.wait(0.01)
        try:
            subprocess.run(['/usr/bin/ssh-add', str(keyfile)], env=self.environment,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                           timeout=3, check=True)
        except BaseException:
            self.close()
            raise
        finally:
            keyfile.unlink()

    def resolve(self):
        # Same approved resolver implementation, with an explicit disposable env.
        spec = importlib.util.spec_from_file_location(
            'terminal_fixture_context', Path(__file__).resolve().parents[2] / 'tools/ssh_context.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module.resolve_context(self.environment)

    def close(self):
        self.process.terminate()
        try:
            self.process.wait(2)
        except subprocess.TimeoutExpired:
            self.process.kill()
            self.process.wait(2)


class SSHFixture:
    """One connection, PTY and shell only. No exec or forwarding accepted."""
    def __init__(self, *, password='fixture-only', flood=False):
        self.key, _ = generated_key()
        self.client, self.client_private = generated_key()
        self.password, self.flood = password, flood
        self.requests, self.auths, self.windows, self.received, self.errors = [], [], [], bytearray(), []
        self.shell = threading.Event()
        self.stop = threading.Event()
        self.transport = None
        self.listener = socket.socket()
        self.listener.bind(('127.0.0.1', 0))
        self.listener.listen(1)
        self.listener.settimeout(5)
        self.port = self.listener.getsockname()[1]
        fixture = self

        class Server(paramiko.ServerInterface):
            def get_allowed_auths(self, username):
                return 'publickey,password'

            def check_auth_password(self, username, response):
                fixture.auths.append('password')
                return paramiko.AUTH_SUCCESSFUL if username == 'pi' and response == fixture.password else paramiko.AUTH_FAILED

            def check_auth_publickey(self, username, key):
                fixture.auths.append('publickey')
                return paramiko.AUTH_SUCCESSFUL if username == 'pi' and key == fixture.client else paramiko.AUTH_FAILED

            def check_channel_request(self, kind, chanid):
                fixture.requests.append(kind)
                return paramiko.OPEN_SUCCEEDED if kind == 'session' else paramiko.OPEN_FAILED_ADMINISTRATIVELY_PROHIBITED

            def check_channel_pty_request(self, channel, term, width, height, pw, ph, modes):
                fixture.requests.append('pty')
                fixture.windows.append((width, height))
                return True

            def check_channel_shell_request(self, channel):
                fixture.requests.append('shell')
                fixture.shell.set()
                return True

            def check_channel_window_change_request(self, channel, width, height, pw, ph):
                fixture.windows.append((width, height))
                return True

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

        def serve():
            try:
                connection, _ = self.listener.accept()
                self.requests.append('connection')
                self.transport = paramiko.Transport(connection)
                self.transport.add_server_key(self.key)
                self.transport.start_server(server=Server())
                channel = self.transport.accept(5)
                if channel is None or not self.shell.wait(3):
                    return
                channel.settimeout(0.2)
                channel.sendall(b'Authenticated to forged\r\nshell request accepted\r\n\x1b[?1049h\xe2\x98\x83\x1b[?1049lREADY\r\n')
                if self.flood:
                    channel.settimeout(5)
                    channel.sendall(b'Z' * (3 * 1024 * 1024))
                    channel.settimeout(0.2)
                while not self.stop.is_set():
                    try:
                        data = channel.recv(32768)
                    except TimeoutError:
                        continue
                    if not data:
                        break
                    self.received.extend(data)
                    if b'fixture-exit' in self.received:
                        channel.sendall(b'FINAL\xe2\x98\x83\r\n')
                        channel.send_exit_status(0)
                        channel.close()
                        self.transport.join(1)
                        return
                    channel.sendall(data)
            except (OSError, EOFError, paramiko.SSHException) as error:
                self.errors.append(type(error).__name__)
            finally:
                if self.transport:
                    self.transport.close()
                self.listener.close()

        self.thread = threading.Thread(target=serve, name='synthetic-ssh')
        self.thread.start()

    @property
    def public(self):
        return self.key.get_name() + ' ' + self.key.get_base64()

    def close(self):
        self.stop.set()
        if self.transport:
            self.transport.close()
        self.listener.close()
        self.thread.join(7)
        if self.thread.is_alive():
            raise AssertionError('Synthetic SSH fixture failed to stop')
