"""Read-only checks inside the isolated ARM guest. Run with python3 -I -B."""
import platform
import sys
from pathlib import Path


def require(condition, message):
    if not condition:
        raise SystemExit('CHECK_FAILED ' + message)


def guest_profile():
    flags = Path('/proc/cmdline').read_text().split()
    require('cloudstickqa=isolated' in flags, 'missing test boot parameter')
    require(platform.machine() == 'aarch64', 'requires ARM64')
    require(Path('/proc/device-tree/model').read_bytes().rstrip(b'\0') == b'Raspberry Pi Zero 2 W',
            'unexpected device tree')
    require(Path('/sys/devices/system/cpu/online').read_text().strip() == '0-3', 'CPU count')
    memory = int(Path('/proc/meminfo').read_text().splitlines()[0].split()[1])
    require(320 * 1024 <= memory <= 512 * 1024, 'guest memory outside expected usable range')
    require(int(Path('/sys/block/mmcblk0/size').read_text()) == 64 * 1024**3 // 512, 'virtual card size')
    require({p.name for p in Path('/sys/class/net').iterdir()} <= {'lo'}, 'external network found')
    print('GUEST_PROFILE_OK ARM64 4_CORES 64_GiB OFFLINE')


def rollback(active_before):
    root = Path('/var/lib/cs-direct-firstboot-status')
    for path in (root / 'ssh-pending', root / 'setup-complete',
                 Path('/etc/systemd/system/ssh.service.d/72-cloudstick-setup.conf'),
                 Path('/etc/systemd/system/multi-user.target.wants/ssh.service'),
                 Path('/etc/systemd/system/sshd.service'),
                 Path('/etc/systemd/system/sockets.target.wants/ssh.socket')):
        require(not path.is_symlink() and not path.exists(), 'unexpected file ' + path.name)
    state = Path('/var/lib/cloudstick-sd-install')
    require((state / 'SSH_START_REQUESTED.json').exists() != active_before, 'start ownership')
    require((state / 'SSH_STARTUP_ENABLED.json').is_file(), 'test never reached SSH enable')
    require(Path('/piusb.img').stat().st_size == 16 * 1024**3, 'drive size')
    sys.path[:0] = ['/usr/share/cloudstick-card', '/usr/share/cloudstick-first-setup']
    import dashboard
    import panel
    import setup_progress
    require(panel.status() == dashboard.installation() == 'recovery-required', 'inconsistent status')
    require(not setup_progress.committed(panel.RECEIPT), 'Accounts unlocked')
    print('SSH_FILES_RESTORED DRIVE_PRESERVED ACCOUNTS_LOCKED')


if __name__ == '__main__':
    guest_profile()
    if len(sys.argv) == 2:
        require(sys.argv[1] in ('started', 'stopped'), 'invalid initial state')
        rollback(sys.argv[1] == 'started')
    else:
        require(len(sys.argv) == 1, 'unexpected arguments')
