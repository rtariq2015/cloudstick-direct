"""Public vocabulary for the paired dashboard. No network identifiers or command output."""
import json
import os
import stat
import subprocess
from pathlib import Path

EVENTS = {
    'watching': 'Wi-Fi monitoring started',
    'lost': 'Wi-Fi disconnected. Waiting for automatic reconnection.',
    'scan': 'Guardian asked for a new Wi-Fi scan.',
    'scan_failed': 'Guardian could not start a Wi-Fi scan.',
    'waiting': 'Wi-Fi is still down. Checking whether a restart is safe.',
    'drive': 'Restart paused. Safely eject CLOUDSTICK and finish USB activity.',
    'backup': 'Restart paused. Waiting for a safe backup checkpoint.',
    'update': 'Restart paused. Check the installer or update status.',
    'busy': 'Restart paused. Another task is running or unavailable.',
    'blocked': 'Restart paused. Safety checks could not be confirmed.',
    'disabled': 'Automatic recovery paused. Check Wi-Fi and auto-connect.',
    'unknown': 'Wi-Fi state could not be confirmed.',
    'changed': 'Connection changed during the safety check. Restart cancelled.',
    'manual': 'Restart requested from Link. Checking the drive and backups.',
    'automatic': 'Wi-Fi stayed disconnected. Requesting one safe restart.',
    'restart': 'Safety checks passed. Requesting the restart from Link.',
    'not_started': 'Restart cancelled before it started. Check the Pi and backup status.',
    'uncertain': 'Restart unconfirmed. Backups may be on hold. Check the Pi before retrying.',
    'boot': 'The Pi started after a restart request.',
    'locked': 'Another automatic restart is blocked until Wi-Fi stays connected.',
    'restored': 'Wi-Fi connected again.',
    'armed': 'Wi-Fi is stable. Automatic recovery is ready.',
}
PUBLIC = Path('/var/lib/cloudstick-wifi/events.json')
LIMIT = 256


def valid(rows):
    return (type(rows) is list and len(rows) <= LIMIT and all(
        type(row) is list and len(row) == 2 and type(row[0]) is int and 0 < row[0] < 10**11
        and type(row[1]) is str and row[1] in EVENTS for row in rows))


def recent():
    """Only a valid, readable log can report zero events. None means unavailable."""
    try:
        fd = os.open(PUBLIC, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
        with os.fdopen(fd, 'rb') as stream:
            info = os.fstat(fd)
            if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_uid
                    or info.st_mode & 0o022 or info.st_size > 16384):
                return None
            rows = json.loads(stream.read(16385))
        return rows[-24:] if valid(rows) else None
    except (OSError, TypeError, ValueError, RecursionError):
        return None


UNIT = Path('/usr/lib/systemd/system/cloudstick-restart-pi.service')
ENGINE = Path('/usr/lib/cloudstick-recovery/wifi_recovery.py')
HOLD = Path('/run/cloudstick-radio-shutdown')


def restart_capability():
    """Check the installed manual service, even before the first timer tick."""
    try:
        if os.path.lexists(HOLD):
            return 'held'
        for path in (UNIT, ENGINE, ENGINE.with_name('restart_guard.py')):
            info = path.lstat()
            if (not stat.S_ISREG(info.st_mode) or info.st_uid or info.st_mode & 0o022
                    or path.resolve(strict=True) != path):
                return 'unavailable'
        reply = subprocess.run(
            ['/usr/bin/systemctl', 'show', UNIT.name, '--all',
             '--property=LoadState,FragmentPath,NeedDaemonReload,DropInPaths,ActiveState'],
            capture_output=True, check=True, timeout=3, text=True,
            env={'LC_ALL': 'C', 'PATH': '/usr/bin:/bin', 'SYSTEMD_PAGER': 'cat'})
        fields = dict(line.split('=', 1) for line in reply.stdout.splitlines())
        if (fields['LoadState'] == 'loaded' and fields['NeedDaemonReload'] == 'no'
                and fields['DropInPaths'] == '' and fields['ActiveState'] == 'inactive'
                and Path(fields['FragmentPath']).resolve(strict=True) == UNIT):
            return 'guarded-v1'
    except (OSError, KeyError, ValueError, subprocess.SubprocessError):
        pass
    return 'unavailable'
