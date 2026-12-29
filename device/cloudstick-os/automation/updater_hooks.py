#!/usr/bin/python3 -ISB
"""Debian upgrade checks. Enable boot recovery only for opted-in installations."""
import fcntl
import hashlib
import tempfile
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path('/var/lib/cloudstick-updater')
TIMER = 'cloudstick-update.timer'
WORKER = 'cloudstick-update.service'
RECOVERY = ('cloudstick-update-recovery.service', 'cloudstick-update-resume.service')


SYSTEM = Path('/')
MIGRATION = 'updater-install'
IDLE = ('ready', 'confirmed', 'recovered')


def check_link(unit):
    target = 'timers.target' if unit == TIMER else 'multi-user.target'
    link = SYSTEM / 'etc/systemd/system' / (target + '.wants') / unit
    vendor = SYSTEM / 'usr/lib/systemd/system' / unit
    if not link.is_symlink() or not vendor.is_file() or vendor.is_symlink():
        raise SystemExit(f'Missing normal boot registration for {unit}.')
    dest = link.readlink()
    dest = SYSTEM / dest.relative_to('/') if dest.is_absolute() else link.parent / dest
    if dest.resolve(strict=True) != vendor.resolve(strict=True):
        raise SystemExit(f'Unexpected boot destination for {unit}.')
    for prefix in ('etc', 'run'):
        override = SYSTEM / prefix / 'systemd/system' / unit
        if os.path.lexists(override):
            raise SystemExit(f'Check the local override for {unit}.')


def enabled(unit):
    # Inspect persistent links even when configuring an offline image.
    result = subprocess.run(['/usr/bin/systemctl', '--root=/', 'is-enabled', unit],
                            capture_output=True, text=True, timeout=30, check=False)
    state = result.stdout.strip()
    if state == 'enabled' and result.returncode == 0:
        check_link(unit)
        return True
    if state == 'disabled' and result.returncode != 0:
        return False
    if unit == TIMER and state == 'masked' and result.returncode != 0:
        return False
    raise SystemExit(f'Cannot verify {unit}. Check local service settings.')


def check_layout(units, *, installed):
    # Inspect the offline image too. Never remove a local rule to make setup pass.
    for unit in units:
        kind = unit.rsplit('.', 1)[1]
        names = [unit, kind]
        names.extend(unit[:i + 1] + '.' + kind for i, ch in enumerate(unit) if ch == '-')
        for folder in ('etc/systemd/system', 'run/systemd/system', 'usr/local/lib/systemd/system',
                       'usr/lib/systemd/system'):
            directory = SYSTEM / folder
            path = directory / unit
            if folder == 'usr/lib/systemd/system':
                if installed:
                    info = path.lstat()
                    if (path.is_symlink() or not path.is_file() or info.st_uid != os.getuid()
                            or info.st_mode & 0o022 or not info.st_size):
                        raise SystemExit(f'Check the packaged service file for {unit}.')
            elif os.path.lexists(path):
                raise SystemExit(f'Check the local override for {unit}.')
            for name in names:
                drop = directory / (name + '.d')
                if os.path.lexists(drop) and (drop.is_symlink() or not drop.is_dir()
                                             or any(item.name.endswith('.conf') for item in drop.iterdir())):
                    raise SystemExit(f'Check the local startup rules for {unit}.')


def check_loaded(unit):
    # The worker is static. Its timer triggers it without an enablement link.
    result = subprocess.run(['/usr/bin/systemctl', 'show', unit, '--all',
                             '-p', 'LoadState,FragmentPath,DropInPaths,NeedDaemonReload'],
                            capture_output=True, text=True, check=True, timeout=30)
    fields = dict(line.split('=', 1) for line in result.stdout.splitlines() if '=' in line)
    vendor = SYSTEM / 'usr/lib/systemd/system' / unit
    if (fields.get('LoadState') != 'loaded' or fields.get('NeedDaemonReload') != 'no'
            or fields.get('DropInPaths') != '' or not fields.get('FragmentPath', '').startswith('/')
            or Path(fields['FragmentPath']).resolve(strict=True) != vendor.resolve(strict=True)):
        raise SystemExit(f'Check the loaded startup settings for {unit}.')


def register():
    opted_in = enabled(TIMER)
    units = (WORKER, *RECOVERY)
    if opted_in:
        units += (TIMER,)
    check_layout(units, installed=True)
    if not opted_in:
        return
    missing = [unit for unit in RECOVERY if not enabled(unit)]
    if missing:
        subprocess.run(['/usr/bin/systemctl', '--root=/', 'enable', *missing],
                       check=True, timeout=60)
    if Path('/run/systemd/system').is_dir():
        subprocess.run(['/usr/bin/systemctl', 'daemon-reload'], check=True, timeout=90)
        for unit in units:
            check_loaded(unit)
    if not all(enabled(unit) for unit in RECOVERY):
        raise SystemExit('CloudStick recovery startup verification failed.')


def check_idle():
    # Both legacy and new workers read this journal under the same lock.
    # Unknown phases stop older releases before they can replace packages.
    path = ROOT / 'transaction.json'
    if os.path.lexists(ROOT / 'hold'):
        raise SystemExit('Complete CloudStick recovery before replacing the updater.')
    if not os.path.lexists(path):
        return None
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 65536:
        raise SystemExit('Invalid update journal.')
    original = path.read_text(encoding='utf-8')
    state = json.loads(original)
    if state['phase'] == MIGRATION:
        previous = state['previous']
        if (state['digest'] != hashlib.sha256(json.dumps(previous).encode()).hexdigest()
                or (previous is not None and json.loads(previous)['phase'] not in IDLE)):
            raise SystemExit('Invalid saved update state.')
        return previous
    if state['phase'] not in IDLE:
        raise SystemExit('Complete CloudStick recovery before replacing the updater.')
    return original


def replace_journal(text):
    path = ROOT / 'transaction.json'
    if text is None:
        path.unlink(missing_ok=True)
    else:
        if len(text.encode()) > 65536:
            raise SystemExit('Update state too large to preserve.')
        with tempfile.NamedTemporaryFile(dir=ROOT, delete=False) as stream:
            temp = Path(stream.name)
            stream.write(text.encode())
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp, path)
    fd = os.open(ROOT, os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def transition(action):
    previous = check_idle()
    if action == 'configure':
        register()
        replace_journal(previous)
    else:
        check_layout((WORKER, *RECOVERY), installed=False)
        replace_journal(json.dumps(dict(phase=MIGRATION, previous=previous,
                                       digest=hashlib.sha256(json.dumps(previous).encode()).hexdigest())))


def main(action):
    if action not in ('upgrade', 'install', 'configure'):
        return
    ROOT.mkdir(mode=0o700, exist_ok=True)
    info = ROOT.lstat()
    if info.st_uid or info.st_mode & 0o077 or ROOT.is_symlink() or not ROOT.is_dir():
        raise SystemExit('Check CloudStick state directory ownership and permissions.')
    with (ROOT / 'lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        transition(action)


if __name__ == '__main__':
    main(sys.argv[1])
