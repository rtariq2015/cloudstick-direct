"""Unprivileged first-run dependency setup, using only qualified binary releases."""
import hashlib
import json
import os
from pathlib import Path
import queue
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
from urllib.parse import urlsplit
import urllib.request
import zipfile

# Already-qualified Python 3.12 desktop and SFTP artifacts. No pip, build
# scripts, path hooks, arbitrary package selection or automatic upgrades.
WHEELS = (
    ('PySide6_Essentials', '6.12.1', 'pyside6_essentials-6.12.1-cp310-abi3-manylinux_2_34_x86_64.whl', 'a00502f8690532b30eb5a40fc2b9268cb43448c668030812f29b542c09f5cec2', 84588205),
    ('shiboken6', '6.12.1', 'shiboken6-6.12.1-cp310-abi3-manylinux_2_34_x86_64.whl', 'd03e14ac31e1c14929ac3962120000165a14d87ffef518c6b06457786c1b6f03', 296599),
    ('bcrypt', '5.1.0', 'bcrypt-5.1.0-cp39-abi3-manylinux_2_34_x86_64.whl', 'af2ca94022c194383f2ce348b865b263d9da264e410333126cb3967698f2b638', 265347),
    ('cffi', '2.1.1', 'cffi-2.1.1-cp312-cp312-manylinux2014_x86_64.manylinux_2_17_x86_64.whl', 'c1453022f490d2459a11819d83ad1d586e9ff65a12ac3e705ffebd46d3685dcf', 221822),
    ('cryptography', '51.0.1', 'cryptography-51.0.1-cp311-abi3-manylinux_2_34_x86_64.whl', '17805e0fa1d90997b0841d4091e7f96b333af9ad5807f6dfee3ea2e630f5ed54', 4922676),
    ('invoke', '3.0.3', 'invoke-3.0.3-py3-none-any.whl', 'f11327165e5cbb89b2ad1d88d3292b5113332c43b8553b494da435d6ec6f5053', 160958),
    ('paramiko', '5.1.0', 'paramiko-5.1.0-py3-none-any.whl', 'd9fe6d67a9d0bbf3eb85b051d26ab850b678c02d060f32915b944e5ca6d0d9e1', 211623),
    ('pycparser', '3.12', 'pycparser-3.12-py3-none-any.whl', 'a076f3f489b39b43ed13563a1dafe42447445bec2e294154ec5c57fcdda4c85e', 62600),
    ('PyNaCl', '1.6.2', 'pynacl-1.6.2-cp38-abi3-manylinux_2_34_x86_64.whl', 'c8a231e36ec2cab018c4ad4358c386e36eede0319a0c41fed24f840b1dac59f6', 1402859),
)
IDENTITY = hashlib.sha256(repr(WHEELS).encode()).hexdigest()
PROBE = ('import sys;sys.path.insert(0,sys.argv[1]);import paramiko,PySide6;'
         'from PySide6 import QtCore,QtGui,QtQml,QtQuick,QtQuickControls2;'
         'sys.exit(0 if PySide6.__version__==QtCore.qVersion()=="6.12.1" and '
         'paramiko.__version__=="5.1.0" else 1)')


def private(folder):
    info = folder.lstat()
    return stat.S_ISDIR(info.st_mode) and info.st_uid == os.getuid() and not info.st_mode & 0o077


def load_existing(folder):
    target = folder / IDENTITY
    if target.exists() and private(folder) and private(target):
        sys.path.insert(0, str(target))
        return True
    return False


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        raise ValueError('Unexpected redirect')


def retrieve(pin, path, cancelled):
    name, version, filename, digest, size = pin
    name = name.lower().replace('_', '-')
    opener = urllib.request.build_opener(NoRedirect)
    with opener.open(f'https://pypi.org/pypi/{name}/{version}/json', timeout=20) as response:
        release = json.loads(response.read(1024 * 1024))
    url, = [row['url'] for row in release['urls'] if row['filename'] == filename
            and row['digests']['sha256'] == digest and row['size'] == size and not row['yanked']]
    parsed = urlsplit(url)
    if (parsed.scheme != 'https' or parsed.netloc != 'files.pythonhosted.org'
            or parsed.path.split('/')[-1] != filename):
        raise ValueError('Unexpected package origin')
    with opener.open(url, timeout=20) as response, path.open('xb') as output:
        while block := response.read(131072):
            if cancelled.is_set() or output.tell() + len(block) > size:
                raise ValueError('Stopped')
            output.write(block)


def prepare(folder, notify, cancelled, fetch=retrieve):
    if os.geteuid() == 0 or sys.version_info[:2] != (3, 12) or os.uname().machine != 'x86_64':
        raise RuntimeError('Unsupported desktop')
    folder.mkdir(mode=0o700, exist_ok=True)
    target = folder / IDENTITY
    if not private(folder) or os.path.lexists(target):
        raise ValueError('Existing or unsafe location')
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        stage = Path(tmp) / 'libraries'
        stage.mkdir(mode=0o700)
        for number, pin in enumerate(WHEELS, 1):
            if cancelled.is_set():
                return
            notify(f'Downloading and checking component {number} of {len(WHEELS)}…')
            archive = Path(tmp) / pin[2]
            fetch(pin, archive, cancelled)
            with archive.open('rb') as stream:
                if archive.stat().st_size != pin[4] or hashlib.file_digest(stream, 'sha256').hexdigest() != pin[3]:
                    raise ValueError('Component integrity failure')
            with zipfile.ZipFile(archive) as zipped:
                for item in zipped.infolist():
                    if cancelled.is_set():
                        return
                    if item.is_dir():
                        continue
                    name = Path(item.filename)
                    if (name.is_absolute() or '..' in name.parts or name.suffix == '.pth'
                            or stat.S_ISLNK(item.external_attr >> 16)):
                        raise ValueError('Unsupported member')
                    output = stage / name
                    output.parent.mkdir(parents=True, exist_ok=True)
                    with zipped.open(item) as source, output.open('xb') as dest:
                        shutil.copyfileobj(source, dest)
        notify('Testing the desktop app and file transfer components…')
        subprocess.run(['/usr/bin/python3', '-I', '-B', '-c', PROBE, str(stage)], timeout=45,
                       stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
        if not cancelled.is_set():
            stage.rename(target)


def graphical_setup(folder):
    import tkinter as tk
    from tkinter import ttk
    window = tk.Tk()
    window.title('Set up CloudStick Direct Manager')
    message = tk.StringVar(value='Manager needs about 90 MB of verified components from PyPI. '
                           'Install them for your user account? Allow 500 MB of free space. '
                           'Your CloudStick and existing settings stay unchanged.')
    ttk.Label(window, textvariable=message, padding=24, wraplength=420).pack()
    events, cancelled = queue.Queue(), threading.Event()
    completed = False

    def run():
        try:
            prepare(folder, events.put, cancelled)
        except Exception:
            events.put(False)
        else:
            events.put(True)

    def poll():
        nonlocal completed
        while not events.empty():
            value = events.get_nowait()
            if value is True or value is False:
                if value and not cancelled.is_set() and load_existing(folder):
                    completed = True
                    window.destroy()
                elif cancelled.is_set():
                    window.destroy()
                else:
                    message.set('Setup could not verify the required files. Check your internet connection, '
                                'free space and Linux version. Reopen Manager to try again.')
                    stop.configure(text='Close', command=window.destroy)
                    window.protocol('WM_DELETE_WINDOW', window.destroy)
                return
            if not cancelled.is_set():
                message.set(value)
        window.after(100, poll)

    def cancel():
        cancelled.set()
        message.set('Stopping after the current check…')

    def start():
        install.configure(state='disabled')
        stop.configure(command=cancel)
        window.protocol('WM_DELETE_WINDOW', cancel)
        threading.Thread(target=run, daemon=False).start()
        poll()

    install = ttk.Button(window, text='Set up Manager', command=start)
    install.pack(side='left', padx=24, pady=18)
    stop = ttk.Button(window, text='Cancel', command=window.destroy)
    stop.pack(side='right', padx=24)
    window.mainloop()
    return completed
