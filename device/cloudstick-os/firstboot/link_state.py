"""One desktop user, one selected private address, one revocable laptop grant."""
import fcntl
import ipaddress
import json
import os
import secrets
import subprocess
import time
from contextlib import contextmanager
from pathlib import Path

from cloudstick_link import TAIL, address, private, read, save

ROOT = Path.home() / '.cloudstick-direct-mcp'
STATE = ROOT / 'grant.json'
CERT = ROOT / 'device.pem'
KEY = ROOT / 'identity.pem'
ACCESS_WAIT = 5.0


def interfaces():
    result = subprocess.run(['/usr/sbin/ip', '-j', '-4', 'address', 'show', 'up'],
                            check=True, timeout=4, capture_output=True)
    found = {}
    for item in json.loads(result.stdout):
        for info in item['addr_info']:
            try:
                ip = address(info['local'])
            except ValueError:
                continue
            dev = item['ifname']
            if (ipaddress.ip_address(ip) in TAIL) == (dev == 'tailscale0'):
                found[ip] = dev
    return found


@contextmanager
def lock(name, *, wait=0):
    private(ROOT)
    with (ROOT / name).open('a') as handle:
        # Retry only acquisition. Never repeat a write or an approved action.
        deadline = time.monotonic() + wait
        while True:
            try:
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if not wait:
                    raise
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise TimeoutError('Access settings busy') from None
                time.sleep(min(0.05, remaining))
                if expired(deadline):
                    raise TimeoutError('Access settings busy') from None
        yield


def active():
    try:
        with lock('listener.lock'):
            return False
    except BlockingIOError:
        return True


def grant():
    try:
        return read(STATE)
    except FileNotFoundError:
        return None


def create(ip):
    dev = interfaces()[address(ip)]
    with lock('state.lock'):
        if grant() is not None or active():
            raise ValueError
        subprocess.run(['/usr/bin/openssl', 'req', '-x509', '-newkey', 'ec', '-pkeyopt',
                        'ec_paramgen_curve:prime256v1', '-nodes', '-sha256', '-days', '365',
                        '-subj', '/CN=CloudStick', '-addext', 'subjectAltName=IP:' + ip,
                        '-addext', 'basicConstraints=critical,CA:FALSE', '-addext', 'extendedKeyUsage=serverAuth',
                        '-keyout', str(KEY), '-out', str(CERT)], check=True,
                       timeout=15, stdin=subprocess.DEVNULL, capture_output=True,
                       env={'PATH': '/usr/bin:/bin', 'LC_ALL': 'C'})
        KEY.chmod(0o600)
        state = {'ip': ip, 'dev': dev, 'generation': secrets.token_hex(16), 'digest': None, 'enabled': True}
        save(STATE, state)
        return state


def observe(state):
    if Path(__file__).with_name('image-edition').is_file():
        import event_history
        event_history.record({'pairing': state})


def change(expected, **values):
    wait = ACCESS_WAIT if values.get('enabled') is False else 0
    with lock('state.lock', wait=wait):
        if expected is None or grant() != expected:
            raise ValueError
        updated = dict(expected, **values)
        if not updated['enabled']:
            updated['generation'] = secrets.token_hex(16)
        save(STATE, updated)
        observe('Approved' if 'digest' in values else 'Resumed' if updated['enabled'] else 'Paused')
        return updated


def revoke(expected):
    with lock('state.lock', wait=ACCESS_WAIT):
        if expected is None or grant() != expected:
            raise ValueError
        STATE.unlink()
        observe('Revoked')
        for path in (KEY, CERT):
            path.unlink(missing_ok=True)
        # Keep the local recovery record if an approved action had started.
        # Its outcome must be reviewed even if this laptop never returns.
        record = ROOT / 'maintenance.json'
        try:
            item = read(record)
        except FileNotFoundError:
            pass
        else:
            if item['status'] != 'running':
                record.unlink()
        fd = os.open(ROOT, os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)


def expired(deadline):
    return time.monotonic() >= deadline
