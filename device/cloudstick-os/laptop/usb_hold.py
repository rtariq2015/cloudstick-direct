#!/usr/bin/python3 -ISB
"""Keep one verified Linux SCSI disk open while the desktop calls UDisks.

The descriptor never leaves this process. No disk bytes, commands, mounts,
account changes or writes. The only reply is a fixed readiness signal.
"""
import fcntl
import json
import os
import pwd
import re
import signal
import stat
import struct
import sys
from pathlib import Path

CONFIG = Path('/usr/share/cloudstick-link-eject/drive.json')
BLKGETDISKSEQ = 0x80081280  # Linux _IOR(0x12, 128, __u64) on supported laptops.


def require(ok):
    if not ok:
        raise ValueError


def validate(path, seq, data):
    require(re.fullmatch(r'/dev/sd[a-z]{1,3}', path) and re.fullmatch(r'[1-9][0-9]{0,19}', seq))
    require(re.fullmatch(r'[0-9A-F]{4}-[0-9A-F]{4}', data['uuid']) and data['uuid'] != '0000-0000')
    require(type(data['bytes']) is int and data['bytes'] > 0)
    dev = Path(path).lstat()
    require(stat.S_ISBLK(dev.st_mode) and dev.st_uid == 0)
    ident = f'{os.major(dev.st_rdev)}:{os.minor(dev.st_rdev)}'
    base = Path('/sys/class/block') / Path(path).name
    require(not (base / 'partition').exists() and not any((base / 'holders').iterdir()))
    require((base / 'device/driver').resolve().name == 'sd')
    fields = {'dev': ident, 'diskseq': seq, 'device/model': 'File-Stor Gadget',
              'device/type': '0', 'device/vendor': 'Linux', 'removable': '1', 'ro': '0'}
    require(all((base / field).read_text().strip() == value for field, value in fields.items()))
    require(int((base / 'size').read_text()) * 512 == data['bytes'])
    record = Path('/run/udev/data') / ('b' + ident)
    info = record.lstat()
    require(stat.S_ISREG(info.st_mode) and info.st_uid == 0 and not info.st_mode & 0o022)
    properties = set(record.read_text().splitlines())
    require({'E:ID_BUS=usb', 'E:ID_FS_USAGE=filesystem', 'E:ID_FS_TYPE=vfat',
             'E:ID_FS_LABEL=CLOUDSTICK', 'E:ID_FS_UUID=' + data['uuid']} <= properties)
    return dev.st_rdev


def hold(path, seq, data):
    number = validate(path, seq, data)
    # An open sd block device retains the gendisk and SCSI disk index even
    # on unplug. A replacement cannot take over this sd name while held.
    fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        st = os.fstat(fd)
        require(stat.S_ISBLK(st.st_mode) and st.st_rdev == number)
        generation, = struct.unpack('=Q', fcntl.ioctl(fd, BLKGETDISKSEQ, bytes(8)))
        require(str(generation) == seq and validate(path, seq, data) == number)
        os.write(1, b'P')
        os.read(0, 1)  # EOF when Link completes, exits or crashes.
    finally:
        os.close(fd)


def main():
    require(os.getuid() == os.geteuid() == 0 and sys.flags.isolated and sys.flags.no_site)
    require(len(sys.argv) == 3)
    uid = int(os.environ['PKEXEC_UID'])
    os.environ.clear()
    os.chdir('/')
    signal.alarm(90)
    require(uid > 0 and CONFIG.resolve() == CONFIG)
    with CONFIG.open('rb') as stream:
        st = os.fstat(stream.fileno())
        require(st.st_uid == 0 and not st.st_mode & 0o022 and stat.S_ISREG(st.st_mode) and st.st_size <= 1024)
        fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        data = json.load(stream)
        require(pwd.getpwuid(uid).pw_name == data['user'])
        hold(sys.argv[1], sys.argv[2], data)


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError, TypeError, KeyError, OverflowError):
        raise SystemExit(1) from None
