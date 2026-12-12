"""Explicit interactive OpenSSH and SFTP sessions to an enrolled device.

Run in an existing local terminal. No shell interpolation, automatic sudo,
password storage, forwarding, automatic reconnect or public Funnel routing.
The trust file survives until the interactive child exits. Remote permissions
are those of the enrolled SSH account; SFTP is not an application sandbox.
"""
import os
import subprocess
import sys

from ssh_connection import ssh_arguments, ConnectionBlocked


def session_arguments(device, known_hosts, kind):
    if known_hosts is None:
        raise ConnectionBlocked("Enrolled host key required")
    args = ssh_arguments(device, known_hosts=known_hosts)
    if kind == "terminal":
        args[args.index("-T")] = "-tt"
        return args
    if kind == "files":
        # OpenSSH sftp accepts the same -o options; omit ssh's terminal flag.
        # Its port option is uppercase P, unlike ssh.
        args[0] = "/usr/bin/sftp"
        args.remove("-T")
        args[args.index("-p")] = "-P"
        return args
    raise ConnectionBlocked("Unsupported session type")


def open_session(routes, name, kind, *, mode, approved):
    if os.geteuid() == 0 or approved is not True:
        raise ConnectionBlocked("Explicit unprivileged session approval required")
    if kind not in ("terminal", "files"):
        raise ConnectionBlocked("Unsupported session type")
    if mode not in ("local", "tailscale"):
        raise ConnectionBlocked("Explicit connection route required")
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        raise ConnectionBlocked("Interactive local terminal required")
    candidates = routes.candidates(name, mode)
    if len(candidates) != 1 or candidates[0][0] != mode:
        raise ConnectionBlocked("Ambiguous session route")

    def connect(device, known_hosts):
        result = subprocess.run(
            session_arguments(device, known_hosts, kind),
            check=False, shell=False, close_fds=True,
        )
        return {"status": "SESSION_EXITED", "returncode": result.returncode,
                "route": mode, "session_type": kind}

    return routes.registry.inspect_with_endpoint(
        name, connect, endpoint=candidates[0][1],
    )
