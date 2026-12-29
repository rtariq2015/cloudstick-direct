"""Open the laptop's private test dashboard, starting it only if necessary."""
import os
import subprocess
import time
import webbrowser
from pathlib import Path

BASE = Path(__file__).resolve().parent
UNIT = "cloudstick-firstboot-display"
SYSTEMCTL = "/usr/bin/systemctl"


def active(unit):
    return subprocess.run([SYSTEMCTL, "--user", "is-active", "--quiet", unit],
                          check=False, timeout=5).returncode == 0


def main():
    os.umask(0o077)
    address = BASE / "address"
    if not active(UNIT):
        address.unlink(missing_ok=True)
        subprocess.run(["/usr/bin/systemd-run", "--user", "--collect", "--quiet",
                        "--unit=" + UNIT, "--working-directory=" + str(BASE),
                        "--property=UMask=0077", "/usr/bin/python3", "-IB",
                        str(BASE / "lab.py")], timeout=10, check=True)
    for _ in range(50):
        if address.exists():
            url = address.read_text()
            if url.startswith("http://127.0.0.1:"):
                webbrowser.open(url)
                return
        time.sleep(0.1)
    raise RuntimeError("CloudStick lab did not start")


if __name__ == "__main__":
    main()
