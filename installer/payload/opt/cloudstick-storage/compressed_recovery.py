
import argparse
import hashlib
import json
import os
import shutil
import stat
import subprocess
import tempfile
from pathlib import Path

ROOT = Path("/var/backups/cloudstick")
REGISTRY = Path(
    "/opt/cloudstick-storage/backup_registry.json"
)
GIB = 1024**3
RESERVE = 10 * GIB + 256 * 1024**2

def require(condition, message):
    if not condition:
        raise RuntimeError(message)

def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(
            lambda: f.read(262144), b""
        ):
            h.update(chunk)
    return h.hexdigest()

def lookup(backup_id):
    records = json.loads(REGISTRY.read_text())

    require(backup_id in records, "Unknown backup")

    record = records[backup_id]
    path = ROOT / record["compressed_archive"]

    require(
        path.is_relative_to(ROOT)
        and path.resolve() == path,
        "Unsafe archive path"
    )

    s = path.lstat()

    require(
        stat.S_ISREG(s.st_mode)
        and s.st_uid == 0
        and s.st_nlink == 1
        and not s.st_mode & 0o077,
        "Unsafe archive permissions"
    )

    require(
        s.st_size == record["compressed_bytes"],
        "Archive size mismatch"
    )

    require(
        digest(path) == record["compressed_sha256"],
        "Compressed checksum mismatch"
    )

    return path, record

def verify(backup_id, output=None):
    path, record = lookup(backup_id)
    expected_size = record["capacity_gib"] * GIB

    h = hashlib.sha256()
    total = 0

    with subprocess.Popen(
        [
            "/usr/bin/nice", "-n", "15",
            "/usr/bin/zstd", "-dc", str(path)
        ],
        stdout=subprocess.PIPE
    ) as process:
        try:
            while True:
                chunk = process.stdout.read(262144)

                if not chunk:
                    break

                total += len(chunk)

                require(
                    total <= expected_size,
                    "Unexpected decompressed size"
                )

                h.update(chunk)

                if output is not None:
                    output.write(chunk)

            require(
                process.wait() == 0,
                "Decompression failed"
            )

        except BaseException:
            process.kill()
            process.wait()
            raise

    require(total == expected_size, "Size mismatch")

    require(
        h.hexdigest() == record["sha256"],
        "Original image checksum mismatch"
    )

    require(
        digest(path) == record["compressed_sha256"],
        "Archive changed during verification"
    )

    return {
        "backup_id": backup_id,
        "verified": True,
        "original_bytes": total,
        "compressed_bytes": record["compressed_bytes"],
        "original_sha256": h.hexdigest(),
        "live_activation_enabled": False
    }

def recovery_test(backup_id):
    _, record = lookup(backup_id)
    size = record["capacity_gib"] * GIB

    require(
        shutil.disk_usage(ROOT).free >= size + RESERVE,
        "Insufficient physical storage"
    )

    with tempfile.TemporaryDirectory(
        prefix="recovery-test-", dir=ROOT
    ) as tmp:

        candidate = Path(tmp) / "recovered.img"

        with candidate.open("xb") as f:
            result = verify(backup_id, f)
            f.flush()
            os.fsync(f.fileno())

        require(
            candidate.stat().st_size == size,
            "Recovered size mismatch"
        )

        require(
            digest(candidate) == record["sha256"],
            "Recovered image checksum mismatch"
        )

        result["reconstruction_test"] = "passed"

    result["temporary_image_removed"] = True

    return result

def main():
    p = argparse.ArgumentParser()
    p.add_argument(
        "command",
        choices=["list", "verify", "test"]
    )
    p.add_argument("backup_id", nargs="?")
    a = p.parse_args()

    if a.command == "list":
        result = json.loads(REGISTRY.read_text())
    else:
        require(a.backup_id, "Backup ID required")

        result = (
            verify(a.backup_id)
            if a.command == "verify"
            else recovery_test(a.backup_id)
        )

    print(json.dumps(result, indent=2))

if __name__ == "__main__":
    main()
