"""Signed CloudStick updates. Never run first boot, format media or import account data."""
import fcntl
import json
import os
import shutil
import socket
import stat
import struct
import subprocess
import sys
import tempfile
import time
from contextlib import ExitStack, contextmanager
from pathlib import Path

HERE = Path(__file__).resolve().parent
if __name__ == '__main__':
    if (os.getuid() or os.geteuid() or not sys.flags.isolated
            or HERE != Path('/usr/lib/cloudstick-updater') or sys.argv[1:] not in ([], ['--recover'], ['--resume'])):
        raise SystemExit(2)
    sys.path.insert(0, str(HERE))

import companions
import github_release
import private_bundle
import site_update as site
import update_plan
import usb_release

import release
from release import need

ROOT = Path('/var/lib/cloudstick-updater')
PUBLIC = Path('/var/lib/cloudstick-public-status')
RECEIPT = PUBLIC / 'installation.json'
REPORT = PUBLIC / 'updates.json'
STATE = ROOT / 'transaction.json'
HELPER = Path('/usr/lib/cloudstick-installer')
UNITS = Path('/etc/systemd/system')
INSTALLER_LOCK = Path('/run/cloudstick-installer.lock')
FILEN = 'cloudstick-filen-usb.service'
OBSERVE = 'cloudstick-observe.timer'
BASELINE = (site.TIMER, site.WEB, 'cloudstick-usb-watch.service')
SCAN = UNITS / (FILEN + '.d/85-usb-scan-415.conf')
PACKAGES = ('cloudstick-installer', 'cloudstick-first-setup')
ERRORS = (OSError, ValueError, KeyError, TypeError, IndexError, RecursionError, subprocess.SubprocessError)
ENV = {'PATH': '/usr/sbin:/usr/bin:/sbin:/bin', 'LC_ALL': 'C', 'DEBIAN_FRONTEND': 'noninteractive'}


def trusted(path):
    for parent in (*reversed(path.parents), path):
        info = parent.lstat()
        need(stat.S_ISDIR(info.st_mode) and info.st_uid == 0 and not info.st_mode & 0o022)


def raw(path, limit=release.LIMIT):
    trusted(path.parent)
    fd = os.open(path, os.O_NOFOLLOW | os.O_RDONLY | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        info = os.fstat(fd)
        need(stat.S_ISREG(info.st_mode) and not info.st_uid and not info.st_mode & 0o022
             and info.st_size <= limit)
        data = stream.read(limit + 1)
        need(len(data) <= limit)
        return data


def atomic(path, data, mode=0o600):
    trusted(path.parent)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        tmp = Path(stream.name)
        try:
            stream.write(data)
            stream.flush()
            os.fchmod(stream.fileno(), mode)
            os.fsync(stream.fileno())
            os.replace(tmp, path)
            fd = os.open(path.parent, os.O_DIRECTORY)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)
        finally:
            tmp.unlink(missing_ok=True)


def report(event):
    try:
        rows = json.loads(raw(REPORT, 16384))
    except FileNotFoundError:
        rows = []
    need(isinstance(rows, list))
    if not rows or rows[-1][1] != event:
        atomic(REPORT, release.canonical((rows + [[int(time.time()), event]])[-128:]), 0o644)
    else:
        # A previous rename may be visible but its directory sync interrupted.
        # Finish that sync before discarding any journal reminder.
        sync_directory(REPORT.parent)


def command(*args, timeout=60, **kw):
    return subprocess.run(args, stdin=subprocess.DEVNULL, capture_output=True, env=ENV, cwd='/',
                          timeout=timeout, check=True, **kw).stdout


def fetch(name):
    try:
        return command('/usr/bin/python3', '-ISB', HERE / 'github_fetch.py', name, user='nobody',
                       group='nogroup', extra_groups=[], timeout=100)
    except subprocess.CalledProcessError as exc:
        if exc.returncode == 2:
            raise ValueError('Rejected GitHub response') from None
        raise OSError('Release unavailable') from None


def system(*args):
    return command('/usr/bin/systemctl', *args).decode().strip()


def active(unit):
    return system('show', unit, '-p', 'ActiveState', '--value') == 'active'


def installed():
    result = []
    for package in PACKAGES:
        data = command('/usr/bin/dpkg-query', '-s', package).decode().splitlines()
        need('Status: install ok installed' in data)
        result.append(next((line[9:] for line in data if line.startswith('Version: ')), None))
    return result


def validate_completion(version):
    code = """import sys,subprocess
sys.path.insert(0,'/usr/lib/cloudstick-installer/setup')
import card_completion as c
r=c.installation_receipt(sys.argv[1])
s=c.first_boot_status(r,lambda args:subprocess.check_output(args,text=True,timeout=10))
if r!='recorded' or s!='locally-installed':sys.exit(1)
"""
    command('/usr/bin/python3', '-ISB', '-c', code, version, timeout=25)


def disconnected():
    folder = Path('/sys/class/udc')
    controllers = list(folder.iterdir()) if folder.is_dir() else []
    return bool(controllers) and all((p / 'state').read_text().strip() == 'not attached' for p in controllers)


GADGET = 'cloudstick-gadget.service'
REFRESH = 'cloudstick-direct-refresh.service'
COLLECT = 'cloudstick-observe.service'
HOLD = ROOT / 'hold'
SOCK = Path('/run/cloudstick-update.sock')
GATE = b'[Unit]\nConditionPathExists=!/var/lib/cloudstick-updater/hold\n'


WATCHER = companions.UNIT.name
GUARDED = (FILEN, GADGET, REFRESH, COLLECT, WATCHER, site.TIMER, site.GUARDIAN, site.WEB)
WEB_TRIAL = Path('/run/cloudstick-website-trial')


def gate_content(unit):
    if unit != site.WEB:
        return GATE
    # Only the fully switched website gets a temporary, boot-local trial.
    return (b'[Unit]\nConditionPathExists=|!/var/lib/cloudstick-updater/hold\n'
            b'ConditionPathExists=|/run/cloudstick-website-trial\n')


def gate(unit):
    return UNITS / (unit + '.d/79-cloudstick-transaction.conf')


def sync_directory(path):
    fd = os.open(path, os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def reserve():
    # Never take ownership of an administrator's pre-existing overrides.
    trusted(UNITS)
    need(not os.path.lexists(WEB_TRIAL))
    for unit in GUARDED:
        guard = gate(unit)
        need(not os.path.lexists(guard))
        if os.path.lexists(guard.parent):
            trusted(guard.parent)


def arm():
    # All start conditions must be durable and loaded before stopping anything.
    for unit in GUARDED:
        guard = gate(unit)
        guard.parent.mkdir(mode=0o755, exist_ok=True)
        trusted(guard.parent)
        sync_directory(UNITS)
        with tempfile.NamedTemporaryFile(dir=guard.parent) as out:
            out.write(gate_content(unit))
            out.flush()
            os.fchmod(out.fileno(), 0o644)
            os.fsync(out.fileno())
            os.link(out.name, guard)
        sync_directory(guard.parent)
    atomic(HOLD, b'held')
    system('daemon-reload')
    gates()


def phase(unit):
    return system('show', unit, '-p', 'ActiveState', '--value')


def connected_release(running, supervised):
    """Only user-confirmed jobs may attempt the ejected-drive handshake."""
    need(supervised and running and active(FILEN) and active(GADGET) and active(WATCHER))
    unit = usb_release.ejected()
    with usb_release.capture(unit, preliminary=True) as ticket:
        return unit, ticket


def idle(running, private=False):
    """Preflight only. The worker itself must grant the actual pause."""
    if not disconnected():
        try:
            connected_release(running, private)
        except ERRORS:
            return False
        return True
    if running:
        return active(FILEN)
    return phase(FILEN) == 'inactive' and (
        system('show', FILEN, '-p', 'LoadState', '--value') == 'not-found'
        or system('show', FILEN, '-p', 'UnitFileState', '--value') == 'disabled')


def gates():
    for unit in GUARDED:
        need(raw(gate(unit)) == gate_content(unit))
        if system('show', unit, '-p', 'LoadState', '--value') != 'not-found':
            need(str(gate(unit)) in system('show', unit, '-p', 'DropInPaths', '--value').split())


def excluded():
    need(raw(HOLD) == b'held')
    for unit in GUARDED:
        need(phase(unit) == 'inactive')
    need(disconnected() and not Path('/sys/module/g_mass_storage').exists())
    gadgets = Path('/sys/kernel/config/usb_gadget')
    if gadgets.exists():
        need(all(not (p / 'UDC').read_text().strip() for p in gadgets.iterdir()))


def pause_worker(released=None, locks=None):
    pid = int(system('show', FILEN, '-p', 'MainPID', '--value'))
    need(pid > 1)
    SOCK.unlink(missing_ok=True)
    with socket.socket(socket.AF_UNIX) as listener:
        listener.bind(str(SOCK))
        try:
            os.chown(SOCK, 0, 1000)
            SOCK.chmod(0o660)
            listener.listen(1)
            listener.settimeout(65)
            peer, _ = listener.accept()
            with peer:
                peer.settimeout(3)
                identity = struct.unpack('3i', peer.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))
                need(identity[:2] == (pid, 1000) and peer.recv(1) == b'P')
                need(int(system('show', FILEN, '-p', 'MainPID', '--value')) == pid)
                need(active(FILEN))
                if released is None:
                    need(disconnected())
                else:
                    unit, ticket = released
                    # Only take the exclusive lock after the worker finishes
                    # its scan. Keep it through watcher and gadget shutdown.
                    need(locks.enter_context(usb_release.capture(unit)) == ticket)
                    need(active(WATCHER) and active(GADGET))
                system('stop', FILEN)
                need(phase(FILEN) == 'inactive')
                need(system('show', FILEN, '-p', 'Result', '--value') == 'success')
        finally:
            SOCK.unlink(missing_ok=True)


def quiesce(state, released=None, *, supervised=False):
    gates()
    with ExitStack() as locks:
        if released is not None:
            need((supervised or state.get('private_delivery')) and state['filen'] and state['gadget']
                 and WATCHER in state['running'])
        if state['filen']:
            pause_worker(released, locks)
        stop_services(state, released)


def stop_services(state, released):
    need(phase(FILEN) == 'inactive')
    if active(OBSERVE):
        system('stop', OBSERVE)
    need(phase(COLLECT) == phase(REFRESH) == 'inactive')
    if 'site' in state:
        for unit in (site.TIMER, site.WEB):
            need(active(unit) == (unit in state['running']))
        if site.TIMER in state['running']:
            system('stop', site.TIMER)
        # Never interrupt a running Guardian check or radio recovery.
        need(phase(site.GUARDIAN) == 'inactive')
        if site.WEB in state['running']:
            system('stop', site.WEB)
    if WATCHER in state['running']:
        need(active(WATCHER))
        system('stop', WATCHER)
    need(phase(WATCHER) == 'inactive')
    if state['gadget']:
        need(active(GADGET))
        if released is None:
            need(disconnected())
        else:
            # The watcher removed its runtime directory on stop. Re-read
            # the kernel device itself before unloading the gadget.
            need(usb_release.ejected() == released[0])
        system('stop', GADGET)
    excluded()


def release_hold(state, boot):
    # Idempotent even if the last attempt exited halfway through cleanup.
    for unit in GUARDED:
        guard = gate(unit)
        if os.path.lexists(guard):
            need(raw(guard) == gate_content(unit))
            guard.unlink()
            sync_directory(guard.parent)
    system('daemon-reload')
    for unit in GUARDED:
        drops = system('show', unit, '-p', 'DropInPaths', '--value').split()
        need(str(gate(unit)) not in drops)
    HOLD.unlink(missing_ok=True)
    sync_directory(ROOT)


@contextmanager
def installer_lock():
    """Share the account helper's lock for decisions that can restart backup."""
    trusted(INSTALLER_LOCK.parent)
    fd = os.open(INSTALLER_LOCK, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
    try:
        info = os.fstat(fd)
        need(stat.S_ISREG(info.st_mode) and info.st_uid == 0 and info.st_nlink == 1
             and stat.S_IMODE(info.st_mode) == 0o600)
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield
    finally:
        os.close(fd)


def worker_identity():
    # Read the service instance together. A restarted process may reuse a PID.
    output = system('show', FILEN, '-p', 'ActiveState,SubState,MainPID,InvocationID,UnitFileState')
    fields = dict(row.split('=', 1) for row in output.splitlines())
    need(fields['UnitFileState'] == 'enabled')
    need(fields['ActiveState'] == 'active' and fields['SubState'] == 'running')
    pid, invocation = int(fields['MainPID']), fields['InvocationID']
    need(pid > 1 and len(invocation) == 32 and all(c in '0123456789abcdef' for c in invocation))
    need(int(invocation, 16) != 0)
    return pid, invocation


def worker_ready(expected=None):
    """Wait for the service that opened its queue, never a replacement or stale report."""
    identity = worker_identity()
    need(expected is None or identity == expected)
    pid, invocation = identity
    deadline = time.monotonic() + 45
    while True:
        with socket.socket(socket.AF_UNIX) as peer:
            peer.settimeout(2)
            try:
                peer.connect(f'\0cloudstick-ready-{invocation}-{pid}')
            except ConnectionRefusedError:
                if expected is not None or time.monotonic() >= deadline:
                    raise
                time.sleep(0.5)
                need(worker_identity() == identity)
                continue
            credentials = struct.unpack('3i', peer.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))
            need(credentials[:2] == (pid, 1000) and peer.recv(1) == b'R')
            need(worker_identity() == identity)
            return identity


def start_required(unit):
    if unit == FILEN:
        # The journal says what *was* running. A later accepted pause
        # (including one between boots) disables the unit and wins.
        preference = system('show', unit, '-p', 'UnitFileState', '--value')
        if preference == 'disabled':
            need(phase(unit) == 'inactive')
            return False
        need(preference == 'enabled')
    if phase(unit) == 'inactive':
        system('start', unit)
    need(active(unit))
    return True


def trial_website(state):
    if site.WEB not in state['running']:
        return
    # Keep the storage and Guardian holds. A failed authentication check
    # goes through normal trial rollback, before any worker is released.
    with WEB_TRIAL.open('xb'):
        try:
            start_required(site.WEB)
            site.challenge(sys.modules[__name__])
        finally:
            WEB_TRIAL.unlink()


def resume(state, boot):
    result = state['outcome']
    need(result in ('waiting', 'confirmed', 'recovered'))
    try:
        if 'kit' in state:
            version = companions.version(state, result == 'confirmed')
            companions.verify_side(sys.modules[__name__], state, result == 'confirmed')
            validate_completion(version)
            if result != 'confirmed':
                verify_receipt(state, upgraded=False)
        if 'site' in state:
            # A stop halfway through arming or releasing the holds can leave
            # systemd's cached drop-ins out of sync. Reconcile them before
            # verifying the services, keeping the hold until verification passes.
            system('daemon-reload')
            site.verify(sys.modules[__name__], state, result == 'confirmed')
        release_hold(state, boot)
        # Early boot runs before the services. Leave a durable task for the
        # post-boot reconciler instead of waiting on our own ordering barrier.
        if boot:
            return
        if 'site' in state:
            if site.WEB in state['running']:
                start_required(site.WEB)
                site.challenge(sys.modules[__name__])
            if site.TIMER in state['running']:
                start_required(site.TIMER)
        if state.get('gadget'):
            start_required(GADGET)
        if WATCHER in state.get('running', ()):
            start_required(WATCHER)
        if state.get('observer') or result == 'confirmed':
            start_required(OBSERVE)
        running = state.get('filen') and start_required(FILEN)
        if result == 'confirmed':
            if running:
                instance = worker_ready()
            system('start', COLLECT)
            need(system('show', COLLECT, '-p', 'Result', '--value') == 'success')
        for unit in state['running']:
            need(active(unit))
        # Keep final verification inside the installation lock, including on
        # resume after interruption. Never announce success before it passes.
        if result == 'confirmed' and ('kit' in state or state.get('private_delivery')):
            need(not os.path.lexists(HOLD))
            verify_migration(state, state['files'])
            verify_packages(ROOT / str(state['revision']), state['files'], True)
        if running:
            if result == 'confirmed':
                worker_ready(instance)
            elif 'kit' in state:
                # Both sides of this transition can prove that the queue reopened.
                worker_ready()
            else:
                # A restored 42.15 worker predates the readiness protocol.
                need(active(FILEN))
    except ERRORS:
        failures = state.get('failures', 0) + 1
        journal(dict(state, failures=failures), 'attention' if failures >= 2 else 'resuming')
        report('recovery-required')
        return
    # Commit the verified outcome and the outstanding history write together.
    # A restart here must only finish reporting, never repeat package work.
    if result == 'waiting':
        final = state['previous_state']
    else:
        final = {k: v for k, v in state.items() if k not in ('outcome', 'failures')}
        final['phase'] = result
    pending = dict(final, pending_report=result)
    journal(pending, final['phase'])
    publish_pending(pending)


def publish_pending(state):
    """Under the updater lock, repair only a recorded, unfinished history write."""
    if 'pending_report' not in state:
        return state
    result = state['pending_report']
    phase = state['phase']
    need(phase in ('ready', 'confirmed', 'recovered') and not os.path.lexists(HOLD))
    need(result == 'waiting' or (result in ('confirmed', 'recovered') and result == phase))
    # report() skips a matching last entry, including after an interrupted cleanup.
    report(result)
    final = {k: v for k, v in state.items() if k != 'pending_report'}
    journal(final, phase)
    return final


def finish(state, result, boot=False):
    # The package result is durable before release. Only resume services from
    # this phase, never replace packages underneath a running worker.
    pending = dict(state, outcome=result)
    journal(pending, 'resuming')
    resume(pending, boot)


def recover(state, boot=False):
    folder = ROOT / str(int(state['revision']))
    need(state['phase'] == 'trial' or ('kit' in state and state['phase'] == 'restoring'))
    if 'kit' in state:
        need(state.get('restore_attempts', 0) < 2)
        state = dict(state, restore_attempts=state.get('restore_attempts', 0) + 1)
    gates()
    if 'site' in state:
        need(raw(HOLD) == b'held')
        WEB_TRIAL.unlink(missing_ok=True)
        if phase(site.WEB) != 'inactive':
            system('stop', site.WEB)
            if phase(site.WEB) == 'failed':
                system('reset-failed', site.WEB)
    excluded()
    files = state['files']
    verify_packages(folder, files, True)
    receipt = raw(folder / 'receipt', 2048)
    need(release.digest(receipt) == state['original'])
    excluded()
    journal(state, 'restoring')
    install(folder, True)
    verify_packages(folder, files, True, compare=True)
    if 'kit' in state:
        companions.switch(sys.modules[__name__], state, restore=True)
    if 'site' in state:
        site.switch(sys.modules[__name__], state, restore=True)
    if state['scanner']:
        atomic(SCAN, raw(folder / 'scanner'), 0o644)
    atomic(RECEIPT, receipt, 0o644)
    if 'kit' in state:
        validate_completion(companions.version(state, False))
    system('daemon-reload')
    excluded()
    finish(state, 'recovered', boot)


def compare_member(installed, expected):
    # Extracted by dpkg-deb as root. Refuse even more restrictive local edits
    # instead of silently broadening access on installation or rollback.
    trusted(installed.parent)
    have = installed.lstat()
    want = expected.lstat()
    need((have.st_mode, have.st_uid, have.st_gid) == (want.st_mode, want.st_uid, want.st_gid))
    if stat.S_ISREG(want.st_mode):
        need(have.st_nlink == 1 and raw(installed) == expected.read_bytes())
    else:
        need(stat.S_ISDIR(want.st_mode))


# The publisher can replace CloudStick software only. Platform integration
# changes require a newer capability, even with both signatures.
APP_PATHS = {
    'cloudstick-installer': ('usr/lib/cloudstick-installer', {
        'usr/bin/cloudstick-manager', 'usr/bin/cloudstick-setup',
        'usr/share/applications/cloudstick-manager.desktop',
        'usr/share/applications/cloudstick-setup.desktop'}),
    'cloudstick-first-setup': ('usr/share/cloudstick-first-setup', {
        'etc/xdg/autostart/cloudstick-direct-mcp.desktop', 'etc/xdg/autostart/cloudstick-first-setup.desktop',
        'usr/bin/cloudstick-mcp', 'usr/lib/systemd/system/cloudstick-observe.service',
        'usr/lib/systemd/system/cloudstick-observe.timer', 'usr/share/applications/cloudstick-first-setup.desktop',
        'usr/share/applications/cloudstick-home.desktop', 'usr/share/doc/cloudstick-first-setup/copyright'}),
}


def app_path(package, path, directory):
    prefix, fixed = APP_PATHS[package]
    if directory:
        return path == prefix or any(n.startswith(path + '/') for n in (*fixed, prefix)) or path.startswith(prefix + '/')
    return path in fixed or path.startswith(prefix + '/')


def verify_packages(folder, files, previous, compare=False):
    names = release.NAMES[:2] if previous else release.NAMES[2:]
    versions = []
    for name, package, arch in zip(names, PACKAGES, ('all', 'arm64')):
        item = files[name]
        path = folder / name
        release.validate_asset(item, raw(path))
        for field, value in [('Package', package), ('Version', item['version']), ('Architecture', arch)]:
            need(command('/usr/bin/dpkg-deb', '-f', path, field).decode().strip() == value)
        versions.append(item['version'])
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            tree = Path(tmp)
            command('/usr/bin/dpkg-deb', '-R', path, tree)
            need({x.name for x in (tree / 'DEBIAN').iterdir()} == {'control'})
            for p in tree.rglob('*'):
                need(not p.is_symlink())
                rel = p.relative_to(tree)
                if rel.parts[0] == 'DEBIAN':
                    continue
                need(app_path(package, str(rel), p.is_dir()))
                need(p.is_file() or p.is_dir())
                info = p.stat()
                need(not info.st_mode & 0o6022 and info.st_uid == info.st_gid == 0)
                need(not p.is_file() or info.st_nlink == 1)
                if compare:
                    compare_member(Path('/') / rel, p)
    if compare:
        need(installed() == versions)
    return versions


def validate_overrides(folder):
    """An old executable override would hide the new site. Leave such installs unchanged."""
    for unit in (FILEN, 'cloudstick-guardian.service', 'cloudstick-direct-ui.service'):
        for filename in system('show', unit, '-p', 'DropInPaths', '--value').split():
            drop = Path(filename)
            if unit == FILEN and drop == gate(unit):
                need(raw(drop) == GATE)
                continue
            need(drop.parent == UNITS / (unit + '.d'))
            allowed = {'90-radio.conf', 'recovery.conf', 'wifi-timeout.conf'}
            if unit == FILEN:
                allowed.add(SCAN.name)
            need(drop.name in allowed)
            raw(drop, 65536)
    with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
        command('/usr/bin/dpkg-deb', '-x', folder / 'new-helper.deb', tmp)
        product = Path(tmp) / HELPER.relative_to('/')
        if not os.path.lexists(SCAN):
            return False
        expected = '[Service]\n'
        for name in ('protection.py', 'source.py'):
            override = SCAN.parent / 'usb-scan-415' / name
            target = HELPER / 'setup/protected' / name
            need(raw(override) == (product / 'setup/protected' / name).read_bytes())
            expected += f'BindReadOnlyPaths={override}:{target}\n'
        need(raw(SCAN) == expected.encode() and not os.path.lexists(SCAN.with_suffix('.retired')))
        return True


def install(folder, previous):
    names = release.NAMES[:2] if previous else release.NAMES[2:]
    command('/usr/bin/dpkg', '--install', *(folder / n for n in names), timeout=360)


def read_state():
    try:
        content = raw(STATE, 65536)
    except FileNotFoundError:
        return {'phase': 'ready', 'revision': 0}
    state = json.loads(content)
    if 'transition' in state:
        check_transition(state)
    return state


def check_transition(state):
    # Boot recovery uses the exact previously authorized step, even offline
    # after expiry. Never resolve an unfinished step from today's release.
    step = state['transition']
    update_plan.transition(step)
    need(step['revision'] == state['revision'] and step['files'] == state['files'])
    saved = raw(ROOT / str(state['revision']) / 'step.json', 16384)
    need(saved == release.canonical(step) and release.digest(saved) == state['step_sha256'])
    if 'kit' in state:
        need(state['kit'] == companions.expected_kit(state))


def journal(state, phase):
    atomic(STATE, release.canonical(dict(state, phase=phase)))


def private_result(state):
    """One receipt per signed plan. Rolling back any step ends that attempt."""
    phase = state.get('phase')
    if (state.get('private_delivery') is not True or phase not in ('confirmed', 'recovered')
            or any(key in state for key in ('pending_report', 'outcome', 'failures'))):
        return None
    step = state['revision']
    plan = state.get('plan_revision', step)
    update_plan.number(step)
    update_plan.number(plan)
    need(step <= plan)
    if phase == 'confirmed' and step != plan:
        return None
    update_plan.checksum(state['private_digest'])
    return [state['private_digest'], plan, phase]


def completed_history(state):
    """Preserve the original three-field wire and history format."""
    rows = list(state.get('completed', []))
    need(len(rows) <= 16)
    for identity, revision, result in rows:
        update_plan.checksum(identity)
        update_plan.number(revision)
        need(result in ('confirmed', 'recovered'))
    current = private_result(state)
    if current:
        rows.append(current)
    return rows[-16:]


def partial_history(state):
    """Keep unfinished plans separate from the final receipts used by older readers."""
    rows = list(state.get('paused_plans', []))
    need(len(rows) <= 16)
    if (state.get('private_delivery') is True and state.get('phase') == 'confirmed'
            and 'transition' in state and state['revision'] < state['plan_revision']
            and not any(k in state for k in ('pending_report', 'outcome', 'failures'))):
        # read_state verified the signed step against the retained step.json.
        rows.append([state['private_digest'], state['plan_revision'], state['revision'], state['step_sha256']])
    latest = {}
    for identity, target, step, checksum in rows:
        update_plan.checksum(identity)
        update_plan.checksum(checksum)
        update_plan.number(target)
        update_plan.number(step)
        need(step < target and step <= state['revision'])
        latest[identity] = [identity, target, step, checksum]
    return list(latest.values())[-16:]


def carry_history(state, previous):
    # Keep the actual recovery point in addition to the file-level receipt.
    # The saved step identifies the restored package pair on its "before" side.
    # Do not raise the installed revision floor to an unattempted step.
    rows = completed_history(previous)
    state['completed'] = rows
    # The current transaction replaces an older checkpoint for its own file.
    # A waiting activation restores previous_state, including that checkpoint.
    paused = [row for row in partial_history(previous) if row[0] != state.get('private_digest')]
    if paused:
        state['paused_plans'] = paused
    restored = dict(previous.get('restored_steps', {}))
    current = private_result(previous)
    if current and current[2] == 'recovered' and current[1] != previous['revision']:
        restored[current[0]] = [previous['revision'], previous['step_sha256']]
    kept = {}
    for identity, plan, result in rows:
        if identity in restored:
            step, checksum = restored[identity]
            update_plan.number(step)
            update_plan.checksum(checksum)
            need(result == 'recovered' and step < plan)
            kept[identity] = [step, checksum]
    if kept:
        state['restored_steps'] = kept


def check_predecessor(prior, receipt, revision):
    """Verify the original dev16 upgrade and its rollback resources without changing them."""
    need(prior['phase'] == 'confirmed' and 'pending_report' not in prior)
    number = prior['revision']
    need(type(number) is int and 0 < number < revision)
    need(prior['kit'] == {'before': companions.DEV16_KIT, 'after': companions.KITS[companions.OLD]})
    private_bundle.check_identities(prior['files'], private_bundle.PREVIOUS)
    folder = ROOT / str(number)
    for name in release.NAMES:
        release.validate_asset(prior['files'][name], raw(folder / name))
    need(companions.inventory(companions.slot(prior)) == companions.DEV16_KIT)
    site.saved(sys.modules[__name__], prior, previous=True)
    original = raw(folder / 'receipt', 2048)
    need(release.digest(original) == prior['original'])
    record = json.loads(original)
    need(record['account_runtime_version'] == private_bundle.PREVIOUS['old-helper.deb'][0])
    need(record['core_sha256'] == companions.CORE)
    record['account_runtime_version'] = companions.OLD
    need(receipt == release.canonical(record))


def check_origin(state):
    """Check the saved dev18 identity, including after an interrupted trial."""
    folder = ROOT / str(int(state['revision']))
    receipt = raw(folder / 'receipt', 2048)
    need(release.digest(receipt) == state['original'])
    data = json.loads(receipt)
    need(data['account_runtime_version'] == companions.version(state, False))
    if 'transition' in state:
        base = raw(folder / 'base-receipt', 2048)
        need(release.digest(base) == state['base_sha256'])
        baseline = json.loads(base)
        need(isinstance(baseline['account_runtime_version'], str))
        baseline['account_runtime_version'] = data['account_runtime_version']
        need(data == baseline)
        receipt = base
    if data['core_sha256'] in site.FRESH_ORIGINS:
        need(state['source_update'] is None)
        return None
    need(data['core_sha256'] == companions.CORE)
    archived = raw(folder / 'source-update.json', 65536)
    need(release.digest(archived) == state['source_update'])
    check_predecessor(json.loads(archived), receipt, state['revision'])
    return archived


def verify_receipt(state, *, upgraded):
    check_origin(state)
    current = raw(RECEIPT, 2048)
    if upgraded:
        original = json.loads(raw(ROOT / str(int(state['revision'])) / 'receipt', 2048))
        original['account_runtime_version'] = companions.version(state, True)
        need(current == release.canonical(original))
    else:
        need(release.digest(current) == state['original'])


def retain_basis(state, core, previous, receipt):
    """Carry a bounded original receipt across routine upgrades and retries."""
    folder = ROOT / str(state['revision'])
    base, archived = receipt, None
    if previous['phase'] in ('confirmed', 'recovered') and 'source_update' in previous:
        confirmed = previous['phase'] == 'confirmed'
        if 'transition' in previous:
            prior = previous['transition']
            need(update_plan.side(prior, confirmed) == update_plan.side(state['transition'], False))
        else:
            # One-time import of the exact legacy dev18 → dev19 record.
            private_bundle.check_packages(previous['files'])
            side = 'new' if confirmed else 'old'
            for kind in ('helper.deb', 'desktop.deb'):
                need(previous['files'][side + '-' + kind] == state['files']['old-' + kind])
        verify_receipt(previous, upgraded=confirmed)
        archived = check_origin(previous)
        source = ROOT / str(previous['revision'])
        base = raw(source / ('base-receipt' if 'transition' in previous else 'receipt'), 2048)
        if confirmed:
            # Validate the prior rollback resources while their original
            # transaction is still current. No recursive journal nesting.
            verify_packages(source, previous['files'], True)
            need(companions.inventory(companions.slot(previous)) == previous['kit']['before'])
        site.saved(sys.modules[__name__], previous)
    elif core in site.FRESH_ORIGINS:
        need(previous == {'phase': 'ready', 'revision': 0})
    else:
        need(core == companions.CORE)
        check_predecessor(previous, receipt, state['revision'])
        archived = raw(STATE, 65536)
        need(archived == release.canonical(previous))
    atomic(folder / 'base-receipt', base)
    state['base_sha256'] = release.digest(base)
    return archived


def save_origin(state, core):
    """Keep one bounded copy of the migration journal across retries and rollback."""
    previous = read_state()
    receipt = raw(RECEIPT, 2048)
    need(release.digest(receipt) == state['original'])
    need(type(previous['revision']) is int and 0 <= previous['revision'] < state['revision'])
    if 'transition' in state:
        archived = retain_basis(state, core, previous, receipt)
    elif previous['phase'] == 'recovered':
        # Preserve the revision floor, but never nest failed attempts in the next journal.
        private_bundle.check_packages(previous['files'])
        need(previous['original'] == state['original'])
        archived = check_origin(previous)
    elif core in site.FRESH_ORIGINS:
        need(previous == {'phase': 'ready', 'revision': 0})
        archived = None
    else:
        need(core == companions.CORE)
        check_predecessor(previous, receipt, state['revision'])
        archived = raw(STATE, 65536)
        need(archived == release.canonical(previous))
    state['source_update'] = None
    if archived is not None:
        atomic(ROOT / str(state['revision']) / 'source-update.json', archived)
        state['source_update'] = release.digest(archived)
    need(check_origin(state) == archived)


def activate(folder, offer, previous, target, scanner, *, supervised=False, progress=None):
    receipt = raw(RECEIPT, 2048)
    data = json.loads(receipt)
    need(data['account_runtime_version'] == previous[0])
    # Keep the original installation identity. The site has its own provision record.
    data['account_runtime_version'] = target[0]
    atomic(folder / 'receipt', receipt)
    if scanner:
        atomic(folder / 'scanner', raw(SCAN))
    state = {'revision': offer['revision'], 'files': offer['files'], 'original': release.digest(receipt),
             'gadget': active(GADGET), 'scanner': scanner, 'filen': active(FILEN), 'observer': active(OBSERVE),
             'running': [unit for unit in BASELINE if active(unit)]}
    if 'transition' in offer:
        state['transition'] = offer['transition']
        state['step_sha256'] = release.digest(release.canonical(state['transition']))
        state['plan_revision'] = offer['plan_revision']
        check_transition(state)
    # A later supported legacy offer can follow a rolled-back plan, too.
    # Keep its receipts regardless of which channel starts the next attempt.
    previous_state = read_state()
    if offer.get('channel') in (release.PRIVATE_CHANNEL, update_plan.PRIVATE):
        state['private_delivery'] = True
        state['private_digest'] = offer['private_digest']
    if 'transition' in state or 'transition' in previous_state or 'completed' in previous_state:
        carry_history(state, previous_state)
    released = None
    try:
        if disconnected():
            need(idle(state['filen']))
        else:
            released = connected_release(state['filen'], supervised or state.get('private_delivery'))
    except ERRORS:
        report('waiting')
        return
    need(target[0] == companions.version(state, True))
    companions.prepare(sys.modules[__name__], state, data['core_sha256'])
    validate_completion(previous[0])
    need(raw(RECEIPT, 2048) == receipt)
    site.prepare(sys.modules[__name__], state, folder)
    report('staged')
    need(previous_state == read_state())
    need(not os.path.lexists(HOLD))
    reserve()
    journal(dict(state, previous_state=previous_state), 'preparing')
    try:
        arm()
        if supervised:
            quiesce(state, released, supervised=True)
        else:
            quiesce(state, released)
        need(raw(RECEIPT, 2048) == receipt)
    except ERRORS:
        finish(dict(state, previous_state=previous_state), 'waiting')
        return
    journal(state, 'trial')
    try:
        report('trial')
        excluded()
        if progress:
            progress('installing')
        install(folder, False)
        if progress:
            progress('testing')
        verify_packages(folder, offer['files'], False, compare=True)
        if 'kit' in state:
            companions.switch(sys.modules[__name__], state, restore=False)
        site.switch(sys.modules[__name__], state)
        if scanner:
            need(raw(SCAN) == raw(folder / 'scanner'))
            SCAN.unlink()
        need(raw(RECEIPT, 2048) == receipt)
        atomic(RECEIPT, release.canonical(data), 0o644)
        validate_completion(target[0])
        system('daemon-reload')
        excluded()
        site.verify(sys.modules[__name__], state, True)
        trial_website(state)
    except ERRORS:
        recover(read_state())
        return
    finish(state, 'confirmed')


def verify_current(state, files):
    """A manual package install alone has no validated migration or rollback record."""
    need(state['phase'] == 'confirmed' and state.get('files') == files)
    verify_migration(state, files)


def verify_migration(state, files):
    need(state.get('kit') == companions.expected_kit(state))
    if 'transition' in state:
        check_transition(state)
        need(files == state['files'])
    else:
        private_bundle.check_packages(files)
    verify_receipt(state, upgraded=True)
    folder = ROOT / str(int(state['revision']))
    verify_packages(folder, files, False, compare=True)
    companions.verify_side(sys.modules[__name__], state, True)
    need(companions.inventory(companions.slot(state)) == state['kit']['before'])
    validate_completion(companions.version(state, True))
    site.verify(sys.modules[__name__], state, True, exact=False)
    # Read-only checks. Never start a paused worker or repair a partial install here.
    if system('show', FILEN, '-p', 'LoadState', '--value') == 'not-found':
        need(not state.get('filen') and phase(FILEN) == 'inactive')
    elif system('show', FILEN, '-p', 'UnitFileState', '--value') == 'disabled':
        need(phase(FILEN) == 'inactive')
    else:
        worker_ready()


def cycle(recovery_only=False):
    state = read_state()
    interrupted = state['phase'] == 'restoring' and 'kit' in state and state.get('restore_attempts', 0) < 2
    if interrupted or state['phase'] in ('trial', 'preparing', 'resuming'):
        with installer_lock():
            if interrupted or state['phase'] == 'trial':
                recover(state, recovery_only)
            elif state['phase'] == 'preparing':
                finish(state, 'waiting', recovery_only)
            else:
                resume(state, recovery_only)
        return
    if state['phase'] in ('restoring', 'attention'):
        report('recovery-required')
        return
    need(state['phase'] in ('ready', 'confirmed', 'recovered'))
    if os.path.lexists(HOLD):
        need(state['phase'] in ('confirmed', 'recovered'))
        with installer_lock():
            finish(state, state['phase'], recovery_only)
        return
    state = publish_pending(state)
    if recovery_only:
        return
    try:
        github_release.check_authority()
    except (OSError, ValueError):
        report('unconfigured')
        return
    try:
        offer, download = github_release.verified_plan(fetch)
    except (OSError, subprocess.TimeoutExpired):
        report('offline')
        return
    except ERRORS:
        report('rejected')
        return
    apply_offer(state, offer, download)


def plan_start(steps, versions):
    for i, step in enumerate(steps):
        if [step['files'][n]['version'] for n in release.NAMES[:2]] == versions:
            return i
    return None


class InsufficientSpace(ValueError):
    """A specific pre-activation refusal. Other errors may have uncertain effects."""


def require_space(mib):
    for mount in (ROOT, HELPER):
        if shutil.disk_usage(mount).free < mib * 1024**2:
            raise InsufficientSpace


def apply_plan(state, offer, read_asset, *, supervised=False, progress=None):
    """Resolve a signed path from the actual card, never from its label alone."""
    private = offer['channel'] == update_plan.PRIVATE
    update_plan.schema({k: v for k, v in offer.items() if k != 'private_digest'}, time.time(), private)
    steps = offer['steps']
    versions = installed()
    first = plan_start(steps, versions)
    if first is None:
        if (state['phase'] == 'confirmed' and state.get('transition') == steps[-1]
                and state['revision'] == offer['revision']):
            with installer_lock():
                verify_current(state, steps[-1]['files'])
            report('current')
            return 'current'
        report('blocked')
        return 'blocked'
    route = steps[first:]
    if route[0]['revision'] <= state['revision']:
        report('blocked')
        return 'replay'
    if not idle(active(FILEN), private or supervised):
        report('waiting')
        return 'waiting'
    need(command('/usr/bin/dpkg', '--print-architecture').strip() == b'arm64')
    need(not command('/usr/bin/dpkg', '--audit').strip())
    require_space(128 + 64 * len(route))
    # Stage the complete remaining route before pausing a service. Hash names
    # prevent a newer GitHub upload mixing files with this signed plan.
    with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
        if progress:
            progress('downloading')
        for name, item in update_plan.assets({'steps': route}).items():
            try:
                data = read_asset(name)
            except ValueError:
                report('rejected')
                return 'rejected'
            except ERRORS:
                report('offline')
                return 'offline'
            release.validate_asset(item, data)
            atomic(Path(tmp) / name, data)
        if progress:
            progress('verifying')
        for i, step in enumerate(route):
            dest = Path(tmp) / str(step['revision'])
            dest.mkdir(mode=0o700)
            for name, item in step['files'].items():
                os.link(Path(tmp) / update_plan.asset_name(item), dest / name)
            if not i:
                verify_packages(dest, step['files'], True, compare=True)
            verify_packages(dest, step['files'], False)
            # The desktop's companion kit and its template origins must agree
            # with the authorized step before any intermediate is committed.
            site.templates(sys.modules[__name__], dest, dict(files=step['files'], transition=step))
        for step in route:
            step_offer = dict(channel=offer['channel'], issued=offer['issued'], expires=offer['expires'],
                              transition=step, revision=step['revision'], files=step['files'],
                              plan_revision=offer['revision'])
            if private:
                step_offer['private_digest'] = offer['private_digest']
            dest = Path(tmp) / str(step['revision'])
            options = {'supervised': True, 'progress': progress} if supervised else {}
            result = apply_step(state, step_offer, lambda name, folder=dest: raw(folder / name), **options)
            if result != 'confirmed':
                return result
            state = read_state()
            need(state['phase'] == 'confirmed' and state['transition'] == step)
    return 'confirmed'


def apply_offer(state, offer, read_asset):
    """Use the same validation, pause, activation and rollback for both sources."""
    if 'steps' in offer:
        return apply_plan(state, offer, read_asset)
    replay = offer['revision'] <= state['revision']
    if replay and state['phase'] == 'recovered':
        report('recovered')
        return 'recovered'
    files = offer['files']
    # Both sources must carry the same tested forward and recovery pairs.
    try:
        private_bundle.check_packages(files)
    except (ValueError, KeyError, TypeError):
        report('rejected')
        return 'rejected'
    versions = installed()
    if versions == [files[n]['version'] for n in release.NAMES[2:]]:
        try:
            with installer_lock():
                verify_current(state, files)
        except ERRORS:
            report('blocked')
            return 'blocked'
        report('current')
        return 'current'
    if replay:
        report('blocked')
        return 'blocked'
    return apply_step(state, offer, read_asset)


def apply_step(state, offer, read_asset, *, supervised=False, progress=None):
    files = offer['files']
    need(offer['revision'] > state['revision'])
    need(installed() == [files[n]['version'] for n in release.NAMES[:2]])
    need(command('/usr/bin/dpkg', '--print-architecture').strip() == b'arm64')
    if not idle(active(FILEN), supervised or offer.get('channel') in (release.PRIVATE_CHANNEL, update_plan.PRIVATE)):
        report('waiting')
        return 'waiting'
    require_space(128)
    need(not command('/usr/bin/dpkg', '--audit').strip())
    folder = ROOT / str(offer['revision'])
    folder.mkdir(mode=0o700, exist_ok=True)
    trusted(folder)
    if 'transition' in offer:
        atomic(folder / 'step.json', release.canonical(offer['transition']))
    for name in release.NAMES:
        try:
            asset = read_asset(name)
        except ERRORS:
            report('offline')
            return 'offline'
        try:
            release.validate_asset(files[name], asset)
        except ERRORS:
            report('rejected')
            return 'rejected'
        atomic(folder / name, asset)
    previous = verify_packages(folder, files, True, compare=True)
    target = verify_packages(folder, files, False)
    for old, new in zip(previous, target):
        command('/usr/bin/dpkg', '--compare-versions', old, 'le', new)
    need(previous != target)
    scanner = validate_overrides(folder)
    need(offer['expires'] > time.time())
    # Download and verify outside the account lock. Serialize the snapshot,
    # service handoff and recovery with an accepted pause or resume.
    with installer_lock():
        need(installed() == previous and validate_overrides(folder) == scanner)
        need(offer['issued'] <= time.time() < offer['expires'])
        options = {'supervised': True, 'progress': progress} if supervised else {}
        activate(folder, offer, previous, target, scanner, **options)
        outcome = read_state()
        if outcome == state:
            return 'waiting'
        if outcome['revision'] == offer['revision'] and outcome['phase'] in ('confirmed', 'recovered'):
            return outcome['phase']
        return 'recovery-required'


def main(recovery_only):
    os.umask(0o077)
    ROOT.mkdir(mode=0o700, exist_ok=True)
    trusted(ROOT)
    need(not ROOT.stat().st_mode & 0o077)
    with (ROOT / 'lock').open('a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise SystemExit(75) from None
        if (os.path.lexists(ROOT / 'updater-remove') or not Path(__file__).is_file()
                or read_state()['phase'] == 'updater-install'):
            raise SystemExit(75)
        if not PUBLIC.exists():
            raise SystemExit(1)
        try:
            if sys.argv[1:] == ['--resume']:
                state = read_state()
                if state['phase'] in ('ready', 'confirmed', 'recovered'):
                    publish_pending(state)
                elif state['phase'] == 'resuming':
                    with installer_lock():
                        resume(state, False)
            else:
                cycle(recovery_only)
        except ERRORS:
            state = read_state()
            if 'pending_report' in state:
                raise SystemExit(1) from None
            phase = state['phase']
            report('recovery-required' if phase in ('trial', 'restoring', 'resuming', 'preparing') else 'blocked')
            raise SystemExit(1) from None


if __name__ == '__main__':
    main(bool(sys.argv[1:]))
