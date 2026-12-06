#!/usr/bin/env python3
"""Local-only compressed backup executor. No live image replacement or remote API."""
import argparse
import hashlib
import json
import os
import re
import runpy
import stat
import sys
import time
import uuid
from pathlib import Path

ROOT = Path('/opt/cloudstick-storage')
RELEASE = ROOT / 'backup-release-v1'
STATE = Path('/var/lib/cloudstick-storage')
OPS = STATE / 'operations'
BACKUPS = Path('/var/backups/cloudstick/verified-backups')
LIVE = Path('/piusb.img')
MOUNT = '/mnt/cloudstick_ro'


def need(ok, msg):
    if not ok:
        raise RuntimeError(msg)


def private(p):
    s = p.lstat()
    need(p.resolve() == p and stat.S_ISDIR(s.st_mode) and s.st_uid == 0
         and stat.S_IMODE(s.st_mode) == 0o700, 'Unsafe directory: ' + str(p))


def load_modules():
    # Verify exact bytes before executing any module. Installer supplies pins.
    for folder in (ROOT, RELEASE):
        st = folder.lstat()
        need(folder.resolve() == folder and stat.S_ISDIR(st.st_mode) and st.st_uid == 0
             and not st.st_mode & 0o022, 'Unprotected code directory')
    pinfile = RELEASE / 'backup_executor_pins.json'
    ps = pinfile.lstat()
    need(stat.S_ISREG(ps.st_mode) and ps.st_uid == 0 and ps.st_nlink == 1
         and not ps.st_mode & 0o022, 'Unsafe integrity manifest')
    pins = json.loads(pinfile.read_text())
    need(set(pins) == {'coordinator.py', 'storage_core.py', 'CloudStick_Storage_Stage04.py',
         'CloudStick_Storage_Stage07.py', 'CloudStick_Storage_Stage09.py', 'file_backup.py'}, 'Unexpected integrity manifest')
    for name, digest in pins.items():
        p = (RELEASE if name == 'file_backup.py' else ROOT) / name
        s = p.lstat()
        need(stat.S_ISREG(s.st_mode) and s.st_uid == 0 and s.st_nlink == 1
             and not s.st_mode & 0o022 and p.resolve() == p,
             'Unsafe source: ' + name)
        need(hashlib.sha256(p.read_bytes()).hexdigest() == digest,
             'Source changed: ' + name)
    c = runpy.run_path(str(ROOT / 'coordinator.py'))
    c['verify_components']()
    m = runpy.run_path(str(ROOT / 'CloudStick_Storage_Stage09.py'))
    safety, recovery = m['load_deps']()
    core = runpy.run_path(str(ROOT / 'storage_core.py'))
    backup = runpy.run_path(str(RELEASE / 'file_backup.py'))
    return c, m, safety, recovery, core, backup


def read_transaction(c):
    state = c['transaction_status'](STATE)
    if state['state'] == 'IDLE':
        return None
    need(state['state'] != 'UNKNOWN', 'Unrecognized transaction journal')
    rec = json.loads((STATE / 'transaction.json').read_text())
    need(rec.get('kind') == 'compressed-backup-v1' and
         re.fullmatch(r'[0-9a-f]{32}', rec.get('operation_id', '')),
         'Not an executor-owned transaction; review required')
    return rec


def save(c, rec, phase, **fields):
    rec.update(fields, state=phase)
    c['write_transaction'](STATE, rec)
    print('STATE:', phase, flush=True)


def check_mount(m, image, mount):
    fields = m['run']('findmnt', '-rn', '-M', str(mount), '-o', 'SOURCE,FSTYPE,OPTIONS').split()
    need(len(fields) == 3 and re.fullmatch(r'/dev/loop\d+', fields[0]) and
         fields[1] == 'vfat' and 'ro' in fields[2].split(','), 'Invalid backup mount')
    need(m['run']('losetup', '-n', '-O', 'BACK-FILE', fields[0]) == str(image),
         'Wrong backing image')
    need(m['run']('losetup', '-n', '-O', 'RO', fields[0]) == '1', 'Loop device not read-only')


def ensure_no_private_mount(m, work):
    targets = m['run']('findmnt', '-rn', '-o', 'TARGET').splitlines()
    need(not any(t == str(work) or t.startswith(str(work) + '/') for t in targets),
         'Private backup mount remains; keep USB detached and review locally')


def restore_services(c, m, safety, recovery, rec):
    work = OPS / rec['operation_id']
    private(work)
    m['guard'](recovery)
    with safety.existing_locks() as lockcheck:
        lockcheck()
        ensure_no_private_mount(m, work)
        j = recovery.prevalidate(work, recovery.BASE, recovery.UNITS, 0)
        need(j['image'] == rec['image'] == recovery.image_id(), 'Live image identity changed')
        need(set(j['active']) == set(recovery.START), 'Saved service inventory differs')
        # A failed unmount may leave a loop without its mount. Refuse unknown loops.
        loops = m['run']('losetup', '-j', str(LIVE)).splitlines()
        if loops:
            m['mount_ok']()
            need(len(loops) == 1, 'Unexpected remaining loop attachment')
        save(c, rec, 'RESTORING_SERVICES')
        recovery.restore_files(work, recovery.BASE, recovery.UNITS, 0)
        recovery.reload()
        lockcheck()
    # Refresh acquires the USB coordination lock itself. Do not hold it here.
    for u in ('cloudstick-gadget.service', 'cloudstick-direct-ui.service', 'cloudstick-maintenance.socket'):
        m['detached_controller']()
        m['run']('systemctl', 'start', u)
    m['run']('systemctl', 'start', 'cloudstick-direct-refresh.service')
    for u in ('cloudstick-direct-refresh.timer', 'cloudstick-guardian.timer'):
        m['run']('systemctl', 'start', u)
    deadline = time.monotonic() + 60
    while True:
        health = c['verify_services_restored']()
        if health['verified']:
            break
        need(time.monotonic() < deadline, 'Service recovery not verified')
        time.sleep(2)
    need(recovery.image_id() == rec['image'], 'Live image identity changed during recovery')
    j['state'] = 'RESTORED'
    recovery.journal(work, j)
    save(c, rec, 'COMPLETED', services_restored=True)


def perform_backup(c, m, safety, recovery, core, backup, ownership=None):
    # Caller holds the persistent operation lock throughout backup and recovery.
    c['require_idle'](STATE)
    m['guard'](recovery)
    need(c['verify_services_restored']()['verified'], 'Initial service health not verified')
    op = uuid.uuid4().hex
    work = OPS / op
    out = BACKUPS / op
    with safety.existing_locks() as lockcheck:
        lockcheck()
        active = []
        for u in recovery.UNITS:
            props = recovery.props(u)
            need(props['LoadState'] == 'loaded' and props['FragmentPath'] == str(recovery.BASE / u),
                 'Unexpected unit: ' + u)
            need(props['ActiveState'] in ('active', 'inactive'), 'Busy unit: ' + u)
            if props['ActiveState'] == 'active':
                active.append(u)
        need(set(active) == set(recovery.START), 'Transient service active or expected service missing')
        m['mount_ok']()
        m['detached_controller']()
        work.mkdir(mode=0o700)
        out.mkdir(mode=0o700)
        recovery.syncdir(OPS)
        recovery.syncdir(BACKUPS)
        mount = work / 'source-mount'
        mount.mkdir(mode=0o700)
        recovery.syncdir(work)
        j = recovery.snapshot(work, recovery.BASE, recovery.UNITS, 0, active, recovery.image_id())
        rec = dict(kind='compressed-backup-v1', operation_id=op, image=j['image'], backup_verified=False)
        save(c, rec, 'PREPARING')
        if ownership is not None:
            # Claim only after the durable write returns; copy mutable image identity.
            ownership.update(json.loads(json.dumps({k: rec[k] for k in ('kind', 'operation_id', 'image')})))
        # Everything required for service recovery is persistent before any service mutation.
        try:
            m['stop_before_mask'](recovery, recovery.UNITS, checkpoint=lockcheck)
            m['detached_controller']()
            recovery.install_masks(work, recovery.BASE, recovery.UNITS, 0)
            recovery.reload()
            if Path('/sys/module/g_mass_storage').exists():
                m['detached_controller']()
                m['run']('/sbin/modprobe', '-r', 'g_mass_storage')
            if MOUNT in m['run']('findmnt', '-rn', '-o', 'TARGET').splitlines():
                m['mount_ok']()
                m['run']('umount', MOUNT)
            safety.offline_gate()
            lockcheck()
            need(recovery.image_id() == rec['image'], 'Live image identity changed')
            j = recovery.load(work, recovery.UNITS, 0)
            j['state'] = 'OFFLINE'
            recovery.journal(work, j)
            save(c, rec, 'OFFLINE')
            core['run']('fsck.fat', '-n', str(LIVE))
            stamp = core['image_identity'](LIVE)
            last = [-100.0]
            def checkpoint(force=False):
                lockcheck()
                m['detached_controller']()
                need(not Path('/sys/module/g_mass_storage').exists(), 'USB gadget unexpectedly loaded')
                need(not os.path.lexists('/var/lib/cloudstick-desktop/paused'), 'Desktop pause marker appeared')
                need(core['image_identity'](LIVE) == stamp, 'Offline image changed')
                if force or time.monotonic() - last[0] >= 2:
                    need(all(safety.masked_inactive(u) for u in safety.MASK_REQUIRED), 'Offline masks changed')
                    cfg = Path('/sys/kernel/config/usb_gadget')
                    if cfg.exists():
                        need(all(not p.read_text().strip() for p in cfg.glob('*/UDC')), 'ConfigFS gadget bound')
                    check_mount(m, LIVE, mount)
                    last[0] = time.monotonic()
            with core['mounted'](LIVE, mount, True):
                checkpoint(True)
                result = backup['_create_archive'](mount, out, LIVE, checkpoint=checkpoint)
                checkpoint(True)
            safety.offline_gate()
            lockcheck()
            need(core['image_identity'](LIVE) == stamp, 'Source changed after backup')
            need(result.get('result') == 'BACKUP_VERIFIED', 'Backup did not verify')
            need(core['digest'](out / 'backup.verified.zip') == result['archive_sha256'], 'Published archive changed')
            receipt = dict(result, operation_id=op, source_capacity_bytes=stamp[2],
                           archive='backup.verified.zip', type='file-level', production_enabled=False)
            # Persist archive verification before exposing the success receipt.
            # A verified journal alone does not establish receipt publication.
            save(c, rec, 'BACKUP_VERIFIED', backup_verified=True)
            recovery.atomic_bytes(out / 'receipt.json', json.dumps(receipt, sort_keys=True).encode(), 0o600)
        except BaseException:
            # Leave durable recovery record and partial artifacts; no image replacement.
            print('Backup interrupted; recovery record retained:', work, file=sys.stderr, flush=True)
            raise
    return rec


def main():
    os.umask(0o077)
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('action', choices=['audit', 'backup', 'recover'])
    a = p.parse_args()
    need(os.geteuid() == 0, 'Root required')
    for folder in (STATE, OPS, BACKUPS):
        private(folder)
    c, m, safety, recovery, core, backup = load_modules()
    with c['operation_lock'](STATE):
        if a.action == 'audit':
            print(json.dumps(dict(transaction=c['transaction_status'](STATE), health=c['verify_services_restored'](),
                                  live_backup_qualified=False, restore_activation_enabled=False), indent=2))
            return
        m['physical_console']()
        need(input('Type LOCAL-BACKUP-MAINTENANCE to authorize: ').strip() == 'LOCAL-BACKUP-MAINTENANCE', 'Authorization missing')
        if a.action == 'recover':
            rec = read_transaction(c)
            need(rec is not None and rec['state'] != 'COMPLETED', 'No unfinished backup transaction')
            restore_services(c, m, safety, recovery, rec)
            print('RECOVERY_COMPLETE; archive verification recorded:', rec.get('backup_verified', False),
                  '; receipt publication not checked')
            return
        ownership = {}
        try:
            rec = perform_backup(c, m, safety, recovery, core, backup, ownership)
        except BaseException:
            if ownership:
                try:
                    rec = read_transaction(c)
                    need(rec is not None and all(rec.get(k) == v for k, v in ownership.items()),
                         'Transaction identity changed; local review required')
                    if rec['state'] != 'COMPLETED':
                        restore_services(c, m, safety, recovery, rec)
                except BaseException as exc:
                    print('Automatic service recovery refused:', exc, file=sys.stderr)
            raise
        restore_services(c, m, safety, recovery, rec)
        print('BACKUP_COMPLETE:', BACKUPS / rec['operation_id'], flush=True)


if __name__ == '__main__':
    try:
        main()
    except (Exception, KeyboardInterrupt) as exc:
        print('STOP:', exc, file=sys.stderr)
        print('If a maintenance transaction is unfinished, keep host disconnected; use local recover after review. Never force unmount or replace the image.', file=sys.stderr)
        sys.exit(1)
