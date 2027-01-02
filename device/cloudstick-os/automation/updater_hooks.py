#!/usr/bin/python3 -ISB
"""Debian upgrade and removal checks. Enable boot recovery only for opted-in installations."""
import fcntl
import hashlib
import json
import os
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path('/var/lib/cloudstick-updater')
TIMER = 'cloudstick-update.timer'
WORKER = 'cloudstick-update.service'
RECOVERY = ('cloudstick-update-recovery.service', 'cloudstick-update-resume.service')


SYSTEM = Path('/')
MIGRATION = 'updater-install'
REMOVAL = 'updater-remove'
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


def check_idle(*, removing=False):
    # Both legacy and new workers read this journal under the same lock.
    # Unknown phases stop older releases before they can replace packages.
    path = ROOT / 'transaction.json'
    if os.path.lexists(ROOT / 'hold') or (removing and os.path.lexists(ROOT / SNAPSHOT)):
        raise SystemExit('Complete CloudStick recovery before changing the updater.')
    if not os.path.lexists(path):
        return None
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 65536:
        raise SystemExit('Invalid update journal.')
    original = path.read_bytes().decode('utf-8')
    state = json.loads(original)
    # A migration may be resumed by a replacement, never by uninstalling it.
    # Even a committed result can need the boot worker to publish its history.
    if removing and (state['phase'] == MIGRATION or 'pending_report' in state):
        raise SystemExit('Finish the CloudStick update before removing the updater.')
    if state['phase'] == MIGRATION:
        previous = state['previous']
        if (state['digest'] != hashlib.sha256(json.dumps(previous).encode()).hexdigest()
                or (previous is not None and json.loads(previous)['phase'] not in IDLE)):
            raise SystemExit('Invalid saved update state.')
        return previous
    if state['phase'] not in IDLE:
        raise SystemExit('Complete CloudStick recovery before changing the updater.')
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


SNAPSHOT = 'updater-abort.json'
VERSIONS = tuple('0.7.1~rc42.16~dev' + value for value in ('16', '18', '18.1', '19', '20', '20.1', '20.2', '20.3', '20.4', '20.5', '20.6', '20.7', '20.7.1', '20.8'))


INVENTORY_RULES = (
    'cloudstick-backup-status.timer.d/40-cloudstick-start.conf',
    'cloudstick-backup-status.service.d/40-cloudstick-limit.conf',
)


def installed_tree():
    """Describe only the updater payload; never follow an unexpected symlink."""
    app = SYSTEM / 'usr/lib/cloudstick-updater'
    paths = [app, SYSTEM / 'usr/share/applications/cloudstick-review-update.desktop']
    paths.extend(SYSTEM / 'usr/lib/systemd/system' / unit
                 for unit in (WORKER, TIMER, *RECOVERY))
    paths.extend(SYSTEM / 'usr/lib/systemd/system' / item for item in INVENTORY_RULES)
    if app.is_symlink() or not app.is_dir():
        raise SystemExit('Cannot verify the previous updater payload.')
    paths.extend(app.rglob('*'))
    result = {}
    for path in sorted(paths):
        if not os.path.lexists(path):
            result[str(path.relative_to(SYSTEM))] = None
            continue
        info = path.lstat()
        if (info.st_uid != os.getuid() or info.st_mode & 0o022
                or not (stat.S_ISREG(info.st_mode) or stat.S_ISDIR(info.st_mode))):
            raise SystemExit('Unsafe previous updater payload.')
        record = [stat.S_IMODE(info.st_mode), info.st_uid, info.st_gid,
                  'directory' if path.is_dir() else 'file']
        if path.is_file():
            record.extend([info.st_size, hashlib.sha256(path.read_bytes()).hexdigest()])
        result[str(path.relative_to(SYSTEM))] = record
    return result


def verify_snapshot(previous, version):
    path = ROOT / SNAPSHOT
    info = path.lstat()
    if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid()
            or info.st_nlink != 1 or info.st_mode & 0o077 or info.st_size > 1048576):
        raise SystemExit('Unsafe updater recovery snapshot.')
    saved = json.loads(path.read_text())
    if version not in VERSIONS or saved != {
            'version': version, 'previous': previous, 'tree': installed_tree()}:
        raise SystemExit('Previous updater was not restored exactly; retain recovery state.')


def save_snapshot(previous, version):
    if version not in VERSIONS:
        raise SystemExit('Unrecognized previous updater version; preserve recovery state.')
    data = json.dumps(dict(version=version, previous=previous, tree=installed_tree()))
    with tempfile.NamedTemporaryFile(dir=ROOT, delete=False) as stream:
        temp = Path(stream.name)
        stream.write(data.encode())
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temp, ROOT / SNAPSHOT)
    sync_state()


def sync_state():
    fd = os.open(ROOT, os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def removal_fence(active):
    """Block both workers between prerm and postrm without rewriting the journal."""
    path = ROOT / REMOVAL
    try:
        info = path.lstat()
    except FileNotFoundError:
        if not active:
            return
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, 'wb') as stream:
            os.fsync(stream.fileno())
    else:
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid()
                or info.st_nlink != 1 or info.st_size or info.st_mode & 0o077):
            raise SystemExit('Check the CloudStick removal marker.')
        if not active:
            path.unlink()
    sync_state()


def abort_upgrade(version):
    # dpkg invokes the NEW postrm after restoring the OLD payload. In particular
    # dev18.1's old postinst ignores abort-upgrade, so this script is standalone.
    previous = check_idle()
    journal = ROOT / 'transaction.json'
    migrating = journal.exists() and json.loads(journal.read_bytes())['phase'] == MIGRATION
    path = ROOT / SNAPSHOT
    # A stop on either side of the migration can leave only the snapshot.
    # Verify the same original history and payload before clearing it.
    if not migrating and not os.path.lexists(path):
        return
    verify_snapshot(previous, version)
    if migrating:
        replace_journal(previous)
    else:
        # The interrupted restore may have renamed the journal but not synced it.
        sync_state()
    path.unlink()
    sync_state()


def transition(action, version=None):
    if action in ('remove', 'removed', 'purge', 'abort-remove'):
        if action != 'abort-remove':
            check_idle(removing=True)
        removal_fence(action == 'remove')
        return
    if action == 'abort-upgrade':
        abort_upgrade(version)
        removal_fence(False)
        return
    previous = check_idle()
    if action == 'configure':
        register()
        # Legacy and private-channel keys are never adopted, rewritten or removed.
        replace_journal(previous)
        (ROOT / SNAPSHOT).unlink(missing_ok=True)
        sync_state()
        removal_fence(False)
    else:
        check_layout((WORKER, *RECOVERY), installed=False)
        journal = ROOT / 'transaction.json'
        migrating = journal.exists() and json.loads(journal.read_text())['phase'] == MIGRATION
        if not migrating:
            # A stop before migration or after restore can leave the original
            # record behind. Never take a new baseline over a failed recovery.
            if os.path.lexists(ROOT / SNAPSHOT):
                if action != 'upgrade':
                    raise SystemExit('Complete CloudStick recovery before installing the updater.')
                verify_snapshot(previous, version)
                sync_state()
            elif action == 'upgrade' and version is not None:
                save_snapshot(previous, version)
        replace_journal(json.dumps(dict(phase=MIGRATION, previous=previous,
                                       digest=hashlib.sha256(json.dumps(previous).encode()).hexdigest())))


def check_root():
    if os.getuid() or os.geteuid() or not sys.flags.isolated:
        raise SystemExit('Run the updater hooks only through an administrator package installation.')
    ROOT.mkdir(mode=0o700, exist_ok=True)
    info = ROOT.lstat()
    if info.st_uid or info.st_mode & 0o077 or ROOT.is_symlink() or not ROOT.is_dir():
        raise SystemExit('Check CloudStick state directory ownership and permissions.')


# The same action can appear in several scripts. Only the new preinst may
# start migration. In particular, old prerm/postrm upgrade must leave it alone.
CALLBACKS = {
    ('preinst', 'install'): 'install',
    ('preinst', 'upgrade'): 'upgrade',
    ('postinst', 'configure'): 'configure',
    ('postrm', 'abort-upgrade'): 'abort-upgrade',
    ('prerm', 'remove'): 'remove',
    ('postinst', 'abort-remove'): 'abort-remove',
    ('postrm', 'remove'): 'removed',
    ('postrm', 'purge'): 'purge',
}


def main(script, action, version=None):
    task = CALLBACKS.get((script, action))
    if task is None:
        return
    # dpkg calls abort-remove even on refusal. Do not turn a busy worker
    # into a half-configured package by contending for the same lock again.
    if task == 'abort-remove' and not os.path.lexists(ROOT / REMOVAL):
        return
    check_root()
    with (ROOT / 'lock').open('a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise SystemExit('CloudStick updater is busy. Wait for it to finish.') from None
        transition(task, version)


if __name__ == '__main__':
    script = os.environ.get('DPKG_MAINTSCRIPT_NAME') or Path(sys.argv[0]).name.rsplit('.', 1)[-1]
    main(script, sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
