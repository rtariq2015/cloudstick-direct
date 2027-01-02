"""Fixed-purpose post-install account setup; never a general remote executor."""
import json
import os
import secrets
import select
import stat
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path('/usr/lib/cloudstick-installer/setup')
STATE = Path('/var/lib/cs-direct-installer-state')


class AccountSetupBlocked(RuntimeError):
    pass


_LOCAL_GUIDE = False


def desktop_guide(action):
    global _LOCAL_GUIDE
    if action not in ("guide-private", "guide-filen", "guide-website", "guide-name"):
        raise AccountSetupBlocked("Unknown desktop action")
    from filen_activate import require_local_desktop
    require_local_desktop()
    _LOCAL_GUIDE = True
    try:
        if action == "guide-filen":
            guided_filen()
        elif action in ("guide-website", "guide-name"):
            # Private login and public access always have separate consent.
            from tailscale_activate import read_status
            if read_status().get("BackendState") == "NeedsLogin":
                guided_private()
            if action == "guide-name":
                from website_name import change
                change()
            else:
                guided_website()
        else:
            guided_private()
    finally:
        _LOCAL_GUIDE = False


def require_context():
    if os.geteuid() != 0 or not sys.flags.isolated or Path(__file__).resolve().parent != ROOT:
        raise AccountSetupBlocked('Use the installed administrator account setup action')
    from privileged_helper import verify_trusted_tree
    verify_trusted_tree()
    from filen_activate import verify_local_installation
    if _LOCAL_GUIDE:
        verify_local_installation(desktop_account_setup=True)
    else:
        verify_local_installation(ssh_account_setup=True)


def claim(name):
    if name not in ('tailscale-login-attempt', 'filen-folder-attempt'):
        raise AccountSetupBlocked('Unsupported account operation')
    from filen_activate import check_root_directory
    check_root_directory(STATE)
    fd = os.open(STATE / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'w') as stream:
        stream.write('OWNER_CONFIRMED\n')
        stream.flush()
        os.fsync(stream.fileno())
    directory = os.open(STATE, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)


def connect_tailscale_graphically():
    connect_tailscale(graphical=True)


def emit_event(code, value):
    from account_events import event
    sys.stdout.buffer.write(event(code, value))
    sys.stdout.buffer.flush()


def approve_connection(public_origin=None):
    challenge = secrets.token_hex(16)
    if public_origin is None:
        emit_event('confirm-connect', challenge)
    else:
        emit_event('confirm-public', challenge + ' ' + public_origin)
    readable, _, _ = select.select([sys.stdin], [], [], 120)
    return bool(readable) and sys.stdin.buffer.readline(64) == challenge.encode('ascii') + b' approve\n'


def run_graphical_login(command, environment, read_status):
    from account_events import BROWSER
    deadline = time.monotonic() + 330
    url_sent = ''
    with subprocess.Popen(command, cwd='/', env=environment, stdin=subprocess.DEVNULL,
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) as child:
        try:
            while child.poll() is None:
                if time.monotonic() >= deadline:
                    raise AccountSetupBlocked('Tailscale sign-in timed out')
                url = read_status().get('AuthURL', '')
                if url and url != url_sent:
                    if not isinstance(url, str) or not BROWSER.fullmatch(url):
                        raise AccountSetupBlocked('Tailscale returned an unsupported sign-in URL')
                    emit_event('browser', url)
                    url_sent = url
                time.sleep(1)
            if child.returncode != 0:
                raise AccountSetupBlocked('Tailscale sign-in did not complete')
        finally:
            if child.poll() is None:
                child.terminate()
                try:
                    child.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    child.kill()


def connect_tailscale(*, graphical=False):
    require_context()
    from tailscale_activate import (read_status, require_empty_routes, verified_origin,
                                   login_command, ENVIRONMENT)
    from tailscale_setup import summarize_status, BINARY
    for directory in (Path('/usr'), Path('/usr/bin')):
        info = directory.lstat()
        if not stat.S_ISDIR(info.st_mode) or info.st_uid != 0 or info.st_mode & 0o022:
            raise AccountSetupBlocked('Unsafe Tailscale installation directory')
    info = Path(BINARY).lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_uid != 0 or info.st_mode & 0o022:
        raise AccountSetupBlocked('Unsafe installed Tailscale executable')
    data = read_status()
    if summarize_status(data)['connected']:
        if graphical:
            emit_event('helper-finished', 'preserved')
            return
        print('PASS: Existing Tailscale connection preserved')
        if summarize_status(data)['origin_available']:
            print('Device HTTPS name:', verified_origin(data))
        print('No account, preferences or public routes changed')
        return
    if data.get('BackendState') != 'NeedsLogin':
        raise AccountSetupBlocked('Tailscale needs review; existing state will not be reset')
    require_empty_routes()
    print('Connect this prepared Pi to your Tailscale account.')
    print('Open the official login link below in the LAPTOP browser; no Pi browser is needed.')
    print('This does not enable a public website, Tailscale SSH, DNS or route acceptance.')
    approved = approve_connection() if graphical else input('Connect this Pi? Type yes: ').strip() == 'yes'
    if not approved:
        raise AccountSetupBlocked('Tailscale connection not authorized')
    require_context()
    require_empty_routes()
    before_login = read_status()
    if before_login.get('BackendState') != 'NeedsLogin':
        raise AccountSetupBlocked('Tailscale state changed; stop for review')
    claim('tailscale-login-attempt')
    if graphical:
        run_graphical_login(login_command(), ENVIRONMENT, read_status)
    else:
        subprocess.run(login_command(), cwd='/', env=ENVIRONMENT, check=True, timeout=330)
    data = read_status()
    if not summarize_status(data)['connected']:
        raise AccountSetupBlocked('Tailscale login did not establish a connection')
    require_empty_routes()
    if graphical:
        emit_event('helper-finished', 'connected')
        return
    print('PASS: Tailscale account connected')
    if summarize_status(data)['origin_available']:
        print('Device HTTPS name:', verified_origin(data))
    print('Public website remains disabled; verify the intended account in your Tailscale console')


def filen_folder_as_pi(destination, *, create=False):
    """The root dispatcher drops privileges before importing/calling this function."""
    if os.getuid() != 1000 or os.geteuid() != 1000:
        raise AccountSetupBlocked('Filen must run as the existing Pi user')
    from filen_service import validate_destination, AUTH, PROFILE, BINARY
    from filen_auth import verify_auth_file, authentication_environment
    from filen_profile import check_private_directory
    from filen_activate import check_root_directory
    from filen_install import verify_binary
    destination = validate_destination(destination)
    for path in (Path('/opt'), Path(BINARY).parent):
        check_root_directory(path)
    info = Path(BINARY).lstat()
    if (not stat.S_ISREG(info.st_mode) or info.st_uid != 0
            or info.st_mode & 0o022 or info.st_nlink != 1):
        raise AccountSetupBlocked('Unsafe installed Filen executable')
    verify_binary(Path(BINARY))
    for path in (Path('/home/pi/cloudstick-filen'), Path(PROFILE), Path(PROFILE) / 'config'):
        check_private_directory(path)
    verify_auth_file(Path(AUTH), 1000)
    args = [BINARY, '--skip-update', '--no-log-file', '--no-input', '--config-dir',
            PROFILE + '/config', '--auth-config-path', AUTH, '--concurrency', '1',
            '--connect-timeout-secs', '15']
    environment = authentication_environment()
    # Identity is shown only in the private native session, never returned to Manager/logs.
    subprocess.run(args + ['whoami'], env=environment, cwd='/', check=True, timeout=60)
    if not create:
        return
    # Native mkdir -r is idempotent for an existing directory; never rm/mv/overwrite.
    subprocess.run(args + ['mkdir', '--recursive', destination], env=environment,
                   cwd='/', check=True, timeout=90)
    subprocess.run(args + ['ls', '--json', destination], env=environment, cwd='/',
                   stdout=subprocess.DEVNULL, check=True, timeout=60)
    print('PASS: Private destination exists and is accessible')
    print('No file upload or backup-service change was performed')


def prepare_filen_folder():
    require_context()
    from filen_activate import verified_service_configuration, run_as_pi
    destination, _ = verified_service_configuration()
    run_as_pi('from account_setup import filen_folder_as_pi; filen_folder_as_pi(' + json.dumps(destination) + ')')
    print('Create or check the private destination selected during installation:', destination)
    print('Check the account identity above. Existing contents and history are preserved. No uploads are enabled.')
    if input('Continue to private folder setup? Type yes: ').strip() != 'yes':
        raise AccountSetupBlocked('Cloud folder setup not authorized')
    require_context()
    if verified_service_configuration()[0] != destination:
        raise AccountSetupBlocked('Backup destination changed; stop for review')
    claim('filen-folder-attempt')
    run_as_pi('from account_setup import filen_folder_as_pi; filen_folder_as_pi(' + json.dumps(destination) + ', create=True)')


def verify_remote_access(public=False, *, expected_origin=None):
    """Read back the selected Pi's own state, independent of a login child exit."""
    import tailscale_activate as ts
    from tailscale_setup import summarize_status
    data = ts.read_status()
    if not summarize_status(data)['connected']:
        state = data.get('BackendState')
        if expected_origin is None:
            emit_event('account-error', {'NeedsMachineAuth': 'pending', 'NeedsLogin': 'expired'}.get(state, 'offline'))
        raise AccountSetupBlocked('Private connection unverified')
    if not public:
        emit_event('private-verified', 'online')
        return
    origin = ts.verified_origin(data)
    if expected_origin is not None and origin != expected_origin:
        raise AccountSetupBlocked("The approved website address changed")
    ts.verify_installed_origin(origin)
    route = subprocess.run([ts.BINARY, 'funnel', 'status', '--json'], cwd='/',
                           env=ts.ENVIRONMENT, capture_output=True, check=True, timeout=15)
    ts.verify_funnel_route(origin, json.loads(route.stdout))
    ts.verify_protected_website(origin)
    if _LOCAL_GUIDE:
        from website_name import remember
        remember(origin)
    emit_event('website-verified', origin)


def guided_private():
    try:
        connect_tailscale_graphically()
    except FileExistsError:
        emit_event('account-error', 'attempt')
        raise
    except AccountSetupBlocked:
        # Report a pending device approval or an expired handoff without replay.
        from tailscale_activate import read_status
        state = read_status().get('BackendState')
        if state in ('NeedsMachineAuth', 'NeedsLogin'):
            emit_event('account-error', 'pending' if state == 'NeedsMachineAuth' else 'expired')
        raise
    verify_remote_access()


def guided_website():
    import tailscale_activate as ts
    require_context()
    from website_name import check_pending
    check_pending()
    # Never republish or remove an existing route when the user reopens setup.
    try:
        ts.require_empty_routes()
    except ts.TailscaleActivationBlocked:
        verify_remote_access(public=True)
        return
    ts.activate_funnel(via_ssh=not _LOCAL_GUIDE, desktop=_LOCAL_GUIDE, graphical=True,
                       guided=True)


def guided_filen():
    from filen_graphical import setup
    setup()


def check_cloud():
    from filen_graphical import setup, check_backup
    setup(check_backup)


def check_sample():
    from filen_graphical import setup, check_backup
    setup(lambda: check_backup(sample=True))
