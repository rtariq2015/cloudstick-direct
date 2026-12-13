#!/usr/bin/python3 -I
"""Private controlling-terminal bridge for an explicit sudo -A prompt."""

import os
from pathlib import Path
import secrets
import select
import sys
import termios

sys.path.insert(0, str(Path(__file__).resolve().parent))
from account_events import event


def read_password(terminal, challenge):
    original = termios.tcgetattr(terminal)
    changed = original.copy()
    changed[3] = (original[3] | termios.ICANON) & ~(termios.ECHO | termios.ECHONL)
    try:
        termios.tcsetattr(terminal, termios.TCSAFLUSH, changed)
        flags = termios.tcgetattr(terminal)[3]
        if flags & (termios.ECHO | termios.ECHONL):
            return None
        os.write(terminal, b"\n" + event("administrator", challenge))
        readable, _, _ = select.select([terminal], [], [], 90)
        if not readable:
            return None
        reply = os.read(terminal, 512)
        prefix = challenge.encode("ascii") + b" "
        if not reply.startswith(prefix) or not reply.endswith(b"\n"):
            return None
        password = reply[len(prefix):-1]
        if not 1 <= len(password) <= 256 or not password.decode("utf-8").isprintable():
            return None
        return password
    finally:
        termios.tcsetattr(terminal, termios.TCSAFLUSH, original)


def main():
    if not sys.flags.isolated or os.geteuid() == 0 or os.getuid() != os.geteuid():
        return 1
    terminal = os.open("/dev/tty", os.O_RDWR | os.O_NOCTTY)
    try:
        password = read_password(terminal, secrets.token_hex(16))
    finally:
        os.close(terminal)
    if password is None:
        return 1
    sys.stdout.buffer.write(password + b"\n")
    sys.stdout.buffer.flush()
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, UnicodeError, ValueError, termios.error, KeyboardInterrupt):
        raise SystemExit(1) from None
