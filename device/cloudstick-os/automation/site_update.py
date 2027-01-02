"""Migrate two commissioned programs, preserving the local origin and recovery record."""
import http.client
import json
import os
import re
import secrets
import stat
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path

import companions

from release import digest, need, validate_asset

WEB = 'cloudstick-direct-ui.service'
GUARDIAN = 'cloudstick-guardian.service'
TIMER = 'cloudstick-guardian.timer'
RECORD = Path('/var/lib/cloudstick-provision/state.json')
FILES = ('home/pi/cloudstick-direct-v2/server.py', 'opt/cloudstick-guardian/guardian.py')
DEV16 = ('aef272ddf0e2bacad1756b6c9060059cd4ffc313135da8b11a35fce1e9be16ed',
       '715f73c54a99ea8986d8168d3d751e7681a9e8cf0a82855a20c12be0d2c7eef3')
NEW = ('e7090a052a834f24603ac84c81cd11d03ff419dc5760d321776e145504de179b',
       '0028e487c4f10a6f25f1415ca99188b715d1ebfbe8f130beb6f29d683ccc727a')
OLD = NEW  # dev18 and dev19 ship the same site and Guardian.
CORE = 'cloudstick-installer_0.6.0+candidate3.fresh14_all.deb'
CORE_HASH = 'd6c16eac26374634383ca6062f2b10dc8a3dcd7cdfd86015810a10646f94be17'
FRESH_ORIGINS = (CORE_HASH, '91757b7331d5c6b2feddef6ab351bfe20e2ee54420072856d210e196d803ec61')
LOCAL = 'https://cloudstick.invalid'
LABEL = r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?'
LIMIT = 1024 * 1024


def check_record(raw, files, pins):
    record = json.loads(raw)
    need(isinstance(record, dict) and record.get('state') == 'LOCAL_COMMISSIONED')
    origin = record.get('origin')
    need(isinstance(origin, str) and
         (origin == LOCAL or re.fullmatch(rf'https://{LABEL}\.{LABEL}\.ts\.net', origin)))
    need(re.fullmatch('[A-Za-z0-9_-]{1,64}', record.get('shared_folder', '')))
    hashes = record.get('installed_hashes')
    need(isinstance(hashes, dict))
    for name, data, pin in zip(FILES, files, pins, strict=True):
        need(hashes.get(name) == digest(data))
        need(origin.encode() in data)
        template = data.replace(origin.encode(), LOCAL.encode())
        need(digest(template) == pin and template.replace(LOCAL.encode(), origin.encode()) == data)
    return record


def versions(state):
    if 'transition' in state:
        step = state['transition']
        return tuple(step['before']['site']), tuple(step['after']['site'])
    return OLD, NEW


def plan(record_bytes, old, templates, *, identities=None):
    source, target = identities or (OLD, NEW)
    record = check_record(record_bytes, old, source)
    need(tuple(map(digest, templates)) == target)
    if source == target:
        # Preserve the exact original record, including its formatting.
        return (*old, record_bytes)
    updated = tuple(data.replace(LOCAL.encode(), record['origin'].encode()) for data in templates)
    for name, data in zip(FILES, updated, strict=True):
        try:
            compile(data, name, 'exec')
        except SyntaxError as error:
            raise ValueError('Invalid program template') from error
        record['installed_hashes'][name] = digest(data)
    encoded = (json.dumps(record, sort_keys=True, indent=2) + '\n').encode()
    need(len(encoded) <= LIMIT)
    check_record(encoded, updated, target)
    return (*updated, encoded)


@contextmanager
def directory(api, index):
    # The website directory lives beneath a user-owned home. Pin the root-owned
    # child descriptor and perform all file operations relative to it.
    path = Path('/') / FILES[index]
    if index == 0:
        api.trusted(Path('/home'))
        home = path.parent.parent.lstat()
        need(stat.S_ISDIR(home.st_mode) and home.st_uid == 1000 and not home.st_mode & 0o022)
    else:
        api.trusted(path.parent.parent)
    fd = os.open(path.parent, os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        info = os.fstat(fd)
        need(info.st_uid == 0 and not info.st_mode & 0o022)
        yield fd, path
        need(os.path.samestat(info, path.parent.lstat()))
    finally:
        os.close(fd)


def read_file(fd, name):
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
    with os.fdopen(os.open(name, flags, dir_fd=fd), 'rb') as stream:
        info = os.fstat(stream.fileno())
        need(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_size <= LIMIT)
        need(info.st_uid == info.st_gid == 0 and stat.S_IMODE(info.st_mode) == 0o644)
        data = stream.read(LIMIT + 1)
        need(len(data) == info.st_size)
        return info, data


def read_record(api):
    raw = api.raw(RECORD, LIMIT)
    info = RECORD.lstat()
    need(info.st_nlink == 1 and info.st_gid == 0 and stat.S_IMODE(info.st_mode) == 0o600)
    need(stat.S_IMODE(RECORD.parent.lstat().st_mode) == 0o700)
    return raw


def read_live(api):
    programs = []
    for i in range(2):
        with directory(api, i) as (fd, path):
            programs.append(read_file(fd, path.name)[1])
    return (*programs, read_record(api))


def replace(api, index, expected, data):
    if index == 2:
        need(read_record(api) == expected)
        api.atomic(RECORD, data)
        return
    with directory(api, index) as (fd, path):
        prior, current = read_file(fd, path.name)
        need(current == expected)
        tmp = '.cloudstick-update-' + secrets.token_hex(12)
        flags = os.O_WRONLY | os.O_NOFOLLOW | os.O_CREAT | os.O_EXCL
        handle = os.open(tmp, flags, 0o600, dir_fd=fd)
        try:
            with os.fdopen(handle, 'wb') as out:
                out.write(data)
                out.flush()
                os.fchmod(out.fileno(), 0o644)
                os.fsync(out.fileno())
            check = os.stat(path.name, dir_fd=fd, follow_symlinks=False)
            need(os.path.samestat(prior, check) and prior.st_ctime_ns == check.st_ctime_ns)
            need(os.path.samestat(os.fstat(fd), path.parent.lstat()))
            os.replace(tmp, path.name, src_dir_fd=fd, dst_dir_fd=fd)
            os.fsync(fd)
        finally:
            try:
                os.unlink(tmp, dir_fd=fd)
            except FileNotFoundError:
                pass


def templates(api, folder, state):
    # Use the same fresh core already inside the signed desktop. The helper
    # package also contains historical payloads and is not the fresh core.
    desktop = folder / 'new-desktop.deb'
    validate_asset(state['files'][desktop.name], api.raw(desktop))
    with tempfile.TemporaryDirectory(dir=api.ROOT) as scratch:
        tree = Path(scratch)
        api.command('/usr/bin/dpkg-deb', '-x', desktop, tree / 'app')
        target = state.get('transition', {}).get('after')
        kit = tree / 'app' / companions.PAYLOAD.relative_to('/')
        if target:
            need(companions.inventory(kit) == target['kit'])
            need(digest(api.raw(kit / companions.WATCH)) == target['watch'])
        core = kit / (target['core'] if target else CORE)
        need(digest(api.raw(core)) == (target['core_sha256'] if target else CORE_HASH))
        api.command('/usr/bin/dpkg-deb', '-x', core, tree / 'base')
        payload = tree / 'base' / api.HELPER.relative_to('/') / 'payload'
        result = tuple(api.raw(payload / name, LIMIT) for name in FILES)
        if target:
            need(list(map(digest, result)) == target['site'])
        return result


def units(api, record):
    for unit in (WEB, GUARDIAN):
        path = api.UNITS / unit
        need(api.system('show', unit, '-p', 'FragmentPath', '--value') == str(path))
        need(api.system('show', unit, '-p', 'NeedDaemonReload', '--value') == 'no')
        data = api.raw(path, 65536)
        need(record['installed_hashes'].get(str(path.relative_to('/'))) == digest(data))
        if unit == WEB:
            token = b'CLOUDSTICK_SHARED_FOLDER=' + record['shared_folder'].encode()
            need(data.count(token) == 1)
            data = data.replace(token, b'CLOUDSTICK_SHARED_FOLDER=qualification')
            need(digest(data) == '82c37f13d3db29fbe28d49deed4170dd9197c7c982ae4f53d0d00f6b771f0e28')
        else:
            need(digest(data) == '948e3df2bb313277b89e006a926a0f820871790acd191360f739977c099ce0ff')


def prepare(api, state, folder):
    old = read_live(api)
    new = plan(old[2], old[:2], templates(api, folder, state), identities=versions(state))
    units(api, json.loads(old[2]))
    for i, data in enumerate(old + new):
        api.atomic(folder / f'site-{i}', data)
    state['site'] = list(map(digest, old + new))
    need(saved(api, state) == (old, new))


def saved(api, state, *, previous=False):
    folder = api.ROOT / str(int(state['revision']))
    files = tuple(api.raw(folder / f'site-{i}', LIMIT) for i in range(6))
    need(state['site'] == list(map(digest, files)))
    source, target = versions(state)
    check_record(files[2], files[:2], DEV16 if previous else source)
    check_record(files[5], files[3:5], target)
    return files[:3], files[3:]


def switch(api, state, restore=False):
    old, new = saved(api, state)
    live = read_live(api)
    # A crash may have replaced any prefix, including just one program.
    for i, data in enumerate(live):
        need(data == old[i] or (restore and data == new[i]))
    target = old if restore else new
    for i, data in enumerate(target):
        if data != live[i]:
            api.excluded()
            replace(api, i, live[i], data)
    need(read_live(api) == target)


def verify(api, state, upgraded, *, exact=True):
    pair = saved(api, state)
    live = read_live(api)
    if exact:
        need(live == pair[int(upgraded)])
    # A legitimate later change from local-only to a public origin is allowed.
    record = check_record(live[2], live[:2], versions(state)[int(upgraded)])
    units(api, record)


def challenge(api):
    # Never follow a redirect, send credentials or contact a public hostname.
    deadline = time.monotonic() + 60
    while True:
        client = http.client.HTTPConnection('127.0.0.1', 8091, timeout=4)
        try:
            client.request('GET', '/')
            with client.getresponse() as response:
                need(response.status == 401 and response.getheader('Location') is None)
                need(re.fullmatch(r'Basic realm="CloudStick"(?:, charset="UTF-8")?',
                                  response.getheader('WWW-Authenticate', ''), re.IGNORECASE))
                need(response.getheader('Cache-Control', '').lower() == 'no-store')
                need(response.getheader('Content-Length') == '0')
            need(api.active(WEB))
            return
        except (OSError, http.client.HTTPException) as error:
            if time.monotonic() >= deadline or not api.active(WEB):
                raise ValueError('Local website unavailable') from error
            time.sleep(1)
        finally:
            client.close()
