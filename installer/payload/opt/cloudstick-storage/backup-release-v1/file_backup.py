
import hashlib
import json
import os
import runpy
import shutil
import tempfile
import zipfile
from pathlib import Path

CORE = runpy.run_path(
    "/opt/cloudstick-storage/storage_core.py"
)

CHUNK = 256 * 1024
RESERVE = 10 * 1024**3
HEADROOM = 256 * 1024**2

def require(condition, message):
    if not condition:
        raise RuntimeError(message)

def create_archive(source, work, *, checkpoint=lambda: None):
    source = Path(source)
    work = Path(work)

    require(
        source.resolve() == source
        and work.resolve() == work
        and source.parent == work.parent
        and source.name == "source-mount"
        and work.name == "backup",
        "Unsafe backup workspace"
    )

    CORE["private_lab"](work.parent)

    return _create_archive(source, work, source.parent / "source.img", checkpoint=checkpoint)

def _create_archive(source, work, image, *, checkpoint):
    # Internal primitive: caller must establish and maintain offline mount admission.
    require(not any(work.iterdir()),
            "Backup workspace must be empty")

    checkpoint()
    expected = CORE["inventory"](source)
    attrs = CORE["metadata"](source, expected)

    total = sum(
        entry[1] for entry in expected.values()
        if entry[0] == "file"
    )

    require(
        shutil.disk_usage(work).free >=
        total + RESERVE + HEADROOM,
        "Insufficient storage"
    )

    partial = work / "backup.partial.zip"
    final = work / "backup.verified.zip"

    require(
        image.is_file() and not image.is_symlink(),
        "Missing source image"
    )

    manifest = {
        "format": 2,
        "volume_identity": CORE["fat_identity"](image),
        "capacity_bytes": image.stat().st_size,
        "entries": expected,
        "metadata": attrs
    }

    manifest_bytes = json.dumps(manifest, sort_keys=True).encode()
    require(len(manifest_bytes) <= 16 * 1024**2, "Manifest exceeds restoration limit")

    with zipfile.ZipFile(
        partial, "x", zipfile.ZIP_DEFLATED,
        compresslevel=3, allowZip64=True
    ) as z:

        for name, entry in sorted(expected.items()):
            checkpoint()

            if entry[0] == "directory":
                z.writestr("files/" + name + "/", b"")
                continue

            digest = hashlib.sha256()
            size = 0

            with (source / name).open("rb") as src:
                with z.open(
                    "files/" + name, "w",
                    force_zip64=True
                ) as dst:

                    while True:
                        chunk = src.read(CHUNK)

                        if not chunk:
                            break

                        checkpoint()
                        digest.update(chunk)
                        size += len(chunk)
                        dst.write(chunk)

                        require(
                            shutil.disk_usage(work).free >=
                            RESERVE + HEADROOM,
                            "Storage reserve reached"
                        )

            require(
                size == entry[1]
                and digest.hexdigest() == entry[2],
                "Source changed during backup"
            )

        z.writestr(
            "manifest.json",
            manifest_bytes
        )

    with partial.open("rb") as f:
        os.fsync(f.fileno())

    checkpoint()
    verify_archive(partial, manifest)
    checkpoint()

    CORE["verify"](
        expected, CORE["inventory"](source)
    )

    CORE["check_metadata"](
        attrs, CORE["metadata"](source, expected)
    )

    archive_sha = CORE["digest"](partial)
    require(shutil.disk_usage(work).free >= RESERVE + HEADROOM, "Final storage reserve violated")
    checkpoint()
    os.rename(partial, final)
    CORE["sync_dir"](work)

    return {
        "result": "BACKUP_VERIFIED",
        "files": sum(
            e[0] == "file" for e in expected.values()
        ),
        "directories": sum(
            e[0] == "directory" for e in expected.values()
        ),
        "source_bytes": total,
        "archive_bytes": final.stat().st_size,
        "archive_sha256": archive_sha,
        "production_enabled": False
    }

def verify_archive(path, expected):
    entries = expected["entries"]

    names = {"manifest.json"}

    for name, entry in entries.items():
        names.add(
            "files/" + name +
            ("/" if entry[0] == "directory" else "")
        )

    with zipfile.ZipFile(path) as z:

        require(
            len(z.namelist()) == len(names)
            and set(z.namelist()) == names,
            "Archive inventory mismatch"
        )

        require(
            json.loads(z.read("manifest.json")) ==
            json.loads(json.dumps(expected)),
            "Manifest mismatch"
        )

        for name, entry in entries.items():

            if entry[0] == "directory":
                require(
                    z.getinfo("files/" + name + "/").file_size == 0,
                    "Invalid directory entry"
                )
                continue

            digest = hashlib.sha256()
            size = 0

            with z.open("files/" + name) as f:
                while True:
                    chunk = f.read(CHUNK)
                    if not chunk:
                        break
                    digest.update(chunk)
                    size += len(chunk)

            require(
                size == entry[1]
                and digest.hexdigest() == entry[2],
                "Archive content mismatch"
            )

    return True


def restore_archive(archive, work, expected_sha256):
    import re

    archive = Path(archive)
    work = Path(work)

    CORE["private_lab"](work.parent)

    require(
        work.resolve() == work
        and work.name == "restore"
        and work.is_dir()
        and not any(work.iterdir()),
        "Unsafe restoration workspace"
    )

    require(
        archive.resolve() == archive
        and archive.parent == work.parent / "backup"
        and archive.name == "backup.verified.zip",
        "Unsafe archive location"
    )

    require(
        CORE["digest"](archive) == expected_sha256,
        "Backup checksum mismatch"
    )

    with zipfile.ZipFile(archive) as z:
        require(
            z.getinfo("manifest.json").file_size <= 16 * 1024**2,
            "Manifest exceeds limit"
        )
        manifest = json.loads(z.read("manifest.json"))

    require(manifest["format"] == 2,
            "Unsupported backup format")

    identity = manifest["volume_identity"]
    capacity = manifest["capacity_bytes"]

    require(
        type(capacity) is int
        and 128 * 1024**2 <= capacity <= 512 * 1024**2
        and capacity % 512 == 0,
        "Capacity outside laboratory limits"
    )

    require(
        set(identity) == {
            "label", "serial", "sector_bytes",
            "sectors_per_cluster"
        }
        and identity["sector_bytes"] == 512
        and identity["sectors_per_cluster"] in
            (1, 2, 4, 8, 16, 32, 64)
        and re.fullmatch(
            r"[A-Z0-9 _-]{1,11}", identity["label"]
        )
        and re.fullmatch(
            r"[0-9A-F]{8}", identity["serial"]
        ),
        "Invalid FAT32 identity"
    )

    entries = {
        name: tuple(entry)
        for name, entry in manifest["entries"].items()
    }

    attrs = {
        name: tuple(entry)
        for name, entry in manifest["metadata"].items()
    }

    require(
        entries.keys() == attrs.keys(),
        "Metadata inventory mismatch"
    )

    seen = set()
    total = 0

    for name, entry in entries.items():
        parts = name.split("/")

        require(
            bool(name)
            and not name.startswith("/")
            and all(part not in ("", ".", "..")
                    for part in parts)
            and not any(c in name for c in '\\:*?"<>|')
            and all(ord(c) >= 32 for c in name),
            "Unsafe archive entry"
        )

        key = name.casefold()
        require(key not in seen,
                "Conflicting FAT32 filenames")
        seen.add(key)

        require(
            entry[0] in ("file", "directory"),
            "Unsupported entry type"
        )

        if entry[0] == "file":
            require(
                type(entry[1]) is int and entry[1] >= 0,
                "Invalid file size"
            )
            total += entry[1]

    require(total < capacity,
            "Files exceed target capacity")

    require(
        shutil.disk_usage(work).free >=
        capacity + RESERVE + HEADROOM,
        "Insufficient restoration space"
    )

    verify_archive(archive, manifest)

    partial = work / "restored.partial.img"
    final = work / "restored.verified.img"
    mount = work / "restore-mount"

    mount.mkdir(mode=0o700)

    CORE["format_matching"](
        partial, capacity, identity
    )

    with CORE["mounted"](partial, mount, False):
        with zipfile.ZipFile(archive) as z:

            directories = sorted(
                (name for name, entry in entries.items()
                 if entry[0] == "directory"),
                key=lambda name: name.count("/")
            )

            for name in directories:
                (mount / name).mkdir()

            for name, entry in entries.items():

                if entry[0] != "file":
                    continue

                target = mount / name
                digest = hashlib.sha256()
                size = 0

                with z.open("files/" + name) as src:
                    with target.open("xb") as dst:
                        while True:
                            chunk = src.read(CHUNK)
                            if not chunk:
                                break

                            size += len(chunk)

                            require(
                                size <= entry[1],
                                "Restored file exceeds declared size"
                            )

                            digest.update(chunk)
                            dst.write(chunk)

                require(
                    size == entry[1]
                    and digest.hexdigest() == entry[2],
                    "Restored file verification failed"
                )

            # Restore child metadata before parent metadata.
            for name in sorted(
                entries,
                key=lambda name: name.count("/"),
                reverse=True
            ):
                target = mount / name
                stamp = attrs[name][1]
                os.utime(target, (stamp, stamp))
                CORE["write_attrs"](target, attrs[name][0])

        CORE["verify"](
            entries, CORE["inventory"](mount)
        )

        CORE["check_metadata"](
            attrs, CORE["metadata"](mount, entries)
        )

    CORE["assert_released"](partial)
    CORE["flush_image"](partial)
    CORE["run"]("fsck.fat", "-n", str(partial))

    require(
        CORE["fat_identity"](partial) == identity,
        "Restored volume identity mismatch"
    )

    with CORE["mounted"](partial, mount, True):
        CORE["verify"](
            entries, CORE["inventory"](mount)
        )

        CORE["check_metadata"](
            attrs, CORE["metadata"](mount, entries)
        )

    CORE["assert_released"](partial)

    require(
        CORE["digest"](archive) == expected_sha256,
        "Archive changed during restoration"
    )

    os.rename(partial, final)
    CORE["sync_dir"](work)

    return {
        "result": "RESTORE_VERIFIED",
        "capacity_bytes": capacity,
        "volume_identity": identity,
        "restored_bytes": total,
        "image_sha256": CORE["digest"](final),
        "production_enabled": False
    }
