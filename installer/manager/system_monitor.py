#!/usr/bin/env python3
"""Read-only Raspberry Pi system monitoring."""

import json
import math
import shlex
import subprocess

from ssh_connection import (
    ssh_arguments,
    classify_error,
)


PROBE = r'''
import json
import shutil
import subprocess
import time

from pathlib import Path


def read(path):
    try:
        return Path(path).read_text().strip()
    except OSError:
        return ""


def command(args):
    try:
        result = subprocess.run(
            args,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=3,
            check=False,
        )

        if result.returncode == 0:
            return result.stdout.strip()

    except (OSError, subprocess.TimeoutExpired):
        pass

    return ""


def cpu_sample():
    values = [
        int(x)
        for x in read("/proc/stat")
        .splitlines()[0].split()[1:9]
    ]

    return sum(values), values[3] + values[4]


def cpu_usage():
    try:
        total1, idle1 = cpu_sample()

        time.sleep(0.25)

        total2, idle2 = cpu_sample()

        delta = total2 - total1

        if delta <= 0:
            return None

        result = 100 * (
            1 - (idle2 - idle1) / delta
        )

        return round(
            max(0, min(100, result)), 1
        )

    except (ValueError, IndexError, OSError):
        return None


def memory():
    values = {}

    for line in read("/proc/meminfo").splitlines():
        fields = line.split()

        if fields and fields[0] in (
            "MemTotal:", "MemAvailable:"
        ):
            values[fields[0]] = int(
                fields[1]
            ) * 1024

    return (
        values.get("MemTotal:", 0),
        values.get("MemAvailable:", 0),
    )


def temperature():
    try:
        return round(
            int(read(
                "/sys/class/thermal/"
                "thermal_zone0/temp"
            )) / 1000,
            1,
        )

    except ValueError:
        return None


def uptime():
    try:
        value = float(
            read("/proc/uptime").split()[0]
        )

        if not 0 <= value < 2**63:
            return None

        return int(value)

    except (
        ValueError,
        IndexError,
        OverflowError,
    ):
        return None


def service_status(unit):
    load = command([
        "/usr/bin/systemctl", "show", "--property=LoadState", "--value", unit,
    ])
    if load == "not-found":
        return "not-installed"
    if load == "masked":
        return "masked"
    if load != "loaded":
        return "unknown"
    value = command([
        "/usr/bin/systemctl",
        "show",
        "--property=ActiveState",
        "--value",
        unit,
    ])

    if value in (
        "active",
        "inactive",
        "failed",
        "activating",
        "deactivating",
        "reloading",
        "maintenance",
    ):
        return value

    return "unknown"


total_ram, available_ram = memory()
disk = shutil.disk_usage("/")

units = (
    "cloudstick-direct-ui.service",
    "cloudstick-filen-usb.service",
    "cloudstick-direct-refresh.timer",
    "cloudstick-guardian.timer",
    "cloudstick-maintenance.socket",
    "cloudstick-gadget.service",
    "tailscaled.service",
    "ssh.service",
)

boot_target = command([
    "/usr/bin/systemctl",
    "get-default",
])

if boot_target not in (
    "graphical.target",
    "multi-user.target",
):
    boot_target = "unknown"


result = {
    "cpu_percent": cpu_usage(),
    "temperature_c": temperature(),
    "memory_total": total_ram,
    "memory_available": available_ram,
    "storage_total": disk.total,
    "storage_available": disk.free,
    "uptime_seconds": uptime(),
    "boot_target": boot_target,
    "services": {
        unit: service_status(unit)
        for unit in units
    },
}

print(json.dumps(result))
'''


UNITS = frozenset({
    "cloudstick-direct-ui.service",
    "cloudstick-filen-usb.service",
    "cloudstick-direct-refresh.timer",
    "cloudstick-guardian.timer",
    "cloudstick-maintenance.socket",
    "cloudstick-gadget.service",
    "tailscaled.service",
    "ssh.service",
})

SERVICE_STATES = frozenset({
    "active",
    "inactive",
    "failed",
    "activating",
    "deactivating",
    "reloading",
    "maintenance",
    "not-installed",
    "masked",
    "unknown",
})

FIELDS = frozenset({
    "cpu_percent",
    "temperature_c",
    "memory_total",
    "memory_available",
    "storage_total",
    "storage_available",
    "uptime_seconds",
    "boot_target",
    "services",
})


def validate_number(value, low, high):
    if value is None:
        return

    if (
        type(value) not in (int, float)
        or not math.isfinite(value)
        or not low <= value <= high
    ):
        raise ValueError("Invalid measurement")


def validate_report(data):
    if (
        not isinstance(data, dict)
        or set(data) != FIELDS
    ):
        raise ValueError("Invalid system report")

    validate_number(
        data["cpu_percent"], 0, 100
    )

    validate_number(
        data["temperature_c"], -40, 150
    )

    for name in (
        "memory_total",
        "memory_available",
        "storage_total",
        "storage_available",
        "uptime_seconds",
    ):
        value = data[name]

        if (
            name == "uptime_seconds"
            and value is None
        ):
            continue

        if (
            type(value) is not int
            or not 0 <= value < 2**63
        ):
            raise ValueError(
                "Invalid resource measurement"
            )

    if (
        data["memory_total"] <= 0
        or data["storage_total"] <= 0
        or data["memory_available"]
        > data["memory_total"]
        or data["storage_available"]
        > data["storage_total"]
    ):
        raise ValueError(
            "Inconsistent resource measurement"
        )

    if data["boot_target"] not in (
        "graphical.target",
        "multi-user.target",
        "unknown",
    ):
        raise ValueError("Invalid boot target")

    services = data["services"]

    if (
        not isinstance(services, dict)
        or set(services) != UNITS
        or any(
            not isinstance(state, str)
            or state not in SERVICE_STATES
            for state in services.values()
        )
    ):
        raise ValueError("Invalid service report")

    result = dict(data)

    result["memory_used_percent"] = round(
        100 * (
            1 - data["memory_available"]
            / data["memory_total"]
        ), 1
    )

    result["storage_used_percent"] = round(
        100 * (
            1 - data["storage_available"]
            / data["storage_total"]
        ), 1
    )

    result["status"] = "MONITORING_COMPLETE"
    result["changes_performed"] = False

    return result


def inspect_remote(device, known_hosts, *, password_session=None):
    return inspect_fixed_probe(device, known_hosts, PROBE, validate_report,
                               password_session=password_session)


def inspect_fixed_probe(device, known_hosts, probe, validator, *, password_session=None):
    """Shared transport for source-defined read-only probes, never caller commands."""
    if known_hosts is None:
        raise ValueError(
            "Registered host identity required"
        )

    command = (
        "/usr/bin/python3 -I -B -c "
        + shlex.quote(probe)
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
            timeout=90,
            check=False,
            shell=False,
        )

    except subprocess.TimeoutExpired:
        return {"status": "CONNECTION_TIMEOUT"}

    except OSError:
        return {"status": "SSH_CLIENT_ERROR"}

    if result.returncode != 0:
        return {
            "status": classify_error(
                result.stderr
            )
        }

    try:
        if len(result.stdout) > 16384:
            raise ValueError("Oversized report")

        return validator(
            json.loads(result.stdout)
        )

    except (ValueError, TypeError):
        return {
            "status": "INVALID_REMOTE_RESPONSE"
        }
