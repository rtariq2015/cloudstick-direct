"""Switch the standalone card kit and USB monitor under the updater's hold."""
import ctypes
import hashlib
import os
import shutil
import stat
import tempfile
from pathlib import Path

import private_bundle

import release
from release import need

CARD = Path('/usr/share/cloudstick-card')
PAYLOAD = Path('/usr/share/cloudstick-first-setup/upgrade-card')
MONITOR = Path('/usr/local/lib/cloudstick-usb/usb_watch.py')
UNIT = Path('/etc/systemd/system/cloudstick-usb-watch.service')
WATCH = Path('product/usb-recovery/usb_watch.py')
OLD = private_bundle.PACKAGES['old-helper.deb'][0]
NEW = private_bundle.PACKAGES['new-helper.deb'][0]
CORE = 'f6382817cedb2b3e1276a1b8d4290acab739aec800f91d2a2f9bc28edff3d5ca'
# Both dev18 histories have the same live kit. Only the original 42.15
# installation has the dev16 rollback slot and confirmed migration.
DEV16_KIT = '92f9fbce02e58b1f3c16ed7ff8fa2ccda013da4644faeb47043a74b4eb310cbb'
KITS = {OLD: 'f427c2991598cf19189e17ec0d764cc96698e4a015d4ba3c4c13888d101c1eab',
        NEW: '7984da1cae7dc09edb14e857abcfdbe598a81a907d511a754c30f2a6b95538ba'}
WATCHES = dict.fromkeys(KITS, '54ec03b9c7a0f6511a20ea5716865f559f92d50ed8b1c3dd0aeac86d7324cfad')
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


def pins(state):
    """Keep historical pins scoped to legacy transactions."""
    if 'transition' in state:
        step = state['transition']
        return step['before'], step['after']
    return ({'kit': KITS[OLD], 'watch': WATCHES[OLD]},
            {'kit': KITS[NEW], 'watch': WATCHES[NEW]})


def version(state, upgraded):
    name = 'new-helper.deb' if upgraded else 'old-helper.deb'
    if 'transition' in state:
        return state['files'][name]['version']
    return NEW if upgraded else OLD


def expected_kit(state):
    before, after = pins(state)
    return {'before': before['kit'], 'after': after['kit']}


def verify(api, version, *, pin=None):
    api.trusted(CARD.parent)
    need(inventory(CARD) == (pin['kit'] if pin else KITS[version]))
    need(watch_digest(api) == (pin['watch'] if pin else WATCHES[version]))
    need(api.raw(api.HELPER / 'usb-recovery/usb_watch.py') == api.raw(MONITOR))


def verify_side(api, state, upgraded):
    if 'transition' not in state:
        return verify(api, version(state, upgraded))
    return verify(api, version(state, upgraded), pin=pins(state)[int(upgraded)])


def prepare(api, state, core):
    if 'transition' not in state:
        private_bundle.check_packages(state['files'])
    need(core == CORE or core in api.site.FRESH_ORIGINS)
    api.save_origin(state, core)
    verify_side(api, state, False)
    need(api.system('show', UNIT.name, '-p', 'FragmentPath', '--value') == str(UNIT))
    need(not api.system('show', UNIT.name, '-p', 'DropInPaths', '--value'))
    need(api.phase(UNIT.name) in ('active', 'inactive'))
    state['kit'] = expected_kit(state)
    need(not os.path.lexists(slot(state)))


def slot(state):
    return CARD.parent / ('.cloudstick-recovery-' + str(int(state['revision'])))


def switch(api, state, *, restore):
    """Recover from either side of the exchange or monitor replacement."""
    need(state['kit'] == expected_kit(state))
    api.excluded()
    api.trusted(CARD.parent)
    backup = slot(state)
    before, after = pins(state)
    goal, other = (before, after) if restore else (after, before)
    live = inventory(CARD)
    current = watch_digest(api)
    need(live in (before['kit'], after['kit']) and current in (before['watch'], after['watch']))
    if not restore:
        need(live == before['kit'] and current == before['watch'])
        api.trusted(PAYLOAD.parent)
        need(inventory(PAYLOAD) == after['kit'])
        with tempfile.TemporaryDirectory(dir=CARD.parent) as scratch:
            staged = Path(scratch) / 'kit'
            shutil.copytree(PAYLOAD, staged, symlinks=True)
            need(inventory(staged, flush=True) == after['kit'])
            need(not os.path.lexists(backup))
            staged.rename(backup)
            sync(CARD.parent)
    if live != goal['kit']:
        need(inventory(backup) == goal['kit'])
        api.excluded()
        exchange(CARD, backup)
        need(inventory(backup) == other['kit'])
    if current != goal['watch']:
        payload = api.raw(CARD / WATCH)
        need(release.digest(payload) == goal['watch'])
        api.excluded()
        need(watch_digest(api) == current)
        api.atomic(MONITOR, payload, 0o644)
    verify_side(api, state, not restore)
