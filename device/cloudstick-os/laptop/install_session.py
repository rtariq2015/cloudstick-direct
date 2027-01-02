"""One supervised OpenSSH connection. Manual input stays in the terminal."""
import os
import re
import select
import socket
import stat
import struct
import subprocess
import sys
import tempfile
import threading
import time
from contextlib import contextmanager
from pathlib import Path

if __name__ == '__main__':
    if os.geteuid() == 0 or not sys.flags.isolated or len(sys.argv) != 2:
        raise SystemExit(2)
    os.umask(0o077)
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import cloudstick_link as link
import install_protocol as protocol

HOSTS = Path('/etc/cloudstick-link/private-hosts')
TERMINAL = '/usr/bin/x-terminal-emulator'
SSH = ['/usr/bin/ssh', '-F', '/dev/null', '-4', '-oConnectionAttempts=1',
       '-oStrictHostKeyChecking=yes', '-oUpdateHostKeys=no', '-oForwardAgent=no',
       '-oForwardX11=no', '-oClearAllForwardings=yes', '-oControlPersist=no',
       '-oEscapeChar=none', '-oVerifyHostKeyDNS=no', '-oPermitLocalCommand=no']


def environment():
    env = {'PATH': '/usr/bin:/bin', 'LC_ALL': 'C', 'SSH_ASKPASS_REQUIRE': 'never'}
    if os.environ.get('SSH_AUTH_SOCK'):
        env['SSH_AUTH_SOCK'] = os.environ['SSH_AUTH_SOCK']
    return env


def connection(control, ip, alias, *, saved_hosts=None):
    if not re.fullmatch('cloudstick-[a-f0-9]{64}', alias):
        raise ValueError
    if saved_hosts is not None:
        auth = ['-oPreferredAuthentications=password', '-oPubkeyAuthentication=no',
                '-oKbdInteractiveAuthentication=no', '-oIdentityAgent=none', '-oIdentityFile=none']
    else:
        # Ask before offering keys. A crowded agent can otherwise use up the
        # Pi's sign-in limit before the user gets a password prompt. Key-only
        # servers can still use the same local and agent identities as before.
        auth = ['-oPreferredAuthentications=password,publickey']
    return SSH + auth + ['-M', '-N', '-S', control, '-oConnectTimeout=12',
                  '-oGlobalKnownHostsFile=/dev/null', '-oUserKnownHostsFile=' + str(saved_hosts or HOSTS),
                  '-oHostKeyAlias=' + alias, '-oHostKeyAlgorithms=ssh-ed25519',
                  '-oNumberOfPasswordPrompts=1',
                  '-oServerAliveInterval=15', '-oServerAliveCountMax=3', 'pi@' + link.address(ip)]


def channel(control, ip):
    # If the private master disappears, even a racing invocation cannot reconnect.
    return SSH + ['-S', control, '-oControlMaster=no', '-oBatchMode=yes',
                  '-oProxyCommand=/usr/bin/false', '-oPreferredAuthentications=none',
                  '-oHostKeyAlgorithms=ssh-ed25519', 'pi@' + link.address(ip)]


def connected(master, control, ip, peer):
    deadline = time.monotonic() + 120
    while master.poll() is None and time.monotonic() < deadline:
        if select.select([peer], [], [], 0.12)[0]:
            return False
        if os.path.exists(control):
            check = channel(control, ip)
            if subprocess.run([*check[:-1], '-O', 'check', check[-1]], env=environment(), timeout=4,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False).returncode == 0:
                return True
    return False


def available():
    return os.path.isfile(TERMINAL) and os.access(TERMINAL, os.X_OK)


def administer(control, ip, digest, revision=None):
    """Relay only the fixed prompt and one exact, digest-bound result to Link."""
    args = channel(control, ip)
    operation = protocol.check_command(digest, revision) if revision is not None else protocol.install_command(digest)
    command = [*args[:-1], '-tt', args[-1], operation]
    response, code = prompt(command)
    return protocol.result(response, code, digest, revision)


def prompt(command, *, password=None):
    """Only answer the fixed first sudo prompt on this pinned command channel."""
    # Never time out or retransmit an installation. SSH itself detects a lost peer.
    pipes = {} if password is None else {'stdin': subprocess.PIPE, 'stderr': subprocess.DEVNULL}
    with subprocess.Popen(command, env=environment(), stdout=subprocess.PIPE, **pipes) as proc:
        first = True
        line = b''
        oversized = False
        response = None
        while byte := proc.stdout.read(1):
            if byte == b'\n':
                first = False
                if oversized:
                    response = b''
                elif line.startswith(b'CLOUDSTICK '):
                    if response is not None:
                        response = b''
                    else:
                        response = line.removesuffix(b'\r')
                line = b''
                oversized = False
            else:
                oversized = oversized or len(line) >= 256
                line = (line + byte)[-256:]
                if line.endswith(b'CloudStick administrator password: '):
                    if password is None:
                        print('Pi administrator password (typing is hidden): ', end='', flush=True)
                    elif first and not oversized and line == b'CloudStick administrator password: ':
                        first = False
                        proc.stdin.write(password + b'\n')
                        proc.stdin.flush()
                    else:
                        proc.terminate()
                        raise PermissionError('Unexpected sign-in prompt')
        return (None if line else response), proc.wait()


def runtime():
    directory = Path('/run/user') / str(os.getuid())
    info = directory.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise PermissionError
    return directory


def check_peer(peer):
    _, uid, _ = struct.unpack('3i', peer.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))
    if uid != os.getuid():
        raise PermissionError


def supervise(path):
    if not os.isatty(0) or not os.isatty(2) or path.parent.parent != runtime() or path.name != 'link':
        raise ValueError
    with socket.socket(socket.AF_UNIX, socket.SOCK_SEQPACKET) as peer:
        peer.settimeout(150)
        peer.connect(str(path))
        check_peer(peer)
        ip, alias, digest, action = peer.recv(256).decode('ascii').split()
        protocol.install_command(digest)
        revision = None if action == 'install' else int(action)
        if revision is not None and not 0 < revision < 2**53:
            raise ValueError
        control = str(path.parent / 'ssh')
        cmd = connection(control, ip, alias)
        label = 'Check result' if revision else 'Update'
        print(f'CloudStick Link  |  {ip}  |  {label} {digest[:16]}\n'
              'Sign in to your Pi here if prompted. Typing stays hidden.\n'
              'Keep this window open until Link finishes.', flush=True)
        with subprocess.Popen(cmd, env=environment(), stdout=subprocess.DEVNULL) as master:
            try:
                if not connected(master, control, ip, peer):
                    return
                peer.sendall(b'ready')
                expected = b'check ' if revision else b'install '
                if peer.recv(100) != expected + digest.encode() or master.poll() is not None:
                    return
                if revision:
                    print('Reading update history only. No installation.', flush=True)
                else:
                    print('File verified. Approve the update if prompted. Leave power connected.', flush=True)
                tag = administer(control, ip, digest, revision)
                peer.sendall(tag.encode('ascii'))
            finally:
                if master.poll() is None:
                    master.terminate()
        print('Return to CloudStick Link for the result.', flush=True)


class Session:
    def __init__(self, peer, control, ip, digest):
        self.peer, self.digest = peer, digest
        self.args = channel(control, ip)

    def transfer(self, blob):
        return subprocess.run([*self.args[:-1], '-T', self.args[-1], protocol.RECEIVER],
                              input=blob, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                              env=environment(), check=False, timeout=100)

    def install(self):
        return self._request(b'install ')

    def check(self):
        return self._request(b'check ')

    def _request(self, action):
        self.peer.settimeout(None)
        self.peer.sendall(action + self.digest.encode())
        tag = self.peer.recv(64).decode('ascii')
        return tag if tag in protocol.RESULTS or protocol.partial_step(tag) else 'unconfirmed'


@contextmanager
def terminal_peer(script):
    # A short, per-operation private directory fits the Unix socket name limit.
    with tempfile.TemporaryDirectory(prefix='link-', dir=runtime()) as directory:
        path = Path(directory) / 'link'
        with socket.socket(socket.AF_UNIX, socket.SOCK_SEQPACKET) as listener:
            listener.bind(str(path))
            listener.listen(1)
            listener.settimeout(20)
            child = subprocess.Popen([TERMINAL, '-e', '/usr/bin/python3', '-ISB',
                                      str(script), str(path)], stdin=subprocess.DEVNULL,
                                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            # Some desktop launchers immediately delegate to an existing terminal.
            threading.Thread(target=child.wait, daemon=True).start()
            peer, _ = listener.accept()
        with peer:
            check_peer(peer)
            peer.settimeout(135)
            yield peer, str(path.parent / 'ssh')


@contextmanager
def terminal(ip, alias, digest, *, revision=None):
    with terminal_peer(Path(__file__).resolve()) as (peer, control):
        action = 'install' if revision is None else str(revision)
        peer.sendall(f'{ip} {alias} {digest} {action}'.encode('ascii'))
        if peer.recv(32) != b'ready':
            raise ConnectionError
        yield Session(peer, control, ip, digest)


if __name__ == '__main__':
    try:
        supervise(Path(sys.argv[1]))
    except (OSError, ValueError, subprocess.SubprocessError):
        raise SystemExit(1) from None
