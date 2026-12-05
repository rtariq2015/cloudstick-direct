
import json
import os
import tempfile
import subprocess
from pathlib import Path
from datetime import datetime, timezone

ROOT = Path("/var/lib/cloudstick-public-status")
TARGET = ROOT / "backup-status.json"

def publish():
    result = subprocess.run(
        [
            "/usr/bin/python3", "-I", "-B",
            "/opt/cloudstick-storage/backup_catalog.py",
            "list"
        ],
        capture_output=True,
        text=True,
        timeout=30,
        check=True
    )

    catalog = json.loads(result.stdout)
    records = catalog["backups"]

    status = {
        "version": 1,
        "updated_at": datetime.now(
            timezone.utc
        ).isoformat(),
        "compressed_backups": len(records),
        "valid_inventory_entries": sum(
            r["status"] == "not_checked"
            for r in records
        ),
        "invalid_entries": sum(
            r["status"] == "invalid"
            for r in records
        ),
        "archive_bytes": sum(
            r.get("archive_bytes", 0)
            for r in records
        ),
        "checksum_verification_required": True,
        "restore_enabled": False,
        "backup_mode": "local_console_only"
    }

    ROOT.mkdir(mode=0o755, exist_ok=True)

    s = ROOT.lstat()

    if ROOT.is_symlink() or s.st_uid != 0 \
            or s.st_mode & 0o022:
        raise RuntimeError("Unsafe status directory")

    fd, name = tempfile.mkstemp(dir=ROOT)

    try:
        with os.fdopen(fd, "w") as f:
            json.dump(status, f, indent=2)
            f.flush()
            os.fchmod(f.fileno(), 0o644)
            os.fsync(f.fileno())

        os.replace(name, TARGET)

        fd = os.open(ROOT, os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)

    finally:
        if os.path.exists(name):
            os.unlink(name)

    print(json.dumps(status, indent=2))

if __name__ == "__main__":
    publish()
