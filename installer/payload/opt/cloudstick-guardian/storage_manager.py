
import json
import os
import shutil
import stat
import subprocess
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


def backup_status():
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

        result = {
            "available": True,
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

    except (OSError, ValueError, KeyError, TypeError):
        return {
            "available": False,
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
