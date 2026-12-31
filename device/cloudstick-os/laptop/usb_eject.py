"""Local drive checks and UDisks actions. Only a verified reconnect requests a mount."""
import json
import os
import pwd
import re
import stat
import time
from dataclasses import dataclass, replace
from pathlib import Path

import cloudstick_link as link
import delivery
import remote

ROOT = '/org/freedesktop/UDisks2'
BUS = 'org.freedesktop.UDisks2'
BLOCK = BUS + '.Block'
DRIVE = BUS + '.Drive'
FS = BUS + '.Filesystem'
CONFIG = Path('/usr/share/cloudstick-link-eject/drive.json')
DENIED = 'This laptop has not allowed safe eject for this drive and account. Check the Link USB permission.'
CHANGED = 'The drive changed. Check the drive again before ejecting.'
BUSY = 'Close any open files and folders on CloudStick, then check the drive again.'
UNKNOWN = 'Eject could not be confirmed. Keep the cable connected and check the drive again.'


class Stop(Exception):
    """A safe, fixed message for the dashboard."""


@dataclass(frozen=True)
class Disk:
    drive: str
    block: str
    device: str
    number: int
    sequence: str
    mounted: bool


def enrollment(profile):
    if not CONFIG.exists():
        raise Stop('Set up the USB permission for this laptop and CloudStick drive first.')
    info = CONFIG.lstat()
    if (CONFIG.resolve() != CONFIG or not stat.S_ISREG(info.st_mode) or info.st_uid != 0
            or info.st_mode & 0o022 or info.st_size > 1024):
        raise Stop(DENIED)
    data = json.loads(CONFIG.read_bytes())
    if (data['user'] != pwd.getpwuid(os.getuid()).pw_name
            or data['pi'] != link.fingerprint(profile['cert']).replace(' ', '')
            or not re.fullmatch(r'[0-9A-F]{4}-[0-9A-F]{4}', data['uuid'])
            or type(data['bytes']) is not int or data['bytes'] <= 0):
        raise Stop('This USB permission belongs to another pairing, drive or account.')
    return data


class Disks:
    def __init__(self):
        from gi.repository import Gio, GLib
        self.gio, self.glib = Gio, GLib
        self.bus = Gio.bus_get_sync(Gio.BusType.SYSTEM)

    def call(self, path, interface, method, args, response, timeout):
        try:
            return self.bus.call_sync(BUS, path, interface, method, args,
                                      self.glib.VariantType.new(response),
                                      self.gio.DBusCallFlags.NONE, timeout, None).unpack()
        except self.glib.Error as exc:
            error = self.gio.DBusError.get_remote_error(exc) or ''
            if error.endswith('.DeviceBusy'):
                raise Stop(BUSY) from None
            if '.NotAuthorized' in error:
                raise Stop(DENIED) from None
            raise Stop(UNKNOWN) from None

    def objects(self):
        return self.call(ROOT, 'org.freedesktop.DBus.ObjectManager', 'GetManagedObjects',
                         None, '(a{oa{sa{sv}}})', 4000)[0]

    def mount(self, disk):
        # Use the active desktop account. Never prompt, force or ask for broader rights.
        options = {'auth.no_user_interaction': self.glib.Variant('b', True),
                   'fstype': self.glib.Variant('s', 'vfat')}
        params = self.glib.Variant('(a{sv})', (options,))
        return self.call(disk.block, FS, 'Mount', params, '(s)', 45000)[0]

    def release(self, disk, *, unmount):
        options = {'auth.no_user_interaction': self.glib.Variant('b', True)}
        params = self.glib.Variant('(a{sv})', (options,))
        if unmount:
            self.call(disk.block, FS, 'Unmount', params, '()', 45000)
        else:
            self.call(disk.drive, DRIVE, 'Eject', params, '()', 45000)


def sequence(device, number):
    info = Path(device).lstat()
    if not stat.S_ISBLK(info.st_mode) or info.st_rdev != number:
        raise Stop(CHANGED)
    path = Path('/sys/class/block') / Path(device).name
    seq = (path / 'diskseq').read_text().strip()
    if not seq.isdecimal() or (path / 'partition').exists() or any((path / 'holders').iterdir()):
        raise Stop(CHANGED)
    return seq


def mounts(number):
    ident = f'{os.major(number)}:{os.minor(number)}'
    rows = [line.split() for line in Path('/proc/self/mountinfo').read_text().splitlines()]
    paths = [r[4] for r in rows if r[2] == ident]
    if len(paths) > 1 or (paths and any(r[4].startswith(paths[0] + '/') for r in rows)):
        raise Stop(BUSY)
    return paths


def expected_paths(data):
    return ('/media/' + data['user'] + '/CLOUDSTICK', '/run/media/' + data['user'] + '/CLOUDSTICK')


def identify(objects, data, *, released=None, empty_slot=False):
    drives = [(path, obj[DRIVE]) for path, obj in objects.items()
              if DRIVE in obj and obj[DRIVE]['ConnectionBus'] == 'usb'
              and obj[DRIVE]['Model'] == 'File-Stor Gadget' and obj[DRIVE]['Vendor'] == 'Linux']
    if len(drives) != 1:
        raise Stop('Connect CloudStick to this laptop.' if not drives else
                   'More than one USB gadget is connected. Leave only CloudStick connected.')
    drive, props = drives[0]
    blocks = [(path, obj) for path, obj in objects.items() if obj.get(BLOCK, {}).get('Drive') == drive]
    if (len(blocks) != 1 or not props['Ejectable'] or not props['Removable']
            or not props['MediaRemovable'] or props['Optical']):
        raise Stop(CHANGED)
    block, obj = blocks[0]
    dev = obj[BLOCK]
    path = os.fsdecode(bytes(dev['Device']).removesuffix(b'\0'))
    if (not re.fullmatch('/dev/sd[a-z]+', path) or block != ROOT + '/block_devices/' + Path(path).name
            or dev['HintSystem'] or dev['HintIgnore'] or BUS + '.Partition' in obj
            or BUS + '.PartitionTable' in obj):
        raise Stop(CHANGED)
    number = dev['DeviceNumber']
    disk = Disk(drive, block, path, number, sequence(path, number), False)
    paths = mounts(number)
    if released and (disk.drive, disk.block, number) != (released.drive, released.block, released.number):
        raise Stop(CHANGED)
    if not props['MediaAvailable'] and props['Size'] == dev['Size'] == 0 and not paths and FS not in obj:
        return disk if empty_slot else None
    if empty_slot:
        raise Stop('The drive is already present or changing. Choose Check drive.')
    if (not props['MediaAvailable'] or dev['ReadOnly'] or props['Size'] != data['bytes']
            or dev['Size'] != data['bytes'] or dev['IdType'] != 'vfat' or dev['IdUsage'] != 'filesystem'
            or dev['IdLabel'] != 'CLOUDSTICK' or dev['IdUUID'] != data['uuid'] or FS not in obj
            or sum(o.get(BLOCK, {}).get('IdUUID') == data['uuid'] for o in objects.values()) != 1):
        raise Stop('The USB drive does not match this CloudStick. Nothing else will be ejected.')
    points = [os.fsdecode(bytes(item).removesuffix(b'\0')) for item in obj[FS]['MountPoints']]
    if points != paths or (paths and paths[0] not in expected_paths(data)):
        raise Stop(BUSY)
    return replace(disk, mounted=bool(paths))


def eject(disks, data, selected, verify):
    def check(expected):
        verify()
        if identify(disks.objects(), data) != expected:
            raise Stop(CHANGED)

    check(selected)
    if selected.mounted:
        disks.release(selected, unmount=True)
        selected = replace(selected, mounted=False)
        check(selected)
    disks.release(selected, unmount=False)
    # The desktop can receive the media change after the method returns.
    for _ in range(16):
        time.sleep(.25)
        if identify(disks.objects(), data, released=selected) is None:
            return
    raise Stop(UNKNOWN)


def run(target, profile, selected=None):
    try:
        if link.read(target) != profile:
            raise Stop('Pairing changed. Reopen Link.')
        data = enrollment(profile)
        disks = Disks()
        if selected is None:
            disk = identify(disks.objects(), data)
            if disk is None:
                return None, 'No USB media loaded. If you already ejected CloudStick, leave it connected.', True
            return disk, ('Close open files before ejecting.' if disk.mounted else
                          'Files are closed. Finish ejecting to let the Pi take over.'), True
        with link.profile_lock(target):
            def verify():
                if link.read(target) != profile or enrollment(profile) != data or delivery.install_hold(target):
                    raise Stop('Pairing or update status changed. Check Link again.')

            verify()
            rows, tools, last = remote.inspect(target, profile)
            if remote.STATUS not in tools or delivery.hold_reason(last) or rows['USB monitor'] != 'Running':
                raise Stop('Check the USB monitor and finish any pending Pi task first.')
            eject(disks, data, selected, verify)
        return None, 'Safely ejected. Leave the cable connected. The Pi can now check for new files.', True
    except Stop as exc:
        return None, str(exc), False
    except (link.ProfileChanged, link.LinkWindowOpen):
        return None, 'Close other Link windows and check the drive again.', False
    except link.FAILURES:
        return None, UNKNOWN if selected else 'Unable to check the drive. Check your pairing and USB cable.', False
