"""One fixed supervised Pi restart. Never restart the laptop or reconnect on failure."""
import os
import shlex
import socket
import subprocess
import sys
from pathlib import Path

if __name__ == '__main__':
    if os.geteuid() == 0 or not sys.flags.isolated or len(sys.argv) != 2:
        raise SystemExit(2)
    os.umask(0o077)
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import cloudstick_link as link
import delivery
import install_session as session
import pi_login
import remote
import saved_session

COMMAND = shlex.join(['/usr/bin/sudo', '-k', '-p', 'CloudStick administrator password: ', '--',
                      '/usr/bin/systemctl', '--no-block', 'start', 'cloudstick-restart-pi.service'])
QUEUED = 'Request sent. The Pi will check USB and backups first. Choose Check now in a few minutes, then Recovery history.'
UNKNOWN = 'Restart not confirmed. Check your Pi and Recovery history before trying again.'
BLOCKED = 'Check your pairing, finish pending tasks and make sure the Pi has the recovery update.'


def supervise(path):
    if not os.isatty(0) or not os.isatty(2) or path.parent.parent != session.runtime() or path.name != 'link':
        raise ValueError
    with socket.socket(socket.AF_UNIX, socket.SOCK_SEQPACKET) as peer:
        peer.settimeout(150)
        peer.connect(str(path))
        session.check_peer(peer)
        ip, alias = peer.recv(192).decode('ascii').split()
        control = str(path.parent / 'ssh')
        command = session.connection(control, ip, alias)
        print('CloudStick Link  |  Restart Pi\nSign in to the Pi if asked. Keep this window open.', flush=True)
        with subprocess.Popen(command, env=session.environment(), stdout=subprocess.DEVNULL) as master:
            try:
                if not session.connected(master, control, ip, peer):
                    return
                peer.sendall(b'ready')
                if peer.recv(64) != b'restart-pi' or master.poll() is not None:
                    return
                args = session.channel(control, ip)
                _, code = session.prompt([*args[:-1], '-tt', args[-1], COMMAND])
                peer.sendall(b'queued' if code == 0 else b'unknown')
            finally:
                if master.poll() is None:
                    master.terminate()


def run(target, profile):
    try:
        with link.profile_lock(target):
            pin = delivery.destination(profile)

            def ready():
                if (link.read(target) != profile or delivery.install_hold(target)
                        or delivery.destination(profile) != pin):
                    return False
                rows, tools, last = remote.inspect(target, profile)
                return (remote.STATUS in tools and not delivery.hold_reason(last)
                        and rows.get('restart_pi') == 'guarded-v1' and link.read(target) == profile
                        and not delivery.install_hold(target) and delivery.destination(profile) == pin)

            if not ready():
                return BLOCKED
            if pi_login.enabled(target):
                with saved_session.connect(target, profile, pin) as transport:
                    if not ready():
                        return BLOCKED
                    _, code = transport.admin(COMMAND)
                    return QUEUED if code == 0 else UNKNOWN
            with session.terminal_peer(Path(__file__).resolve()) as (peer, _):
                peer.sendall(f"{profile['ip']} {pin[0]}".encode('ascii'))
                if peer.recv(64) != b'ready' or not ready():
                    return BLOCKED
                peer.settimeout(None)
                peer.sendall(b'restart-pi')
                return QUEUED if peer.recv(64) == b'queued' else UNKNOWN
    except pi_login.Unavailable:
        return pi_login.NOTICE
    except (*link.FAILURES, link.ProfileChanged, link.LinkWindowOpen, subprocess.SubprocessError):
        return UNKNOWN


if __name__ == '__main__':
    try:
        supervise(Path(sys.argv[1]))
    except (*link.FAILURES, subprocess.SubprocessError):
        raise SystemExit(1) from None
