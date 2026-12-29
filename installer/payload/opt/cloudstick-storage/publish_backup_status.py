
import json
import os
import tempfile
import importlib.util
import time
from pathlib import Path
from datetime import datetime, timezone

ROOT = Path("/var/lib/cloudstick-public-status")
TARGET = ROOT / "backup-status.json"

def load_catalog():
    # Reuse the installed, root-owned catalog without starting a second
    # interpreter or serializing the full list of receipts and archive names.
    spec = importlib.util.spec_from_file_location(
        "backup_catalog", "/opt/cloudstick-storage/backup_catalog.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.catalog()["backups"]


def publish():
    started = time.monotonic_ns()
    records = load_catalog()
    listed = time.monotonic_ns()

    status = {
        "version": 1,
        "boot_id": Path("/proc/sys/kernel/random/boot_id").read_text().strip(),
        "checked_boottime": time.clock_gettime(time.CLOCK_BOOTTIME),
        "catalog_ms": (listed - started) // 1_000_000,
        "catalog_start_monotonic_us": started // 1000,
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
