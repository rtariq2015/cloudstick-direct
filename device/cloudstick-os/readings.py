"""Bounded, read-only system and mount observations for both desktops."""
import subprocess
from pathlib import Path


def service_status(capture=None):
    units = ("cloudstick-direct-ui.service", "cloudstick-guardian.timer",
             "cloudstick-usb-watch.service", "tailscaled.service", "cloudstick-filen-usb.service")
    try:
        args = ["/usr/bin/systemctl", "show", "--property=Id,LoadState,ActiveState", *units]
        result = capture(args) if capture else subprocess.run(
            args, check=False, text=True, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=3)
        if result.returncode:
            return {}
        states = {}
        for block in result.stdout.strip().split("\n\n"):
            fields = {}
            for line in block.splitlines():
                key, sep, value = line.partition("=")
                if not sep or key in fields:
                    return {}
                fields[key] = value
            unit = fields.get("Id")
            if unit not in units or unit in states:
                return {}
            load, value = fields.get("LoadState"), fields.get("ActiveState")
            state = {"not-found": "not-installed", "masked": "masked"}.get(load, "unknown")
            if load == "loaded" and value in ("active", "inactive", "failed", "activating",
                                              "deactivating", "reloading", "maintenance"):
                state = value
            states[unit] = state
        return states
    except (OSError, subprocess.TimeoutExpired):
        pass
    return {}


def readonly_mount(path=Path("/proc/self/mountinfo")):
    """Only a single read-only FAT mount at the exact source qualifies."""
    matches = []
    try:
        for line in path.read_bytes().splitlines():
            parts = line.split()
            if parts[4] == b"/mnt/cloudstick_ro":
                filesystem = parts[parts.index(b"-", 6) + 1]
                matches.append(filesystem == b"vfat" and b"ro" in parts[5].split(b","))
    except (OSError, IndexError, ValueError):
        return None
    return matches[0] if len(matches) == 1 else None
