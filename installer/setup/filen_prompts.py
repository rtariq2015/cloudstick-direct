"""Filen 0.3.1 only. The inner terminal never reaches the desktop or logs."""
import errno
import fcntl
import os
import pty
import re
import select
import signal
import struct
import termios
import time

from filen_auth import authentication_environment
from filen_service import BINARY

PROMPTS = {
    'export': 'The auth config holds your full, unencrypted credentials: anyone who can read the file can access your account. Export? (y/N)',
    'email': 'Email:',
    'password': 'Password:',
    'mfa': 'Two-factor authentication code or recovery key:',
    'keep': 'Keep me logged in? (Y/n)',
}
NEXT = {
    'start': ('export',), 'export': ('email',), 'email': ('password',),
    'password': ('mfa', 'keep'), 'mfa': ('keep',), 'keep': (),
}
START = b'\x1b[?2004h'
END = b'\x1b[?25h'


class Stop(Exception):
    """Only fixed, public error codes cross the boundary."""


def prompt_state(frame, previous):
    # Inquire starts a fresh bracketed-paste session for each question.
    # Do not match a substring of a warning, echoed answer or partial repaint.
    if frame.count(START) != 1:
        raise Stop('prompt')
    question = frame.split(START)[1]
    for kind, label in PROMPTS.items():
        prefix = b'\x1b[?25l\x1b[38;5;10m?\x1b[39m ' + label.encode() + b'  \r'
        if question == prefix + b'\x1b[' + str(len(label) + 3).encode() + b'C' + END:
            if kind == 'email' and previous in ('password', 'mfa'):
                raise Stop('rejected')
            if kind not in NEXT[previous]:
                break
            return kind
    raise Stop('prompt')


def answer(kind, ask):
    if kind == 'export':
        return b'y'
    if kind == 'keep':
        return b'n'  # Export only. Never save a second login in a keyring.
    value = ask(kind)
    if not value or not value.isprintable() or len(value.encode()) > 256:
        raise Stop('input')
    if kind == 'email' and not re.fullmatch(r'[^\s@]+@[^\s@]+', value):
        raise Stop('input')
    if kind == 'mfa' and not re.fullmatch(r'[0-9]{6}', value):
        raise Stop('input')
    return value.encode()


def converse(fd, ask):
    deadline = time.monotonic() + 420
    previous = 'start'
    data = b''
    total = 0
    while time.monotonic() < deadline:
        if not select.select([fd], [], [], 1)[0]:
            continue
        try:
            chunk = os.read(fd, 8192)
        except OSError as exc:
            if exc.errno != errno.EIO:
                raise
            chunk = b''
        if not chunk:
            if START in data:
                raise Stop('prompt')
            if previous != 'keep':
                raise Stop('network')
            return
        total += len(chunk)
        if total > 262144:
            raise Stop('prompt')
        data += chunk
        if START not in data or END not in data.split(START, 1)[1]:
            continue
        previous = prompt_state(data, previous)
        data = b''
        reply = answer(previous, ask) + b'\r'
        if termios.tcgetattr(fd)[3] & (termios.ECHO | termios.ICANON):
            raise Stop('prompt')
        if select.select([fd], [], [], 0)[0] or os.write(fd, reply) != len(reply):
            raise Stop('prompt')
        del reply
    raise Stop('timeout')


def export(path, ask):
    pid, fd = pty.fork()
    if not pid:
        try:
            fcntl.ioctl(0, termios.TIOCSWINSZ, struct.pack('HHHH', 40, 240, 0, 0))
            os.chdir(path.parent)
            os.execve(BINARY, [BINARY, '--json', '--skip-update', '--no-log-file',
                              '--config-dir', str(path.parent / 'config'),
                              'export-auth-config', str(path)], authentication_environment())
        finally:
            os._exit(1)
    try:
        converse(fd, ask)
    finally:
        os.close(fd)
        for _ in range(20):
            child, status = os.waitpid(pid, os.WNOHANG)
            if child:
                break
            time.sleep(.025)
        else:
            os.kill(pid, signal.SIGKILL)
            _, status = os.waitpid(pid, 0)
    if status:
        raise Stop('network')
