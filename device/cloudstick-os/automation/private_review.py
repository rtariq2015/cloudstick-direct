"""Unprivileged delivery and Pi desktop review. Receiving a file never installs it."""
import os
import queue
import stat
import subprocess
import sys
import threading
from pathlib import Path

if __name__ == '__main__':
    if os.geteuid() == 0 or not sys.flags.isolated:
        raise SystemExit(2)
    os.umask(0o077)
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import private_bundle as bundle
import release
import update_plan

INSTALL = '/usr/lib/cloudstick-updater/private_install.py'
RESULTS = {
    'confirmed': 'Update verified. CloudStick is ready.',
    'current': 'This update is already installed and verified.',
    'recovered': 'The update failed. CloudStick restored the earlier version.',
    'low-space': 'Update did not start. Free space on the Pi, then choose the file again.',
    'waiting': 'Update paused. Eject CloudStick on the connected computer and let backups finish. Keep power on.',
    'busy': 'Another update is running. Wait for it to finish.',
    'replay': 'This revision has already been processed. Check the installed version before continuing.',
    'recovery-disabled': 'Recovery at startup is unavailable. Check recovery services before installing.',
    'recovery-required': 'Recovery needs attention. Keep the Pi powered and USB data disconnected. '
                         'Leave the SD card in place. Get help before trying another update.',
    'blocked': 'The installed files need review before updating.',
    'cancelled': 'Administrator approval was cancelled or unavailable.',
    'unconfirmed': 'Update not confirmed. Check the Pi’s update history before retrying.',
}


def message(tag):
    step = update_plan.partial_step(tag)
    if step:
        return (f'Update paused after revision {step}. Check free space, eject the drive and wait for backups. '
                'Choose the same file again to continue.')
    return RESULTS[tag]


def inbox():
    path = Path.home() / '.cloudstick-updates'
    path.mkdir(mode=0o700, exist_ok=True)
    info = path.lstat()
    release.need(stat.S_ISDIR(info.st_mode) and info.st_uid == os.getuid() and not info.st_mode & 0o077)
    return path


def receive(stream):
    blob = stream.read(bundle.MAXIMUM + 1)
    bundle.verify(blob, bundle.publisher())
    digest = release.digest(blob)
    dest = inbox() / (digest + '.csupdate')
    try:
        bundle.publish_copy(dest, blob)
    except FileExistsError:
        release.need(bundle.read_file(dest) == blob)
    return digest


def install(blob, digest):
    release.need(release.digest(blob) == digest)
    bundle.verify(blob, bundle.publisher())
    # Never terminate a package transaction on a GUI timer.
    done = subprocess.run(['/usr/bin/pkexec', INSTALL, digest], input=blob,
                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, check=False)
    if done.returncode in (126, 127):
        return 'cancelled'
    result = done.stdout.decode('ascii').strip()
    if (done.returncode != (0 if result in ('confirmed', 'current') else 1)
            or not (result in RESULTS or update_plan.partial_step(result))):
        return 'unconfirmed'
    return result


def inspect_file(path):
    blob = bundle.read_file(path)
    offer, _ = bundle.verify(blob, bundle.publisher())
    return blob, offer['revision'], release.digest(blob)


def review():
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk

    root = tk.Tk()
    root.title('CloudStick · Review update')
    root.geometry('630x430')
    root.minsize(550, 410)
    body = ttk.Frame(root, padding=26)
    body.pack(fill='both', expand=True)
    ttk.Label(body, text='Private update', font=('Sans', 20, 'bold')).pack(anchor='w')
    ttk.Label(body, text='Eject CloudStick on the computer. Leave power and the USB cable connected. '
              'Wait for backups to finish. The drive may reappear afterward.', wraplength=475).pack(anchor='w', pady=(12, 16))
    status = tk.StringVar(value='Choose the signed file you received from CloudStick Link.')
    ttk.Label(body, textvariable=status, wraplength=470, justify='left').pack(anchor='w')
    progress = ttk.Progressbar(body, mode='indeterminate')
    progress.pack(fill='x', pady=18)
    row = ttk.Frame(body)
    row.pack(side='bottom', fill='x')
    ready = None
    working = False
    results = queue.Queue()

    def start(job, success, error):
        nonlocal working
        working = True
        choose.configure(state='disabled')
        apply.configure(state='disabled')
        progress.start(15)

        def worker():
            # Always notify Tk, even when a background check fails unexpectedly.
            result = (False, None)
            try:
                result = (True, job())
            except Exception:
                return  # Only show the safe, operation-specific message.
            finally:
                results.put(result)

        def poll():
            nonlocal working
            try:
                ok, value = results.get_nowait()
            except queue.Empty:
                root.after(100, poll)
                return
            progress.stop()
            working = False
            choose.configure(state='normal')
            if ok:
                success(value)
            else:
                status.set(error)

        try:
            threading.Thread(target=worker).start()
        except (RuntimeError, OSError):
            results.put((False, None))
        root.after(100, poll)

    def checked(value):
        nonlocal ready
        ready = value
        _, revision, digest = ready
        status.set(f'Signature verified  ·  Revision {revision}\n'
                   f"{bundle.label('old', ready[0])} → {bundle.label('new', ready[0])}\n"
                   f'File ID  {digest[:16]}\nThe earlier files are included for recovery.')
        apply.configure(state='normal')

    def select():
        nonlocal ready
        try:
            folder = inbox()
        except bundle.ERRORS:
            status.set('Check permissions for the CloudStick update folder.')
            return
        path = filedialog.askopenfilename(parent=root, initialdir=folder, title='Choose a private update',
                                          filetypes=[('CloudStick update', '*.csupdate')])
        if path:
            ready = None
            status.set('Checking the signature and all four packages…')
            start(lambda: inspect_file(Path(path)), checked,
                  'Could not verify this update. Check the trusted publisher, file and expiry date.')

    def confirm():
        nonlocal ready
        if working or not ready:
            return
        blob, revision, digest = ready
        if not messagebox.askyesno('Install on this Pi?', f'Install {bundle.label("new", blob)}, revision {revision}?\n\n'
                                  f'File ID  {digest[:16]}\nCloudStick will pause services and verify the update. '
                                  'Keep the Pi powered. The SD card will not be formatted.',
                                  default='no', parent=root):
            return
        ready = None
        status.set('Waiting for administrator approval, then installing and checking the update…')
        start(lambda: install(blob, digest), lambda result: status.set(message(result)), RESULTS['unconfirmed'])

    choose = ttk.Button(row, text='Choose update file…', command=select)
    choose.pack(side='left')
    apply = ttk.Button(row, text='Install on this Pi', command=confirm, state='disabled')
    apply.pack(side='right')
    root.protocol('WM_DELETE_WINDOW', lambda: None if working else root.destroy())
    root.mainloop()


if __name__ == '__main__':
    if sys.argv[1:] == ['--receive']:
        try:
            print(receive(sys.stdin.buffer))
        except bundle.ERRORS:
            raise SystemExit(1) from None
    elif sys.argv[1:]:
        raise SystemExit(2)
    else:
        review()
