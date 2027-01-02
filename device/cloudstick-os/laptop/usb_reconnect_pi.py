"""Fixed supervised Link operation, run in isolated Python on the Pi.

No network listener, stored password or installed Pi helper. Only the existing
USB gadget unit may be restarted, once per witnessed, captured eject.
"""
import fcntl
import hashlib
import json
import os
import re
import runpy
import socket
import stat
import struct
import sys
import time
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace

WATCH = Path('/usr/local/lib/cloudstick-usb/usb_watch.py')
WATCH_SHA = '54ec03b9c7a0f6511a20ea5716865f559f92d50ed8b1c3dd0aeac86d7324cfad'
UPDATE = Path('/var/lib/cloudstick-updater')
INSTALLER = Path('/run/cloudstick-installer.lock')
PAUSE = Path('/run/cloudstick-update.sock')
CLAIMS = Path('/run')
MONITOR = 'cloudstick-usb-watch.service'
FILEN = 'cloudstick-filen-usb.service'
TICKET = r'[0-9]{1,20}-[0-9a-f]{32}'


class Blocked(Exception):
    pass


def require(condition, reason='blocked'):
    if not condition:
        raise Blocked(reason)


def protected(path, *, directory=False, owner=0):
    info = path.lstat()
    require(info.st_uid == owner and not info.st_mode & 0o022 and path.resolve(strict=True) == path)
    if directory:
        require(stat.S_ISDIR(info.st_mode))
    else:
        require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1)
    return info


def monitor():
    for folder in WATCH.parents:
        protected(folder, directory=True)
    protected(WATCH)
    require(hashlib.sha256(WATCH.read_bytes()).hexdigest() == WATCH_SHA)
    return SimpleNamespace(**runpy.run_path(str(WATCH)))


@contextmanager
def exclusive(path):
    protected(path.parent, directory=True)
    fd = os.open(path, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
    try:
        info = protected(path)
        require(os.path.samestat(info, os.fstat(fd)))
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        require(os.path.samestat(info, path.lstat()))
        yield
    finally:
        os.close(fd)


def check_update():
    for name in ('hold', 'updater-abort.json', 'updater-remove'):
        require(not os.path.lexists(UPDATE / name), 'update')
    journal = UPDATE / 'transaction.json'
    if os.path.lexists(journal):
        require(protected(journal).st_size <= 65536)
        state = json.loads(journal.read_bytes())
        require(state['phase'] in ('ready', 'confirmed', 'recovered') and 'pending_report' not in state,
                'update')


@contextmanager
def clean_scan(w, *, restart=False):
    signal_byte = b"S" if restart else b"P"
    # Use the worker's existing idle handshake under both update locks.
    # A captured ticket alone does not rule out skipped or pending files.
    # Holding this peer pauses the next scan. Never stop the backup service.
    def worker():
        pid = int(w.run('/usr/bin/systemctl', 'show', FILEN, '-p', 'MainPID', '--value'))
        require(pid > 1, 'backup')
        return pid

    pid = worker()
    if not restart:
        require(not os.path.lexists(PAUSE), 'busy')
    with socket.socket(socket.AF_UNIX) as server:
        server.bind(f"\0cloudstick-restart-{pid}" if restart else str(PAUSE))
        try:
            if not restart:
                os.chown(PAUSE, 0, 1000)
                PAUSE.chmod(0o660)
            server.listen(1)
            server.settimeout(65)
            channel, _ = server.accept()
        except TimeoutError:
            raise Blocked('backup') from None
        finally:
            if not restart:
                PAUSE.unlink()
    with channel:
        channel.settimeout(3)
        credentials = struct.unpack('3i', channel.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))
        require(credentials[:2] == (pid, 1000) and worker() == pid, 'backup')
        if restart:
            channel.sendall(b'V')
            channel.settimeout(45)
        try:
            require(channel.recv(1) == signal_byte and worker() == pid, 'backup')
        except TimeoutError:
            raise Blocked('backup') from None
        yield channel


def service_instances(w):
    ids = []
    for name in (MONITOR, FILEN):
        result = w.run('/usr/bin/systemctl', 'show', name, '-p', 'ActiveState,SubState,InvocationID')
        fields = dict(line.split('=', 1) for line in result.splitlines())
        require(fields['ActiveState'] == 'active' and fields['SubState'] == 'running', 'busy')
        uid = fields['InvocationID']
        require(re.fullmatch('[a-f0-9]{32}', uid) and int(uid, 16))
        ids.append(uid)
    return ids


def identity(w, capacity, uuid):
    image = w.check_mount()
    require(image[2] == capacity, 'identity')
    loop = w.run('/usr/bin/findmnt', '-rn', '-M', '/mnt/cloudstick_ro', '-o', 'SOURCE')
    require(re.fullmatch(r'/dev/loop[0-9]+', loop))
    block = w.SYS / 'class/block' / Path(loop).name
    require((block / 'ro').read_text().strip() == '1')
    require(all((block / 'loop' / key).read_text().strip() == '0' for key in ('offset', 'sizelimit')))
    fields = w.run('/usr/sbin/blkid', '-p', '-o', 'export', loop)
    data = dict(line.split('=', 1) for line in fields.splitlines())
    require((data['TYPE'], data['LABEL'], data['UUID']) == ('vfat', 'CLOUDSTICK', uuid), 'identity')
    return image


def released(w, ticket, original, *, detached=False):
    path = w.RUN / 'handoff'
    reading = w.read_port()
    expected = 'not attached' if detached else 'configured'
    require(reading.state == expected and not reading.suspended and not reading.loaded, 'drive')
    require(ticket.startswith(str(reading.instance) + '-') and path.read_text() == ticket
            and os.path.samestat(protected(path), original), 'drive')
    captured = w.CAPTURE / 'captured'
    require(captured.is_symlink() and os.readlink(captured) == ticket, 'backup')
    status = 'detached-ejected' if detached else 'ejected'
    require((w.RUN / 'status').read_text().strip() == status, 'drive')
    return reading.controller, reading.instance


def claim(ticket):
    # /run lasts exactly this boot. A lost reply never authorizes a replay.
    path = CLAIMS / ('cloudstick-link-reconnect-' + hashlib.sha256(ticket.encode()).hexdigest())
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    except FileExistsError:
        raise Blocked('claimed') from None
    os.close(fd)


def reconnect(w, ticket, capacity, uuid):
    require(re.fullmatch(TICKET, ticket) and re.fullmatch('[0-9A-F]{4}-[0-9A-F]{4}', uuid)
            and 0 < capacity < 2**63)
    # Same outer lock order as the updater. admission() owns the coordinator,
    # exclusive handoff, installation and refresh locks through job completion.
    with exclusive(UPDATE / 'lock'), exclusive(INSTALLER):
        check_update()
        instances = service_instances(w)
        protected(w.RUN, directory=True)
        original = protected(w.RUN / 'handoff')
        unit = released(w, ticket, original)
        with clean_scan(w) as peer, w.admission():
            require(released(w, ticket, original) == unit, 'drive')
            image = identity(w, capacity, uuid)
            require(service_instances(w) == instances, 'busy')
            check_update()
            peer.setblocking(False)
            try:
                peer.recv(1, socket.MSG_PEEK | socket.MSG_DONTWAIT)
            except BlockingIOError:
                pass  # The authenticated worker is still waiting for release.
            else:
                raise Blocked('backup')
            require(released(w, ticket, original) == unit, 'drive')
            claim(ticket)
            try:
                w.restart_gadget()
                for _ in range(60):
                    try:
                        now = w.read_port()
                    except w.ERRORS:
                        now = None
                    if (now and now.controller == unit[0] and now.loaded and not now.suspended
                            and now.state == 'configured'
                            and (w.RUN / 'status').read_text().strip() == 'configured'):
                        require(identity(w, capacity, uuid) == image)
                        require(service_instances(w) == instances)
                        fresh = w.read_port()
                        require(fresh.controller == now.controller and fresh.instance == now.instance
                                and fresh.loaded and fresh.status == 'configured')
                        return
                    time.sleep(.25)
            except Exception as exc:
                raise Blocked('unconfirmed') from exc
            raise Blocked('unconfirmed')


def main():
    os.umask(0o077)
    os.chdir('/')
    os.environ.clear()
    os.environ.update(PATH='/usr/sbin:/usr/bin:/sbin:/bin', LC_ALL='C', SYSTEMD_PAGER='cat')
    require(os.getuid() == os.geteuid() == 0 and sys.flags.isolated and sys.flags.no_site)
    ticket, size, uuid = sys.argv[1:]
    reconnect(monitor(), ticket, int(size), uuid)


if __name__ == '__main__':
    try:
        main()
    except Blocked as error:
        result = str(error)
    except BlockingIOError:
        result = 'busy'
    except Exception:
        result = 'unconfirmed'
    else:
        result = 'loaded'
    print('CLOUDSTICK USB', result, flush=True)
    raise SystemExit(0 if result == 'loaded' else 1)
