
import argparse
import hashlib
import json
import os
import re
import stat
from pathlib import Path
from datetime import datetime, timezone

ROOT = Path(
    "/var/backups/cloudstick/verified-backups"
)

def inspect_backup(folder, verify=False):
    record = {
        "id": folder.name,
        "type": "file-level",
        "status": "invalid",
        "restore_enabled": False,
        "delete_enabled": False
    }

    try:
        if not re.fullmatch(
            r"[0-9a-f]{32}", folder.name
        ):
            raise ValueError("Invalid backup ID")

        s = folder.lstat()
        if not stat.S_ISDIR(s.st_mode):
            raise ValueError("Unsafe folder")

        receipt = folder / "receipt.json"
        archive = folder / "backup.verified.zip"

        for p in (receipt, archive):
            s = p.lstat()
            if not stat.S_ISREG(s.st_mode):
                raise ValueError("Unsafe file")

        if receipt.stat().st_size > 65536:
            raise ValueError("Oversized receipt")

        r = json.loads(receipt.read_text())

        if r["operation_id"] != folder.name:
            raise ValueError("ID mismatch")

        if r["result"] != "BACKUP_VERIFIED":
            raise ValueError("Incomplete backup")

        if r["type"] != "file-level":
            raise ValueError("Invalid backup type")

        if r["archive"] != archive.name:
            raise ValueError("Archive mismatch")

        expected = r["archive_sha256"]

        if not re.fullmatch(r"[0-9a-f]{64}", expected):
            raise ValueError("Invalid checksum")

        s = archive.stat()

        if s.st_size != r["archive_bytes"]:
            raise ValueError("Archive size mismatch")

        record.update({
            "archive_bytes": s.st_size,
            "source_capacity_bytes":
                r["source_capacity_bytes"],
            "files": r["files"],
            "directories": r["directories"],
            "sha256": expected,
            "receipt_modified": datetime.fromtimestamp(
                receipt.stat().st_mtime,
                timezone.utc
            ).isoformat(),
            "status": "not_checked"
        })

        if verify:
            h = hashlib.sha256()

            fd = os.open(
                archive,
                os.O_RDONLY | os.O_NOFOLLOW
            )

            with os.fdopen(fd, "rb") as f:
                before = os.fstat(f.fileno())

                if not stat.S_ISREG(before.st_mode):
                    raise ValueError("Unsafe archive")

                for chunk in iter(
                    lambda: f.read(262144), b""
                ):
                    h.update(chunk)

                after = os.fstat(f.fileno())

            # Reading may update atime. Retain all other legacy stat fields,
            # with nanosecond precision for modification/change detection.
            stable_fields = (
                "st_mode", "st_ino", "st_dev", "st_nlink", "st_uid",
                "st_gid", "st_size", "st_mtime_ns", "st_ctime_ns"
            )
            if any(
                getattr(before, field) != getattr(after, field)
                for field in stable_fields
            ):
                raise ValueError("Archive changed")

            record["status"] = (
                "checksum_verified"
                if h.hexdigest() == expected
                else "checksum_mismatch"
            )

    except (OSError, ValueError, TypeError, KeyError) as e:
        record["status"] = "invalid"
        record["error"] = type(e).__name__

    return record

def catalog(root=ROOT):
    records = [
        inspect_backup(p)
        for p in sorted(root.iterdir())
    ]

    return {
        "version": 1,
        "backup_count": len(records),
        "backups": records
    }

def main():
    p = argparse.ArgumentParser()
    p.add_argument(
        "command", choices=["list", "verify"]
    )
    p.add_argument("backup_id", nargs="?")
    a = p.parse_args()

    if a.command == "list":
        result = catalog()
    else:
        if not re.fullmatch(
            r"[0-9a-f]{32}", a.backup_id or ""
        ):
            p.error("Valid backup ID required")

        result = inspect_backup(
            ROOT / a.backup_id, verify=True
        )

    print(json.dumps(result, indent=2))

    if a.command == "verify":
        if result["status"] != "checksum_verified":
            raise SystemExit(1)

if __name__ == "__main__":
    main()
