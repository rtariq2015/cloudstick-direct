"""Generate only the reviewed fresh-core inputs in a clean kit build tree."""

import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = "f2a5271e4f8a750bceea625878b2b8b8943de172b80013c3580e2653e47a30f6"
REVIEW = "0b56e0e72db748710224192b432c46bc735efbd3075fc0faf4fd51c3f6a6a404"
RESULT = "94390785e7f13755545ec57dce89aaed92178e87fa8351d7a3224602ec56392f"


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def inputs(folder, raw):
    if digest(raw) != BASE:
        raise ValueError("Unexpected fresh-core manifest")
    files = {
        p.relative_to(folder).as_posix(): p.read_bytes()
        for p in sorted(folder.rglob("*"))
        if p.is_file()
    }
    sums = "".join(f"{digest(data)}  ./{name}\n" for name, data in files.items())
    if digest(sums.encode()) != REVIEW:
        raise ValueError("Guardian bundle differs from the reviewed revision")
    manifest = json.loads(raw)
    output = {}
    for name, data in files.items():
        if name.startswith("overlay/"):
            target = name.removeprefix("overlay/")
        elif name.endswith(".py"):
            target = "opt/cloudstick-guardian/" + name
        else:
            target = "etc/systemd/system/" + name
        mode = manifest.get(target, {"mode": 0o644})["mode"]
        manifest[target] = {"sha256": digest(data), "mode": mode}
        output["payload/" + target] = (data, mode)
    updated = (json.dumps(manifest, sort_keys=True, indent=2) + "\n").encode()
    if digest(updated) != RESULT:
        raise ValueError("Unexpected final inventory")
    output["manifest.json"] = (updated, 0o644)
    return output


def build(root):
    installer = root.resolve(strict=True) / "installer"
    if installer.is_symlink() or not installer.is_dir():
        raise ValueError("Use a private installer source tree")
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(
            [sys.executable, "-B", HERE / "build.py", tmp], check=True, timeout=60
        )
        inventory = inputs(Path(tmp), (installer / "manifest.json").read_bytes())
    destination = installer / "guardian-r3"
    destination.mkdir()
    for name, (data, mode) in inventory.items():
        path = destination / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(data)
        path.chmod(mode)


if __name__ == "__main__":
    build(Path(sys.argv[1]))
