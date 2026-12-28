"""Launch Manager using only the ready, saved user-manager agent.

Explicit policy: ignore inherited SSH_AUTH_SOCK, even when valid. No discovery,
agent mutation, remote operation or persistent environment change is performed.
The caller selects the Python/Qt runtime by invoking this file with that Python.
"""
import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

import ssh_context

ROOT = Path(__file__).resolve().parents[1]
READINESS = ROOT / 'tools/ssh_context.py'
DASHBOARD = ROOT / 'installer/manager/dashboard.py'


class LocalParser(argparse.ArgumentParser):
    def error(self, message):
        self.exit(2, 'Invalid Manager launcher arguments. Use --help.\n')


def registered_context():
    """Validate the single registration and retain socket/parent identity."""
    path, source = ssh_context.resolve_context({})
    if source != 'user_manager':
        raise ssh_context.ContextError()
    socket = Path(path)
    # Retain identity as well as the pathname to reject same-path replacement.
    stamp = tuple((info.st_dev, info.st_ino, info.st_uid, info.st_mode,
                   info.st_ctime_ns) for info in
                  (socket.lstat(), socket.parent.lstat()))
    return path, stamp


def main(argv=None):
    parser = LocalParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--legacy-tk', action='store_true',
                        help='Explicitly use the existing legacy Tk interface.')
    args = parser.parse_args(argv)
    if os.getuid() == 0 or os.geteuid() == 0:
        print('Run the Manager launcher as your regular laptop user.', file=sys.stderr)
        return 1
    try:
        saved = registered_context()
        child_env = os.environ.copy()
        child_env['SSH_AUTH_SOCK'] = saved[0]
        result = subprocess.run(
            [sys.executable, '-B', str(READINESS), '--check'],
            env=child_env, stdin=subprocess.DEVNULL, capture_output=True,
            timeout=10, check=False,
        )
        ready = json.loads(result.stdout)
        if (result.returncode != 0 or not isinstance(ready, dict)
                or ready.get('status') != 'ready'
                or ready.get('source') != 'inherited'
                or type(ready.get('identity_count')) is not int
                or ready['identity_count'] <= 0):
            raise ssh_context.ContextError()
        if registered_context() != saved:
            raise ssh_context.ContextError()
        command = [sys.executable, '-B', str(DASHBOARD)]
        if args.legacy_tk:
            command.append('--legacy-tk')
        os.execve(sys.executable, command, child_env)
    except (ssh_context.ContextError, OSError, ValueError, UnicodeError, RecursionError,
            subprocess.SubprocessError):
        print('Manager launch unavailable. Check the saved agent and local runtime.',
              file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
