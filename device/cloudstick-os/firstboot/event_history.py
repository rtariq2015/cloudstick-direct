"""Bounded observations from Home, never raw logs. Times are device wall-clock seconds."""
import fcntl
import json
import os
import stat
import tempfile
import time
from pathlib import Path

SERVICES = ('Running', 'Stopped', 'Failed', 'Disabled', 'Starting', 'Not installed', 'Unknown')
ALLOWED = dict.fromkeys(('website', 'guardian_timer', 'watcher', 'filen_service', 'tailscale_service', 'ssh'), SERVICES)
ALLOWED.update({
    'collector': ('Checked', 'Unavailable'),
    'guardian_run': ('Checking', 'Passed', 'Failed', 'No completed run', 'Unknown'),
    'internet': ('Internet available', 'Sign-in needed', 'Limited access', 'Offline', 'Unconfirmed',
                 'Wi-Fi offline', 'Unknown'),
    'setup': ('ready', 'new', 'connecting', 'pending', 'checking', 'packages', 'commissioning',
              'account-runtime', 'recovery-required', 'check', 'package-error', 'offline',
              'ssh-error', 'ssh-unconfirmed', 'package-busy', 'waiting-packages', 'updater-timeout',
              'interrupted-packages', 'interrupted-commissioning', 'interrupted-account-runtime'),
    'home_revision': ('unconfirmed',),
    'home_outcome': ('unconfirmed', 'base', 'installed', 'restored', 'failed', 'interrupted', 'late', 'fallback'),
    'maintenance': ('home_current', 'home_held', 'pending', 'declined', 'running', 'unconfirmed',
                    'website_active', 'restart_skipped',
                    'scan_requested', 'scan_unavailable', 'scan_skipped', 'publisher_unconfigured',
                    'update_available', 'no_newer_update', 'update_already_queued', 'check_unconfirmed',
                    'available', 'current', 'expired', 'completed'),
    'pairing': ('Approved', 'Revoked', 'Paused', 'Resumed'),
    'wifi': ('Connected', 'Disconnected', 'Unknown'),
    'drive': ('Read-only', 'Check drive', 'Unconfirmed'),
    'activity': ('Uploading', 'Checking cloud copy', 'Saving history', 'Last transfer verified',
                 'Retry scheduled', 'Check backup storage', 'Monitoring USB', 'Source unavailable', 'No recent reading',
                 'Check skipped files', 'Transfer pending', 'Waiting for stable files',
                 'Waiting for safe eject', 'Check Filen conflict'),
    'home_update': ('queued', 'restore', 'late', 'interrupted', 'installed', 'restored', 'failed', 'fallback'),
    'upgrade': ('staged', 'trial', 'confirmed', 'recovered', 'rejected'),
    'desktop': ('opened', 'observation unavailable'),
})
LIMIT = 512
MAX_BYTES = 65536


def _valid(row):
    return (type(row) is list and len(row) == 3 and type(row[0]) is int and 0 < row[0] < 10**11
            and type(row[1]) is str and type(row[2]) is str
            and (row[2] in ALLOWED.get(row[1], ())
                 or (row[1] == 'home_revision' and 1 <= len(row[2]) <= 10 and row[2].isascii()
                     and row[2].isdecimal() and str(int(row[2])) == row[2] and int(row[2]) < 2**31)))


def _folder():
    folder = Path.home() / '.cloudstick-events'
    info = folder.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise PermissionError
    return folder


def _read(folder):
    fd = os.open(folder / 'history.json', os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
    with os.fdopen(fd, 'rb') as stream:
        info = os.fstat(fd)
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_nlink != 1
                or info.st_mode & 0o077 or info.st_size > MAX_BYTES):
            raise PermissionError
        rows = json.loads(stream.read(MAX_BYTES + 1))
    if type(rows) is not list or len(rows) > LIMIT or not all(map(_valid, rows)):
        raise ValueError
    return rows


def record(values):
    """Best effort. A full disk or damaged history must not block normal operation."""
    try:
        now = int(time.time())
        incoming = [[now, key, value] for key, value in values.items()]
        if not incoming or not all(map(_valid, incoming)):
            return False
        (Path.home() / '.cloudstick-events').mkdir(mode=0o700, exist_ok=True)
        folder = _folder()
        fd = os.open(folder, os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            try:
                rows = _read(folder)
            except FileNotFoundError:
                rows = []
            previous = {key: value for _, key, value in rows}
            fresh = [r for r in incoming if r[1] in ('desktop', 'upgrade', 'home_update')
                     or previous.get(r[1]) != r[2]]
            if 'collector' in values and 'collector' in previous:
                index = next(i for i in range(len(rows) - 1, -1, -1) if rows[i][1] == 'collector')
                last = rows[index][0]
                if previous['collector'] == values['collector'] and not 0 <= now - last < 900:
                    # Keep the first sample of every transition. Only the
                    # second, renewable sample of the same state can be replaced.
                    prior = next((rows[i][2] for i in range(index - 1, -1, -1)
                                  if rows[i][1] == 'collector'), None)
                    if prior == values['collector']:
                        rows.pop(index)
                    fresh.append([now, 'collector', values['collector']])
            if not fresh:
                return True
            raw = json.dumps((rows + fresh)[-LIMIT:], separators=(',', ':')).encode('ascii')
            with tempfile.NamedTemporaryFile(dir=folder, delete=False) as tmp:
                name = Path(tmp.name)
                try:
                    tmp.write(raw)
                    tmp.flush()
                    os.fsync(tmp.fileno())
                    os.replace(name, folder / 'history.json')
                    os.fsync(fd)
                finally:
                    name.unlink(missing_ok=True)
            return True
        finally:
            os.close(fd)
    except (OSError, ValueError, TypeError, RecursionError):
        return False


def observe(data):
    if not data:
        return record({'desktop': 'observation unavailable'})
    return record(filtered(data))


def filtered(data):
    result = {key: data[source] for key in ALLOWED
                   if (source := 'guardian' if key == 'guardian_timer' else key) in data
                   and data[source] in ALLOWED[key]}
    if 'setup' in data and 'setup' not in result:
        result['setup'] = 'check'
    return result


def recent():
    try:
        rows = _read(_folder())
    except FileNotFoundError:
        return {'history': 'no observations', 'events': []}
    except (OSError, ValueError, TypeError, RecursionError):
        return {'history': 'unavailable', 'events': []}
    return {'history': 'observed changes only, oldest first', 'time_unit': 'Unix seconds',
            'older_events_omitted': len(rows) > 24,
            'events': [{'time': t, 'component': key, 'state': state} for t, key, state in rows[-24:]]}


UPDATE = Path('/var/lib/cloudstick-public-status/updates.json')
MESSAGES = {
    'unconfigured': 'Device updates need a trusted publisher.',
    'checking': 'Checking for a signed update…',
    'current': 'No newer compatible release.',
    'waiting': 'Waiting for idle storage and a safe time to install.',
    'staged': 'Update verified and saved.',
    'trial': 'Installing. Keep the power on.',
    'confirmed': 'Device update installed. Reopen Home to see the new version.',
    'recovered': 'Previous software restored. Check diagnostics before retrying.',
    'rejected': 'Update could not be verified. No changes made.',
    'blocked': 'Installation checks failed. Keep this card for review.',
    'offline': 'Update check unavailable. The next check will retry.',
    'recovery-required': 'Recovery needs attention. Keep the card and power connected.',
}


def update_events(path=UPDATE):
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, 'rb') as f:
            st = os.fstat(fd)
            if not stat.S_ISREG(st.st_mode) or st.st_uid or st.st_mode & 0o022 or st.st_size > 16384:
                return []
            rows = json.loads(f.read(16385))
        if (type(rows) is list and len(rows) <= 128
                and all(type(r) is list and len(r) == 2 and type(r[0]) is int and 0 < r[0] < 10**11
                        and type(r[1]) is str and r[1] in MESSAGES for r in rows)):
            return rows
    except (OSError, ValueError, TypeError, RecursionError):
        pass
    return []


def recovery():
    try:
        import wifi_events
    except ImportError:
        return {}
    return {'wifi_recovery': wifi_events.recent(),
            'restart_pi': wifi_events.restart_capability()}


def summary():
    try:
        rows = _read(_folder())
        available = True
    except (OSError, ValueError, TypeError, RecursionError):
        rows = []
        available = False
    updates = update_events()
    latest = {}
    last = None
    for t, key, value in rows:
        if key == 'collector':
            last = t
            if latest.get(key, {}).get('state') == value:
                continue
        latest[key] = {'changed_at': t, 'state': value}
    issues = ('Failed', 'Retry scheduled', 'Check backup storage', 'Check skipped files', 'recovery-required',
              'package-error', 'Check Filen conflict', 'Source unavailable', 'Offline', 'Sign-in needed', 'Disconnected', 'unconfirmed',
              'interrupted', 'fallback', 'failed', 'late', 'home_held', 'Check drive', 'Unavailable')
    return {'time_unit': 'Unix seconds', 'history_available': available,
            'collector_seen_within_20_minutes': bool(last and 0 <= time.time() - last < 1200),
            'last_observed_changes': latest,
            'recent_problems': [row for row in rows if row[2] in issues][-12:],
            'device_update_history': updates[-12:],
            **recovery(),
            'scope': 'Sampled changes only. A scheduled timer or active process does not prove a successful backup.'}
