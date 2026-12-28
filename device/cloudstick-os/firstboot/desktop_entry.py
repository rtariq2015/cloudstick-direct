"""Run only for the prepared desktop user."""
import os
import pwd
import sys
from pathlib import Path

if __name__ == "__main__":
    user = pwd.getpwuid(os.getuid())
    if (user.pw_uid == os.geteuid() == 1000 and user.pw_name == "pi"
            and user.pw_dir == os.getenv("HOME") == "/home/pi" and os.getenv("DISPLAY")):
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        if sys.argv[1:] not in ([], ["--home"]):
            raise SystemExit("Unknown option")
        if Path(__file__).with_name('image-edition').is_file():
            import home_updates
            home_updates.launch(autostart=not sys.argv[1:])
        else:
            import home
            home.run(autostart=not sys.argv[1:])
