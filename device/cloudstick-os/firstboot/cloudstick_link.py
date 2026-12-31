#!/usr/bin/python3 -IB
"""CloudStick laptop pairing window and stdio to HTTPS MCP connector."""
import fcntl
import hashlib
import http.client
import ipaddress
import json
import os
import re
import secrets
import ssl
import stat
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path

# Shared by the Pi and laptop. Only bounded metadata leaves the Home supervisor.
HOME_RESULTS = {
    'home_current': 'Matches the signed release.',
    'home_held': 'No automatic retry.',
    'update_available': 'A newer version is available.',
}
HOME_EVENTS = {
    'base': 'Original version', 'installed': 'Installed', 'failed': 'Update failed',
    'restored': 'Rolled back', 'interrupted': 'Update interrupted',
    'fallback': 'Startup failed', 'late': 'Home stopped unexpectedly',
}


def home_check(data):
    revision, outcome = data.get('home_revision'), data.get('home_outcome')
    if (type(data.get('status')) is not str or data['status'] not in HOME_RESULTS
            or type(revision) is not int or type(outcome) is not str
            or not 0 <= revision < 2**31 or outcome not in HOME_EVENTS
            or (not revision and outcome == 'installed') or (revision and outcome in ('base', 'fallback', 'late'))
            or (data['status'] == 'home_current' and (not revision or outcome != 'installed'))):
        raise ValueError
    return {'status': data['status'], 'home_revision': revision, 'home_outcome': outcome}


def home_message(data):
    check = home_check(data)
    revision = check['home_revision']
    name = f'Home revision {revision}' if revision else 'Original Home'
    event = HOME_EVENTS[check['home_outcome']]
    return f"{name} at last check · {event}. {HOME_RESULTS[check['status']]}"


PORT = 8743
LIMIT = 16384
PRIVATE = tuple(ipaddress.ip_network(net) for net in ('10.0.0.0/8', '172.16.0.0/12', '192.168.0.0/16'))
TAIL = ipaddress.ip_network('100.64.0.0/10')
CLIENT = Path.home() / '.cloudstick-client'
FAILURES = (OSError, ValueError, KeyError, TypeError, RecursionError, http.client.HTTPException)


def address(value):
    ip = ipaddress.IPv4Address(value)
    if str(ip) != value or not any(ip in net for net in (*PRIVATE, TAIL)):
        raise ValueError('Choose a private IPv4 address')
    return str(ip)


def private(folder):
    folder.mkdir(mode=0o700, exist_ok=True)
    st = folder.lstat()
    if not stat.S_ISDIR(st.st_mode) or st.st_uid != os.getuid() or st.st_mode & 0o077:
        raise PermissionError


def sync_directory(folder):
    fd = os.open(folder, os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def save(path, data, *, replace=True, reservation=None):
    private(path.parent)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
            temporary = Path(tmp.name)
            tmp.write(json.dumps(data).encode())
            tmp.flush()
            os.fsync(tmp.fileno())
        if replace:
            # Recheck the actual slot after the potentially slow file sync.
            if reservation is not None and not owns_slot(path, reservation):
                raise FileExistsError('The saved pairing changed')
            os.replace(temporary, path)
            temporary = None
        else:
            # Publish only if absent, even if an older client wrote during pairing.
            os.link(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
    sync_directory(path.parent)


class LinkWindowOpen(ValueError):
    """Another Link window may still be completing an older pairing."""


WINDOW_NOTICE = ('Finish or cancel pairing in the other CloudStick Link window, '
                 'close it, then try again here.')
PROCESSES = Path('/proc')


def other_link_window(target):
    """Earlier Linux clients do not take our lock. Check their known launch forms.

    Only the standard per-user profile is shared with these programs. Never
    log process arguments, contact another app or stop an in-flight operation.
    """
    if target != CLIENT / 'profile.json':
        return False
    for entry in PROCESSES.iterdir():
        if not entry.name.isdecimal() or entry.name == str(os.getpid()):
            continue
        try:
            if entry.stat().st_uid != os.getuid():
                continue
            name = (entry / 'comm').read_text(errors='replace').strip().lower()
            if not name.startswith(('python', 'start.py', 'cloudstick')):
                continue
            with (entry / 'cmdline').open('rb') as stream:
                args = stream.read(8192).split(b'\0')
            # The menu runs Python with -IB. The single-file client uses --pair.
            script = next((arg for arg in args[1:] if not arg.startswith(b'-')), b'')
            path = Path(os.fsdecode(script))
            if path.name == 'start.py':
                if not path.is_absolute():
                    path = (entry / 'cwd').readlink() / path
                if path.parent.name == 'cloudstick-link':
                    return True
            if (path.name == 'cloudstick_link.py' or path.match('CloudStick-Link-*.py')) and b'--pair' in args:
                return True
        except (FileNotFoundError, ProcessLookupError):
            continue  # The other process exited while we checked it.
    return False


class ProfileChanged(ValueError):
    """The local pairing changed or is in use before this operation started."""


@contextmanager
def profile_lock(target):
    # Lock the stable private directory. The profile may not exist yet, and
    # locking the profile inode would not protect a replacement or deletion.
    private(target.parent)
    fd = os.open(target.parent, os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise ProfileChanged from None
        if other_link_window(target):
            raise LinkWindowOpen
        yield
    finally:
        os.close(fd)


def revision(target):
    try:
        data = target.lstat()
    except OSError:
        return None
    return data.st_dev, data.st_ino, data.st_ctime_ns


class SavedLogin(ProfileChanged):
    """The desktop app needs to clear its saved credential first."""


def forget_profile(target, expected):
    with profile_lock(target):
        if expected is None or revision(target) != expected:
            raise ProfileChanged
        if os.path.lexists(target.with_name('remember.json')):
            raise SavedLogin
        target.unlink()
        sync_directory(target.parent)


def read(path):
    private(path.parent)
    st = path.lstat()
    if not stat.S_ISREG(st.st_mode) or st.st_uid != os.getuid() or st.st_mode & 0o077 or st.st_size > LIMIT:
        raise PermissionError
    return json.loads(path.read_bytes())


def fingerprint(pem):
    value = hashlib.sha256(ssl.PEM_cert_to_DER_cert(pem)).hexdigest().upper()
    return ' '.join(value[i:i+4] for i in range(0, 64, 4))


class ExpiredSession(ValueError):
    pass


def exchange(profile, body, session=None, pairing=False):
    ip = address(profile['ip'])
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.minimum_version = ssl.TLSVersion.TLSv1_3
    ctx.load_verify_locations(cadata=profile['cert'])
    ctx.verify_flags |= ssl.VERIFY_X509_PARTIAL_CHAIN
    conn = http.client.HTTPSConnection(ip, PORT, timeout=20, context=ctx)
    try:
        conn.connect()
        expected = ssl.PEM_cert_to_DER_cert(profile['cert'])
        if not secrets.compare_digest(conn.sock.getpeercert(True), expected):
            raise ValueError('Device identity changed')
        headers = {'Content-Type': 'application/json', 'Accept': 'application/json, text/event-stream'}
        if not pairing:
            headers['Authorization'] = 'Bearer ' + profile['token']
        if session:
            headers['Mcp-Session-Id'] = session
        conn.request('DELETE' if body is None else 'POST', '/pair' if pairing else '/mcp', body, headers)
        response = conn.getresponse()
        data = response.read(4 * LIMIT + 1)
        if response.status == 404 and session:
            raise ExpiredSession
        if response.status not in (200, 202, 204) or len(data) > 4 * LIMIT:
            raise ValueError('Request declined')
        return (json.loads(data) if data else None), response.getheader('Mcp-Session-Id', session)
    finally:
        conn.close()


def probe(ip, code, target):
    ip = address(ip.strip())
    if not re.fullmatch('[0-9]{8}', code) or os.path.lexists(target):
        raise ValueError('Check code or existing pairing')
    # Discovery only. No code or credential is sent before local identity confirmation.
    pem = ssl.get_server_certificate((ip, PORT), timeout=6)
    return {'ip': ip, 'cert': pem}


def enroll(ip, code, confirm, target):
    profile = probe(ip, code, target)
    return confirm(fingerprint(profile['cert'])) and complete(profile, code, target)


def owns_slot(path, slot):
    try:
        st = path.lstat()
    except FileNotFoundError:
        return False
    return os.path.samestat(st, os.fstat(slot.fileno())) and st.st_size == 0


@contextmanager
def reserve_profile(target):
    """Keep the name occupied from the last legacy check through publication.

    Older Link clients ignore our directory lock but check for an existing
    profile before sending. Use an empty, private file, never a partial token.
    An interrupted process can leave an invalid entry for explicit removal.
    """
    with tempfile.NamedTemporaryFile(dir=target.parent) as slot:
        os.link(slot.name, target)  # Exclusive, including dangling symlinks.
        try:
            if other_link_window(target):
                raise OSError('Another Link window opened during pairing')
            yield slot
        finally:
            if owns_slot(target, slot):
                target.unlink()


def complete(profile, code, target):
    with profile_lock(target):
        if os.path.lexists(target):
            raise ProfileChanged
        answer, _ = exchange(profile, json.dumps({'code': code}).encode(), pairing=True)
        if not re.fullmatch('[0-9a-f]{64}', answer['token']):
            raise ValueError
        # From here the Pi may have granted access. Any failure is uncertain.
        with reserve_profile(target) as slot:
            save(target, dict(profile, token=answer['token']), reservation=slot)
    return True


def forward(target, stream, output):
    original = revision(target)
    profile = read(target)
    session = None
    init = None

    def verify():
        # Replacing even an identical profile ends this connector's lifetime.
        if original is None or revision(target) != original or read(target) != profile:
            raise ProfileChanged

    def send(body, sid=None):
        verify()
        reply = exchange(profile, body, sid)
        verify()
        return reply

    try:
        while line := stream.readline(LIMIT + 1):
            if len(line) > LIMIT:
                return
            if json.loads(line).get('method') == 'initialize':
                init = line
            try:
                answer, session = send(line, session)
            except ExpiredSession:
                if not init:
                    raise
                session = None
                _, session = send(init)
                send(b'{"jsonrpc":"2.0","method":"notifications/initialized"}', session)
                answer, session = send(line, session)
            if answer is not None:
                text = json.dumps(answer, separators=(',', ':'))
                verify()
                print(text, file=output, flush=True)
    except ProfileChanged:
        return
    finally:
        if session and original is not None and revision(target) == original:
            send(None, session)


def background(root, work, done, failed):
    """Only the main thread touches Tk, including scheduling and completion."""
    from concurrent.futures import ThreadPoolExecutor

    pool = ThreadPoolExecutor(max_workers=1)
    result = pool.submit(work)
    pool.shutdown(wait=False)

    def poll():
        if not result.done():
            root.after(50, poll)
        elif result.exception() is not None:
            failed()
        else:
            done(result.result())

    root.after(50, poll)


def fingerprint_lines(value):
    return value[:39] + '\n' + value[40:]


def confirm_fingerprint(root, value):
    """Show the same two unwrapped rows as the Pi, with a safe default."""
    import tkinter as tk
    from tkinter import ttk

    if not re.fullmatch(r'[0-9A-F]{4}( [0-9A-F]{4}){15}', value):
        return False
    approved = False
    dialog = tk.Toplevel(root)
    dialog.withdraw()
    dialog.transient(root)
    dialog.title('CloudStick Link')
    dialog.resizable(False, False)
    face = getattr(root, 'face', 'Sans')
    body = ttk.Frame(dialog, padding=24)
    body.pack(fill='both', expand=True)
    ttk.Label(body, text='Do both lines match your Pi?', font=(face, -21, 'bold')).pack(anchor='w')
    ttk.Label(body, text='Check every group on both screens.').pack(anchor='w', pady=(6, 14))
    tk.Label(body, name='fingerprint', text=fingerprint_lines(value), font=('DejaVu Sans Mono', -18),
             bg='#edf4ff', fg='#163665', padx=14, pady=12, wraplength=0).pack(fill='x')
    ttk.Label(body, text='If unsure, choose No. Your code has not been sent.', wraplength=455).pack(
        anchor='w', pady=(14, 20))
    actions = ttk.Frame(body)
    actions.pack(anchor='e')

    def accept():
        nonlocal approved
        approved = True
        dialog.destroy()

    no = ttk.Button(actions, name='no', text='No', width=10, default='active', command=dialog.destroy)
    no.pack(side='left', padx=(0, 8))
    yes = ttk.Button(actions, name='yes', text='Yes', width=10, command=accept)
    yes.pack(side='left')
    dialog.protocol('WM_DELETE_WINDOW', dialog.destroy)
    dialog.bind('<Escape>', lambda _: dialog.destroy())
    dialog.bind('<Return>', lambda event: accept() if event.widget == yes else dialog.destroy())
    dialog.update_idletasks()
    width, height = dialog.winfo_reqwidth(), dialog.winfo_reqheight()
    x = root.winfo_rootx() + (root.winfo_width() - width) // 2
    y = root.winfo_rooty() + (root.winfo_height() - height) // 2
    dialog.geometry(f'+{max(0, min(x, root.winfo_screenwidth()-width))}'
                    f'+{max(0, min(y, root.winfo_screenheight()-height))}')
    dialog.deiconify()
    dialog.grab_set()
    no.focus_set()
    root.wait_window(dialog)
    return approved


def pairing_panel(root, target, *, review_saved=None):
    import tkinter as tk
    from tkinter import messagebox, ttk

    root.title('CloudStick · Laptop connection')
    panel = ttk.Frame(root, padding=22)
    panel.pack(fill='both')
    ttk.Label(panel, text='Connect a CloudStick', font=('Sans', 17, 'bold')).pack(anchor='w')
    note = tk.StringVar(value='Already paired' if target.exists() else 'Open Settings → AI access on the Pi.')
    ttk.Label(panel, textvariable=note, wraplength=430).pack(anchor='w', pady=10)
    ttk.Label(panel, text='Private IPv4 address displayed on the Pi').pack(anchor='w')
    ip = ttk.Entry(panel, width=38)
    ip.pack(fill='x', pady=4)
    ttk.Label(panel, text='Eight-digit pairing code').pack(anchor='w')
    code = ttk.Entry(panel, show='*')
    code.pack(fill='x', pady=4)

    original = revision(target)
    busy = cancelled = sending = False

    def pending(value):
        nonlocal busy
        busy = value
        for widget in (ip, code, pair_button, forget_button):
            widget.configure(state='disabled' if busy else 'normal')
        cancel_button.configure(state='normal' if busy and not sending else 'disabled')

    def finish(text):
        nonlocal sending
        sending = False
        pending(False)
        note.set(text)

    def cancel():
        nonlocal cancelled
        if sending:
            note.set('Finishing approved pairing. Please wait for the result before closing.')
        elif busy:
            cancelled = True
            note.set('Cancelling. No code sent.')
        else:
            root.destroy()

    def failed():
        nonlocal original
        if sending and os.path.lexists(target):
            original = revision(target)
            finish('Pairing unconfirmed. Check the saved Pi. To start over, choose Revoke on the Pi, '
                   'then Forget pairing here and get a new code.')
            if review_saved is not None:
                # Keep the user in control. Do not retry or check the Pi automatically.
                pair_button.configure(text='Review saved pairing', command=review_saved)
                for entry in (ip, code):
                    entry.configure(state='disabled')
        elif sending:
            finish('Pairing unconfirmed. Please revoke access on the Pi, then choose Pair laptop for a new code.')
        elif cancelled:
            finish('Cancelled. No code sent.')
        else:
            finish('Check the address, code and existing pairing, then try again.')

    def connect():
        nonlocal cancelled
        if busy:
            return
        host, pin = ip.get().strip(), code.get()
        try:
            address(host)
        except ValueError:
            note.set('Copy just the address with dots from the Pi. Leave out the port and any words.')
            ip.focus_set()
            return
        if not re.fullmatch('[0-9]{8}', pin):
            note.set('Enter all 8 digits, including any zeros at the start. Leave out spaces.')
            code.focus_set()
            return
        code.delete(0, 'end')
        cancelled = False
        pending(True)
        note.set('Checking the Pi identity…')

        def verified(profile):
            nonlocal sending
            approved = not cancelled and confirm_fingerprint(root, fingerprint(profile['cert']))
            if not approved or cancelled:
                finish('Cancelled. No code sent.')
                return
            sending = True
            pending(True)
            note.set('Saving pairing…')
            def submit():
                try:
                    complete(profile, pin, target)
                except LinkWindowOpen:
                    return 'No code sent. ' + WINDOW_NOTICE
                except ProfileChanged:
                    return 'Another window is pairing or has saved a Pi. No code sent. Reopen Link to check.'
                return 'Paired. Close this window to use the MCP connector.'

            background(root, submit, finish, failed)

        background(root, lambda: probe(host, pin, target), verified, failed)

    def forget():
        if messagebox.askyesno('Forget this Pi?', 'Also revoke access on your Pi to invalidate the token.', default='no'):
            try:
                forget_profile(target, original)
            except LinkWindowOpen:
                note.set(WINDOW_NOTICE)
            except SavedLogin:
                note.set('In CloudStick Link, choose Pi login and Forget saved login first.')
            except ProfileChanged:
                note.set('The pairing changed or is in use. Reopen Link to check it.')
            except OSError:
                note.set('Removal unconfirmed. Reopen Link to check it.')
            else:
                note.set('Removed locally. Revoke on the Pi too.')

    pair_button = ttk.Button(panel, text='Pair this laptop', command=connect)
    pair_button.pack(fill='x', pady=8)
    cancel_button = ttk.Button(panel, text='Cancel', command=cancel, state='disabled')
    cancel_button.pack(fill='x')
    forget_button = ttk.Button(panel, text='Forget local pairing', command=forget)
    forget_button.pack(fill='x')
    root.protocol('WM_DELETE_WINDOW', cancel)
    return ip, code, pair_button, cancel_button, note


def window(target):
    import tkinter as tk

    root = tk.Tk()
    pairing_panel(root, target)
    root.mainloop()


if __name__ == '__main__':
    if os.geteuid() == 0 or not sys.flags.isolated or sys.argv[1:] not in ([], ['--pair']):
        raise SystemExit(2)
    os.umask(0o077)
    try:
        if sys.argv[1:]:
            window(CLIENT / 'profile.json')
        else:
            forward(CLIENT / 'profile.json', sys.stdin.buffer, sys.stdout)
    except FAILURES:
        raise SystemExit('Check CloudStick pairing and connectivity.') from None
