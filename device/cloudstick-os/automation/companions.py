"""Switch the standalone card kit and USB monitor under the updater's hold."""
import ctypes
import hashlib
import os
import shutil
import stat
import tempfile
from pathlib import Path

import release
from release import need

CARD = Path('/usr/share/cloudstick-card')
PAYLOAD = Path('/usr/share/cloudstick-first-setup/upgrade-card')
MONITOR = Path('/usr/local/lib/cloudstick-usb/usb_watch.py')
UNIT = Path('/etc/systemd/system/cloudstick-usb-watch.service')
WATCH = Path('product/usb-recovery/usb_watch.py')
OLD = '0.7.1~rc42.16~dev16'
NEW = '0.7.1~rc42.16~dev17'
CORE = 'f6382817cedb2b3e1276a1b8d4290acab739aec800f91d2a2f9bc28edff3d5ca'
# Exact bridge inventories, including the helper, original core, card scripts
# and installed modes. Requalify for each new card format.
KITS = {OLD: '92f9fbce02e58b1f3c16ed7ff8fa2ccda013da4644faeb47043a74b4eb310cbb', NEW: '4098b689fe5e0e75e246d2c6e16384805ed05e1b6d43d27b6d1fb8d4d9e4a5ab'}
WATCHES = {OLD: '184d794e8cbffeb5c259ea1e7689dc311829e41fe3ae92283fd7bf0b4ba3b253', NEW: '54ec03b9c7a0f6511a20ea5716865f559f92d50ed8b1c3dd0aeac86d7324cfad'}
UNIT_DIGEST = '864ad4ca59a82a8b35488b1e0dab2b4a4ca1c38004ce2f3184f1d251d400661f'


def inventory(folder, owner=0, flush=False):
    """Hash every name, type, mode and file. Never traverse a card link."""
    records = {}
    def visit(path):
        st = path.lstat()
        mode = stat.S_IMODE(st.st_mode)
        need(st.st_uid == owner and mode in (0o644, 0o755))
        name = path.relative_to(folder).as_posix()
        if stat.S_ISDIR(st.st_mode):
            need(mode == 0o755)
            records[name] = [mode, 'directory']
            for child in path.iterdir():
                visit(child)
            if flush:
                sync(path)
        else:
            need(stat.S_ISREG(st.st_mode) and st.st_nlink == 1 and st.st_size <= release.LIMIT)
            fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
            with os.fdopen(fd, 'rb') as stream:
                need(os.path.samestat(st, os.fstat(fd)))
                records[name] = [mode, hashlib.file_digest(stream, 'sha256').hexdigest()]
                if flush:
                    os.fsync(fd)
    visit(folder)
    return release.digest(release.canonical(records))


def sync(path):
    fd = os.open(path, os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def exchange(left, right):
    # Both names stay present across a crash. Fail closed on a filesystem
    # without Linux RENAME_EXCHANGE instead of doing two separate renames.
    rename = ctypes.CDLL(None, use_errno=True).renameat2
    if rename(-100, os.fsencode(left), -100, os.fsencode(right), 2):
        raise OSError(ctypes.get_errno(), 'Card exchange failed')
    sync(left.parent)
    sync(right.parent)


def watch_digest(api):
    raw = api.raw(MONITOR)
    info = MONITOR.lstat()
    need(info.st_nlink == 1 and stat.S_IMODE(info.st_mode) == 0o644)
    need(release.digest(api.raw(UNIT)) == UNIT_DIGEST)
    return release.digest(raw)


def verify(api, version):
    api.trusted(CARD.parent)
    need(inventory(CARD) == KITS[version])
    need(watch_digest(api) == WATCHES[version])
    need(api.raw(api.HELPER / 'usb-recovery/usb_watch.py') == api.raw(MONITOR))


def prepare(api, state, core):
    files = state['files']
    need(core == CORE and files['old-helper.deb']['version'] == OLD)
    need(files['new-helper.deb']['version'] == NEW)
    need(files['old-desktop.deb']['version'] == '0.7.0~rc42.16~dev16')
    need(files['new-desktop.deb']['version'] == '0.7.0~rc42.16~dev17')
    verify(api, OLD)
    need(api.system('show', UNIT.name, '-p', 'FragmentPath', '--value') == str(UNIT))
    need(not api.system('show', UNIT.name, '-p', 'DropInPaths', '--value'))
    need(api.phase(UNIT.name) in ('active', 'inactive'))
    state['kit'] = {'before': KITS[OLD], 'after': KITS[NEW]}
    need(not os.path.lexists(slot(state)))


def slot(state):
    return CARD.parent / ('.cloudstick-recovery-' + str(int(state['revision'])))


def switch(api, state, *, restore):
    """Recover from either side of the exchange or monitor replacement."""
    need(state['kit'] == {'before': KITS[OLD], 'after': KITS[NEW]})
    api.excluded()
    api.trusted(CARD.parent)
    backup = slot(state)
    goal = OLD if restore else NEW
    other = NEW if restore else OLD
    live = inventory(CARD)
    current = watch_digest(api)
    need(live in KITS.values() and current in WATCHES.values())
    if not restore:
        need(live == KITS[OLD] and current == WATCHES[OLD])
        api.trusted(PAYLOAD.parent)
        need(inventory(PAYLOAD) == KITS[NEW])
        with tempfile.TemporaryDirectory(dir=CARD.parent) as scratch:
            staged = Path(scratch) / 'kit'
            shutil.copytree(PAYLOAD, staged, symlinks=True)
            need(inventory(staged, flush=True) == KITS[NEW])
            need(not os.path.lexists(backup))
            staged.rename(backup)
            sync(CARD.parent)
    if live != KITS[goal]:
        need(inventory(backup) == KITS[goal])
        api.excluded()
        exchange(CARD, backup)
        need(inventory(backup) == KITS[other])
    if current != WATCHES[goal]:
        payload = api.raw(CARD / WATCH)
        need(release.digest(payload) == WATCHES[goal])
        api.excluded()
        need(watch_digest(api) == current)
        api.atomic(MONITOR, payload, 0o644)
    verify(api, goal)
