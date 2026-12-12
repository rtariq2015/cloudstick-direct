#!/usr/bin/env python3
"""Remote compatibility assessment.

Read-only preliminary inspection.
Never authorizes installation.
"""

import json
import shlex
import subprocess

from ssh_connection import ssh_arguments, classify_error


MINIMUM_STORAGE = (
    26 * 1024**3 + 256 * 1024**2
)


PROBE = r'''
import json
import os
import platform
import pwd
import shutil
from pathlib import Path


def read_text(path):
    try:
        return Path(path).read_text(
            errors="replace"
        ).strip().strip("\x00")
    except OSError:
        return ""


def inspect_path(path):
    try:
        os.lstat(path)
        return "PRESENT"
    except FileNotFoundError:
        return "ABSENT"
    except OSError:
        return "UNKNOWN"


os_info = {}

for line in read_text(
    "/etc/os-release"
).splitlines():
    if "=" in line:
        key, value = line.split("=", 1)
        os_info[key] = value.strip('"')


try:
    pi = pwd.getpwnam("pi")
    account = (
        pi.pw_uid == 1000
        and pi.pw_gid == 1000
        and pi.pw_dir == "/home/pi"
    )
except KeyError:
    account = False


paths = (
    "/piusb.img",
    "/opt/cloudstick",
    "/opt/cloudstick-guardian",
    "/opt/cloudstick-storage",
    "/opt/cloudstick-maintenance",
    "/home/pi/cloudstick-direct-v2",
    "/var/lib/cloudstick-provision",
    "/var/lib/cs-direct-installer-state",
    "/var/lib/cloudstick-installer-state",
    "/etc/systemd/system/cloudstick-gadget.service",
)


memory = 0

for line in read_text(
    "/proc/meminfo"
).splitlines():
    if line.startswith("MemAvailable:"):
        memory = int(line.split()[1]) * 1024
        break


result = {
    "model": read_text("/proc/device-tree/model"),
    "architecture": platform.machine(),
    "os_id": os_info.get("ID", ""),
    "os_version": os_info.get("VERSION_ID", ""),
    "kernel": platform.release(),
    "available_storage": shutil.disk_usage("/").free,
    "available_memory": memory,
    "pi_account_matches": account,
    "systemd_running": Path(
        "/run/systemd/system"
    ).is_dir(),
    "usb_controller_available": bool(
        list(Path("/sys/class/udc").glob("*/state"))
    ),
    "installation_paths": [
        inspect_path(path)
        for path in paths
    ],
}

print(json.dumps(result))
'''


EXPECTED_FIELDS = {
    "model",
    "architecture",
    "os_id",
    "os_version",
    "kernel",
    "available_storage",
    "available_memory",
    "pi_account_matches",
    "systemd_running",
    "usb_controller_available",
    "installation_paths",
}


def assess(data):
    if (
        not isinstance(data, dict)
        or set(data) != EXPECTED_FIELDS
    ):
        raise ValueError(
            "Invalid compatibility response"
        )

    for key in (
        "model",
        "architecture",
        "os_id",
        "os_version",
        "kernel",
    ):
        value = data[key]

        if (
            not isinstance(value, str)
            or len(value) > 256
            or any(ord(c) < 32 for c in value)
        ):
            raise ValueError(
                "Invalid system information"
            )

    for key in (
        "available_storage",
        "available_memory",
    ):
        if (
            type(data[key]) is not int
            or data[key] < 0
            or data[key] >= 2**63
        ):
            raise ValueError(
                "Invalid resource information"
            )

    for key in (
        "pi_account_matches",
        "systemd_running",
        "usb_controller_available",
    ):
        if type(data[key]) is not bool:
            raise ValueError(
                "Invalid compatibility flag"
            )

    paths = data["installation_paths"]

    if (
        not isinstance(paths, list)
        or len(paths) != 10
        or any(
            state not in (
                "PRESENT", "ABSENT", "UNKNOWN"
            )
            for state in paths
        )
    ):
        raise ValueError(
            "Invalid installation inventory"
        )

    checks = {
        "supported_hardware":
            data["model"].startswith(
                "Raspberry Pi Zero 2 W"
            ),
        "supported_architecture":
            data["architecture"] == "aarch64",
        "supported_os_version":
            data["os_id"] in (
                "debian", "raspbian"
            )
            and data["os_version"] == "13",
        "sufficient_storage":
            data["available_storage"]
            >= MINIMUM_STORAGE,
        "pi_account_matches":
            data["pi_account_matches"],
        "systemd_running":
            data["systemd_running"],
        "fresh_installation_candidate":
            all(
                state == "ABSENT"
                for state in paths
            ),
    }

    failures = [
        name
        for name, passed in checks.items()
        if not passed
    ]

    if "PRESENT" in paths:
        status = "EXISTING_INSTALLATION_REVIEW"

    elif "UNKNOWN" in paths:
        status = "INVENTORY_REVIEW_REQUIRED"

    elif failures:
        status = "COMPATIBILITY_REVIEW_REQUIRED"

    else:
        status = "PRELIMINARY_COMPATIBLE"

    return {
        "status": status,
        "checks": checks,
        "failed_checks": failures,
        "hardware": data["model"],
        "kernel": data["kernel"],
        "available_storage":
            data["available_storage"],
        "available_memory":
            data["available_memory"],
        "usb_controller_available":
            data["usb_controller_available"],
        "installation_authorized": False,
        "changes_performed": False,
    }


def inspect_remote(device, known_hosts, *, password_session=None):
    if known_hosts is None:
        raise ValueError(
            "Registered host identity required"
        )

    command = (
        "/usr/bin/python3 -I -B -c "
        + shlex.quote(PROBE)
    )

    if password_session is None:
        arguments = ssh_arguments(device, known_hosts=known_hosts)
    else:
        from ssh_auth import probe_arguments
        arguments = probe_arguments(device, known_hosts, password_session)

    try:
        result = (subprocess.run if password_session is None else password_session.run)(
            arguments + [command],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=30,
            check=False,
            shell=False,
        )

    except subprocess.TimeoutExpired:
        return {
            "status": "CONNECTION_TIMEOUT",
            "installation_authorized": False,
        }

    except OSError:
        return {
            "status": "SSH_CLIENT_ERROR",
            "installation_authorized": False,
        }

    if result.returncode != 0:
        return {
            "status": classify_error(
                result.stderr
            ),
            "installation_authorized": False,
        }

    try:
        if len(result.stdout) > 16384:
            raise ValueError(
                "Oversized compatibility response"
            )

        return assess(
            json.loads(result.stdout)
        )

    except (ValueError, TypeError):
        return {
            "status": "INVALID_REMOTE_RESPONSE",
            "installation_authorized": False,
        }
