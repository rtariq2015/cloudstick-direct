"""Provision the public channel on a clean card only. Never start an update."""
import hashlib
import os
import stat
import subprocess
import sys
import time
from pathlib import Path

CA_SHA256 = '0f5656b76228822b2ce9c6dec5705d325152f1faf7fcfb58b3f2559d1a6b8094'
AUTHORITY = Path('/usr/lib/cloudstick-updater/github-release-ca.pem')
STAGED = Path('/usr/share/cloudstick-first-update')
SYSTEMCTL = '/usr/bin/systemctl'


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


def main(action):
    if action not in ('preflight', 'configure', 'check', 'completion') or os.geteuid() or not sys.flags.isolated:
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

    check_recovery(updater_hooks, action == 'configure')
    check_authority()


if __name__ == '__main__':
    main(sys.argv[1])
