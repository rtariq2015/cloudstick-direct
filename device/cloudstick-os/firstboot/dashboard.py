"""Local observations for the desktop image. No probes or account queries."""
import fcntl
import ipaddress
import json
import os
import re
import stat
import subprocess
import time
from datetime import UTC, datetime
from pathlib import Path

import desktop_wifi
import recovery_tools
import setup_progress
import wizard
from home import cloudstick_status, readings

RECEIPT = Path('/var/lib/cloudstick-public-status/installation.json')
UNIT = Path('/etc/systemd/system/cloudstick-sd-finalize.service')
STATES = {'active': 'Running', 'inactive': 'Stopped', 'failed': 'Failed',
          'masked': 'Disabled', 'activating': 'Starting', 'not-installed': 'Not installed'}


def rename(name, path=wizard.CONFIG):
    with path.with_suffix('.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if path.is_symlink():
            raise ValueError
        state = wizard.read(path)
        if not state['finished']:
            raise ValueError
        state.update(name=name.strip(), revision=state['revision'] + 1)
        wizard.save(state, path)
        return state['name']


def installation(receipt=RECEIPT, unit=UNIT):
    try:
        if receipt.exists() or unit.exists() or setup_progress.STATUS.exists():
            return setup_progress.installation(receipt)
        return 'new'
    except (OSError, ValueError):
        return 'check'


def storage():
    try:
        fd = os.open('/mnt/cloudstick_ro', os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            info = os.fstatvfs(fd)
            if info.f_flag & os.ST_RDONLY and readings.readonly_mount():
                scale = info.f_frsize / 2**30
                return f'{info.f_bavail * scale:.1f} GiB free of {info.f_blocks * scale:.1f} GiB'
        finally:
            os.close(fd)
    except OSError:
        pass
    return 'Unavailable'


ACTIVITY = Path('/run/cloudstick-backup/activity.json')
PHASES = {'uploading': 'Uploading', 'checking': 'Checking cloud copy', 'archiving': 'Saving history',
          'verified': 'Last transfer verified', 'retry': 'Retry scheduled', 'damaged': 'Check backup storage',
          'eject': 'Waiting for safe eject',
          'conflict': 'Check Filen conflict',
          'idle': 'Monitoring USB', 'unavailable': 'Source unavailable'}


def activity(service, boot, path=ACTIVITY):
    unknown = {'activity': 'No recent reading', 'versions': 'Unknown', 'queue': 'Unknown'}
    if service != 'Running' or not boot:
        return unknown
    try:
        with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), 'rb') as stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid() or info.st_size > 1024:
                return unknown
            data = json.loads(stream.read(1025))
        if data['boot'] != str(boot) or type(data['tick']) is not int or not 0 <= time.monotonic() - data['tick'] <= 90:
            return unknown
        waiting, pending, verified, blocked = (data[k] for k in
            ('waiting', 'pending_versions', 'verified_versions', 'blocked'))
        if any(type(n) is not int or not 0 <= n < 10**9 for n in (waiting, pending, verified, blocked)):
            return unknown
        damaged = data.get('damaged', 0)
        exhausted = data.get('repair_exhausted', 0)
        if (type(damaged) is not int or type(exhausted) is not int
                or not 0 <= exhausted <= damaged <= min(pending, blocked)):
            return unknown
        retained = data.get('unindexed', 0)
        if type(retained) is not int or not 0 <= retained < 10**9:
            return unknown
        if damaged or retained:
            summary = [f'{pending} pending']
            if damaged:
                summary.extend([f'{damaged} damaged', f'{exhausted} out of retries'])
            if retained:
                summary.append(f'{retained} retained for review')
            return {'activity': 'Check backup storage', 'versions': str(verified),
                    'queue': ' · '.join(summary)}
        phase = PHASES[data['stage']]
        if data['stage'] == 'idle':
            if blocked:
                phase = 'Check skipped files'
            elif pending:
                phase = 'Transfer pending'
            elif waiting:
                phase = 'Waiting for stable files'
        if data['unavailable']:
            phase = 'Source unavailable'
        return {'activity': phase, 'versions': str(verified),
                'queue': f'{waiting} waiting · {pending} pending · {blocked} skipped'}
    except (OSError, KeyError, ValueError, TypeError, RecursionError):
        return unknown


def connection_details(wifi):
    """Read local network metadata and only the public SSH host fingerprint."""
    address = 'Unavailable'
    fingerprint = 'Unavailable'
    if wifi == 'Connected':
        try:
            result = subprocess.run(
                ['/usr/sbin/ip', '-4', '-o', 'address', 'show', 'dev', 'wlan0', 'scope', 'global'],
                capture_output=True, text=True, timeout=2, check=True)
            for line in result.stdout.splitlines():
                parts = line.split()
                if len(parts) >= 4 and parts[1:3] == ['wlan0', 'inet']:
                    address = str(ipaddress.IPv4Interface(parts[3]).ip)
                    break
        except (OSError, ValueError, subprocess.SubprocessError):
            pass
    try:
        result = subprocess.run(
            ['/usr/bin/ssh-keygen', '-E', 'sha256', '-lf', '/etc/ssh/ssh_host_ed25519_key.pub'],
            capture_output=True, text=True, timeout=2, check=True, stdin=subprocess.DEVNULL)
        parts = result.stdout.split()
        if (len(parts) >= 3 and parts[0] == '256' and parts[-1] == '(ED25519)'
                and re.fullmatch(r'SHA256:[A-Za-z0-9+/]{43}', parts[1])):
            fingerprint = parts[1]
    except (OSError, UnicodeError, subprocess.SubprocessError):
        pass
    return address, fingerprint


def ssh_enabled():
    try:
        result = subprocess.run(['/usr/bin/systemctl', 'is-enabled', 'ssh.service'],
                                capture_output=True, text=True, timeout=2, check=False)
        return {'enabled': 'On', 'disabled': 'Off'}.get(result.stdout.strip(), 'Unknown')
    except (OSError, subprocess.SubprocessError, UnicodeError):
        return 'Unknown'


def change_ssh(enable):
    """Request desktop administrator authorization for one fixed service action."""
    if type(enable) is not bool:
        raise ValueError
    try:
        subprocess.run(['/usr/bin/pkexec', '--disable-internal-agent', '/usr/bin/systemctl',
                        'enable' if enable else 'disable', '--now', 'ssh.service'],
                       check=True, timeout=120, stdin=subprocess.DEVNULL, capture_output=True)
        state = subprocess.run(['/usr/bin/systemctl', 'is-active', 'ssh.service'],
                               capture_output=True, text=True, timeout=3, check=False)
        return (state.stdout.strip() == ('active' if enable else 'inactive')
                and ssh_enabled() == ('On' if enable else 'Off'))
    except (OSError, subprocess.SubprocessError, UnicodeError):
        return False


def remote_address():
    # An interface address is not proof that a laptop can reach this Pi.
    from link_state import interfaces
    try:
        return next((ip for ip, dev in interfaces().items() if dev == 'tailscale0'), 'Unavailable')
    except (ValueError, TypeError, OSError, subprocess.SubprocessError):
        return 'Unavailable'


def measure(*, connection_info=True):
    boot = cloudstick_status.boot_id()
    snapshot = {}
    services = readings.service_status(snapshot=snapshot)
    mount = readings.readonly_mount()
    space = storage() if mount else 'Unavailable'
    wifi = internet = ssh = 'Unknown'
    try:
        devices = desktop_wifi.read_nm('-t', '-f', 'TYPE,STATE', 'device', 'status').splitlines()
        if 'wifi:connected' in devices:
            wifi = 'Connected'
            state = desktop_wifi.read_nm('-t', '-f', 'CONNECTIVITY', 'general')
            internet = {'full': 'Internet available', 'portal': 'Sign-in needed',
                        'limited': 'Limited access', 'none': 'Offline'}.get(state, 'Unconfirmed')
        elif 'wifi:disconnected' in devices:
            wifi = 'Disconnected'
            internet = 'Wi-Fi offline'
    except (OSError, subprocess.SubprocessError, UnicodeError):
        pass
    ssh = STATES.get(services.get('ssh.service'), 'Unknown')
    result = readings.guardian_result(snapshot, require_observer=connection_info)
    # Only Home's Connection details view uses the local key and addresses.
    details = {}
    if connection_info:
        address, fingerprint = connection_details(wifi)
        details.update(ssh_startup=ssh_enabled(), address=address, remote=remote_address(),
                       fingerprint=fingerprint)
    if not boot or boot != cloudstick_status.boot_id():
        return {}
    fields = cloudstick_status.project(services, datetime.now(UTC), same_boot=True,
                                      monitor_active=None, port=None, mount=mount)['fields']
    data = {key: STATES.get(fields[key]['value'], 'Unknown')
            for key in ('website', 'guardian', 'filen_service', 'tailscale_service')}
    data.update(activity(data['filen_service'], boot))
    setup = installation()
    data["public_address"] = setup_progress.website_address() if setup == "ready" else ""
    return dict(data, **details, guardian_result=result,
                capacity=recovery_tools.capacity(setup), wifi=wifi, internet=internet, ssh=ssh, space=space,
                drive={True: 'Read-only', False: 'Check drive'}.get(mount, 'Unconfirmed'),
                watcher=STATES.get(services.get('cloudstick-usb-watch.service'), 'Unknown'),
                setup=setup)


def headline(data, finished):
    if data.get('setup') in ('ssh-unconfirmed', 'ssh-error'):
        return 'Check remote login', setup_progress.MESSAGES[data['setup']]
    if finished is None:
        return 'Check setup', 'Your saved preferences could not be read.'
    if not finished or data.get('setup') == 'new':
        return 'Finish setup', 'Open setup to prepare this Pi and link accounts.'
    if not data:
        return 'Checking this Pi', 'Waiting for fresh status readings.'
    stage = data.get('setup')
    if stage == 'pending':
        return 'Checking startup', 'Keep power and Wi-Fi on. Open setup for restart guidance.'
    if stage in setup_progress.MESSAGES:
        stopped = stage.startswith('interrupted-') or stage in ('check', 'recovery-required', 'package-error', 'package-busy', 'ssh-error', 'ssh-unconfirmed', 'updater-timeout', 'offline')
        return ('Check setup' if stopped else 'Installing CloudStick'), setup_progress.MESSAGES[stage]
    if data.get('setup') != 'ready':
        return 'Check setup', 'Open setup to check installation progress.'
    if data.get('internet') == 'Sign-in needed':
        return 'Sign in to Wi-Fi', 'Open Wi-Fi to accept the network terms.'
    if data.get('wifi') == 'Disconnected':
        return 'Wi-Fi disconnected', 'Select Wi-Fi from the desktop menu.'
    if data.get('filen_service') == 'Failed':
        return 'Backup needs attention', 'Open backup details to check the services.'
    if data.get('drive') != 'Read-only':
        return 'Check USB drive', 'Open Backup details to check the drive and USB monitor.'
    if data.get('filen_service') in ('Stopped', 'Disabled'):
        return 'Backup is off', 'Open Accounts to review Filen and start backup.'
    if data.get('filen_service') == 'Not installed':
        return 'Local storage only', 'Filen backup is not installed on this Pi.'
    if data.get('activity') == 'Waiting for safe eject':
        return 'Waiting for safe eject', 'Finish copying and eject CloudStick on your computer. Leave the cable connected.'
    if data.get('activity') == 'Check Filen conflict':
        return 'Check Filen conflict', 'A different file already exists. Your new copy is saved on this Pi.'
    if data.get('activity') == 'Waiting for stable files':
        return 'Waiting for files to settle', 'Allow at least 5 minutes after the last change. Leave USB connected.'
    if data.get('activity') == 'Retry scheduled':
        return 'Backup will retry', 'The pending copy is saved. Check Wi-Fi and leave power on.'
    if data.get('activity') not in (None, 'No recent reading'):
        return data['activity'], data['queue']
    return 'Backup source available', 'Open backup details to check service status.'
