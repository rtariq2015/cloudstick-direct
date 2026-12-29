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
# This bridge is qualified only for the reviewed installer and desktop set.
# Pin both recovery files too. Requalify together with companions.KITS.
PACKAGES = {
    'old-helper.deb': ('0.7.1~rc42.16~dev16', '99c26640ed61217e35b7ffdf85e373d203ac0d67949c66b08725de2551440d88'),
    'old-desktop.deb': ('0.7.0~rc42.16~dev16', 'a714f180d59d018181711694cb395a22da9dccdbeb4992f9da1c969d96a83c24'),
    'new-helper.deb': ('0.7.1~rc42.16~dev17', '3e17b080a15782d5f8f1f6c36c2e8531a994cf8f445371ab02a954ff1109fd97'),
    'new-desktop.deb': ('0.7.0~rc42.16~dev17', '56a3daec4f1b13148ad0386f5e10d7e0e9915528fd9f0953c5898a0a11161b5f'),
}


def label(side):
    """The two screens describe only the exact package set accepted below."""
    version = PACKAGES[side + '-desktop.deb'][0]
    return version.split('~rc', 1)[-1].replace('~', ' ')


def check_packages(files):
    need(set(files) == set(PACKAGES))
    for name, identity in PACKAGES.items():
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


def verify(blob, key):
    need(type(blob) is bytes and len(blob) <= MAXIMUM and blob.startswith(MAGIC))
    size = int.from_bytes(blob[len(MAGIC):HEADER], 'big')
    need(0 < size <= 16384)
    offset = HEADER + size
    offer = release.verify(blob[HEADER:offset], key, private=True)
    check_packages(offer['files'])
    assets = {}
    for name in release.NAMES:
        item = offer['files'][name]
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
