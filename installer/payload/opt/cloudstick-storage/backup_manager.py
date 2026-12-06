
import json
import os
import stat
import shutil
from datetime import datetime
from pathlib import Path

ROOT = Path("/var/backups/cloudstick")
LIVE = Path("/piusb.img")
GIB = 1024**3
RESERVE = 10 * GIB
HEADROOM = 256 * 1024**2


# CLOUDSTICK_COMPRESSED_SUPPORT_V1

def inventory():
    registry = json.loads(
        Path("/opt/cloudstick-storage/backup_registry.json")
        .read_text()
    )

    records = []

    for backup_id, record in registry.items():
        raw = ROOT / backup_id
        archive = ROOT / record["compressed_archive"]

        allocated = 0
        compressed = False
        raw_present = False

        for path in (raw, archive):
            try:
                st = path.lstat()

                if not stat.S_ISREG(st.st_mode):
                    continue

                if path.resolve() != path:
                    continue

                allocated += st.st_blocks * 512

                if path == raw:
                    raw_present = True
                else:
                    compressed = (
                        st.st_size ==
                        record["compressed_bytes"]
                    )

            except OSError:
                continue

        records.append({
            "backup_id": backup_id,
            "size_bytes": record["capacity_gib"] * GIB,
            "size_gib": record["capacity_gib"],
            "allocated_bytes": allocated,
            "compressed_bytes": record["compressed_bytes"],
            "compressed_available": compressed,
            "raw_present": raw_present,
            "storage_format": (
                "zstd" if compressed else
                "raw" if raw_present else "missing"
            ),
            "checksum_status": "not_checked",
            "protected": True,
            "restore_enabled": False,
            "delete_enabled": False
        })

    return records


def audit():
    current = LIVE.stat().st_size
    free = shutil.disk_usage(ROOT).free
    backups = inventory()

    return {
        "version": "8.3.5-backup-preview",
        "active_usb_gib": current / GIB,
        "available_sd_gib": round(free / GIB, 2),
        "protected_reserve_gib": RESERVE / GIB,
        "backup_count": len(backups),
        "backup_allocated_gib": round(
            sum(b["allocated_bytes"] for b in backups) / GIB,
            2
        ),
        "full_local_backup_space_eligible":
            free >= current + RESERVE + HEADROOM,
        "backups": backups,
        "create_enabled": False,
        "restore_enabled": False,
        "delete_enabled": False
    }



def verify_backup(backup_id):
    import runpy

    engine = runpy.run_path(
        "/opt/cloudstick-storage/compressed_recovery.py"
    )

    return engine["verify"](backup_id)



def backup_lab_test():
    import tempfile
    import zipfile
    import hashlib
    import secrets

    def digest(data):
        return hashlib.sha256(data).hexdigest()

    with tempfile.TemporaryDirectory(
        prefix="cloudstick-backup-lab-"
    ) as tmp:

        root = Path(tmp)
        source = root / "source"
        source.mkdir()

        (source / "QA").mkdir()
        (source / "EmptyFolder").mkdir()

        (source / "QA" / "synthetic.pdf").write_bytes(
            b"CloudStick synthetic QA test"
        )

        (source / "random.bin").write_bytes(
            secrets.token_bytes(1024 * 1024)
        )

        archive = root / "backup.zip"

        manifest = {}

        with zipfile.ZipFile(
            archive, "w", zipfile.ZIP_DEFLATED
        ) as z:

            for item in sorted(source.rglob("*")):
                name = item.relative_to(source).as_posix()

                if item.is_dir():
                    z.write(item, name + "/")
                    continue

                if not item.is_file() or item.is_symlink():
                    raise RuntimeError("Unsupported source entry")

                data = item.read_bytes()

                manifest[name] = {
                    "sha256": digest(data),
                    "size": len(data),
                    "mtime_ns": item.stat().st_mtime_ns
                }

                z.write(item, name)

        restored = root / "restored"
        restored.mkdir()

        with zipfile.ZipFile(archive) as z:

            assert z.testzip() is None

            for info in z.infolist():
                name = info.filename
                target = restored / name

                if (
                    name.startswith("/")
                    or not target.resolve().is_relative_to(restored)
                    or ".." in Path(name).parts
                ):
                    raise RuntimeError("Unsafe archive path")

                if info.is_dir():
                    target.mkdir(parents=True, exist_ok=True)
                    continue

                assert name in manifest

                data = z.read(info)

                assert len(data) == manifest[name]["size"]
                assert digest(data) == manifest[name]["sha256"]

                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)

                stamp = manifest[name]["mtime_ns"]
                os.utime(target, ns=(stamp, stamp))

        for name, record in manifest.items():
            target = restored / name

            assert digest(target.read_bytes()) == record["sha256"]
            assert target.stat().st_mtime_ns == record["mtime_ns"]

        assert (restored / "EmptyFolder").is_dir()

        print("PASS: Compressed backup")
        print("PASS: Random binary data")
        print("PASS: SHA256 verification")
        print("PASS: File modification timestamps")
        print("PASS: Empty directory preservation")
        print("PASS: Restoration verification")

    print("ALL BACKUP CORE LAB TESTS PASSED")
    print("Production USB modified: NO")

if __name__ == "__main__":
    print(json.dumps(audit(), indent=2))
