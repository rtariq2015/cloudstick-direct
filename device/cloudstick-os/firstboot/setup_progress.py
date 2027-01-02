"""Public first-boot phases only. A phase never authorizes setup or proves success."""
import json
import os
import re
import stat
import subprocess
import tempfile
from pathlib import Path

import card_completion

STATUS = Path('/var/lib/cs-direct-firstboot-status/status.json')
BOOT = Path('/proc/sys/kernel/random/boot_id')
STARTUP = Path('/run/cloudstick-startup.json')
MESSAGES = {
    'connecting': 'Checking Internet access. Use Wi-Fi sign-in if this network requires it.',
    'offline': 'Setup has not started. Connect to the Internet and restart from the desktop.',
    'checking': 'Checking the prepared card before installation.',
    'updater-timeout': 'System updates are still busy. Installation has not started. Once updates finish, restart from the desktop.',
    'packages': 'Step 1 of 3 · Installing the base software.',
    'commissioning': 'Step 2 of 3 · Preparing storage, local services and backup software.',
    'account-runtime': 'Step 3 of 3 · Installing account tools and USB monitoring.',
    'ssh-error': 'Setup stopped while starting remote login (SSH). Keep this card intact for recovery.',
    'ssh-unconfirmed': 'Setup stopped. Remote login (SSH) may still be on. Check it on this Pi before continuing.',
    'package-busy': 'System updates stayed busy. Setup stopped. Preserve the card for recovery.',
    'package-error': 'Package installation failed. Preserve the card. Do not replay setup.',
    'waiting-packages': 'Waiting for the system updater to finish. Setup will continue automatically.',
    'recovery-required': 'Setup stopped. Keep the card intact. Do not restart or repeat setup.',
    'check': 'Setup could not be confirmed. Keep the card intact and check the installer.',
}


INSTALL_STEPS = ('packages', 'commissioning', 'account-runtime')
for step in INSTALL_STEPS:
    MESSAGES[step] += ' Do not restart during setup.'
    MESSAGES['interrupted-' + step] = (
        'Setup was interrupted after ' + MESSAGES[step].split(' · ')[0].lower()
        + ' began. Keep this card for recovery. Do not restart or repeat setup.'
    )


SITE_FILE = Path('/var/lib/cloudstick-public-status/website-address')
LABEL = r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?'
SITE_URL = re.compile(rf'https://{LABEL}\.{LABEL}\.ts\.net')


def website_address():
    """Last password-protected address confirmed on this Pi. Never a live probe."""
    try:
        for parent in SITE_FILE.parents:
            info = parent.lstat()
            if not stat.S_ISDIR(info.st_mode) or info.st_uid or info.st_mode & 0o022:
                return ''
        fd = os.open(SITE_FILE, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, 'rb') as stream:
            info = os.fstat(fd)
            if (not stat.S_ISREG(info.st_mode) or info.st_uid or info.st_mode & 0o022
                    or info.st_nlink != 1 or info.st_size > 160):
                return ''
            url = stream.read(161).decode('ascii')
            return url if SITE_URL.fullmatch(url) else ''
    except (OSError, UnicodeError):
        return ''


def command(argv):
    try:
        return subprocess.run(argv, check=True, text=True, capture_output=True,
                              stdin=subprocess.DEVNULL, timeout=3,
                              env={'PATH': '/usr/bin:/bin', 'LC_ALL': 'C'}).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ''


def installation(receipt):
    """Use the exact account gate for the panel and Home, including recovery warnings."""
    version = command(['/usr/bin/dpkg-query', '-W', '-f=${Version}', 'cloudstick-installer'])
    evidence = card_completion.installation_receipt(version)
    stage = card_completion.first_boot_status(evidence, command)
    if stage == 'locally-installed':
        return 'ready'
    # A valid receipt may already exist while remote login cleanup is running.
    if stage in ('account-runtime', 'package-busy', 'package-error', 'ssh-error', 'ssh-unconfirmed'):
        return stage
    if receipt.exists():
        return 'recovery-required'
    if not STATUS.exists():
        return preliminary(stage)
    if stage in INSTALL_STEPS or stage == 'waiting-packages':
        return stage
    if stage == 'recovery-required':
        # Keep the last known step, but never represent it as active.
        last = hint(STATUS)
        return 'interrupted-' + last if last in INSTALL_STEPS else stage
    return 'check'


def committed(receipt):
    return installation(receipt) == 'ready'


def hint(path):
    try:
        with path.open('rb') as stream:
            data = json.loads(stream.read(513))
        if (not isinstance(data, dict) or data.get('schema') != 1
                or data.get('boot') != BOOT.read_text().strip()):
            return 'check'
        return data.get('phase') if isinstance(data.get('phase'), str) else 'check'
    except (OSError, ValueError, RecursionError):
        return 'check'


PREPARED = Path.home() / '.cloudstick-prepared'


def preparation_id(unit):
    boot = BOOT.read_text().strip()
    info = unit.lstat()
    if (not re.fullmatch(r'[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}', boot)
            or not stat.S_ISREG(info.st_mode) or info.st_uid or info.st_mode & 0o022):
        raise ValueError
    return f'{boot} {info.st_dev} {info.st_ino} {info.st_ctime_ns}'.encode('ascii')


def remember_preparation(unit):
    """Only after successful preparation. Never persist automatic restart consent."""
    try:
        with tempfile.NamedTemporaryFile(dir=PREPARED.parent, delete=False) as temp:
            try:
                temp.write(preparation_id(unit))
                temp.flush()
                os.replace(temp.name, PREPARED)
            finally:
                Path(temp.name).unlink(missing_ok=True)
        return True
    except (OSError, ValueError):
        return False


def restart_available(unit):
    """A pending status alone can also mean a failed status query after reboot."""
    try:
        with os.fdopen(os.open(PREPARED, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), 'rb') as stream:
            info = os.fstat(stream.fileno())
            if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid()
                    or info.st_mode & 0o077 or stream.read(256) != preparation_id(unit)):
                return False
        state = command(['/usr/bin/systemctl', 'show', '--no-pager',
                         '--property=ActiveState,Result', unit.name])
        return (sorted(state.splitlines()) == ['ActiveState=inactive', 'Result=success']
                and not STARTUP.exists() and not STATUS.exists())
    except (OSError, ValueError):
        return False


def preliminary(stage):
    if not STARTUP.exists():
        # A freshly prepared card needs its first restart before the unit loads.
        return 'pending' if stage == 'unavailable' else ('checking' if stage == 'waiting' else 'check')
    name = hint(STARTUP)
    if name in ('offline', 'updater-timeout'):
        return name
    if stage == 'waiting' and name in ('checking', 'connecting', 'waiting-packages'):
        return name
    return 'check'


def guide(stage):
    """Only a local completion receipt fills all three installation segments."""
    if stage == 'new':
        return 'Storage and passwords', 0
    if stage == 'ready':
        return 'Connect accounts', 3
    if stage in INSTALL_STEPS:
        index = INSTALL_STEPS.index(stage)
        return ('Installing software', 'Preparing storage', 'Finishing setup')[index], index
    if stage in ('checking', 'pending', 'connecting', 'waiting-packages'):
        return 'Checking startup', 0
    return 'Setup needs attention', 0
