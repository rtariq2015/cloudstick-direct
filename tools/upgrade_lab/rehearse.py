"""Unprivileged, network-free release rehearsal. Never installs or executes package code."""
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'device/cloudstick-os/firstboot'))
import event_history

CHANNEL = 'cloudstick-preview-arm64-lab'
PINS = {
    '41.5': {
        'cloudstick-first-setup_0.7.0~rc41.4_arm64.deb': '48d3fa72bf711ccbc73ecc31991cd080edd1892f807fbfd812232d9bcb3fcc43',
        'cloudstick-installer_0.7.1~rc41.5_all.deb': 'b5493ab60d2d6aed9b004f8df7f75297987c14cb025a2f6e0756f07be314bff2',
    },
    '42': {
        'cloudstick-first-setup_0.7.0~rc42_arm64.deb': '3a2efb45595edd35d309f2c6198c1a659a6f560441a5a0b1bf12cc3873fb55cd',
        'cloudstick-installer_0.7.1~rc42_all.deb': '5017a63ac21987f78d222a9c42d927c40df0116c5f4cb2571a3021091fd4a29a',
    },
}
SAMPLES = ('usb.img', 'settings', 'website', 'filen', 'tailscale', 'pairing', 'retry-queue', 'history')


def require(ok):
    if not ok:
        raise ValueError('Rehearsal stopped')


def atomic(path, value):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        f.write(json.dumps(value, sort_keys=True).encode())
        f.flush()
        os.fsync(f.fileno())
    os.replace(f.name, path)
    fd = os.open(path.parent, os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def check_signature(root, body):
    return subprocess.run(['/usr/bin/ssh-keygen', '-Y', 'verify', '-f', root / 'allowed',
                           '-I', 'lab', '-n', CHANNEL, '-s', root / 'signature'],
                          input=body, check=False, capture_output=True, timeout=10).returncode == 0


def fixture(root):
    key = root / 'ephemeral'
    subprocess.run(['/usr/bin/ssh-keygen', '-q', '-t', 'ed25519', '-N', '', '-C', 'lab',
                    '-f', key], check=True, timeout=10)
    (root / 'allowed').write_text('lab ' + key.with_suffix('.pub').read_text())
    body = json.dumps({'channel': CHANNEL, 'previous': '41.5', 'target': '42', 'files': PINS['42']},
                      sort_keys=True).encode()
    signed = subprocess.run(['/usr/bin/ssh-keygen', '-Y', 'sign', '-f', key, '-n', CHANNEL],
                            input=body, check=True, capture_output=True, timeout=10)
    (root / 'signature').write_bytes(signed.stdout)
    key.unlink()
    require(check_signature(root, body))
    require(not check_signature(root, body + b' '))
    return body


def extract(folder, target, version):
    target.mkdir()
    for name, digest in PINS[version].items():
        with (folder / name).open('rb') as f:
            raw = f.read(1024 * 1024 + 1)
        require(hashlib.sha256(raw).hexdigest() == digest)
        subprocess.run(['/usr/bin/dpkg-deb', '-x', '-', target], input=raw, check=True, timeout=20)
    for path in target.rglob('*'):
        require(not path.is_symlink())
        if path.suffix == '.py':
            compile(path.read_bytes(), str(path), 'exec')
    require((target / 'usr/share/cloudstick-first-setup/setup_ui.py').is_file())
    require((target / 'usr/lib/cloudstick-installer/setup/card_completion.py').is_file())


def snapshot(folder):
    return {p.relative_to(folder): hashlib.sha256(p.read_bytes()).digest()
            for p in folder.rglob('*') if p.is_file()}


def read_state(root):
    state = json.loads((root / 'state').read_bytes())
    require(state in [{'active': '41.5', 'trial': False}, {'active': '42', 'trial': True},
                      {'active': '42', 'trial': False}])
    return state


def recover(root, expected):
    if read_state(root)['trial']:
        require(snapshot(root / '41.5') == expected)
        atomic(root / 'state', {'active': '41.5', 'trial': False})
        require(event_history.record({'upgrade': 'recovered'}))
    return read_state(root)['active']


def run(old, new):
    require(os.geteuid() != 0)
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        os.environ['HOME'] = str(root)
        shared = root / 'synthetic'
        shared.mkdir()
        for name in SAMPLES:
            (shared / name).write_bytes(os.urandom(2048))
        original = snapshot(shared)
        extract(old, root / '41.5', '41.5')
        prior = snapshot(root / '41.5')
        atomic(root / 'state', {'active': '41.5', 'trial': False})
        body = fixture(root)
        offer = json.loads(body)
        require(offer['files'] == PINS['42'] and offer['previous'] == read_state(root)['active'])
        damaged = root / 'damaged'
        damaged.mkdir()
        (damaged / next(iter(PINS['42']))).write_bytes(b'truncated')
        try:
            extract(damaged, root / 'rejected', '42')
        except ValueError:
            require(event_history.record({'upgrade': 'rejected'}))
        else:
            raise RuntimeError('Damaged asset accepted')
        require(read_state(root)['active'] == '41.5')
        print('PASS test signature, altered manifest and damaged package rejection')
        extract(new, root / '42', '42')
        require(event_history.record({'upgrade': 'staged'}))
        staged = snapshot(root / '42')
        require(recover(root, prior) == '41.5')
        print('PASS interruption before switch')
        atomic(root / 'state', {'active': '42', 'trial': True})
        require(event_history.record({'upgrade': 'trial'}))
        require(recover(root, prior) == '41.5')
        require(recover(root, prior) == '41.5')
        print('PASS interruption after switch and repeat recovery')
        require(snapshot(root / '42') == staged)
        atomic(root / 'state', {'active': '42', 'trial': True})
        require(snapshot(shared) == original and snapshot(root / '41.5') == prior)
        atomic(root / 'state', {'active': '42', 'trial': False})
        require(event_history.record({'upgrade': 'confirmed'}))
        require(recover(root, prior) == '42')
        require(offer['previous'] != read_state(root)['active'])
        require([e['state'] for e in event_history.recent()['events']] ==
                ['rejected', 'staged', 'trial', 'recovered', 'confirmed'])
        print('PASS simulated commit, eight synthetic data checks and recovery history')


if __name__ == '__main__':
    run(Path(sys.argv[1]), Path(sys.argv[2]))
