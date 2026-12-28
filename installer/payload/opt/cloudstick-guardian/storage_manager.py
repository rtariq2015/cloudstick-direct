
import json
import os
import shutil
import stat
import subprocess
import time
from datetime import UTC, datetime
from pathlib import Path

GIB = 1024**3
RESERVE = 10 * GIB
HEADROOM = 256 * 1024**2
LIVE = Path("/piusb.img")

UNITS = (
    "tailscaled.service",
    "cloudstick-gadget.service",
    "cloudstick-direct-ui.service",
    "cloudstick-direct-refresh.timer",
    "cloudstick-guardian.timer",
    "cloudstick-maintenance.socket",
    "cloudstick-clock.timer",
)

def run(*args):
    try:
        r = subprocess.run(
            args, capture_output=True,
            text=True, timeout=10
        )
        return r.returncode, r.stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return 1, ""


# Five minute interval, thirty seconds of timer coalescing and a bounded
# ninety second publication. A missed cycle needs a visible warning.
INVENTORY_MAX_AGE = 300 + 30 + 90


def refresh_result():
    code, text = run("/usr/bin/systemctl", "show", "--no-pager",
                     "--property=LoadState,ActiveState,Result",
                     "cloudstick-backup-status.service")
    if code:
        return "unknown"
    values = dict(line.split("=", 1) for line in text.splitlines() if "=" in line)
    if values.get("LoadState") != "loaded":
        return "unknown"
    if values.get("ActiveState") == "failed" or values.get("Result") not in (None, "success"):
        return "failed"
    if values.get("ActiveState") in ("activating", "active"):
        return "refreshing"
    if values.get("ActiveState") == "inactive" and values.get("Result") == "success":
        return "current"
    return "unknown"


def snapshot_state(data, refresh, age):
    # Never promote a previous boot's snapshot on the default "success"
    # value of a oneshot service that has not yet run. Keep the counts.
    if refresh == "failed":
        return refresh
    try:
        boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
        if not boot or data.get("boot_id") != boot:
            return "previous"
        checked = data.get("checked_boottime")
        if type(checked) not in (int, float):
            return "unknown"
        elapsed = time.clock_gettime(time.CLOCK_BOOTTIME) - checked
    except (OSError, ValueError, OverflowError):
        return "unknown"
    if not (0 <= elapsed <= INVENTORY_MAX_AGE and -5 <= age <= INVENTORY_MAX_AGE):
        return "stale"
    return refresh


def backup_status():
    refresh = refresh_result()
    path = Path(
        "/var/lib/cloudstick-public-status/backup-status.json"
    )

    try:
        st = path.lstat()

        if (
            not stat.S_ISREG(st.st_mode)
            or st.st_uid != 0
            or st.st_mode & 0o022
            or st.st_size > 65536
        ):
            raise ValueError("Unsafe status file")

        d = json.loads(path.read_text())

        if d.get("version") != 1:
            raise ValueError("Unknown status version")

        stamp = datetime.fromisoformat(d["updated_at"])
        if stamp.tzinfo is None:
            raise ValueError("Missing time zone")
        age = (datetime.now(UTC) - stamp).total_seconds()
        refresh = snapshot_state(d, refresh, age)
        result = {
            "available": refresh == "current",
            "has_snapshot": True,
            "refresh_state": refresh,
            "updated_at": d["updated_at"],
            "snapshot_only": True,
            "backup_mode": "local_console_only",
            "restore_enabled": False
        }

        for key in (
            "compressed_backups",
            "valid_inventory_entries",
            "invalid_entries",
            "archive_bytes"
        ):
            value = d[key]

            if type(value) is not int or value < 0:
                raise ValueError("Invalid statistic")

            result[key] = value

        return result

    except (OSError, ValueError, KeyError, TypeError, OverflowError, AttributeError, RecursionError):
        return {
            "available": False,
            "has_snapshot": False,
            "refresh_state": refresh if refresh != "current" else "unavailable",
            "restore_enabled": False
        }

def audit():
    s = LIVE.lstat()

    if not (
        stat.S_ISREG(s.st_mode)
        and s.st_uid == 0
        and s.st_nlink == 1
        and not s.st_mode & 0o022
    ):
        raise RuntimeError("Unsafe backing image")

    free = shutil.disk_usage("/").free
    current = s.st_size
    plans = []

    for gib in (4, 8, 16, 24, 32):
        target = gib * GIB
        unchanged = target == current

        plans.append({
            "capacity_gib": gib,
            "current": unchanged,
            "space_eligible": (
                unchanged or
                free - target >= RESERVE + HEADROOM
            ),
            "additional_bytes": 0 if unchanged else target,
            "activation_allowed": False
        })

    controllers = list(Path("/sys/class/udc").glob("*/state"))

    detached = bool(controllers) and all(
        p.read_text().strip() == "not attached"
        for p in controllers
    )

    services = {}

    for unit in UNITS:
        rc, status = run("systemctl", "is-active", unit)
        services[unit] = status or "unknown"

    return {
        "version": "8.3.3-readiness",
        "mode": "READ_ONLY",
        "current_capacity_gib": current / GIB,
        "available_sd_gib": round(free / GIB, 2),
        "reserve_gib": 10,
        "usb_host_detached": detached,
        "services": services,
        "capacity_options": plans,
        "backup_status": backup_status(),
        "production_resize_enabled": False
    }

if __name__ == "__main__":
    print(json.dumps(audit(), indent=2))
