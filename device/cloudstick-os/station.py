"""CloudStick OS lab. The serial console has no shell or general command channel."""
import json
import os
import platform
import select
import shutil
import subprocess
import sys
import time
import uuid
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import status_report
from readings import readonly_mount, service_status

IDENTITY = Path("/home/pi/.cloudstick-lab-id")


def identity():
    if not IDENTITY.exists():
        with IDENTITY.open("x") as stream:
            stream.write(uuid.uuid4().hex)
    return uuid.UUID(hex=IDENTITY.read_text()).hex


def sample(device_id):
    memory = {}
    for line in Path("/proc/meminfo").read_text().splitlines():
        key, value, *_ = line.split()
        if key in ("MemAvailable:", "MemTotal:"):
            memory[key] = int(value) // 1024
    disk = shutil.disk_usage("/")
    links = Path("/sys/class/net")
    interfaces = [p for p in links.iterdir() if p.name != "lo"]
    before = status_report.boot_id()
    services = service_status()
    monitor = services.get("cloudstick-usb-watch.service")
    event = status_report.last_event() if monitor == "active" else None
    mount = readonly_mount()
    current = before is not None and before == status_report.boot_id()
    if not current:
        services = {}
    shared = status_report.project(
        services, datetime.now(UTC), same_boot=current, port=event, mount=mount,
        monitor_active=None if monitor in (None, "unknown") else monitor == "active")
    usb = shared["fields"]["usb_last_event"]["value"] or "unavailable"
    return {
        "services": services, "shared_status": shared, "id": device_id,
        "arch": platform.machine(), "cores": os.cpu_count(),
        "ram": memory["MemTotal:"], "available": memory["MemAvailable:"],
        "total": disk.total, "used": disk.used, "free": disk.free,
        "uptime": int(float(Path("/proc/uptime").read_text().split()[0])),
        "network": "unchecked" if interfaces else "isolated", "usb": usb,
    }


def main():
    key = identity()
    while True:
        data = sample(key)
        print("CSOS1 " + json.dumps(data, separators=(",", ":")), flush=True)
        print("\033[2J\033[H   CLOUDSTICK OS     /     Virtual Pi lab\n")
        print("   Device", key[:8], "   •   Raspberry Pi OS Lite")
        print("   System ready   |   USB", data["usb"], "  |  Network", data["network"])
        print("   Open CloudStick on the laptop to view this device.", flush=True)
        if select.select([sys.stdin], [], [], 5)[0]:
            line = sys.stdin.readline()
            if not line:
                time.sleep(5)
            elif line.strip() == "poweroff":
                # The disposable base permits this one command for its console user.
                subprocess.run(["/usr/bin/sudo", "/usr/bin/systemctl", "poweroff"],
                               check=True, stdin=subprocess.DEVNULL, timeout=30)
                time.sleep(60)


if __name__ == "__main__":
    main()
