"""Bounded private release. File order is fixed, no archive paths or executable hooks."""
import os
import stat
import subprocess
import time
from pathlib import Path

import release
from release import need

KEY = Path('/etc/cloudstick-private-release.pub')
MAGIC = b'CloudStick-private-v2\n'
HEADER = len(MAGIC) + 4
MAXIMUM = HEADER + 16384 + len(release.NAMES) * release.LIMIT
ERRORS = (OSError, ValueError, KeyError, TypeError, IndexError, RecursionError, subprocess.SubprocessError)
# The preceding offer is used only to validate a migrated card's recovery
# history. Neither reader accepts it as a new update.
PREVIOUS = {
    'old-helper.deb': ('0.7.1~rc42.16~dev16', '99c26640ed61217e35b7ffdf85e373d203ac0d67949c66b08725de2551440d88'),
    'old-desktop.deb': ('0.7.0~rc42.16~dev16', 'a714f180d59d018181711694cb395a22da9dccdbeb4992f9da1c969d96a83c24'),
    'new-helper.deb': ('0.7.1~rc42.16~dev18', '12472df2e28537293a967676aa9ee64064a3c6516b0a20b20f7e0585d3bf433b'),
    'new-desktop.deb': ('0.7.0~rc42.16~dev18', '32ff8dcc77148b27b4cb47168007f84cb7e5ae182aadcce7650b79ae755771c4'),
}


PACKAGES = {
    'old-helper.deb': PREVIOUS['new-helper.deb'],
    'old-desktop.deb': PREVIOUS['new-desktop.deb'],
    'new-helper.deb': ('0.7.1~rc42.16~dev19', '4481c679fdc7314e9c5d09e4b822a594a67a40009593f44a09a7c67d3a729950'),
    'new-desktop.deb': ('0.7.0~rc42.16~dev19', '061621cb292d63f13bfd50aea3b15d381d02fc5eb5e1839ac7f97e55bc9fc17b'),
}


def label(side, blob=None):
    """The two screens describe only the exact package set accepted below."""
    version = PACKAGES[side + '-desktop.deb'][0]
    # Call only on the immutable bytes already verified by the selection worker.
    if blob is not None and blob.startswith(MAGIC):
        import json
        length = int.from_bytes(blob[len(MAGIC):HEADER], 'big')
        body = json.loads(blob[HEADER:HEADER+length])['body']
        if 'steps' in body:
            step = body['steps'][0 if side == 'old' else -1]
            version = step['files'][side + '-desktop.deb']['version']
    return version.split('~rc', 1)[-1].replace('~', ' ')


def check_packages(files):
    check_identities(files, PACKAGES)


def check_identities(files, pins):
    need(set(files) == set(pins))
    for name, identity in pins.items():
        item = files[name]
        need((item['version'], item['sha256']) == identity)


def read_file(path, limit=MAXIMUM, *, trusted=False):
    if trusted:
        for parent in path.parents:
            st = parent.lstat()
            need(stat.S_ISDIR(st.st_mode) and st.st_uid == 0 and not st.st_mode & 0o022)
    fd = os.open(path, os.O_NOFOLLOW | os.O_RDONLY | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        info = os.fstat(fd)
        need(stat.S_ISREG(info.st_mode) and 0 < info.st_size <= limit)
        if trusted:
            need(info.st_uid == 0 and not info.st_mode & 0o022)
        data = stream.read(limit + 1)
        need(len(data) == info.st_size)
        return data


def publisher():
    key = read_file(KEY, 512, trusted=True).decode('ascii').strip()
    need(key.startswith('ssh-ed25519 '))
    return key


def pack(envelope, assets):
    need(0 < len(envelope) <= 16384 and set(assets) == set(release.NAMES))
    return b''.join([MAGIC, len(envelope).to_bytes(4, 'big'), envelope] + [assets[n] for n in release.NAMES])


def verify(blob, key, *, approval=None):
    need(type(blob) is bytes and len(blob) <= MAXIMUM and blob.startswith(MAGIC))
    size = int.from_bytes(blob[len(MAGIC):HEADER], 'big')
    need(0 < size <= 16384)
    offset = HEADER + size
    offer = release.verify(blob[HEADER:offset], key, private=True, approval=approval)
    if 'steps' in offer:
        import update_plan
        items = update_plan.assets(offer)
    else:
        check_packages(offer['files'])
        items = {n: offer['files'][n] for n in release.NAMES}
    assets = {}
    for name, item in items.items():
        end = offset + item['size']
        assets[name] = blob[offset:end]
        release.validate_asset(item, assets[name])
        offset = end
    need(offset == len(blob) and offer['expires'] > time.time())
    return offer, assets


def publish_copy(path, blob):
    """Write without overwriting an earlier delivery, including a dangling link."""
    import tempfile

    with tempfile.NamedTemporaryFile(dir=path.parent) as out:
        out.write(blob)
        out.flush()
        os.fsync(out.fileno())
        os.link(out.name, path)
    fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
