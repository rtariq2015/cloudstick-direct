#!/usr/bin/python3 -ISB
"""One explicitly authorized update from a local, signed bundle on standard input."""
import errno
import fcntl
import os
import re
import sys
from pathlib import Path

if __name__ == '__main__':
    if (os.getuid() or os.geteuid() or not sys.flags.isolated or not sys.flags.no_site
            or Path(__file__).resolve() != Path('/usr/lib/cloudstick-updater/private_install.py')
            or (len(sys.argv) != 2 and sys.argv[1:] != ['--check', 'result']
                and not (len(sys.argv) == 4 and sys.argv[1] == '--check'
                         and re.fullmatch('[0-9a-f]{64}', sys.argv[2])
                         and re.fullmatch('[1-9][0-9]{0,15}', sys.argv[3])))):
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


def settled(state):
    return (state['phase'] in hooks.IDLE and not os.path.lexists(device.HOLD)
            and not any(key in state for key in ('pending_report', 'outcome', 'failures')))


def progress(state, digest, revision):
    for identity, target, step, checksum in device.partial_history(state):
        if (identity, target) == (digest, revision):
            saved = device.raw(device.ROOT / str(step) / 'step.json', 16384)
            need(release.digest(saved) == checksum)
            return f'partial-{step}'
    return None


def space_record(state, digest, revision):
    # The original journal must stay byte-for-byte intact for migration and rollback.
    return release.canonical([digest, revision, release.digest(release.canonical(state))])


def final_result(state, digest, revision):
    """A rollback ends this file even when later steps were never attempted."""
    for identity, target, result in reversed(device.completed_history(state)):
        if (identity, target) == (digest, revision):
            return result
    return None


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
        if (state['phase'] not in hooks.IDLE or os.path.lexists(device.HOLD)
                or os.path.lexists(device.ROOT / 'updater-remove') or not Path(__file__).is_file()):
            return 'recovery-required'
        offer, assets = bundle.verify(blob, bundle.publisher())
        state = device.publish_pending(state)
        # Both channels share the revision journal and rollback directory.
        revision = offer['revision']
        if revision <= state['revision'] or final_result(state, digest, revision) is not None:
            return 'replay'
        try:
            require_recovery()
        except (*device.ERRORS, SystemExit):
            return 'recovery-disabled'
        marker = device.ROOT / 'low-space.json'
        try:
            # Invalidate the previous refusal before any retry can have side effects.
            if os.path.lexists(marker):
                marker.unlink()
                device.sync_directory(device.ROOT)
            result = device.apply_offer(state, dict(offer, private_digest=digest), assets.__getitem__)
            if result in ('waiting', 'blocked', 'replay'):
                current = device.read_state()
                need(settled(current))
                return progress(current, digest, revision) or result
            return result
        except device.ERRORS as exc:
            # Still under the updater lock. Only the journal and hold tell us
            # whether recovery is pending. Never retry the package operation here.
            try:
                current = device.read_state()
                if settled(current):
                    partial = progress(current, digest, revision)
                    if partial:
                        return partial
                    if isinstance(exc, device.InsufficientSpace) and current == state:
                        try:
                            device.atomic(marker, space_record(state, digest, revision))
                        except OSError as write_error:
                            # A full disk can prevent a later lookup. The direct
                            # reply is still valid. Never infer it from a missing record.
                            if write_error.errno != errno.ENOSPC:
                                raise
                        return 'low-space'
                    return 'unconfirmed'
                if current['phase'] in hooks.IDLE and not os.path.lexists(device.HOLD):
                    return 'unconfirmed'
                device.report('recovery-required')
            except device.ERRORS:
                # A full or unreadable disk must not mask the warning on screen.
                return 'recovery-required'
            return 'recovery-required'


def completed_install(digest=None, revision=None):
    """Read an exact outcome without advancing recovery. Legacy queries stay final-only."""
    device.trusted(device.ROOT)
    need(not device.ROOT.stat().st_mode & 0o077)
    with (device.ROOT / 'lock').open('rb') as lock:
        fcntl.flock(lock, fcntl.LOCK_SH | fcntl.LOCK_NB)
        state = device.read_state()
        need(settled(state))
        if digest is not None:
            device.update_plan.checksum(digest)
            device.update_plan.number(revision)
            if state['phase'] != 'ready':
                result = final_result(state, digest, revision)
                if result is not None:
                    return f"CLOUDSTICK CHECK {digest} {revision} {result}"
                partial = progress(state, digest, revision)
                if partial:
                    return f"CLOUDSTICK CHECK {digest} {revision} {partial}"
            marker = device.ROOT / 'low-space.json'
            need(os.path.lexists(marker) and revision > state['revision']
                 and device.raw(marker, 512) == space_record(state, digest, revision))
            return f"CLOUDSTICK CHECK {digest} {revision} low-space"
        current = device.private_result(state)
        need(current is not None)
        identity, number, result = current
        return f"CLOUDSTICK CHECK {identity} {number} {result}"


def execute():
    try:
        if sys.argv[1:] == ['--check', 'result']:
            print(completed_install(), flush=True)
            return 0
        if len(sys.argv) == 4 and sys.argv[1] == '--check':
            print(completed_install(sys.argv[2], int(sys.argv[3])), flush=True)
            return 0
        result = apply(sys.stdin.buffer.read(bundle.MAXIMUM + 1), sys.argv[1])
    except device.ERRORS:
        result = 'unconfirmed'
    print(result, flush=True)
    return 0 if result in ('current', 'confirmed') else 1


if __name__ == '__main__':
    raise SystemExit(execute())
