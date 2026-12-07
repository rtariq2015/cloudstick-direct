"""Prepared metadata-only collector; live use requires exact package approval.

Unknown names never leave this process. Depth is zero: directories are not opened.
Opaque IDs are invocation-local, never correlations with earlier enumeration IDs.
"""
import datetime
import json
import os
import re
import signal
import stat

ROOTS = ('home/pi/cloudstick-direct-v2', 'opt/cloudstick-guardian',
         'opt/cloudstick-storage')
PER_ROOT = 128
TOTAL = 384
MAX_OUTPUT = 65536
MAX_FILE = 2097152
MAX_NAME_BYTES = 128
# Exact reviewed original49 list; exclusions are path-specific, never extension-based.
KNOWN_PATHS = frozenset(('etc/systemd/system/cloudstick-backup-status.service', 'etc/systemd/system/cloudstick-backup-status.timer', 'etc/systemd/system/cloudstick-clock.service', 'etc/systemd/system/cloudstick-clock.service.d/guardian.conf', 'etc/systemd/system/cloudstick-clock.timer', 'etc/systemd/system/cloudstick-clock.timer.d/interval.conf', 'etc/systemd/system/cloudstick-direct-refresh.service', 'etc/systemd/system/cloudstick-direct-refresh.timer', 'etc/systemd/system/cloudstick-direct-ui.service', 'etc/systemd/system/cloudstick-gadget.service', 'etc/systemd/system/cloudstick-gadget.service.d/desktop-pause.conf', 'etc/systemd/system/cloudstick-guardian.service', 'etc/systemd/system/cloudstick-guardian.service.d/recovery.conf', 'etc/systemd/system/cloudstick-guardian.service.d/wifi-timeout.conf', 'etc/systemd/system/cloudstick-guardian.timer', 'etc/systemd/system/cloudstick-maintenance.service', 'etc/systemd/system/cloudstick-maintenance.socket', 'etc/tmpfiles.d/cloudstick-direct.conf', 'home/pi/cloudstick-direct-v2/server.py', 'opt/cloudstick-guardian/guardian.py', 'opt/cloudstick-guardian/storage_manager.py', 'opt/cloudstick-guardian/web_auth.py', 'opt/cloudstick-guardian/wifi_controller.py', 'opt/cloudstick-guardian/wifi_decision.py', 'opt/cloudstick-guardian/wifi_selection.py', 'opt/cloudstick-maintenance/server.py', 'opt/cloudstick-storage/CloudStick_Storage_Stage04.py', 'opt/cloudstick-storage/CloudStick_Storage_Stage07.py', 'opt/cloudstick-storage/CloudStick_Storage_Stage09.py', 'opt/cloudstick-storage/backup-release-v1/backup_executor.py', 'opt/cloudstick-storage/backup-release-v1/backup_executor_pins.json', 'opt/cloudstick-storage/backup-release-v1/file_backup.py', 'opt/cloudstick-storage/backup-release-v1/test_integration.py', 'opt/cloudstick-storage/backup_catalog.py', 'opt/cloudstick-storage/backup_manager.py', 'opt/cloudstick-storage/compressed_recovery.py', 'opt/cloudstick-storage/coordinator.py', 'opt/cloudstick-storage/file_backup.py', 'opt/cloudstick-storage/publish_backup_status.py', 'opt/cloudstick-storage/restore-release-v1/candidate_core.py', 'opt/cloudstick-storage/restore-release-v1/pins.json', 'opt/cloudstick-storage/restore-release-v1/restore_candidate.py', 'opt/cloudstick-storage/restore-release-v1/test_candidate.py', 'opt/cloudstick-storage/storage_core.py', 'opt/cloudstick/desktop_mode.py', 'usr/local/lib/cloudstick/clock_recovery.py', 'usr/local/lib/cloudstick/publish_clock.py', 'usr/local/sbin/cloudstick-direct-refresh', 'usr/local/sbin/cloudstick-maintenance'))


def identity(s):
    return (s.st_dev, s.st_ino, s.st_mode, s.st_size, s.st_mtime_ns, s.st_ctime_ns)


# Fixed public component basenames; role hints never establish source eligibility.
COMPONENTS = {
    'backup_executor.py': 'backup-component', 'file_backup.py': 'backup-component',
    'candidate_core.py': 'restore-component', 'restore_candidate.py': 'restore-component',
    'wifi_controller.py': 'network-component', 'web_auth.py': 'auth-component',
}
PATTERNS = (
    ('cache', r'(?:__pycache__|\.cache|\.pytest_cache)', {'directory'}),
    ('compiled-code', r'[A-Za-z0-9_.-]+\.(?:pyc|pyo)', {'regular'}),
    ('backup', r'[A-Za-z0-9_.-]+(?:\.bak|\.old|~)', {'regular'}),
    ('test', r'(?:tests|test_[a-z0-9_]+\.py)', {'regular', 'directory'}),
    ('packaging', r'(?:pyproject\.toml|setup\.(?:cfg|py)|requirements\.txt)', {'regular'}),
    ('runtime', r'(?:run|runtime|[a-z0-9_-]+\.(?:pid|sock|lock))', {'regular', 'directory', 'special'}),
    ('state', r'(?:state|status\.json)', {'regular', 'directory'}),
    ('config', r'(?:config|settings)\.(?:json|ini|toml)', {'regular'}),
    ('log', r'(?:logs|[a-z0-9_-]+\.log)', {'regular', 'directory'}),
    ('data', r'(?:data|[a-z0-9_-]+\.(?:sqlite|sqlite3|db))', {'regular', 'directory'}),
)
CATEGORIES = frozenset({'unknown-excluded', 'changed-excluded', 'oversize-excluded',
                        'unavailable', 'symlink-excluded', 'special-excluded'}
                       | set(COMPONENTS.values()) | {p[0] for p in PATTERNS})
BASES = frozenset({'none', 'name-cap', 'type-only', 'identity-change', 'size-only',
                  'fixed-public-basename', 'tentative-name-pattern', 'metadata-unavailable'})
LIMITS = 'not atomic; invocation-local IDs; tentative categories never authorize source eligibility'


def categorize(name, kind):
    if len(os.fsencode(name)) > MAX_NAME_BYTES:
        return 'unknown-excluded', 'name-cap'
    if kind == 'symlink':
        return 'symlink-excluded', 'type-only'
    # Conservative ambiguity guard; this is not a content/privacy detector.
    if re.search(r'(?i)(patient|credential|password|secret|token|auth|medical|dicom)', name):
        return 'unknown-excluded', 'none'
    if kind == 'regular' and name in COMPONENTS:
        return COMPONENTS[name], 'fixed-public-basename'
    matches = [category for category, pattern, kinds in PATTERNS
               if kind in kinds and re.fullmatch(pattern, name)]
    if len(matches) == 1:
        return matches[0], 'tentative-name-pattern'
    return ('special-excluded', 'type-only') if kind == 'special' else ('unknown-excluded', 'none')


def open_root(base, relative):
    fd = os.open(base, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        for part in relative.split('/'):
            nxt = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
                          dir_fd=fd)
            os.close(fd)
            fd = nxt
        return fd
    except BaseException:
        os.close(fd)
        raise


def collect(base='/'):
    rows = []
    total = 0
    for number, root in enumerate(ROOTS, 1):
        row = {'component_id': number, 'status': 'unknown', 'scanned': 0,
               'known_excluded': 0, 'entries': []}
        fd = None
        try:
            fd = open_root(base, root)
            before = identity(os.fstat(fd))
            with os.scandir(fd) as entries:
                for index, entry in enumerate(entries):
                    if index >= PER_ROOT or total >= TOTAL:
                        row['status'] = 'capped'
                        break
                    total += 1
                    row['scanned'] += 1
                    if root + '/' + entry.name in KNOWN_PATHS:
                        row['known_excluded'] += 1
                        continue
                    try:
                        first = entry.stat(follow_symlinks=False)
                        second = os.stat(entry.name, dir_fd=fd, follow_symlinks=False)
                        mode = first.st_mode
                        kind = ('regular' if stat.S_ISREG(mode) else
                                'directory' if stat.S_ISDIR(mode) else
                                'symlink' if stat.S_ISLNK(mode) else 'special')
                        category, basis = categorize(entry.name, kind)
                        if identity(first) != identity(second):
                            category, basis = 'changed-excluded', 'identity-change'
                            row['status'] = 'changed'
                        elif kind == 'regular' and first.st_size > MAX_FILE:
                            category, basis = 'oversize-excluded', 'size-only'
                        row['entries'].append({'opaque_id': len(row['entries']) + 1,
                                               'kind': kind, 'category': category, 'basis': basis})
                    except TimeoutError:
                        raise
                    except OSError:
                        row['status'] = 'unavailable'
                        row['entries'].append({'opaque_id': len(row['entries']) + 1,
                                               'kind': 'unknown', 'category': 'unavailable',
                                               'basis': 'metadata-unavailable'})
                else:
                    if row['status'] == 'unknown':
                        row['status'] = 'complete'
            if before != identity(os.fstat(fd)):
                row['status'] = 'changed'
        except TimeoutError:
            raise
        except OSError:
            row['status'] = 'unavailable'
        finally:
            if fd is not None:
                os.close(fd)
        rows.append(row)
    return {'observed_utc': datetime.datetime.now(datetime.UTC).isoformat(),
            'evidence_class': 'shallow-metadata-no-content', 'roots': rows,
            'limits': LIMITS}


def deadline(_signum, _frame):
    raise TimeoutError('metadata deadline')


def main():
    signal.signal(signal.SIGALRM, deadline)
    signal.alarm(10)
    try:
        output = json.dumps(collect(), separators=(',', ':')).encode()
        if len(output) > MAX_OUTPUT:
            raise ValueError('output cap')
        os.write(1, output + b'\n')
    except (TimeoutError, ValueError):
        os.write(1, b'{"status":"failed-no-replay"}\n')
        return 1
    finally:
        signal.alarm(0)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
