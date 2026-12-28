#!/usr/bin/env python3
"""Read-only SSH connection foundation.

Uses existing OpenSSH authentication.
Never accepts an unknown host automatically.
Never executes caller-supplied remote commands.
"""

import ipaddress
import json
import re
import subprocess
from ssh_auth import ProbeOutputLimit, run_bounded_probe
import time
from dataclasses import dataclass


class ConnectionBlocked(RuntimeError):
    pass


@dataclass(frozen=True)
class Device:
    host: str
    username: str = "pi"
    port: int = 22

    def __post_init__(self):
        validate_device(self)


def validate_device(device):
    host = device.host

    if not isinstance(host, str) or not host:
        raise ConnectionBlocked("Invalid hostname")

    try:
        ipaddress.IPv4Address(host)
    except ValueError:
        if not re.fullmatch(
            r"[A-Za-z0-9]"
            r"(?:[A-Za-z0-9.-]{0,251}"
            r"[A-Za-z0-9])?",
            host,
        ):
            raise ConnectionBlocked(
                "Invalid hostname"
            )

        for label in host.split("."):
            if not re.fullmatch(
                r"[A-Za-z0-9]"
                r"(?:[A-Za-z0-9-]{0,61}"
                r"[A-Za-z0-9])?",
                label,
            ):
                raise ConnectionBlocked(
                    "Invalid hostname label"
                )

    if not isinstance(device.username, str):
        raise ConnectionBlocked("Invalid username")

    if not re.fullmatch(
        r"[a-z_][a-z0-9_-]{0,31}",
        device.username,
    ):
        raise ConnectionBlocked("Invalid username")

    if (
        type(device.port) is not int
        or not 1 <= device.port <= 65535
    ):
        raise ConnectionBlocked("Invalid SSH port")


def ssh_arguments(device, known_hosts=None):
    validate_device(device)

    trust_options = []

    if known_hosts is not None:
        path = str(known_hosts)

        if not re.fullmatch(
            r"/tmp/cloudstick-trust-[A-Za-z0-9_-]+/known_hosts",
            path,
        ):
            raise ConnectionBlocked(
                "Invalid dedicated trust file"
            )

        trust_options = [
            "-o", "UserKnownHostsFile=" + path,
            "-o", "GlobalKnownHostsFile=/dev/null",
            "-o", "HostKeyAlias=cloudstick-enrolled",
            "-o", "HostKeyAlgorithms=ssh-ed25519",
            "-o", "CheckHostIP=no",
            "-o", "VerifyHostKeyDNS=no",
            "-o", "KnownHostsCommand=none",
        ]

    return [
        "/usr/bin/ssh",
        *trust_options,
        "-F", "/dev/null",
        "-T",
        "-o", "BatchMode=yes",
        "-o", "StrictHostKeyChecking=yes",
        "-o", "ConnectTimeout=8",
        "-o", "ConnectionAttempts=1",
        "-o", "ServerAliveInterval=5",
        "-o", "ServerAliveCountMax=2",
        "-o", "ForwardAgent=no",
        "-o", "ForwardX11=no",
        "-o", "ClearAllForwardings=yes",
        "-o", "ControlMaster=no",
        "-o", "ControlPath=none",
        "-o", "UpdateHostKeys=no",
        "-o", "PasswordAuthentication=no",
        "-o", "KbdInteractiveAuthentication=no",
        "-o", "NumberOfPasswordPrompts=0",
        "-p", str(device.port),
        "--",
        f"{device.username}@{device.host}",
    ]


IDENTITY_COMMAND = (
    "/usr/bin/python3 -I -B -c "
    "'import json,platform,socket;"
    "from pathlib import Path;"
    "p=Path(\"/proc/device-tree/model\");"
    "print(json.dumps({"
    "\"hostname\":socket.gethostname(),"
    "\"architecture\":platform.machine(),"
    "\"model\":p.read_bytes().decode("
    "\"utf-8\",errors=\"replace\").rstrip("
    "\"\\x00\") if p.is_file() else "
    "\"unknown\"}))'"
)


def classify_error(stderr):
    message = stderr.lower()

    if (
        "host key verification failed" in message
        or "remote host identification has changed"
        in message
        or "no ed25519 host key is known" in message
    ):
        return "HOST_IDENTITY_REJECTED"

    if "permission denied" in message:
        return "AUTHENTICATION_REQUIRED"

    if "could not resolve hostname" in message:
        return "HOST_NOT_FOUND"

    if any(item in message for item in (
        "connection timed out",
        "operation timed out",
        "connection refused",
        "no route to host",
        "network is unreachable",
        "connection reset",
        "connection closed",
    )):
        return "CONNECTION_UNAVAILABLE"

    return "SSH_ERROR"


def validate_identity(data):
    required = {
        "hostname",
        "architecture",
        "model",
    }

    if (
        not isinstance(data, dict)
        or set(data) != required
    ):
        raise ValueError("Invalid identity response")

    for key in required:
        value = data[key]

        if (
            not isinstance(value, str)
            or not value
            or len(value) > 256
            or any(ord(c) < 32 for c in value)
        ):
            raise ValueError(
                "Invalid identity field"
            )

    return {
        **data,
        "supported_hardware": (
            data["model"].startswith(
                "Raspberry Pi Zero 2 W"
            )
            and data["architecture"] == "aarch64"
        ),
    }


def inspect_device(device, known_hosts=None, *, password_session=None, agent=None, agent_only=False):
    if agent_only and (not agent or not known_hosts or password_session is not None):
        raise ConnectionBlocked("A trusted agent and pinned identity are required")
    if password_session is None:
        arguments = ssh_arguments(device, known_hosts=known_hosts)
    else:
        from ssh_auth import probe_arguments
        arguments = probe_arguments(device, known_hosts, password_session)

    try:
        if agent_only:
            arguments[1:1] = ["-o", "IdentityFile=none", "-o", "IdentityAgent=" + agent]
        command = arguments + [IDENTITY_COMMAND]
        if password_session is None:
            result = run_bounded_probe(command, timeout=25, output_limit=8192, agent=agent)
        else:
            result = password_session.run(command, timeout=25, output_limit=8192)
    except ProbeOutputLimit:
        return {"status": "INVALID_REMOTE_RESPONSE", "connected": False}

    except subprocess.TimeoutExpired:
        return {
            "connected": False,
            "status": "CONNECTION_TIMEOUT",
        }

    except FileNotFoundError:
        return {
            "connected": False,
            "status": "SSH_CLIENT_MISSING",
        }

    except OSError:
        return {
            "connected": False,
            "status": "SSH_CLIENT_ERROR",
        }

    if result.returncode != 0:
        return {
            "connected": False,
            "status": classify_error(
                result.stderr
            ),
        }

    try:
        if len(result.stdout) > 8192:
            raise ValueError("Oversized response")

        identity = validate_identity(
            json.loads(result.stdout)
        )

    except (ValueError, TypeError, RecursionError):
        return {
            "connected": False,
            "status": "INVALID_REMOTE_RESPONSE",
        }

    return {
        "connected": True,
        "status": "CONNECTED",
        "identity": identity,
        "changes_performed": False,
    }


def reconnect(device, attempts=3, delay=3):
    if (
        type(attempts) is not int
        or not 1 <= attempts <= 3
    ):
        raise ValueError("Invalid retry limit")

    if (
        type(delay) not in (int, float)
        or not 0 <= delay <= 10
    ):
        raise ValueError("Invalid retry delay")

    transient = {
        "CONNECTION_UNAVAILABLE",
        "CONNECTION_TIMEOUT",
        "HOST_NOT_FOUND",
    }

    for attempt in range(1, attempts + 1):
        result = inspect_device(device)

        result["attempts"] = attempt

        if result["connected"]:
            return result

        if result["status"] not in transient:
            return result

        if attempt < attempts:
            time.sleep(delay)

    return result
