"""Resolve existing local agent context; never execute remote operations.

The returned path is private caller data. CLI output is deliberately allowlisted.
"""
import argparse
import json
import os
import re
import shlex
from pathlib import Path
import socket
import stat
import subprocess


class ContextError(Exception):
    """No safely usable existing context (no private detail in message)."""


def validate_socket(value):
    """Validate owned socket and private parent without following symlinks."""
    try:
        path = Path(value)
        if not path.is_absolute() or ".." in path.parts:
            raise ContextError()
        for parent in path.parents:
            info = parent.lstat()
            if not stat.S_ISDIR(info.st_mode):
                raise ContextError()
        parent = path.parent.lstat()
        info = path.lstat()
        if (parent.st_uid != os.getuid() or parent.st_mode & 0o077
                or info.st_uid != os.getuid() or not stat.S_ISSOCK(info.st_mode)):
            raise ContextError()
        # Local connection detects a stale socket; sends no agent request.
        with socket.socket(socket.AF_UNIX) as client:
            client.settimeout(1)
            client.connect(str(path))
        return str(path)
    except (OSError, ValueError, TypeError):
        raise ContextError() from None


def decode_manager_value(value):
    """Decode systemd shell quoting as data, with no shell evaluation."""
    try:
        if value.startswith("$'"):
            if not value.endswith("'"):
                raise ValueError()
            body = value[2:-1]
            result = []
            escapes = {'a': '\a', 'b': '\b', 'f': '\f', 'n': '\n',
                       'r': '\r', 't': '\t', 'v': '\v', '\\': '\\',
                       "'": "'", '"': '"', 's': ' '}
            while body:
                if body[0] == "'":
                    raise ValueError()
                if body[0] != '\\':
                    result.append(body[0])
                    body = body[1:]
                    continue
                match = re.match(r"\\(?:[abfnrtv\\'\"s]|[0-7]{3}|x[0-9a-fA-F]{2}|u[0-9a-fA-F]{4}|U[0-9a-fA-F]{8})", body)
                if not match:
                    raise ValueError()
                code = match.group()[1:]
                result.append(escapes[code] if code in escapes else
                              chr(int(code if code[0].isdigit() else code[1:],
                                      8 if code[0].isdigit() else 16)))
                body = body[len(match.group()):]
            decoded = ''.join(result)
        else:
            words = shlex.split(value)
            if len(words) != 1:
                raise ValueError()
            decoded = words[0]
        if not decoded or '\0' in decoded:
            raise ValueError()
        return decoded
    except (ValueError, OverflowError):
        raise ContextError() from None


def manager_socket():
    """Read manager registration with a fixed local bus, never inherited bus URLs."""
    runtime = Path('/run/user') / str(os.getuid())
    validate_socket(str(runtime / 'bus'))
    env = {'PATH': '/usr/bin:/bin', 'LC_ALL': 'C',
           'XDG_RUNTIME_DIR': str(runtime),
           'DBUS_SESSION_BUS_ADDRESS': 'unix:path=' + str(runtime / 'bus')}
    try:
        result = subprocess.run(['/usr/bin/systemctl', '--user', 'show-environment'],
                                env=env, capture_output=True, timeout=5, check=False)
        if result.returncode:
            raise ContextError()
        values = [line[len(b'SSH_AUTH_SOCK='):].decode('utf-8')
                  for line in result.stdout.splitlines()
                  if line.startswith(b'SSH_AUTH_SOCK=')]
        if len(values) != 1:
            raise ContextError()
        return validate_socket(decode_manager_value(values[0]))
    except (OSError, UnicodeError, subprocess.SubprocessError):
        raise ContextError() from None


def resolve_context(environ=None):
    """Return (private socket path, source); invalid explicit context fails closed."""
    environ = os.environ if environ is None else environ
    if 'SSH_AUTH_SOCK' in environ:
        return validate_socket(environ['SSH_AUTH_SOCK']), 'inherited'
    return manager_socket(), 'user_manager'


def check_context():
    try:
        path, source = resolve_context()
        result = subprocess.run(['/usr/bin/ssh-add', '-l'],
                                env={'PATH': '/usr/bin:/bin', 'LC_ALL': 'C',
                                     'SSH_AUTH_SOCK': path},
                                capture_output=True, timeout=5, check=False)
        if result.returncode != 0:
            raise ContextError()
        count = len(result.stdout.splitlines())
        if not count:
            raise ContextError()
        return {'status': 'ready', 'source': source, 'identity_count': count}
    except (ContextError, OSError, subprocess.SubprocessError):
        return {'status': 'unavailable'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', required=True, action='store_true')
    parser.parse_args()
    result = check_context()
    print(json.dumps(result, sort_keys=True))
    return 0 if result['status'] == 'ready' else 1


if __name__ == '__main__':
    raise SystemExit(main())
