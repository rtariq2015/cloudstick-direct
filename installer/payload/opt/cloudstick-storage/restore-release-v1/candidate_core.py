"""Candidate-only reconstruction, adapted from the existing verified FAT32 restore routine."""
import hashlib, json, os, re, shutil, zipfile
from pathlib import Path
CHUNK = 256 * 1024
RESERVE = 10 * 1024**3
HEADROOM = 256 * 1024**2
CORE = None

def require(condition, message):
    if not condition:
        raise RuntimeError(message)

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
                    require(size <= entry[1], "Archive exceeds declared size")

            require(
                size == entry[1]
                and digest.hexdigest() == entry[2],
                "Archive content mismatch"
            )

    return True


def reconstruct(archive, work, expected_sha256, expected_capacity):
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
        and capacity == expected_capacity
        and capacity % 512 == 0,
        "Capacity differs from authorized candidate capacity"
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

        require(len(attrs[name]) == 2 and all(type(x) is int for x in attrs[name]), "Invalid metadata")
        if entry[0] == "directory":
            require(len(entry) == 1, "Invalid directory entry")
        if entry[0] == "file":
            require(
                len(entry) == 4 and type(entry[1]) is int and 0 <= entry[1] < 2**32 and isinstance(entry[2], str) and re.fullmatch(r"[0-9a-f]{64}", entry[2]) is not None and type(entry[3]) is int,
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
    require(shutil.disk_usage(work).free >= capacity + RESERVE + HEADROOM, "Storage reserve changed")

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

    require(shutil.disk_usage(work).free >= RESERVE + HEADROOM, "Final storage reserve violated")
    CORE["flush_image"](partial)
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
