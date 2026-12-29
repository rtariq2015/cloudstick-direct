"""Virtual display for isolated qualification only. Real desktops supply DISPLAY."""
import os
import select
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wizard


def main():
    if os.geteuid() == 0:
        raise SystemExit("A regular session is required")
    if wizard.read(wizard.CONFIG.with_name(".cloudstick-graphical-lab.json"))["finished"]:
        print("Setup already completed", flush=True)
        return
    os.environ.update(GDK_BACKEND="x11", GSETTINGS_BACKEND="memory", NO_AT_BRIDGE="1")
    display = subprocess.Popen(["/usr/bin/Xvfb", "-displayfd", "1", "-nolisten", "tcp", "-screen", "0",
                                "960x640x24", "-fbdir", "/run/cloudstick-setup-lab"], stdout=subprocess.PIPE)
    try:
        if not select.select([display.stdout], [], [], 60)[0]:
            raise RuntimeError("Virtual display timeout")
        number = display.stdout.readline(16).strip()
        if not number.isdigit():
            raise RuntimeError("Virtual display unavailable")
        os.environ["DISPLAY"] = ":" + number.decode("ascii")
        Path("/run/cloudstick-setup-lab/display").write_text(os.environ["DISPLAY"])
        subprocess.run([sys.executable, "-IB", str(Path(__file__).with_name("graphical.py")),
                        "--lab"], check=True)
    finally:
        if display.poll() is None:
            display.terminate()
            display.wait(timeout=10)


if __name__ == "__main__":
    main()
