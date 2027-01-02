"""Desktop-only machine name selection. Called under the account/update lock."""
import json
import os
import re
import secrets
import select
import subprocess
import sys
import time
from pathlib import Path

import account_events as events
import account_setup as account
import tailscale_activate as ts
import website_origin as site
from filen_activate import check_root_directory

LOCAL = 'https://cloudstick.invalid'
LOOPBACK = 'http://127.0.0.1:8091'
SAVED = Path('/var/lib/cloudstick-public-status/website-address')
PENDING = site.DIRECTORY.parent / 'website-rename-pending'
UPDATE_HOLD = Path('/var/lib/cloudstick-updater/hold')


def require(ok):
    if not ok:
        raise account.AccountSetupBlocked('Website address needs review')


def check_pending():
    # Both operations hold the installer lock. A crashed trial releases the
    # lock but leaves its hold until the original site has been recovered.
    for marker in (UPDATE_HOLD, PENDING):
        try:
            marker.lstat()
        except FileNotFoundError:
            continue
        raise account.AccountSetupBlocked('Website or update recovery needs review')


def remember(origin):
    """Only the verified HTTPS address is readable by Home. No sign-in details."""
    for parent in reversed(SAVED.parents):
        check_root_directory(parent)
    if origin is None:
        SAVED.unlink(missing_ok=True)
    else:
        require(events.SITE.fullmatch(origin))
        temp = SAVED.with_name('.website-' + secrets.token_hex(8))
        site.write_new(temp, origin.encode('ascii'))
        os.chmod(temp, 0o644)
        os.replace(temp, SAVED)
    site.sync_directory(SAVED.parent)


def request(code, detail):
    token = secrets.token_hex(16)
    account.emit_event(code, token + ' ' + detail)
    if not select.select([sys.stdin], [], [], 120)[0]:
        raise account.AccountSetupBlocked('No confirmation')
    line = sys.stdin.buffer.readline(98)
    require(line.startswith(token.encode() + b' ') and line.endswith(b'\n'))
    return line[33:-1].decode('ascii')


def identity():
    data = ts.read_status()
    origin = ts.verified_origin(data)
    node = data['Self'].get('ID')
    require(isinstance(node, str) and node and events.SITE.fullmatch(origin))
    return node, origin


def own_route(origin):
    ts.verify_funnel_route(origin, ts.current_route())
    # Protect other routes even when Serve and Funnel report different state.
    result = command([ts.BINARY, 'serve', 'status', '--json'])
    ts.verify_funnel_route(origin, json.loads(result.stdout))


def command(args):
    return subprocess.run(args, cwd='/', env=ts.ENVIRONMENT, stdin=subprocess.DEVNULL,
                          capture_output=True, check=True, timeout=30)


def confirm_current(node, origin, public):
    account.require_context()
    require(identity() == (node, origin))
    ts.verify_installed_origin(origin if public else LOCAL)
    ts.verify_protected_website(LOOPBACK)
    if public:
        own_route(origin)
        ts.verify_protected_website(origin)
    else:
        ts.require_empty_routes()


def set_name(node, original, target):
    ts.require_empty_routes()
    require(identity() == (node, original))
    label, suffix = events.SITE.fullmatch(target).groups()
    require(events.SITE.fullmatch(original)[2] == suffix)
    command([ts.BINARY, 'set', '--hostname=' + label])
    # Status can briefly retain the old name. Never accept an auto-suffixed name.
    until = time.monotonic() + 30
    while True:
        current, assigned = identity()
        require(node == current)
        if assigned == target:
            ts.require_empty_routes()
            return
        require(assigned == original and time.monotonic() < until)
        time.sleep(1)


def snapshot(old, target):
    """Retain the exact installed bytes, including unrelated configuration."""
    record = ts.load_installed_record()
    ts.require_matching_installed_origin(old, record)
    raw = site.RECORD.read_bytes()
    require(json.loads(raw) == record)
    site.write_new(PENDING / 'state.original.json', raw)
    hashes = record['installed_hashes'].copy()
    pairs = []
    for index, name in enumerate(site.FILES):
        fd, path, _, source = site.open_source(name, hashes[name])
        os.close(fd)
        require(old.encode() in source and target.encode() not in source)
        new = source.replace(old.encode(), target.encode())
        compile(new, str(path), 'exec')
        site.write_new(PENDING / f'{index}.original.py', source)
        hashes[name] = site.digest(new)
        pairs.append((source, new))
    updated = dict(record, origin=target, installed_hashes=hashes)
    return pairs + [(raw, (json.dumps(updated, indent=2, sort_keys=True) + '\n').encode())]


def replace_one(index, before, after):
    if index == len(site.FILES):
        ts.load_installed_record()
        temp = site.RECORD.with_name('.website-' + secrets.token_hex(8))
        site.write_new(temp, after)
        require(site.RECORD.read_bytes() == before)
        os.replace(temp, site.RECORD)
        site.sync_directory(site.RECORD.parent)
        require(site.RECORD.read_bytes() == after)
        return
    name = site.FILES[index]
    fd, path, info, _ = site.open_source(name, site.digest(before))
    try:
        site.replace_source(fd, path, info, after)
    finally:
        os.close(fd)
    fd, *_ = site.open_source(name, site.digest(after))
    os.close(fd)


def matches(index, expected):
    if index == len(site.FILES):
        ts.load_installed_record()
        return site.RECORD.read_bytes() == expected
    try:
        fd, *_ = site.open_source(site.FILES[index], site.digest(expected))
    except site.OriginChangeBlocked:
        return False
    os.close(fd)
    return True


def verify_files(pairs, side):
    for index, pair in enumerate(pairs):
        require(matches(index, pair[side]))


def restart_site():
    command(['/usr/bin/systemctl', 'restart', 'cloudstick-direct-ui.service'])
    ts.wait_for_website(LOOPBACK, local=True)


def publish(node, origin):
    account.require_context()
    ts.verify_installed_origin(origin)
    ts.verify_protected_website(LOOPBACK)
    ts.require_empty_routes()
    require(identity() == (node, origin))
    command(ts.funnel_command())
    own_route(origin)
    ts.wait_for_website(origin)
    confirm_current(node, origin, True)


def closed_journal(result):
    site.write_new(PENDING / result, b'checked\n')
    PENDING.rename(PENDING.with_name('website-rename-' + secrets.token_hex(12)))
    site.sync_directory(PENDING.parent)


def restore(node, old, target, public, pairs, changed, requested, opened):
    """Undo only our own changes. Unknown identity or route leaves the claim intact."""
    current, assigned = identity()
    require(current == node)
    if public and ts.current_route() not in (None, {}):
        if opened and assigned == target:
            own_route(target)
            ts.remove_new_route(target)
        else:
            require(not requested and not changed and assigned == old)
            confirm_current(node, old, True)
            verify_files(pairs, 0)
            remember(old)
            return
    ts.require_empty_routes()
    if requested:
        # A timed-out command may still have been accepted. Pin the old label again.
        label, suffix = events.SITE.fullmatch(target).groups()
        require(assigned in (old, target) or re.fullmatch(
            r'https://' + re.escape(label) + r'-[0-9]+' + re.escape(suffix), assigned))
        set_name(node, assigned, old)
    for index in reversed(changed):
        before, after = pairs[index]
        # rename(2) can succeed before fsync or readback fails. Compare
        # actual bytes with both known states and refuse any third state.
        if not matches(index, before):
            require(matches(index, after))
            replace_one(index, after, before)
    if public:
        verify_files(pairs, 0)
        if changed:
            restart_site()
        publish(node, old)
        verify_files(pairs, 0)
        remember(old)
    else:
        confirm_current(node, old, False)


def change():
    require(account._LOCAL_GUIDE)
    account.require_context()
    check_pending()
    site.check_prior_change()
    try:
        node, old = identity()
    except (ts.TailscaleActivationBlocked, OSError, ValueError, subprocess.SubprocessError):
        account.emit_event('name-error', 'offline')
        raise
    public = ts.load_installed_record().get('origin') != LOCAL
    confirm_current(node, old, public)
    mode = 'public' if public else 'private'
    name = request('choose-name', mode + ' ' + old)
    target = events.named_origin(old, name)
    require(old != target and request('approve-name', target) == 'approve')
    confirm_current(node, old, public)
    account.emit_event('name-step', 'changing')
    check_root_directory(PENDING.parent)
    PENDING.mkdir(mode=0o700)
    site.sync_directory(PENDING.parent)
    site.write_new(PENDING / 'addresses.json', json.dumps([old, target, mode]).encode())
    pairs = snapshot(old, target) if public else []
    requested = opened = False
    changed = []
    try:
        remember(None)
        if public:
            own_route(old)
            require(identity() == (node, old))
            ts.remove_new_route(old)
        requested = True
        set_name(node, old, target)
        if public:
            for index, pair in enumerate(pairs):
                changed.append(index)
                replace_one(index, *pair)
            verify_files(pairs, 1)
            restart_site()
            account.emit_event('name-step', 'checking')
            opened = True
            publish(node, target)
            verify_files(pairs, 1)
            remember(target)
        else:
            confirm_current(node, target, False)
    except Exception:
        try:
            account.emit_event('name-step', 'restoring')
        except OSError:
            pass
        try:
            restore(node, old, target, public, pairs, changed, requested, opened)
            closed_journal('RESTORED')
        except Exception:
            account.emit_event('name-error', 'review')
            raise
        account.emit_event('name-error', 'restored')
        raise
    closed_journal('VERIFIED')
    account.emit_event('name-saved', target)
