"""Check an open USB view, including the kernel's current loop attachment."""

import ctypes
import fcntl
import os
import re
import stat
import struct
from contextlib import contextmanager
from pathlib import Path

from protection import AwaitEject, Deferred, MountGap

SOURCE = Path("/mnt/cloudstick_ro")
IMAGE = Path("/piusb.img")


# Linux UAPI <linux/stat.h>. The ordinary mountinfo ID can be recycled as
# soon as the old mount is removed. Ask about the directory we actually opened.
_AT_EMPTY_PATH = 0x1000
_STATX_MNT_ID_UNIQUE = 0x4000
_statx = getattr(ctypes.CDLL(None, use_errno=True), "statx", None)
if _statx is not None:
    _statx.argtypes = (ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_uint, ctypes.c_void_p)
    _statx.restype = ctypes.c_int


def mount_identity(fd):
    """Return the Linux 6.8+ lifetime ID. Never substitute a recycled number."""
    data = ctypes.create_string_buffer(256)
    if _statx is None or _statx(fd, b"", _AT_EMPTY_PATH, _STATX_MNT_ID_UNIQUE, data):
        raise Deferred("cannot identify USB mount")
    # statx.stx_mask starts at byte 0 and stx_mnt_id at byte 0x90.
    mask, identity = struct.unpack_from("=I140xQ", data)
    if not mask & _STATX_MNT_ID_UNIQUE or not identity:
        raise Deferred("unique USB mount ID unavailable")
    return identity


def validate(fd):
    rows = [line.split() for line in Path("/proc/self/mountinfo").read_text().splitlines()
            if line.split()[4] == str(SOURCE)]
    if not rows:
        raise MountGap("USB view not mounted")
    info = os.fstat(fd)
    if (SOURCE.resolve(strict=True) != SOURCE or not os.path.samestat(info, SOURCE.stat())
            or not os.fstatvfs(fd).f_flag & os.ST_RDONLY):
        raise Deferred("missing or writable source")
    if len(rows) != 1:
        raise Deferred("ambiguous mount")
    row, = rows
    fs, device = row[row.index("-") + 1:][:2]
    if (fs != "vfat" or row[3] != "/" or "ro" not in row[5].split(",")
            or not re.fullmatch(r"/dev/loop[0-9]+", device)
            or row[2] != f"{os.major(info.st_dev)}:{os.minor(info.st_dev)}"):
        raise Deferred("unexpected mount")
    loop = Path("/sys/dev/block") / row[2]
    image = IMAGE.lstat()
    if (not stat.S_ISREG(image.st_mode) or image.st_uid or image.st_mode & 0o022
            or image.st_nlink != 1 or (loop / "ro").read_text().strip() != "1"
            or (loop / "loop/backing_file").read_text().rstrip("\n") != str(IMAGE)
            or any((loop / "loop" / field).read_text().strip() != "0"
                   for field in ("offset", "sizelimit"))):
        raise Deferred("unexpected loop image")

    return mount_identity(fd)


CONTROLLERS = Path("/sys/class/udc")
TICKET = Path("/run/cloudstick-usb-watch/handoff")
RECEIPT = Path("/run/cloudstick-backup/captured")


def medium():
    """Read the kernel medium directly. Suspension and unplugging are not eject."""
    ports = list(CONTROLLERS.iterdir())
    if len(ports) != 1:
        raise Deferred("ambiguous USB controller")
    port = ports[0]
    device = (port / "device").resolve(strict=True)
    if (not re.fullmatch(r"[a-f0-9]+\.usb", device.name) or device.name != port.name
            or not port.resolve(strict=True).is_relative_to(device)
            or (device / "driver").resolve(strict=True).name != "dwc2"
            or (port / "function").read_text().strip() != "g_mass_storage"):
        raise Deferred("unexpected USB function")
    units = list(device.glob("gadget*/lun*"))
    if len(units) != 1 or units[0].name != "lun0" or not units[0].resolve(strict=True).is_relative_to(device):
        raise Deferred("unexpected USB unit")
    unit = units[0]
    instance = unit.stat().st_ino
    state = (port / "state").read_text().strip()
    contents = (unit / "file").read_bytes()
    if (unit.stat().st_ino != instance or contents not in (b"", os.fsencode(IMAGE) + b"\n")
            or state not in ("configured", "not attached", "suspended")):
        raise Deferred("USB transition")
    return (device.name, instance), bool(contents), state


class ReleasedView:
    """Admit only an unloaded LUN and a read-only view mounted after release."""

    def __init__(self):
        self.ticket = self.before = self.current = None
        self.detached = False

    @contextmanager
    def window(self):
        """Hold the same release file locked against monitor reload for the scan."""
        self.detached = False
        self.current = None
        unit, loaded, state = medium()
        if loaded:
            self.ticket = None
            self.detached = state == "not attached"
            raise AwaitEject("waiting for safe eject")
        with TICKET.open() as handle:
            fcntl.flock(handle, fcntl.LOCK_SH | fcntl.LOCK_NB)
            ticket = handle.read(96)
            if not re.fullmatch(str(unit[1]) + r"-[0-9a-f]{32}", ticket):
                raise Deferred("missing USB release")
            self.current = ticket
            yield

    def __call__(self, fd):
        unit, loaded, _ = medium()
        if loaded:
            self.ticket = None
            raise AwaitEject("USB drive in use")
        if (not self.current or not self.current.startswith(str(unit[1]) + "-")
                or TICKET.read_text() != self.current):
            raise Deferred("USB release changed")
        mount = validate(fd)
        if medium()[:2] != (unit, False):
            self.ticket = None
            raise AwaitEject("USB changed")
        if self.ticket != self.current:
            # Close the directory and wait for the existing ten-second refresh
            # timer. Never reuse a view from before this specific eject.
            self.ticket, self.before = self.current, mount
        if mount == self.before:
            raise AwaitEject("waiting for a fresh USB view")

    def captured(self):
        # A receipt only releases a hold. The monitor still requires its own
        # witnessed transition, quiet interval, identity checks and locks.
        try:
            unit, loaded, _ = medium()
            if (loaded or not self.current or not self.current.startswith(str(unit[1]) + "-")
                    or TICKET.read_text() != self.current):
                return
            tmp = RECEIPT.with_suffix(".new")
            tmp.unlink(missing_ok=True)
            tmp.symlink_to(self.current)
            tmp.replace(RECEIPT)
        except (OSError, Deferred):
            return
