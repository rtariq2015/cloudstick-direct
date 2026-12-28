#!/usr/bin/python3 -ISB
"""One explicitly authorized update from a local, signed bundle on standard input."""
import fcntl
import os
import sys
from pathlib import Path

if __name__ == '__main__':
    if (os.getuid() or os.geteuid() or not sys.flags.isolated or not sys.flags.no_site
            or Path(__file__).resolve() != Path('/usr/lib/cloudstick-updater/private_install.py')
            or len(sys.argv) != 2):
        raise SystemExit(2)
    os.umask(0o077)
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import device_update as device
import private_bundle as bundle
import release
import updater_hooks as hooks
from release import need


def require_recovery():
    # Never opt into automatic updates or repair a disabled boot path here.
    hooks.check_layout(hooks.RECOVERY, installed=True)
    for unit in hooks.RECOVERY:
        need(hooks.enabled(unit))
        hooks.check_loaded(unit)


def apply(blob, digest):
    # The immutable bytes in this process are the only inputs used after consent.
    need(release.digest(blob) == digest)
    device.trusted(device.ROOT)
    need(not device.ROOT.stat().st_mode & 0o077)
    device.trusted(device.PUBLIC)
    with (device.ROOT / 'lock').open('a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return 'busy'
        state = device.read_state()
        if state['phase'] not in hooks.IDLE or os.path.lexists(device.HOLD):
            return 'recovery-required'
        offer, assets = bundle.verify(blob, bundle.publisher())
        state = device.publish_pending(state)
        # Both channels share the revision journal and rollback directory.
        if offer['revision'] <= state['revision']:
            return 'replay'
        try:
            require_recovery()
        except (*device.ERRORS, SystemExit):
            return 'recovery-disabled'
        try:
            return device.apply_offer(state, offer, assets.__getitem__)
        except device.ERRORS:
            # Still under the updater lock. Only the journal and hold tell us
            # whether recovery is pending. Never retry the package operation here.
            try:
                if device.read_state()['phase'] in hooks.IDLE and not os.path.lexists(device.HOLD):
                    return 'unconfirmed'
                device.report('recovery-required')
            except device.ERRORS:
                # A full or unreadable disk must not mask the warning on screen.
                return 'recovery-required'
            return 'recovery-required'


def execute():
    try:
        result = apply(sys.stdin.buffer.read(bundle.MAXIMUM + 1), sys.argv[1])
    except device.ERRORS:
        result = 'unconfirmed'
    print(result, flush=True)
    return 0 if result in ('current', 'confirmed') else 1


if __name__ == '__main__':
    raise SystemExit(execute())
