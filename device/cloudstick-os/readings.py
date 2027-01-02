"""Read-only service observations shared by Home, Guardian reporting and diagnostics."""
import json
import os
import stat
import subprocess
import time
from pathlib import Path

GUARDIAN = 'cloudstick-guardian.service'
OBSERVER = 'cloudstick-observe.service'
CHECKS = ('website', 'protection', 'clock', 'wifi', 'filen', 'tailscale', 'public')
WARNINGS = dict(zip(CHECKS, ('Check website', 'Check sign-in', 'Check clock', 'Check Wi-Fi',
                           'Check Filen', 'Check Tailscale', 'Check public site'), strict=True))
PROBE = Path('/var/lib/cloudstick-public-probe/status.json')
BOOT = Path('/proc/sys/kernel/random/boot_id')
DESKTOP = ('cloudstick-direct-ui.service', 'cloudstick-guardian.timer',
           'cloudstick-usb-watch.service', 'tailscaled.service', 'cloudstick-filen-usb.service')
RUNS = (GUARDIAN, OBSERVER, 'cloudstick-observe.timer')
PROPERTIES = 'Id,LoadState,ActiveState,Result,ExecMainStatus,ExecMainStartTimestampMonotonic,ExecMainExitTimestampMonotonic'


def unit_fields(units, capture=None):
    """One bounded, named query. An unknown, malformed or repeated reply is not a healthy unit."""
    args = ['/usr/bin/systemctl', 'show', '--property=' + PROPERTIES, *units]
    try:
        result = capture(args) if capture else subprocess.run(
            args, check=False, text=True, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=3)
        if result.returncode or len(result.stdout) > 32768:
            return {}
        records = {}
        for block in result.stdout.strip().split('\n\n'):
            fields = {}
            for line in block.splitlines():
                key, sep, value = line.partition('=')
                if not sep or key in fields:
                    return {}
                fields[key] = value
            unit = fields.get('Id')
            if unit == 'sshd.service' and 'ssh.service' in units:
                unit = 'ssh.service'
            if unit not in units:
                continue
            if unit in records:
                return {}
            records[unit] = fields
        return records
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return {}


def unit_state(fields):
    load, value = fields.get('LoadState'), fields.get('ActiveState')
    if load == 'loaded' and value in ('active', 'inactive', 'failed', 'activating',
                                      'deactivating', 'reloading', 'maintenance'):
        return value
    return {'not-found': 'not-installed', 'masked': 'masked'}.get(load, 'unknown')


def service_status(capture=None, *, snapshot=None):
    units = DESKTOP if snapshot is None else DESKTOP + RUNS + ('ssh.service',)
    records = unit_fields(units, capture)
    if snapshot is not None:
        snapshot.update(records)
    return {unit: unit_state(fields) for unit, fields in records.items()}


def probe_data():
    """The existing atomic Guardian probe is private to the unprivileged Pi user."""
    with os.fdopen(os.open(PROBE, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW), 'rb') as src:
        info = os.fstat(src.fileno())
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid() or info.st_nlink != 1
                or info.st_mode & 0o077 or info.st_size > 4096):
            return None
        data = json.loads(src.read(4097))
    if type(data) is dict and data.get('boot_id') == BOOT.read_text().strip():
        return data
    return None


def run_age(row, now):
    end = int(row['ExecMainExitTimestampMonotonic'])
    if not 0 < end <= now:
        raise ValueError
    return now - end


def guardian_result(records, *, require_observer=True):
    """Return only fixed labels. A successful process exit alone never means healthy."""
    try:
        now = time.monotonic_ns() // 1000
        if require_observer:
            observer = records.get(OBSERVER, {})
            if unit_state(records.get('cloudstick-observe.timer', {})) != 'active':
                return 'No recent report'
            state = unit_state(observer)
            if state == 'activating':
                return 'Checking'
            if state == 'failed':
                return 'Reporting failed'
            if (state != 'inactive' or observer.get('Result') != 'success'
                    or observer.get('ExecMainStatus') != '0'
                    or run_age(observer, now) > 300_000_000):
                return 'No recent report'
        row = records.get(GUARDIAN, {})
        state = unit_state(row)
        if state == 'activating':
            return 'Checking'
        if state == 'failed':
            return 'Failed'
        if state != 'inactive':
            return 'Unknown'
        if row.get('ExecMainExitTimestampMonotonic', '0') == '0':
            return 'No completed run'
        age = run_age(row, now)
        if age > 300_000_000:
            return 'No recent report'
        if row.get('Result') != 'success' or row.get('ExecMainStatus') != '0':
            return 'Failed'
        entry = probe_data()
        if entry is None:
            return 'Unknown'
        if 'checks' not in entry:
            return 'Run finished'
        checked = entry.get('checked_monotonic')
        start = int(row['ExecMainStartTimestampMonotonic'])
        if (type(checked) not in (int, float) or
                not 0 < start <= checked * 1_000_000 <= now - age or
                now - checked * 1_000_000 > 300_000_000):
            return 'No recent report'
        values = entry['checks']
        if type(values) is not dict or set(values) != set(CHECKS):
            return 'Unknown'
        for key in CHECKS:
            if values[key] == 'warn':
                return WARNINGS[key]
        for key in CHECKS:
            if values[key] != 'ok' and not (key == 'public' and values[key] == 'off'
                                            and entry.get('skipped') is True):
                return 'Unknown'
        if values['public'] == 'ok':
            if (entry.get('skipped') is not False or entry.get('http_code') != '401'
                    or entry.get('ok') is not True):
                return 'Unknown'
        elif entry.get('ok') is not False or entry.get('http_code') is not None:
            return 'Unknown'
        return 'Passed'
    except (OSError, ValueError, KeyError, TypeError, OverflowError, RecursionError):
        return 'Unknown'


def for_link(summary, capture):
    """Freshness comes from this boot, independent of the sparse disk history."""
    result = guardian_result(unit_fields(RUNS, capture))
    changes = dict(summary.get('last_observed_changes', {}))
    summary = dict(summary, last_observed_changes=changes)
    checked = (summary.get('history_available') is True
               and changes.get('collector', {}).get('state') == 'Checked')
    if not checked and result != 'Reporting failed':
        result = 'No recent report'
    summary['guardian_check'] = result
    # Older Link must not turn an out-of-date last change into a current success.
    previous = changes.get('guardian_run', {}).get('state')
    compatible = 'Failed' if result in WARNINGS.values() else result
    if previous != compatible:
        changes.pop('guardian_run', None)
    return summary


def readonly_mount(path=Path("/proc/self/mountinfo")):
    """Only a single read-only FAT mount at the exact source qualifies."""
    matches = []
    try:
        for line in path.read_bytes().splitlines():
            parts = line.split()
            if parts[4] == b"/mnt/cloudstick_ro":
                filesystem = parts[parts.index(b"-", 6) + 1]
                matches.append(filesystem == b"vfat" and b"ro" in parts[5].split(b","))
    except (OSError, IndexError, ValueError):
        return None
    return matches[0] if len(matches) == 1 else None
