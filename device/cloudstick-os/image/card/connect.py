#!/usr/bin/python3 -IB
"""Administrator entry point for fixed local actions."""
import os
import sys
from pathlib import Path


def main():
    if (os.geteuid() != 0 or os.environ.get("PKEXEC_UID") != "1000"
            or not sys.flags.isolated or len(sys.argv) != 2
            or sys.argv[1] not in ("guide-filen", "guide-private", "guide-website", "guide-name")
            or Path(__file__) != Path("/usr/share/cloudstick-card/connect.py")):
        return 1
    sys.path.insert(0, "/usr/share/cloudstick-first-setup")
    from setup_progress import committed
    sys.path.pop(0)
    if not committed(Path("/var/lib/cloudstick-public-status/installation.json")):
        return 1
    os.umask(0o077)
    sys.path.insert(0, "/usr/lib/cloudstick-installer/setup")
    from privileged_helper import execute
    execute(sys.argv[1], desktop=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
