"""Compare a trusted test card's boot files to the isolated VM inputs, offline."""
import argparse
import gzip
import hashlib
import shlex
import stat
import subprocess
import sys
from pathlib import Path

# Reviewed pair. Recheck the complete property diff if either tree changes.
CARD_TREE = '14459de216e3d3a9455d69cc0ef182b27b63b1223a0f84ae7cd9e52092f77524'
GUEST_TREE = '3b40fa761e4dc7153f46387a6d31dc047632c560a456d645a4402c8de284c0dd'
FLAGS = {
    '-M': 'raspi3ap', '-cpu': 'cortex-a53', '-smp': '4', '-m': '512M',
    '-nic': 'none', '-monitor': 'none', '-display': 'none', '-serial': 'stdio',
    '-kernel': 'Image', '-dtb': 'zero.dtb', '-initrd': 'initramfs8',
    '-drive': 'file=lab.raw,format=raw,if=sd',
    '-sandbox': 'on,obsolete=deny,elevateprivileges=deny,spawn=deny,resourcecontrol=deny',
}


def check_command(line, boot_mode):
    """Detect accidental profile drift in the existing fixed launch scripts."""
    args = shlex.split(line)
    for flag, value in FLAGS.items():
        if args.count(flag) != 1 or args[args.index(flag) + 1:][:1] != [value]:
            raise ValueError('Unexpected virtual Pi setting ' + flag)
    if set(args) & {'-netdev', '-device', '-net', '-virtfs', '-fsdev', '-readconfig', '-blockdev'}:
        raise ValueError('Unexpected external device option')
    if '-no-user-config' not in args or args.count('-append') != 1:
        raise ValueError('Unexpected configuration source')
    params = args[args.index('-append') + 1].split()
    if 'cloudstickqa=isolated' not in params or 'systemd.unit=' + boot_mode not in params:
        raise ValueError('Unexpected test boot target')


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def check_ramdisk(tree):
    """Bound the unpacked test archive, counting hard links only once."""
    if not tree.is_dir():
        raise ValueError('Missing startup archive input')
    sizes = {}
    for path in tree.rglob('*'):
        info = path.lstat()
        if stat.S_ISREG(info.st_mode):
            sizes[info.st_dev, info.st_ino] = info.st_size
    total = sum(sizes.values())
    # Allow QA files above the reviewed ~55 MiB tree without using the
    # full 512 MiB as the unpack budget. Catch expanded copies before boot.
    if not 0 < total <= 96 * 1024**2:
        raise ValueError('Check startup archive size and preserved hard links')
    return total


def check_launchers(guest):
    """Check both profiles and the script actually selected for the next boot."""
    accepted = []
    for name, target in [('boot.qa', 'lab.target'), ('boot.normal', 'multi-user.target')]:
        script = (guest / name).read_bytes()
        command, = [line for line in script.decode().splitlines() if line.startswith('exec ')]
        check_command(command, target)
        accepted.append(script)
    current = guest / 'boot'
    if current.is_symlink() or current.read_bytes() not in accepted:
        raise ValueError('Unexpected active launch script')


def check_trial(tree):
    """Fail before QEMU starts if an update fixture mixes builds or cannot read a drive."""
    fixture = tree / 'p41'
    if any((fixture / name).exists() for name in ('path-id', 'transitions.py')):
        subprocess.run([sys.executable, '-IB', Path(__file__).with_name('verify_trial.py'), fixture],
                       check=True, timeout=15)


def verify(card, guest):
    with gzip.open(card / 'kernel8.img', 'rb') as kernel:
        kernel_sha = hashlib.file_digest(kernel, 'sha256').hexdigest()
    if kernel_sha != digest(guest / 'Image'):
        raise ValueError('The card and VM kernels differ')
    if digest(card / 'bcm2710-rpi-zero-2-w.dtb') != CARD_TREE or digest(guest / 'zero.dtb') != GUEST_TREE:
        raise ValueError('Recheck the device tree differences')
    check_launchers(guest)
    check_ramdisk(guest / 'tmp/main')
    check_trial(guest / 'tmp/main')
    return kernel_sha


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('card', type=Path, help='Boot files extracted from the verified card image')
    parser.add_argument('guest', type=Path, help='Isolated QEMU fixture directory')
    inputs = parser.parse_args()
    print('MATCHED_KERNEL', verify(inputs.card, inputs.guest))
    print('REVIEWED_TREE_PAIR ISOLATED_LAUNCH_FLAGS')
