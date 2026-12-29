"""Boot into the setup state machine instead of a login shell in the test guest."""
import json
import os
import select
import subprocess
import sys
import termios
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import station
import wizard


def main():
    attrs = termios.tcgetattr(0)
    attrs[3] &= ~termios.ECHO
    termios.tcsetattr(0, termios.TCSANOW, attrs)
    ident = station.identity()
    boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    while True:
        try:
            state = wizard.read()
            print("CSSET " + json.dumps({"setup":state, "guest":station.sample(ident),
                                           "boot":boot}, separators=(",", ":")), flush=True)
        except (OSError, ValueError):
            print("CSSET " + json.dumps({"error":"Cannot read settings. No reset performed."}), flush=True)
        if not select.select([sys.stdin], [], [], 3)[0]:
            continue
        line = sys.stdin.readline(768).strip()
        if line == "poweroff":
            subprocess.run(["/usr/bin/sudo", "/usr/bin/systemctl", "poweroff"],
                           stdin=subprocess.DEVNULL, check=True, timeout=30)
            return
        if not line.startswith("SET "):
            continue
        try:
            wizard.change(json.loads(line[4:]))
        except (OSError, ValueError, RecursionError):
            print('CSSET {"error":"No change made. Check the fields and refresh."}', flush=True)


if __name__ == "__main__":
    os.umask(0o077)
    main()
