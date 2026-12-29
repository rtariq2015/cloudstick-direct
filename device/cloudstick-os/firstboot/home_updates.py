"""Unprivileged Home-only updates. The installed supervisor never updates itself."""
import fcntl
import hashlib
import http.client
import json
import os
import re
import signal
import socket
import subprocess
import sys
import tempfile
from contextlib import ExitStack, contextmanager
from pathlib import Path

HERE = Path(__file__).resolve().parent
TRUST = Path('/etc/cloudstick-home.pub')
LOCAL = Path('/var/lib/cloudstick-home/preview33.json')
STATE = Path.home() / '.cloudstick-home-33.json'
MODULES = ('dashboard.py', 'dashboard_ui.py', 'recovery_tools.py')
CHANNEL = 'cloudstick-home-33-arm64'
LIMIT = 256 * 1024
ERRORS = (OSError, ValueError, TypeError, RecursionError, subprocess.SubprocessError,
          http.client.HTTPException)
BASE = ''
HANDSHAKE = None


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(',', ':'), ensure_ascii=True) + '\n'


def payload(folder, revision):
    return canonical({'channel': CHANNEL, 'revision': revision,
                      'files': {name: (folder / name).read_text() for name in MODULES}})


def bounded(path, limit):
    with path.open('rb') as stream:
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise ValueError('Oversized input')
    return data.decode('ascii')


def verify(raw):
    if len(raw) > LIMIT:
        raise ValueError
    envelope = json.loads(raw)
    if not isinstance(envelope, dict) or canonical(envelope) != raw or set(envelope) != {'body', 'signature'}:
        raise ValueError
    body, signature = envelope['body'], envelope['signature']
    if not isinstance(body, str) or not isinstance(signature, str):
        raise TypeError
    key = bounded(TRUST, 512).strip()
    if not re.fullmatch(r'ssh-ed25519 [A-Za-z0-9+/]{68}', key):
        raise ValueError
    with tempfile.TemporaryDirectory() as scratch:
        signers = Path(scratch) / 'allowed_signers'
        sig = Path(scratch) / 'signature'
        signers.write_text(f'cloudstick-home {key}\n')
        sig.write_bytes(signature.encode('ascii'))
        subprocess.run(['/usr/bin/ssh-keygen', '-Y', 'verify', '-f', str(signers),
                        '-I', 'cloudstick-home', '-n', CHANNEL, '-s', str(sig)],
                       input=body.encode('ascii'), stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL, timeout=8, check=True)
    data = json.loads(body)
    if (not isinstance(data, dict) or set(data) != {'channel', 'revision', 'files'}
            or canonical(data) != body or data['channel'] != CHANNEL
            or type(data['revision']) is not int or not 0 < data['revision'] < 2**31
            or not isinstance(data['files'], dict) or set(data['files']) != set(MODULES)
            or not all(isinstance(v, str) and v for v in data['files'].values())):
        raise ValueError
    return data


def fetch():
    if not TRUST.is_file():
        raise ValueError('Publisher unavailable')
    if LOCAL.is_file():
        return bounded(LOCAL, LIMIT)
    return bounded_process('--download', 20)


def bounded_process(mode, seconds):
    # The verifier inherits this private process group. Stop both on timeout.
    proc = subprocess.Popen(['/usr/bin/python3', '-ISB', str(HERE / 'home_updates.py'), mode],
                            start_new_session=True, stdin=subprocess.DEVNULL,
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    try:
        try:
            data, _ = proc.communicate(timeout=seconds)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            proc.wait(timeout=1)
            raise
    finally:
        proc.stdout.close()
    if proc.returncode or len(data) > LIMIT:
        raise ValueError
    return data.decode('ascii')


def check_offer():
    from cloudstick_link import home_check
    try:
        result = bounded_process('--check-offer', 30)
        if result in ('publisher_unconfigured', 'update_already_queued', 'update_available', 'no_newer_update'):
            return result
        report = json.loads(result)
        if isinstance(report, dict) and report == home_check(report):
            return report
    except ERRORS:
        pass
    return 'check_unconfirmed'


def _live_path(data):
    # Name the lock for the actual verified content, not just its revision.
    key = hashlib.sha256(canonical(data).encode('ascii')).hexdigest()
    return STATE.with_name('.cloudstick-home-live-' + key)


@contextmanager
def live_home(data):
    """Only the launcher holds this lock, from acknowledgement until exit."""
    path = _live_path(data)
    with ExitStack() as scope:
        try:
            handle = scope.enter_context(path.open('ab'))
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            # Storage trouble must not prevent opening the original desktop.
            yield
            return
        try:
            yield
        finally:
            try:
                path.unlink(missing_ok=True)
            except OSError:
                pass  # A leftover file alone cannot confirm a running copy.


def observed(data):
    try:
        with _live_path(data).open('rb') as handle:
            try:
                fcntl.flock(handle, fcntl.LOCK_SH | fcntl.LOCK_NB)
            except BlockingIOError:
                return True
    except OSError:
        pass
    return False


def offer_report():
    if not TRUST.is_file():
        return 'publisher_unconfigured'
    local = load()
    if local['pending'] is not None:
        return 'update_already_queued'
    offered = verify(bounded(LOCAL, LIMIT) if LOCAL.is_file() else download())
    active = verify(local['active']) if local['active'] else None
    revision = active['revision'] if active else 0
    # An attempt prevents automatic replay. Only verified, activated content
    # can establish a match. Discard a snapshot changed during network I/O.
    if local != load() or revision > local['highest']:
        raise ValueError
    if not observed(active):
        return 'check_unconfirmed'
    return {'status': offer_status(local, active, offered), 'home_revision': revision,
            'home_outcome': local['event']}


def offer_status(local, active, offered):
    if offered['revision'] > local['highest']:
        return 'update_available'
    if active == offered and local['event'] == 'installed' and offered['revision'] == local['highest']:
        return 'home_current'
    return 'home_held'


def inspect_offer():
    report = offer_report()
    return report['status'] if isinstance(report, dict) else report


def download():
    conn = http.client.HTTPSConnection('raw.githubusercontent.com', timeout=10)
    try:
        conn.request('GET', '/rtariq2015/cloudstick-direct/main/releases/home/preview33.json')
        response = conn.getresponse()
        if response.status != 200:
            raise ValueError('Channel unavailable')
        data = response.read(LIMIT + 1)
        if len(data) > LIMIT:
            raise ValueError
        return data.decode('ascii')
    finally:
        conn.close()


def initial():
    return {'active': BASE, 'previous': None, 'pending': None, 'highest': 0,
            'automatic': False, 'event': 'base'}


def load():
    try:
        state = json.loads(bounded(STATE, LIMIT * 8))
    except FileNotFoundError:
        return initial()
    if (not isinstance(state, dict) or set(state) != set(initial())
            or type(state['highest']) is not int or state['highest'] < 0
            or type(state['automatic']) is not bool or not isinstance(state['active'], str)
            or not isinstance(state['event'], str)
            or any(v is not None and (not isinstance(v, str) or len(v) > LIMIT)
                   for v in (state['active'], state['previous'], state['pending']))):
        raise ValueError
    return state


def save(state):
    raw = canonical(state).encode('ascii')
    if len(raw) > LIMIT * 8:
        raise ValueError
    with tempfile.NamedTemporaryFile(dir=STATE.parent, delete=False) as tmp:
        try:
            tmp.write(raw)
            tmp.flush()
            os.fsync(tmp.fileno())
            os.replace(tmp.name, STATE)
            fd = os.open(STATE.parent, os.O_DIRECTORY)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)
        finally:
            Path(tmp.name).unlink(missing_ok=True)
    if (HERE / 'image-edition').is_file():
        import event_history
        event_history.record({'home_update': state.get('event')})


def stage(raw, automatic=False):
    revision = verify(raw)['revision']
    state = load()
    if state['pending'] is not None or revision <= state['highest']:
        raise ValueError('Already tried')
    if automatic and not state['automatic']:
        raise ValueError('Automatic updates disabled')
    save(dict(state, pending=raw, highest=revision, event='queued'))


def rollback():
    state = load()
    if state['pending'] is not None or state['previous'] is None:
        raise ValueError
    save(dict(state, pending=state['previous'], automatic=False, event='restore'))


def ready():
    if HANDSHAKE is not None:
        HANDSHAKE.sendall(b'R')
        if HANDSHAKE.recv(1) != b'Y':
            raise SystemExit(1)
        HANDSHAKE.close()


def run_signed(data, autostart, commit, timeout=60):
    """Do not mark healthy until the actual Home window reaches its GTK loop."""
    with tempfile.TemporaryDirectory() as folder:
        for name, source in data['files'].items():
            (Path(folder) / name).write_text(source)
        parent, child = socket.socketpair()
        with parent, child:
            command = [sys.executable, '-IB', str(HERE / 'home_updates.py'),
                       folder, str(child.fileno()), str(int(autostart))]
            proc = subprocess.Popen(command, pass_fds=(child.fileno(),))
            child.close()
            try:
                parent.settimeout(timeout)
                if parent.recv(1) != b'R':
                    raise ValueError('Home failed to start')
                commit()
                parent.sendall(b'Y')
            except BaseException:
                proc.kill()
                proc.wait()
                raise
        if proc.wait() != 0:
            raise ValueError('Updated Home exited unexpectedly')


def fallback(state, event):
    # Keep only a distinct signed predecessor for an explicit restore. The
    # packaged Home is already running and must not become its own rollback.
    previous = state['previous']
    try:
        if not previous or previous == state['active'] or verify(previous)['revision'] >= state['highest']:
            previous = None
    except ERRORS:
        previous = None
    save(dict(state, active=BASE, previous=previous, automatic=False, event=event))


def supervised(data, autostart, runner, commit):
    """After the startup acknowledgement only the current on-disk state counts."""
    started = False

    def acknowledge():
        nonlocal started
        commit()
        lifetime.enter_context(live_home(data))
        started = True

    try:
        with ExitStack() as lifetime:
            runner(data, autostart, acknowledge)
    except ERRORS:
        if not started:
            raise
        # The child can have queued a new release or an explicit rollback.
        # Never feed this late exit to the pre-launch recovery handlers.
        try:
            latest = load()
            if latest['pending'] is None:
                fallback(latest, 'late')
                return False
        except ERRORS:
            # Do not overwrite ambiguous state or replay the crashed release.
            return False
        # End this session. Consume the saved decision only on the next launch.
    return True


def activate(autostart, runner=run_signed):
    """Consume the trial durably first. A power cut leaves the old version active."""
    state = load()
    trial = state['pending']
    if trial is not None:
        restoring = state['event'] == 'restore'
        auto = state['automatic']
        state = dict(state, pending=None, automatic=False, event='interrupted')
        save(state)
        try:
            data = verify(trial) if trial else None
            revision = data['revision'] if data else 0
            if restoring:
                if trial != state['previous']:
                    raise ValueError
            elif revision != state['highest'] or not revision:
                raise ValueError
            updated = dict(state, active=trial, previous=None if restoring else state['active'],
                           automatic=auto and not restoring, event='restored' if restoring else 'installed')
            if not trial:
                save(updated)
                return False
            return supervised(data, autostart, runner, lambda: save(updated))
        except ERRORS:
            state = dict(state, event='failed')
            save(state)
    if state['active']:
        try:
            return supervised(verify(state['active']), autostart, runner, lambda: None)
        except ERRORS:
            fallback(state, 'fallback')
    return False


def launch(autostart):
    import home
    os.umask(0o077)
    with (Path.home() / '.cloudstick-launch.lock').open('a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return
        if home.preferences()[1] is True:
            try:
                if activate(autostart):
                    return
            except ERRORS:
                pass
        with live_home(None):
            home.run(autostart)


if __name__ == '__main__':
    if sys.argv[1:] in (['--download'], ['--check-offer']):
        if os.getuid() != 1000 or os.geteuid() != 1000 or not sys.flags.isolated or not TRUST.is_file():
            raise SystemExit(1)
        try:
            result = download() if sys.argv[1] == '--download' else offer_report()
            sys.stdout.write(canonical(result) if isinstance(result, dict) else result)
        except ERRORS:
            raise SystemExit(1) from None
        raise SystemExit(0)
    if os.getuid() != 1000 or os.geteuid() != 1000 or len(sys.argv) != 4:
        raise SystemExit(1)
    sys.path[:0] = [sys.argv[1], str(HERE)]
    import home
    import home_updates
    home_updates.HANDSHAKE = socket.socket(fileno=int(sys.argv[2]))
    home.run(sys.argv[3] == '1')
