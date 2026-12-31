"""Reconnect a safely ejected CloudStick from Link, using one pinned Pi login."""
import os
import re
import select
import shlex
import socket
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path

if __name__ == '__main__':
    if os.geteuid() == 0 or not sys.flags.isolated or len(sys.argv) != 2:
        raise SystemExit(2)
    os.umask(0o077)
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import cloudstick_link as link
import delivery
import install_session as session
import remote
import pi_login
import saved_session
import usb_eject as usb
import usb_reconnect_pi as guard

UNKNOWN = 'Reconnect not confirmed. Leave both cables connected and choose Check drive. Do not retry yet.'
MOUNT_FAILED = ('Link could not confirm a writable mount. Choose Check drive. If the correct drive is '
                'available, select CLOUDSTICK in Files. Do not reconnect again.')
MESSAGES = {
    'identity': 'The drive on the Pi does not match this laptop. Check your pairing.',
    'backup': 'The Pi is still checking files or needs attention. Check Backup details before reconnecting.',
    'busy': 'CloudStick is busy. Wait for it to finish, then check the drive.',
    'update': 'Finish the update or recovery on the Pi first.',
    'drive': 'The Pi could not confirm a safe eject on this cable. Choose Check drive.',
    'blocked': 'The USB safety checks did not pass. Leave both cables connected and check the Pi.',
    'claimed': 'A reconnect was already requested for this eject. Choose Check drive.',
    'unconfirmed': UNKNOWN,
}


def operation(ticket, capacity, uuid):
    if (not re.fullmatch(guard.TICKET, ticket) or not re.fullmatch('[0-9A-F]{4}-[0-9A-F]{4}', uuid)
            or type(capacity) is not int or not 0 < capacity < 2**63):
        raise ValueError
    # Only the fixed, packaged program runs as administrator. No user-supplied
    # command, filenames, module selection or general remote shell interface.
    source = Path(__file__).with_name('usb_reconnect_pi.py').read_text()
    return shlex.join(['/usr/bin/sudo', '-k', '-p', 'CloudStick administrator password: ', '--',
                       '/usr/bin/python3', '-ISB', '-c', source, ticket, str(capacity), uuid])


def parse(line, code):
    for status in ('loaded', *MESSAGES):
        if line == f'CLOUDSTICK USB {status}'.encode() and code == (0 if status == 'loaded' else 1):
            return status
    return 'unconfirmed'


def supervise(path):
    if not os.isatty(0) or not os.isatty(2) or path.parent.parent != session.runtime() or path.name != 'link':
        raise ValueError
    with socket.socket(socket.AF_UNIX, socket.SOCK_SEQPACKET) as peer:
        peer.settimeout(150)
        peer.connect(str(path))
        session.check_peer(peer)
        ip, alias, size, uuid = peer.recv(256).decode('ascii').split()
        control = str(path.parent / 'ssh')
        command = session.connection(control, ip, alias)
        print('CloudStick Link  |  Reconnect USB\nSign in to the Pi here if prompted. '
              'Typing stays hidden. Keep both cables connected.\n'
              'Only the USB drive service will restart. Leave this window open.', flush=True)
        with subprocess.Popen(command, env=session.environment(), stdout=subprocess.DEVNULL) as master:
            try:
                if not session.connected(master, control, ip, peer):
                    return
                args = session.channel(control, ip)
                # Bind the forthcoming admin request to the current eject before
                # waiting for sudo. A later eject is never permission to replay.
                read = subprocess.run([*args[:-1], '-T', args[-1], '/usr/bin/cat /run/cloudstick-usb-watch/handoff'],
                                      env=session.environment(), stdin=subprocess.DEVNULL, capture_output=True,
                                      timeout=10, check=False)
                if read.returncode or not re.fullmatch(guard.TICKET.encode(), read.stdout):
                    peer.sendall(b'no-ticket')
                    return
                action = operation(read.stdout.decode('ascii'), int(size), uuid)
                peer.sendall(b'ready')
                if peer.recv(64) != b'reconnect' or master.poll() is not None:
                    return
                line, code = session.prompt([*args[:-1], '-tt', args[-1], action])
                peer.sendall(parse(line, code).encode('ascii'))
            finally:
                if master.poll() is None:
                    master.terminate()


def sign_in(ip, alias, data, verify):
    with session.terminal_peer(Path(__file__).resolve()) as (peer, _):
        peer.sendall(f"{ip} {alias} {data['bytes']} {data['uuid']}".encode('ascii'))
        ready = peer.recv(32)
        if ready != b'ready':
            raise usb.Stop(MESSAGES['drive'] if ready == b'no-ticket' else
                           'Could not sign in to the Pi. Check that SSH is running and the Pi ID is saved.')
        verify()
        peer.settimeout(None)
        peer.sendall(b'reconnect')
        return peer.recv(64).decode('ascii')


def returning(disks, data, verify):
    # Re-enumeration can transiently remove the object or show a partial
    # filesystem. Wait for the enrolled drive. Never resubmit a restart.
    until = time.monotonic() + 35
    while time.monotonic() < until:
        verify()
        try:
            disk = usb.identify(disks.objects(), data)
        except usb.Stop:
            disk = None
        if disk:
            time.sleep(.4)
            verify()
            again = usb.identify(disks.objects(), data)
            if again and usb.replace(again, mounted=disk.mounted) == disk:
                return again
        time.sleep(.5)
    raise usb.Stop(UNKNOWN)


def writable_mount(disk, data, returned):
    paths = usb.mounts(disk.number)
    if len(paths) != 1 or paths[0] not in usb.expected_paths(data) or (returned and returned != paths[0]):
        return False
    path = Path(paths[0])
    return (path.resolve() == path and path.stat().st_dev == disk.number
            and not os.statvfs(path).f_flag & os.ST_RDONLY and os.access(path, os.R_OK | os.W_OK | os.X_OK))


@contextmanager
def hold_disk(disk):
    helper = '/usr/lib/cloudstick-link/usb-hold'
    command = ['/usr/bin/pkexec', '--disable-internal-agent', helper, disk.device, disk.sequence]
    if not os.path.isfile(helper):
        raise usb.Stop(MOUNT_FAILED)
    with subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                          env={'PATH': '/usr/bin:/bin', 'LC_ALL': 'C'}) as pin:
        try:
            if (not select.select([pin.stdout], [], [], 8)[0] or pin.stdout.read(1) != b'P'
                    or pin.poll() is not None):
                raise usb.Stop(MOUNT_FAILED)
            yield pin
        finally:
            pin.stdin.close()


def mount_returned(disks, data, disk, verify):
    """One mount at most, after the Pi's confirmed handoff. Reconcile desktop races by observation."""
    mounted = usb.replace(disk, mounted=True)
    verify()
    current = usb.identify(disks.objects(), data)
    if current not in (disk, mounted):
        raise usb.Stop(usb.CHANGED)
    returned = None
    if not current.mounted:
        with hold_disk(current) as pin:
            verify()
            observed = usb.identify(disks.objects(), data)
            if observed != mounted:
                if observed != current or pin.poll() is not None:
                    raise usb.Stop(usb.CHANGED)
                try:
                    returned = disks.mount(current)
                except usb.Stop:
                    # A concurrent desktop mount can win. Observe, never resubmit.
                    pass
                else:
                    if returned not in usb.expected_paths(data):
                        raise usb.Stop(MOUNT_FAILED)
            if pin.poll() is not None:
                raise usb.Stop(MOUNT_FAILED)
    for _ in range(20):
        verify()
        try:
            current = usb.identify(disks.objects(), data)
        except usb.Stop as exc:
            if str(exc) != usb.BUSY:
                raise
            # MountPoints and the kernel mount table can update separately.
        else:
            if current == mounted:
                if writable_mount(current, data, returned):
                    verify()
                    if usb.identify(disks.objects(), data) == mounted:
                        return mounted
                break
            if current != disk:
                break
        time.sleep(.25)
    raise usb.Stop(MOUNT_FAILED)


def run(target, profile):
    try:
        with link.profile_lock(target):
            data = usb.enrollment(profile)
            disks = usb.Disks()
            slot = usb.identify(disks.objects(), data, empty_slot=True)
            alias, pin = delivery.destination(profile)

            def verify():
                if (link.read(target) != profile or usb.enrollment(profile) != data or delivery.install_hold(target)
                        or delivery.destination(profile) != (alias, pin)):
                    raise usb.Stop('Pairing or update status changed. Choose Check drive.')

            def ready():
                verify()
                rows, tools, last = remote.inspect(target, profile)
                if (remote.STATUS not in tools or delivery.hold_reason(last)
                        or rows['USB monitor'] != 'Running' or rows['Filen backup'] != 'Running'
                        or rows['USB access'] != 'Read-only'):
                    raise usb.Stop('Check Filen, USB monitoring and any pending task on the Pi first.')
                verify()
                if usb.identify(disks.objects(), data, empty_slot=True) != slot:
                    raise usb.Stop(usb.CHANGED)

            ready()
            if pi_login.enabled(target):
                with saved_session.connect(target, profile, (alias, pin)) as transport:
                    read = transport.ticket()
                    if read.returncode or not re.fullmatch(guard.TICKET.encode(), read.stdout):
                        raise usb.Stop(MESSAGES['drive'])
                    ready()
                    action = operation(read.stdout.decode('ascii'), data['bytes'], data['uuid'])
                    result = parse(*transport.admin(action))
            else:
                result = sign_in(profile['ip'], alias, data, ready)
            if result != 'loaded':
                raise usb.Stop(MESSAGES.get(result, UNKNOWN))
            disk = returning(disks, data, verify)
            try:
                mounted = mount_returned(disks, data, disk, verify)
            except (usb.Stop, *link.FAILURES):
                return None, MOUNT_FAILED, False
            return mounted, 'CLOUDSTICK is mounted and ready to use in Files.', True
    except pi_login.Unavailable:
        return None, pi_login.NOTICE, False
    except usb.Stop as exc:
        return None, str(exc), False
    except (link.ProfileChanged, link.LinkWindowOpen):
        return None, 'Close other Link windows and check the drive again.', False
    except (*link.FAILURES, subprocess.SubprocessError):
        return None, UNKNOWN, False


if __name__ == '__main__':
    try:
        supervise(Path(sys.argv[1]))
    except (*link.FAILURES, subprocess.SubprocessError):
        raise SystemExit(1) from None
