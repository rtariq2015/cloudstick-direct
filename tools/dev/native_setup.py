"""Explicit approved local setup; never called automatically by checks."""
import hashlib
import json
import os
from pathlib import Path
import platform
import tarfile
import urllib.request

ROOT = Path(__file__).resolve().parents[2]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def extract(archive, destination):
    with tarfile.open(archive) as source:
        members = source.getmembers()
        if sum(m.size for m in members) > 100_000_000:
            raise ValueError("archive too large")
        for member in members:
            p = Path(member.name)
            if p.is_absolute() or ".." in p.parts or not (member.isfile() or member.isdir() or member.issym()):
                raise ValueError("unsafe archive member")
            if member.issym():
                target = (destination / p.parent / member.linkname).resolve()
                if not target.is_relative_to(destination.resolve()):
                    raise ValueError("unsafe archive link")
        source.extractall(destination, members=members, filter="data")


def main():
    os.umask(0o077)
    if (platform.system(), platform.machine()) != ("Linux", "x86_64"):
        raise ValueError("unsupported platform")
    lock = json.loads((ROOT / "tools/dev/native-tools.lock.json").read_text())
    for name, spec in lock.items():
        archive = ROOT / ".devtools/downloads" / spec["archive"]
        archive.parent.mkdir(parents=True, exist_ok=True)
        if not archive.exists():
            with urllib.request.urlopen(spec["url"], timeout=60) as response:
                data = response.read(spec["size"] + 1)
            if len(data) != spec["size"] or hashlib.sha256(data).hexdigest() != spec["sha256"]:
                raise ValueError("download integrity")
            archive.write_bytes(data)
        if archive.stat().st_size != spec["size"] or digest(archive) != spec["sha256"]:
            raise ValueError("cached archive integrity")
        prefix = ROOT / spec["prefix"]
        if prefix.exists():
            manifest = prefix / "manifest.json"
            if not manifest.exists() or digest(manifest) != spec["manifest_sha256"] or any(digest(prefix / p) != h for p, h in json.loads(manifest.read_text()).items()):
                raise ValueError("prefix exists without valid manifest; never overwrite")
            print(name, "existing manifest verified")
            continue
        prefix.mkdir(parents=True)
        extract(archive, prefix)
        files = {str(p.relative_to(prefix)): digest(p) for p in prefix.rglob("*") if p.is_file()}
        (prefix / "manifest.json").write_text(json.dumps(files, sort_keys=True, indent=2) + "\n")
        if digest(prefix / "manifest.json") != spec["manifest_sha256"]:
            raise ValueError("extracted manifest mismatch")
        print(name, spec["version"], "extracted; inspect before first execution")


if __name__ == "__main__":
    main()
