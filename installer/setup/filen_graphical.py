"""Protected setup for the staged native backup. No shell or free-form commands."""
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import select
import shutil
import stat
import subprocess
import sys
import tempfile
import termios

import filen_activate as activation
from account_events import event, sample_file, unique_fields
from account_setup import require_context, STATE, claim
from filen_auth import authentication_environment, verify_auth_file
from filen_profile import check_private_directory, DIRECTORIES
from filen_prompts import export, Stop
from filen_service import InvalidDestination, AUTH, BINARY, PROFILE, validate_destination, render_service

AUTH_FILE = Path(AUTH)
BINDING = STATE / 'filen-account-sha256'
MAX_RESULT = 1048576


def send(code, value):
    sys.stderr.buffer.write(event(code, value))
    sys.stderr.buffer.flush()


def ask(kind, subject=''):
    token = secrets.token_hex(16)
    flags = termios.tcgetattr(0)
    hidden = flags.copy()
    hidden[3] = (hidden[3] | termios.ICANON) & ~(termios.ECHO | termios.ECHONL)
    try:
        termios.tcsetattr(0, termios.TCSAFLUSH, hidden)
        if termios.tcgetattr(0)[3] & (termios.ECHO | termios.ECHONL):
            raise Stop('guard')
        send('sample-token' if kind == 'sample' else 'filen-' + kind, token + (' ' + subject if subject else ''))
        if not select.select([0], [], [], 120)[0]:
            raise Stop('timeout')
        reply = os.read(0, 512)
        prefix = token.encode() + b' '
        if not reply.startswith(prefix) or not reply.endswith(b'\n'):
            raise Stop('input')
        return reply[len(prefix):-1].decode()
    finally:
        termios.tcsetattr(0, termios.TCSAFLUSH, flags)


def approve(kind, subject):
    if ask(kind, subject) != 'approve':
        raise Stop('input')
    require_context()


def native(auth, *args):
    """Bound both streams before parsing. Never forward client output."""
    verify_auth_file(auth, 1000)
    command = [BINARY, '--skip-update', '--no-input', '--no-log-file', '--json',
               '--config-dir', PROFILE + '/config', '--auth-config-path', str(auth),
               '--concurrency', '1', '--connect-timeout-secs', '15', *args]
    import selectors
    import time
    with subprocess.Popen(command, env=authentication_environment(), cwd='/',
                          stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE) as child, selectors.DefaultSelector() as streams:
        out, err = bytearray(), bytearray()
        streams.register(child.stdout, selectors.EVENT_READ, out)
        streams.register(child.stderr, selectors.EVENT_READ, err)
        deadline = time.monotonic() + 60
        try:
            while streams.get_map():
                ready = streams.select(max(0, deadline - time.monotonic()))
                if not ready:
                    raise Stop('network')
                for key, _ in ready:
                    block = os.read(key.fd, 8192)
                    if not block:
                        streams.unregister(key.fileobj)
                    key.data.extend(block)
                    if len(out) + len(err) > MAX_RESULT:
                        raise Stop('folder')
            result = child.wait(timeout=3)
        finally:
            if child.poll() is None:
                child.kill()
    if result:
        failure = json.loads(err, object_pairs_hook=unique_fields)['error']
        if (failure.get('kind') == 'failure' and failure.get('exitCode') == result
                and '(the server no longer accepts this login)' in failure['message']):
            raise Stop('expired')
        raise Stop('network')
    if args[0] == 'mkdir':  # Only the subsequent structured listing proves access.
        return
    return json.loads(out, object_pairs_hook=unique_fields)


def folders(auth, path):
    items = native(auth, 'ls', path)
    if not isinstance(items, list) or any(
        not isinstance(row, dict) or row.get('type') not in ('directory', 'file')
        or not isinstance(row.get('name'), str) for row in items
    ):
        raise Stop('folder')
    return items


def account(auth):
    data = native(auth, 'whoami')
    if not isinstance(data, dict) or set(data) != {'email'} or not data['email'].isprintable():
        raise Stop('profile')
    event('filen-identity', data['email'])
    return data['email']


def digest(email):
    return hashlib.sha256(email.casefold().encode()).hexdigest()


def login(expected):
    # Only the Pi user touches profile data. Retain the old file privately on renewal.
    with tempfile.TemporaryDirectory(dir=AUTH_FILE.parent) as temp:
        candidate = Path(temp) / 'login'
        entered = []

        def request(kind):
            value = ask(kind)
            if kind == 'email':
                if expected and digest(value) != expected:
                    raise Stop('changed')
                entered.append(value)
            return value

        export(candidate, request)
        identity = account(candidate)
        if not entered or digest(identity) != digest(entered[0]):
            raise Stop('changed')
        folders(candidate, '/')
        if expected:
            try:
                account(AUTH_FILE)
            except Stop as exc:
                if exc.args != ('expired',):
                    raise
            else:
                raise Stop('changed')
            with tempfile.NamedTemporaryFile(dir=AUTH_FILE.parent, prefix='previous-', delete=False) as backup:
                with AUTH_FILE.open('rb') as old:
                    shutil.copyfileobj(old, backup)
                backup.flush()
                os.fsync(backup.fileno())
            os.replace(candidate, AUTH_FILE)
        else:
            os.link(candidate, AUTH_FILE)
            candidate.unlink()
        verify_auth_file(AUTH_FILE, 1000)


def compare_sample(token, path, source=Path('/mnt/cloudstick_ro')):
    """Read the one synthetic sample as pi and independently download it with Filen."""
    filename, text = sample_file(token)
    try:
        fd = os.open(source / filename, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except FileNotFoundError:
        raise Stop('missing') from None
    with os.fdopen(fd, 'rb') as stream:
        if not stat.S_ISREG(os.fstat(fd).st_mode) or stream.read(len(text) + 1) != text.encode():
            raise Stop('mismatch')
    matches = [row for row in folders(AUTH_FILE, path) if row['name'] == filename]
    if not matches:
        raise Stop('waiting')
    if len(matches) != 1 or matches[0]['type'] != 'file' or matches[0].get('size') != len(text):
        raise Stop('mismatch')
    if native(AUTH_FILE, 'cat', path + '/' + filename) != {'text': text}:
        raise Stop('mismatch')


def check_selection(path, rows, *, existing=False):
    parent = ''
    for name in validate_destination(path).lstrip('/').split('/'):
        matches = [row for row in rows if row['name'].casefold() == name.casefold()]
        if not matches:
            if existing:
                raise Stop("folder")
            return
        if len(matches) != 1 or matches[0]['type'] != 'directory' or matches[0]['name'] != name:
            raise Stop('folder')
        parent += '/' + name
        rows = folders(AUTH_FILE, parent)
    if rows:
        raise Stop('folder')


def profile_action(action, path, expected):
    if os.getuid() != 1000 or os.geteuid() != 1000:
        raise Stop('profile')
    root = activation.PROFILE_ROOT
    for directory in [root, *(root / name for name in DIRECTORIES)]:
        check_private_directory(directory)
    if action == 'login':
        login(expected)
    elif not os.path.lexists(AUTH_FILE):
        raise Stop('profile' if expected else 'new')
    email = account(AUTH_FILE)
    if expected and digest(email) != expected:
        raise Stop('changed')
    if action.startswith('sample-'):
        compare_sample(action[7:], path + '/Current')
        return [email, path]
    if action in ('choose', 'choose-existing'):
        root_items = folders(AUTH_FILE, '/')
        choices = [row['name'] for row in root_items if row['type'] == 'directory'
                   and re.fullmatch('[A-Za-z0-9_-]{1,64}', row['name'])]
        send('filen-identity', email)
        send('filen-destination', path)
        for name in sorted(choices)[:60]:
            send('filen-option', name)
        recovering = action == 'choose-existing'
        selection = ask('existing' if recovering else 'folder')
        if recovering and selection != 'default' and not selection.startswith('use '):
            raise Stop('folder')
        if selection != 'default':
            mode, name = selection.split(' ', 1)
            if not re.fullmatch('[A-Za-z0-9_-]{1,64}', name) or (
                    mode not in ('new', 'use', 'select') or
                    (mode == 'select' and len(choices) < 60) or
                    (mode != 'select' and (name in choices) != (mode == 'use'))):
                raise Stop('folder')
            path = '/' + name
        # Reject occupied destinations before spending the one-use creation claim.
        # Creation and activation still independently check for intervening writes.
        check_selection(path, root_items, existing=recovering)
        return [email, path]
    if action == 'create':
        native(AUTH_FILE, 'mkdir', '--recursive', path)
    if action in ('create', 'check', 'empty'):
        listing = folders(AUTH_FILE, path)
        if action != 'check' and listing:
            raise Stop('folder')
    else:
        folders(AUTH_FILE, '/')
    return [email, path]


def as_user(action, path, expected):
    try:
        result = profile_action(action, path, expected)
    except Stop as exc:
        result = str(exc)
    except Exception:
        result = 'unknown'
    print(json.dumps(result))


def probe(action, path, expected=''):
    # Small fixed return pipe. No user profile reads with administrator privileges.
    reader, writer = os.pipe()
    try:
        with os.fdopen(writer, 'wb') as output:
            activation.run_as_pi('from filen_graphical import as_user; as_user(' +
                                 ','.join(map(repr, (action, path, expected))) + ')',
                                 timeout=600, result_fd=output.fileno())
        result = json.loads(os.read(reader, 4096))
    finally:
        os.close(reader)
    if isinstance(result, str):
        raise Stop(result)
    email, chosen = result
    event('filen-identity', email)
    if not email.isprintable() or (expected and digest(email) != expected):
        raise Stop('changed')
    if action not in ('choose', 'choose-existing') and path != chosen:
        raise Stop('changed')
    return email, validate_destination(chosen)


def service(content):
    unit = activation.UNIT_PATH
    for directory in reversed(unit.parents):
        activation.check_root_directory(directory)
    if not os.path.lexists(unit):
        activation.require_service_absent()
        return 'absent'
    info = unit.lstat()
    if (not stat.S_ISREG(info.st_mode) or info.st_uid or info.st_mode & 0o022
            or info.st_nlink != 1 or info.st_size != len(content) or unit.read_text() != content):
        raise Stop('service')
    raw = activation.system_command('/usr/bin/systemctl', 'show', activation.UNIT,
        '--property=FragmentPath,DropInPaths,NeedDaemonReload,UnitFileState,ActiveState,LoadState')
    data = dict(line.split('=', 1) for line in raw.splitlines())
    radio = unit.parent / (unit.name + '.d') / '90-radio.conf'
    activation.check_root_directory(radio.parent)
    guard = radio.lstat()
    if (not stat.S_ISREG(guard.st_mode) or guard.st_uid or guard.st_mode & 0o022
            or guard.st_nlink != 1 or guard.st_size != 149
            or hashlib.sha256(radio.read_bytes()).hexdigest() != 'b671b0ad72c67f2a19bfdbe99a872255c3b53bf18b05e7d2ee58a02e1584ba59'):
        raise Stop('service')
    drops = data.get('DropInPaths', '').split()
    fence = Path('/usr/lib/systemd/system/cloudstick-filen-usb.service.d/79-update.conf')
    if str(fence) in drops:
        activation.check_root_directory(fence.parent)
        info = fence.lstat()
        if (not stat.S_ISREG(info.st_mode) or info.st_uid or info.st_mode & 0o022
                or fence.read_bytes() != b'[Unit]\nConditionPathExists=!/var/lib/cloudstick-updater/hold\n'):
            raise Stop('service')
        drops.remove(str(fence))
    if (data.get('FragmentPath') != str(unit) or drops != [str(radio)]
            or data.get('NeedDaemonReload') != 'no' or data.get('LoadState') != 'loaded'):
        raise Stop('service')
    pair = data.get('UnitFileState'), data.get('ActiveState')
    if pair == ('enabled', 'active'):
        return 'running'
    if pair == ('disabled', 'inactive'):
        return 'paused'
    if pair[0] in ('enabled', 'disabled'):
        if pair[1] == 'failed':
            return 'failed' if pair[0] == 'enabled' else 'failed-disabled'
        if pair[1] == 'activating':
            return 'starting'
        if pair[1] == 'inactive':
            return 'stopped'
    raise Stop('service')


def bind_account(email):
    if not os.path.lexists(BINDING):
        with BINDING.open('x') as output:
            os.fchmod(output.fileno(), 0o600)
            output.write(digest(email))
            output.flush()
            os.fsync(output.fileno())
    if BINDING.read_text() != digest(email):
        raise Stop('changed')


def require_service(state, destination, content):
    require_context()
    if activation.verified_service_configuration() != (destination, content) or service(content) != state:
        raise Stop('changed')


def pause_for_repair(state, destination, content):
    send('filen-destination', destination)
    approve('review', 'pause-repair')
    require_service(state, destination, content)
    activation.system_command('/usr/bin/systemctl', 'disable', '--now', activation.UNIT)
    stopped = service(content)
    if stopped not in ('paused', 'failed-disabled'):
        raise Stop('service')
    send('filen-paused', 'checked')
    return stopped


def change_service(state, content, destination, email=None, *, offline=False, repair=False):
    action = 'pause' if state == 'running' else 'resume'
    if action == 'resume' and not email:
        raise Stop('profile')
    approve('review', 'restart' if repair else 'pause-offline' if offline else action if email else 'pause-expired')
    if action == 'resume':
        probe('check', destination, digest(email))
    if email:
        bind_account(email)
    require_service(state, destination, content)
    if repair and state == 'failed-disabled':
        activation.system_command('/usr/bin/systemctl', 'reset-failed', activation.UNIT)
        require_service('paused', destination, content)
    activation.system_command('/usr/bin/systemctl', 'disable' if action == 'pause' else 'enable',
                              '--now', activation.UNIT)
    if service(content) != ('paused' if action == 'pause' else 'running'):
        raise Stop('service')


def journey():
    require_context()
    destination, content = activation.verified_service_configuration()
    state = service(content)
    if state == 'starting':
        raise Stop('starting')
    repair = state in ('failed', 'failed-disabled', 'stopped')
    if repair:
        state = pause_for_repair(state, destination, content)
    expected = BINDING.read_text() if BINDING.exists() else ''
    try:
        email, _ = probe('check' if state != 'absent' else 'inspect', destination, expected)
    except Stop as exc:
        if repair and str(exc) == 'network':
            require_service(state, destination, content)
            send('filen-result', 'paused')
            return
        if state == 'running' and not (str(exc) == 'expired' and expected):
            # Pausing the exact installed unit never needs a working cloud account.
            send('filen-destination', destination)
            change_service(state, content, destination, offline=True)
            send('filen-result', 'paused')
            return
        if str(exc) not in ('new', 'expired'):
            raise
        if not expected and (str(exc) == 'expired' or state != 'absent'):
            raise Stop('profile') from None
        if state == 'running':
            send('filen-destination', destination)
            change_service(state, content, destination)
            state = 'paused'
        approve('login', str(exc))
        if service(content) != state:
            raise Stop('changed') from None
        email, _ = probe('login', destination, expected)
        bind_account(email)
        if state != 'absent':
            probe('check', destination, digest(email))
    if state != 'absent':
        send('filen-identity', email)
        send('filen-destination', destination)
        change_service(state, content, destination, email, repair=repair)
        if state != 'running':
            send('filen-running', 'checked')
            probe('check', destination, digest(email))
        send('filen-result', 'paused' if state == 'running' else 'running')
        return

    import account_setup
    attempted = os.path.lexists(STATE / 'filen-folder-attempt')
    mode = 'choose-existing' if attempted and account_setup._LOCAL_GUIDE else 'choose'
    _, chosen = probe(mode, destination, digest(email))
    require_context()
    if service(content) != 'absent' or activation.verified_service_configuration() != (destination, content):
        raise Stop('changed')
    if attempted or os.path.lexists(STATE / 'filen-folder-attempt'):
        # A previous creation may have succeeded. Never repeat it on ambiguous state.
        probe('empty', chosen, digest(email))
    else:
        claim('filen-folder-attempt')
        probe('create', chosen, digest(email))
    bind_account(email)
    if chosen != destination:
        require_context()
        if service(content) != 'absent' or activation.verified_service_configuration() != (destination, content):
            raise Stop('changed')
        with tempfile.NamedTemporaryFile(mode='w', dir=activation.INSTALL_DIR, delete=False) as staged:
            staged.write(render_service(chosen))
            staged.flush()
            os.fsync(staged.fileno())
        unit = activation.INSTALL_DIR / activation.UNIT
        with tempfile.NamedTemporaryFile(dir=activation.INSTALL_DIR, prefix='previous-', delete=False) as old:
            old.write(content.encode())
            old.flush()
            os.fsync(old.fileno())
        os.replace(staged.name, unit)

    def review(actual):
        if actual != chosen:
            raise Stop('changed')
        send('filen-destination', actual)
        approve('review', 'enable')
        probe('empty', actual, digest(email))

    if account_setup._LOCAL_GUIDE:
        activation.activate_filen_backup(desktop=True, graphical_review=review)
    else:
        activation.activate_filen_backup(via_ssh=True, graphical_review=review)
    if service(render_service(chosen)) != 'running':
        raise Stop('service')
    send('filen-running', 'checked')
    probe('check', chosen, digest(email))
    send('filen-result', 'running')


def check_backup(*, sample=False):
    require_context()
    destination, content = activation.verified_service_configuration()
    state = service(content)
    send('backup-state', state)
    expected = BINDING.read_text() if BINDING.exists() else ''
    action = 'check'
    if sample:
        token = ask('sample')  # Only the fixed, locally generated test identifier.
        sample_file(token)
        action = 'sample-' + token
    try:
        probe(action, destination, expected)
        outcome = 'sample' if sample else 'cloud'
    except Stop as exc:
        if str(exc) not in ('missing', 'waiting', 'mismatch', 'new', 'expired', 'network', 'folder'):
            raise
        outcome = str(exc)
    require_context()
    if activation.verified_service_configuration() != (destination, content) or service(content) != state:
        raise Stop('changed')
    send('filen-destination', destination)
    send('backup-result', outcome)


def setup(operation=journey):
    from filen_install import FilenInstallationBlocked
    from account_events import CODES
    try:
        operation()
        return
    except Stop as exc:
        code = str(exc) if CODES['account-error'].fullmatch(str(exc)) else 'unknown'
    except InvalidDestination:
        code = 'destination'
    except activation.UsbAttached:
        code = 'usb-detach'
    except activation.UsbSourceUnavailable:
        code = 'usb-source'
    except FilenInstallationBlocked:
        code = 'version'
    except FileExistsError:
        code = 'attempt'
    except Exception:
        code = 'guard'
    send('account-error', code)
    raise SystemExit(1)
