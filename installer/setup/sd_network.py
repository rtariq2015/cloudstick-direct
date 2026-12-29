"""Check the package host without following portal redirects or using proxy settings."""
import http.client
import subprocess
import time
from pathlib import Path


def reachable():
    conn = http.client.HTTPSConnection("deb.debian.org", timeout=6)
    try:
        conn.request("GET", "/debian/dists/trixie/InRelease")
        response = conn.getresponse()
        return response.status == 200 and response.read(40).startswith(
            b"-----BEGIN PGP SIGNED MESSAGE-----\n")
    except (OSError, http.client.HTTPException):
        return False
    finally:
        conn.close()


def online():
    # Bound DNS as well as socket I/O. The marker only tests connectivity.
    try:
        result = subprocess.run(
            ["/usr/bin/python3", "-IB", str(Path(__file__).resolve())],
            env={"PATH": "/usr/bin:/bin", "LC_ALL": "C"}, timeout=10,
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL, check=False)
        return result.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def ready():
    # A portal can allow specific mirrors even before the user accepts terms.
    try:
        state = subprocess.run(
            ["/usr/bin/nmcli", "-t", "networking", "connectivity", "check"],
            env={"PATH": "/usr/bin:/bin", "LC_ALL": "C"}, timeout=8,
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return state.returncode == 0 and state.stdout.strip() not in (b"portal", b"none") and online()


def wait_online(probe=ready, sleep=time.sleep, clock=time.monotonic):
    deadline = clock() + 1800
    while clock() <= deadline - 18:
        if probe():
            return True
        sleep(min(20, max(0, deadline - clock())))
    return False


if __name__ == "__main__":
    raise SystemExit(0 if reachable() else 1)
