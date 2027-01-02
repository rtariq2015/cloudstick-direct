"""User-requested public updates. The Pi owns the download and the transaction."""
import fcntl
import json
import os
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path

if __name__ == '__main__':
    if (not sys.flags.isolated or not sys.flags.no_site or
            Path(__file__).resolve() != Path('/usr/lib/cloudstick-updater/hub_update.py')):
        raise SystemExit(2)
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import device_update as device
import github_release
import private_install
from hub_protocol import ACTIVE, SCRIPT, Reply, identifier, version

import release
from release import need

UNIT = 'cloudstick-link-update.service'
RESULT = device.PUBLIC / 'link-update.status'
PYTHON = '/usr/bin/python3'


@contextmanager
def locked(*, wait=False):
    device.trusted(device.ROOT)
    device.trusted(device.PUBLIC)
    need(not device.ROOT.stat().st_mode & 0o077)
    with (device.ROOT / 'lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | (0 if wait else fcntl.LOCK_NB))
        yield


def versions():
    helper, desktop = device.installed()
    return version(desktop), version(helper)


def ready(state):
    return (private_install.settled(state) and not os.path.lexists(device.ROOT / 'updater-remove')
            and Path(__file__).is_file())


def fingerprint(state, installed, plan):
    # A new release, different installed pair or intervening transaction voids consent.
    return release.digest(release.canonical([state, installed, plan]))


def inspect():
    state = device.read_state()
    if not ready(state):
        return Reply('recovery'), None
    pair = versions()
    try:
        github_release.check_authority()
        plan, fetch = github_release.verified_plan(device.fetch)
    except (OSError, subprocess.TimeoutExpired):
        return Reply('offline', *pair), None
    except device.ERRORS:
        return Reply('rejected', *pair), None
    steps = plan['steps']
    first = device.plan_start(steps, list(reversed(pair)))
    final = steps[-1]
    target = tuple(final['files'][name]['version'] for name in reversed(release.NAMES[2:]))
    if first is None and pair != target:
        return Reply('unsupported', *pair), None
    if first is not None and steps[first]['revision'] <= state['revision']:
        return Reply('blocked', *pair), None
    try:
        private_install.require_recovery()
        before = final['after'] if first is None else steps[first]['before']
        # Confirm the actual kit, installation receipt and website, not just both labels.
        device.companions.verify(device, pair[1], pin=before)
        record = json.loads(device.raw(device.RECEIPT, 2048))
        need(record['account_runtime_version'] == pair[1])
        if 'transition' in state:
            # The original card receipt survives later app upgrades.
            upgraded = state['phase'] == 'confirmed'
            device.verify_receipt(state, upgraded=upgraded)
            need(state['transition']['after' if upgraded else 'before'] == before)
        elif state['phase'] == 'ready':
            need(record['core_sha256'] == before['core_sha256'] in device.site.FRESH_ORIGINS)
        else:
            need(record['core_sha256'] in (*device.site.FRESH_ORIGINS, device.companions.CORE))
        live = device.site.read_live(device)
        device.site.check_record(live[2], live[:2], before['site'])
    except (*device.ERRORS, SystemExit):
        return Reply('blocked', *pair), None
    if first is None:
        return Reply('current', *pair), None
    token = fingerprint(state, pair, plan)
    return Reply('available', *pair, target[0], token), (state, plan, fetch, target)


def last():
    try:
        raw = device.raw(RESULT, 256)
    except FileNotFoundError:
        return None
    return Reply.parse(raw, job=raw.split()[-1].decode('ascii'))


def store(reply):
    device.atomic(RESULT, reply.wire(), 0o644)
    return reply


def status(job, *, reconcile=False):
    previous = last()
    if not previous or previous.key != job:
        if reconcile and device.phase(UNIT) in ('failed', 'inactive'):
            with locked():
                if last() == previous and ready(device.read_state()) and device.phase(UNIT) in ('failed', 'inactive'):
                    return Reply('interrupted', *versions(), key=job)
        return Reply('unavailable', key=job)
    if reconcile and previous.state in ACTIVE | {'recovery'} and device.phase(UNIT) in ('failed', 'inactive'):
        # A lost transient unit is never a reason to apply the offer again.
        with locked():
            if last() == previous and device.phase(UNIT) in ('failed', 'inactive'):
                # Recovery may have restored an older app after a power loss.
                # Never infer success from a version label or replay this operation.
                state = 'interrupted' if ready(device.read_state()) else 'recovery'
                return store(Reply(state, *versions(), key=job))
        return Reply('unavailable', key=job)
    return previous


def enqueue(job, token):
    identifier(job)
    identifier(token, 64)
    prev = last()
    if prev and prev.key == job:
        return prev
    if device.phase(UNIT) not in ('inactive', 'failed') or not ready(device.read_state()):
        return Reply('busy', key=job)
    now = int(time.monotonic())
    queued = store(Reply('queued', *versions(), key=job))
    # One detached service, no timer, no automatic retries, no laptop-supplied commands.
    device.command('/usr/bin/systemd-run', '--collect', '--no-block', '--quiet',
                   '--unit=' + UNIT, '--property=UMask=0077', '--property=RuntimeMaxSec=40min',
                   PYTHON, '-ISB', SCRIPT, 'worker', job, token, str(now), timeout=20)
    return queued


def outcome(state, plan, target, result):
    current = device.read_state()
    pair = versions()
    if not ready(current):
        return 'recovery'
    if current == state:
        return {'waiting': 'unsafe', 'offline': 'offline', 'rejected': 'rejected'}.get(result, 'blocked')
    if current['phase'] == 'recovered':
        return 'recovered'
    if current['phase'] == 'confirmed':
        if current['revision'] != plan['revision']:
            return 'partial'
        if (result == 'confirmed' and pair == target and current.get('transition') == plan['steps'][-1]):
            return 'confirmed'
    return 'recovery'


def execute(job, token, queued_at):
    def progress(stage):
        # A progress display failure must not break rollback or service restoration.
        try:
            store(Reply(stage, key=job))
        except device.ERRORS:
            pass

    if not 0 <= time.monotonic() - queued_at <= 60:
        return 'blocked'
    progress('checking')
    preview, offer = inspect()
    if not offer:
        return preview.state if preview.state in ('offline', 'rejected', 'recovery') else 'changed'
    if preview.key != token:
        return 'changed'
    state, plan, download, target = offer
    if not device.idle(device.active(device.FILEN), True):
        progress('waiting')
        # One bounded grace period. Never force an eject or retry a transaction.
        time.sleep(60)
        if not device.idle(device.active(device.FILEN), True):
            return 'unsafe'
    need(device.read_state() == state and ready(state))
    private_install.require_recovery()
    result = device.apply_plan(state, plan, download, supervised=True, progress=progress)
    return outcome(state, plan, target, result)


def worker(job, token, queued_at):
    with locked(wait=True):
        prev = last()
        need(prev is not None and prev.key == job and prev.state == 'queued')
        try:
            result = execute(job, token, queued_at)
        except device.InsufficientSpace:
            result = 'space'
        except (*device.ERRORS, SystemExit):
            result = 'recovery'
        try:
            pair = versions()
        except device.ERRORS:
            result, pair = 'recovery', ('-', '-')
        return store(Reply(result, *pair, key=job))


def main(args):
    os.umask(0o077)
    if len(args) == 2 and args[0] == 'observe':
        return status(identifier(args[1]))
    need(os.geteuid() == os.getuid() == 0)
    if len(args) == 4 and args[0] == 'worker':
        return worker(identifier(args[1]), identifier(args[2], 64), int(args[3]))
    if len(args) == 2 and args[0] == 'result':
        return status(identifier(args[1]), reconcile=True)
    job = '-'
    if len(args) == 3 and args[0] == 'start':
        job = identifier(args[1])
    else:
        need(args == ['check'])
    try:
        with locked():
            if job != '-':
                return enqueue(job, args[2])
            if device.phase(UNIT) not in ('inactive', 'failed'):
                return Reply('busy')
            return inspect()[0]
    except BlockingIOError:
        return Reply('busy', key=job)


if __name__ == '__main__':
    try:
        print(main(sys.argv[1:]).wire().decode('ascii'), flush=True)
    except device.ERRORS:
        raise SystemExit(2) from None
