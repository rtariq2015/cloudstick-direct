"""Read-only proof of a host eject for a supervised CloudStick update."""
import fcntl
import os
import re
import stat
from contextlib import contextmanager
from pathlib import Path

from release import need

SYS = Path('/sys')
TICKET = Path('/run/cloudstick-usb-watch/handoff')
CAPTURED = Path('/run/cloudstick-backup/captured')


def ejected():
    """Identify the actual empty medium. An unmount or suspended bus is insufficient."""
    port, = (SYS / 'class/udc').iterdir()
    dev = (port / 'device').resolve(strict=True)
    need(re.fullmatch(r'[a-f0-9]+\.usb', dev.name) and dev.name == port.name)
    need(port.resolve(strict=True).is_relative_to(dev))
    need((dev / 'driver').resolve(strict=True).name == 'dwc2')
    need((port / 'function').read_text().strip() == 'g_mass_storage')
    params = SYS / 'module/g_mass_storage/parameters'
    for name, expected in [('file', '/piusb.img'), ('removable', 'Y'), ('ro', 'N')]:
        need((params / name).read_text().strip() == expected)
    lun, = dev.glob('gadget*/lun*')
    need(lun.name == 'lun0' and lun.resolve(strict=True).is_relative_to(dev))
    instance = lun.stat()
    need((lun / 'ro').read_text().strip() == '0')
    need((port / 'state').read_text().strip() == 'configured')
    # DWC2 may still say configured during suspend. Use the monitor's checks.
    registers = (SYS / 'kernel/debug/usb' / dev.name / 'state').read_text()
    match = re.search(r'\bDSTS=0x([0-9a-fA-F]{8})\b', registers)
    need(match and not int(match[1], 16) & 9)
    need((lun / 'file').read_bytes() == b'')
    need(os.path.samestat(instance, lun.stat()))
    return dev.name, instance.st_ino


def trusted_ticket(info):
    return info.st_uid == 0 and not info.st_mode & 0o022


@contextmanager
def capture(expected, *, preliminary=False):
    """Exclude monitor reload until systemd stops the watcher and the gadget.

    Enter only after the worker's pause reply or for a brief preliminary check.
    Neither marker alone is sufficient. The watcher's runtime directory goes
    away during shutdown, so the final medium check uses sysfs directly.
    """
    parent = TICKET.parent.lstat()
    need(stat.S_ISDIR(parent.st_mode) and trusted_ticket(parent))
    fd = os.open(TICKET, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as handle:
        info = os.fstat(fd)
        need(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and trusted_ticket(info))
        mode = fcntl.LOCK_SH if preliminary else fcntl.LOCK_EX
        fcntl.flock(fd, mode | fcntl.LOCK_NB)
        ticket = handle.read(96).decode('ascii')
        need(re.fullmatch(str(expected[1]) + '-[0-9a-f]{32}', ticket))
        need(os.readlink(CAPTURED) == ticket)
        need(ejected() == expected and os.path.samestat(info, TICKET.lstat()))
        yield ticket
