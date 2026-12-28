"""Pi desktop tools. Only explicit user requests can trigger discovery."""
import os
import stat
import subprocess
from pathlib import Path

import desktop_wifi

GIB = 1024**3
RESERVE = 10 * GIB + GIB // 4
SIZES = (8, 16, 24, 32)
SCAN_OK = 'Scan requested. NetworkManager handles saved networks.'
SCAN_ERROR = 'Scan unavailable. Check the desktop Wi-Fi menu.'


def capacity(setup, root=Path('/')):
    """Observe free bytes and file metadata only. Never open the drive."""
    try:
        fs = os.statvfs(root)
        if fs.f_flag & os.ST_RDONLY:
            return None
        free = fs.f_frsize * fs.f_bavail
        try:
            image = (root / 'piusb.img').lstat()
        except FileNotFoundError:
            return (free, 0) if setup == 'new' else None
        if (setup == 'ready' and stat.S_ISREG(image.st_mode) and image.st_nlink == 1
                and image.st_dev == root.stat().st_dev and image.st_uid == 0
                and not image.st_mode & 0o022 and image.st_size in {size * GIB for size in SIZES}):
            return free, image.st_size
    except OSError:
        pass
    return None


def estimate(snapshot, target):
    """Full allocation plus a safety copy. Space alone never proves file fit."""
    if not snapshot:
        return 'Unavailable', '—', 'Waiting for confirmed SD storage information.'
    free, current = snapshot
    if type(target) is not int or target not in SIZES or type(free) is not int or free < 0:
        raise ValueError('Invalid estimate')
    remaining = free - RESERVE - current - target * GIB
    available = f'{free / GIB:.2f} GiB'
    if target * GIB == current:
        return available, 'No change', 'This is the current drive size.'
    required = f'{(free - remaining) / GIB:.2f} GiB'
    if remaining < 0:
        short = (-remaining * 100 + GIB - 1) // GIB
        return available, required, f'Needs {short / 100:.2f} GiB more free space.'
    note = ' File fit still needs checking.' if current else ''
    return available, required, f'{remaining / GIB:.2f} GiB left after reserve.' + note


def retry_scan(read=desktop_wifi.read_nm):
    """Never raise the radio, select a profile, or override a disconnect."""
    try:
        if read('radio', 'wifi') != 'enabled':
            return 'Check that Wi-Fi is enabled in the desktop menu.'
        lines = read('-g', 'GENERAL.STATE,GENERAL.AUTOCONNECT',
                     'device', 'show', 'wlan0').splitlines()
        if len(lines) != 2 or lines[0].partition(' ')[0] != '30' or lines[1] != 'yes':
            return 'No scan requested. Check connection and automatic Wi-Fi settings.'
        read('device', 'wifi', 'rescan', 'ifname', 'wlan0')
        return SCAN_OK
    except (OSError, subprocess.SubprocessError, UnicodeError):
        return SCAN_ERROR


def guidance(wifi, internet):
    if wifi == 'Disconnected':
        return 'Waiting for saved Wi-Fi. Retry a scan or select a network on the desktop.'
    if wifi != 'Connected':
        return 'Check Wi-Fi in the desktop menu. No changes made.'
    if internet == 'Sign-in needed':
        return 'Open guest sign-in to review the network terms.'
    if internet == 'Internet available':
        return 'NetworkManager reports internet access.'
    return 'Wi-Fi is connected. Check internet access or open guest sign-in.'
