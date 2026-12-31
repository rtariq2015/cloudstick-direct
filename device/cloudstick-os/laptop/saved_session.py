"""One pinned OpenSSH master per user action. No passwords in argv, logs or environment."""
import os
import select
import socket
import struct
import subprocess
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path

import install_protocol as protocol
import install_session as session
import pi_login

ASKPASS = Path(__file__).with_name('link_askpass.py')


def answer(peer, master, ip, alias, password):
    peer.settimeout(3)
    pid, uid, _ = struct.unpack('3i', peer.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))
    # Only the direct child of this live OpenSSH process may ask, once.
    if uid != os.getuid() or master.poll() is not None:
        raise pi_login.Unavailable
    parent = (Path('/proc') / str(pid) / 'status').read_text().split('PPid:', 1)[-1].splitlines()[0]
    if parent.strip() != str(master.pid):
        raise pi_login.Unavailable
    # Some OpenSSH clients display HostKeyAlias, others the destination.
    # Both are fixed by this action. The same strict host pin is mandatory.
    prompts = {f"pi@{host}'s password:".encode('ascii') for host in (ip, alias)}
    if peer.recv(256).rstrip() not in prompts:
        raise pi_login.Unavailable
    if master.poll() is not None:
        raise pi_login.Unavailable
    peer.sendall(password)


def authenticate(master, listener, control, ip, alias, password):
    deadline = time.monotonic() + 24
    answered = False
    while master.poll() is None and time.monotonic() < deadline:
        if select.select([listener], [], [], .06)[0]:
            peer, _ = listener.accept()
            with peer:
                if answered:
                    break
                answer(peer, master, ip, alias, password)
                answered = True
        if answered and os.path.exists(control):
            channel = session.channel(control, ip)
            check = subprocess.run([*channel[:-1], '-O', 'check', channel[-1]], env=session.environment(),
                                   timeout=4, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                   stderr=subprocess.DEVNULL, check=False)
            if check.returncode == 0:
                return
    raise pi_login.Unavailable


class Saved(session.Session):
    def __init__(self, control, ip, password, digest, revision):
        super().__init__(None, control, ip, digest)
        self.password = password
        self.revision = revision

    def admin(self, action):
        args = [*self.args[:-1], '-tt', self.args[-1], action]
        return session.prompt(args, password=self.password)

    def install(self):
        response, code = self.admin(protocol.install_command(self.digest))
        return protocol.result(response, code, self.digest)

    def check(self):
        response, code = self.admin(protocol.check_command(self.digest, self.revision))
        return protocol.result(response, code, self.digest, self.revision)

    def ticket(self):
        return subprocess.run([*self.args[:-1], '-T', self.args[-1],
                               '/usr/bin/cat /run/cloudstick-usb-watch/handoff'],
                              env=session.environment(), stdin=subprocess.DEVNULL,
                              capture_output=True, timeout=10, check=False)


@contextmanager
def connect(target, profile, pin, digest=None, revision=None):
    ip, alias = profile['ip'], pin[0]
    password = pi_login.password(target, profile, pin)
    with tempfile.TemporaryDirectory(prefix='link-', dir=session.runtime()) as directory:
        control = str(Path(directory)/'ssh')
        path = str(Path(directory)/'prompt')
        # Freeze exactly the verified key bound to this credential for this connection.
        hosts = Path(directory) / 'host'
        hosts.write_text(pin[1] + '\n', encoding='ascii')
        args = session.connection(control, ip, alias, saved_hosts=hosts)
        env = dict(session.environment(), SSH_ASKPASS=str(ASKPASS),
                   SSH_ASKPASS_REQUIRE='force', CLOUDSTICK_PROMPT=path)
        with socket.socket(socket.AF_UNIX, socket.SOCK_SEQPACKET) as listener:
            listener.bind(path)
            listener.listen(1)
            with subprocess.Popen(args, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                  stderr=subprocess.DEVNULL, start_new_session=True) as master:
                try:
                    try:
                        authenticate(master, listener, control, ip, alias, password)
                    except (OSError, subprocess.SubprocessError, ValueError):
                        raise pi_login.Unavailable from None
                    listener.close()
                    transport = Saved(control, ip, password, digest, revision)
                    try:
                        yield transport
                    finally:
                        transport.password = None
                finally:
                    if master.poll() is None:
                        master.terminate()
