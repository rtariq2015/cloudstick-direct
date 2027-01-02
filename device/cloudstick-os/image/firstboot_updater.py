"""Provision the public channel on a clean card only. Never start an update."""
import hashlib
import os
import stat
import subprocess
import sys
import time
from contextlib import ExitStack
from pathlib import Path

CA_SHA256 = '0f5656b76228822b2ce9c6dec5705d325152f1faf7fcfb58b3f2559d1a6b8094'
AUTHORITY = Path('/usr/lib/cloudstick-updater/github-release-ca.pem')
STAGED = Path('/usr/share/cloudstick-first-update')
SYSTEMCTL = '/usr/bin/systemctl'
WIFI_TIMER = 'cloudstick-wifi-recovery.timer'
WIFI_SERVICE = 'cloudstick-wifi-recovery.service'
OBSERVER_TIMER = 'cloudstick-observe.timer'
OBSERVER_SERVICE = 'cloudstick-observe.service'
CLOCK_TIMER = 'cloudstick-clock.timer'
CLOCK_SERVICE = 'cloudstick-clock.service'
SYSTEM = Path('/etc/systemd/system')
WANTS = SYSTEM / 'timers.target.wants'
VENDOR = Path('/usr/lib/systemd/system')
# Link needs fresh Guardian results even when automatic software updates are off.
TIMERS = {CLOCK_TIMER: SYSTEM / CLOCK_TIMER, WIFI_TIMER: VENDOR / WIFI_TIMER,
          OBSERVER_TIMER: VENDOR / OBSERVER_TIMER}
DEFAULTS_DONE = Path('/var/lib/cloudstick-timer-defaults-applied')
CLOCK_FILES = {
    Path('/etc/systemd/system/cloudstick-clock.service'):
        'd06f948ead28f7a8c0c66605d5231e9bcbbae8d2c8a94dac321d67e815a784cd',
    Path('/etc/systemd/system/cloudstick-clock.service.d/guardian.conf'):
        'e9c23bd03e6adec880a7591b1c680c5bff370e54df92c65b4c3e327700b4a2b3',
    Path('/etc/systemd/system/cloudstick-clock.timer'):
        '3e172b76b85a9582596b67ef314ec86f40c34d2faf8b269c2b46439297b6584c',
    Path('/etc/systemd/system/cloudstick-clock.timer.d/interval.conf'):
        'd88839a4c9ee9feb1296ffa397e3e71182169b9d3163493ebfa91e2906a4ca82',
    Path('/usr/local/lib/cloudstick/clock_recovery.py'):
        '1cad0c9dfb176c3b98d3fe23d9984ce93a2bdf4abf525894e124d994fe0ae57a',
    Path('/usr/local/lib/cloudstick/publish_clock.py'):
        '5158de5bed449d478b392b9694fd0de8a5c82f2a22df9b5d179b6bdcdae07fc3',
}


def check_authority():
    info = AUTHORITY.lstat()
    if (not stat.S_ISREG(info.st_mode) or info.st_uid or info.st_nlink != 1
            or stat.S_IMODE(info.st_mode) != 0o644 or info.st_size > 4096
            or hashlib.sha256(AUTHORITY.read_bytes()).hexdigest() != CA_SHA256):
        raise SystemExit('Check the GitHub release authority in the installed updater.')


def check_recovery(hooks, configure):
    units = (hooks.WORKER, *hooks.RECOVERY)
    hooks.check_layout(units, installed=True)
    if hooks.enabled(hooks.TIMER):
        raise SystemExit('Scheduled updates are already enabled. Check this card.')
    missing = []
    if configure:
        missing = [name for name in hooks.RECOVERY if not hooks.enabled(name)]
        if missing:
            subprocess.run([SYSTEMCTL, '--root=/', 'enable', *missing], check=True, timeout=60)
    if not all(hooks.enabled(name) for name in hooks.RECOVERY):
        raise SystemExit('Update recovery is not ready.')
    state = subprocess.check_output([SYSTEMCTL, 'show', hooks.TIMER, '-p', 'ActiveState', '--value'],
                                    text=True, timeout=30)
    if state.strip() != 'inactive' or hooks.enabled(hooks.TIMER):
        raise SystemExit('Unexpected scheduled update settings.')

    # A reload can lose track of SSH after setup adds its sshd alias.
    # Only newly registered units may need a normal boot for discovery.
    # Keep the package staged. A second failure must stop even on a fresh card.
    for name in units:
        try:
            hooks.check_loaded(name)
        except SystemExit as error:
            if not missing:
                raise
            print(error, file=sys.stderr)
            raise SystemExit(os.EX_TEMPFAIL) from error


def require_completion():
    # The final marker can appear just before the type=exec service exits.
    # Wait for post-install cleanup, then use the existing protected checks.
    deadline = time.monotonic() + 180
    while True:
        state = subprocess.check_output(
            [SYSTEMCTL, 'show', 'cloudstick-sd-finalize.service', '-p', 'ActiveState', '--value'],
            text=True, timeout=30).strip()
        if state == 'inactive':
            break
        if state not in ('active', 'activating', 'deactivating') or time.monotonic() >= deadline:
            raise SystemExit('Card setup did not finish normally.')
        time.sleep(2)
    sys.path.insert(0, '/usr/share/cloudstick-first-setup')
    import card_completion

    receipt = card_completion.installation_receipt(card_completion.FRESH_RUNTIME)
    result = card_completion.first_boot_status(
        receipt, lambda args: subprocess.check_output(args, text=True, timeout=30))
    if receipt != 'recorded' or result != 'locally-installed':
        raise SystemExit('Check the completed card setup before installing the updater.')


def check_clock():
    # Unlike the packaged Wi-Fi units, these are provisioned into /etc with
    # two intentional drop-ins. Verify the actual helpers that can set time.
    for path, digest in CLOCK_FILES.items():
        info = path.lstat()
        if (not stat.S_ISREG(info.st_mode) or info.st_uid or info.st_nlink != 1
                or info.st_mode & 0o022 or info.st_size > 65536 or path.resolve(strict=True) != path
                or hashlib.sha256(path.read_bytes()).hexdigest() != digest):
            raise SystemExit('Check the installed clock files.')
        for directory in path.parents:
            parent = directory.lstat()
            if parent.st_uid or parent.st_mode & 0o022:
                raise SystemExit('Check the clock installation directory.')
    for name, drop in ((CLOCK_SERVICE, 'guardian.conf'), (CLOCK_TIMER, 'interval.conf')):
        output = subprocess.check_output([SYSTEMCTL, 'show', name, '--all', '-p',
                                          'LoadState,FragmentPath,DropInPaths,NeedDaemonReload'],
                                         text=True, timeout=30)
        fields = dict(line.split('=', 1) for line in output.splitlines() if '=' in line)
        if (fields.get('LoadState') != 'loaded' or fields.get('NeedDaemonReload') != 'no'
                or fields.get('FragmentPath') != str(SYSTEM / name)
                or fields.get('DropInPaths') != str(SYSTEM / (name + '.d') / drop)):
            raise SystemExit(f'Check the loaded clock settings for {name}.')


def timer_linked(name):
    link = WANTS / name
    if not os.path.lexists(link):
        return False
    if not link.is_symlink() or link.resolve(strict=True) != TIMERS[name]:
        raise SystemExit(f'Unexpected startup link for {name}.')
    return True


def timer_active(name):
    state = subprocess.check_output([SYSTEMCTL, 'show', name, '-p', 'ActiveState', '--value'],
                                    text=True, timeout=30).strip()
    if state not in ('active', 'inactive'):
        raise SystemExit(f'Check the timer state for {name}.')
    return state == 'active'


def undo_link(name):
    if timer_linked(name):
        (WANTS / name).unlink()


def timer_defaults(hooks, configure):
    # This marker survives a crash during stage cleanup. An explicit opt-out
    # after setup must survive both a retry and future software updates.
    if os.path.lexists(DEFAULTS_DONE):
        info = DEFAULTS_DONE.lstat()
        if not stat.S_ISDIR(info.st_mode) or info.st_uid or stat.S_IMODE(info.st_mode) != 0o700:
            raise SystemExit('Unexpected timer setup record.')
        return
    if not configure or not STAGED.is_dir() or STAGED.is_symlink():
        raise SystemExit('Timer setup is incomplete.')
    require_completion()
    units = (WIFI_SERVICE, WIFI_TIMER, OBSERVER_SERVICE, OBSERVER_TIMER)
    hooks.check_layout(units, installed=True)
    for unit in units:
        hooks.check_loaded(unit)
    check_clock()
    before = {name: (timer_linked(name), timer_active(name)) for name in TIMERS}
    with ExitStack() as rollback:
        for name, (linked, active) in before.items():
            if not linked:
                # Offline enable avoids reloading the service manager during SSH.
                rollback.callback(undo_link, name)
                subprocess.run([SYSTEMCTL, '--root=/', 'enable', name], check=True, timeout=60)
            if not timer_linked(name):
                raise SystemExit(f'{name} was not registered for startup.')
            if not active:
                rollback.callback(subprocess.run, [SYSTEMCTL, 'stop', name], check=True, timeout=60)
                subprocess.run([SYSTEMCTL, 'start', name], check=True, timeout=60)
        for name in TIMERS:
            if not timer_linked(name) or not timer_active(name):
                raise SystemExit(f'{name} did not start.')
        DEFAULTS_DONE.mkdir(mode=0o700)
        rollback.pop_all()
def main(action):
    if (action not in ('preflight', 'configure', 'check', 'completion', 'check-timers', 'configure-timers')
            or os.geteuid() or not sys.flags.isolated):
        raise SystemExit(2)
    if action == 'completion':
        require_completion()
        return
    # Never mix files from the old two-key overlay with this installer.
    if any(os.path.lexists(STAGED / name) for name in ('cloudstick-release.pub', 'cloudstick-approval.pub')):
        raise SystemExit('Unexpected files in the staged updater. Check the card image.')
    if action == 'preflight':
        return
    check_authority()
    # The caller has verified the installed package tree against the build.
    sys.path.insert(0, '/usr/lib/cloudstick-updater')
    import updater_hooks

    configure = action in ('configure', 'configure-timers')
    check_recovery(updater_hooks, configure)
    check_authority()
    if action in ('check-timers', 'configure-timers'):
        timer_defaults(updater_hooks, configure)


if __name__ == '__main__':
    main(sys.argv[1])
