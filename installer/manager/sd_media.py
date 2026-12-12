"""Selected-card unmount only. No startup discovery, force, elevation or retries."""
import copy
from pathlib import Path
import subprocess
import sys


def topology():
    setup = str(Path(__file__).resolve().parents[1] / "setup")
    if setup not in sys.path:
        sys.path.insert(0, setup)
    import sd_target
    return sd_target


def checked_metadata(target, metadata, removed):
    """Reuse admission, restoring only proven-absent mounts for identity comparison."""
    sd = topology()
    data = copy.deepcopy(metadata)
    for key in removed:
        bound = target["binding"][key]
        part, mount = bound["partition"], bound["mount"]
        sd.require(not any(m["dev"] == part["maj:min"] or m["target"] == mount["target"]
                           for m in data["mountinfo"]), "Partition still mounted or rebound")
        sd.require(not any(m.get("maj:min") == part["maj:min"] or m.get("target") == mount["target"]
                           for m in data["filesystems"]), "Partition still mounted")
        def restore(nodes, part=part):
            for node in nodes:
                if node["name"] == part["name"]:
                    sd.require(not any(node.get("mountpoints") or []), "Partition remounted")
                    node["mountpoints"] = part["mountpoints"]
                restore(node.get("children", []))
        restore(data["blockdevices"])
        data["mountinfo"].append(copy.deepcopy(mount))
        data["filesystems"].append(dict(id=mount["id"], parent=mount["parent"],
            **{"maj:min": mount["dev"]}, fsroot=mount["fsroot"], target=mount["target"],
            source=mount["source"], fstype=mount["fstype"], options=",".join(mount["options"])))
    sd.validate_target(target, data)


def eject_selected(target, *, approved=False, write_complete=False, collect=None, run=None):
    """Effects require exact validated backend binding and an explicit UI confirmation.

    No drive power-off: the current topology API carries no verified UDisks drive
    capability/identity. Verified unmount of every admitted partition is sufficient
    for removal; the reader can remain powered. Partial/unknown effects stop here.
    """
    removed = []
    if approved is not True or write_complete is not True:
        return {"status": "blocked", "unmounted": 0}
    collect = collect or topology().collect_metadata
    run = run or subprocess.run
    try:
        # Deep copy prevents caller mutation during this operation.
        target = copy.deepcopy(target)
        for key in ("root", "boot"):
            checked_metadata(target, collect(), removed)
            name = target["binding"][key]["partition"]["name"]
            result = run(("/usr/bin/udisksctl", "unmount", "--block-device", name,
                          "--no-user-interaction"), stdin=subprocess.DEVNULL,
                         capture_output=True, timeout=30, check=False,
                         env={"PATH": "/usr/bin:/bin", "LANG": "C", "LC_ALL": "C"})
            if result.returncode != 0:
                error = result.stderr.decode("utf-8", errors="replace").lower()
                status = "auth-required" if "notauthorized" in error or "authentication" in error else (
                    "busy" if "busy" in error else "failed")
                return {"status": status, "unmounted": len(removed)}
            removed.append(key)
            checked_metadata(target, collect(), removed)
        return {"status": "ejected", "unmounted": len(removed), "powered_off": False}
    except FileNotFoundError:
        return {"status": "unavailable", "unmounted": len(removed)}
    except Exception:
        return {"status": "failed", "unmounted": len(removed)}
