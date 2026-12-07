"""Developer-only owned-fixture qualification; no arbitrary-path upload interface."""

import hashlib
import json
import os
import stat
import subprocess
import tempfile
import time
import unicodedata
from pathlib import Path


class Fixture:
    """Single-process, single-owner synthetic sandbox, never a live source lease."""

    def __init__(self):
        self._temp = tempfile.TemporaryDirectory(prefix="rclone-qualification-")
        self.root = Path(self._temp.name)
        self.source = self.root / "source"
        self.destination = self.root / "destination"
        self.history = self.root / "history"
        for path in (self.source, self.destination, self.history):
            path.mkdir()
        self.owner = os.getpid()
        self.jobs = 0
        self.results = []

    def close(self):
        self._temp.cleanup()

    def admit(self):
        if os.getpid() != self.owner:
            raise ValueError("fixture owner")
        paths = (self.source, self.destination, self.history)
        if paths != tuple(self.root / name for name in ("source", "destination", "history")):
            raise ValueError("fixture containment")
        if len(set(paths)) != 3:
            raise ValueError("overlap")
        if self.root.is_symlink() or not self.root.is_dir():
            raise ValueError("unsafe root")
        count = total = 0
        # lstat before traversal/open: links and special files are never followed.
        pending = [(self.root, 0)]
        while pending:
            directory, depth = pending.pop()
            if depth > 8:
                raise ValueError("fixture depth")
            with os.scandir(directory) as entries:
                for entry in entries:
                    count += 1
                    mode = entry.stat(follow_symlinks=False)
                    if count > 100:
                        raise ValueError("fixture count")
                    if stat.S_ISDIR(mode.st_mode):
                        pending.append((Path(entry.path), depth + 1))
                    elif stat.S_ISREG(mode.st_mode) and mode.st_nlink == 1:
                        total += mode.st_size
                        if total > 65536:
                            raise ValueError("fixture byte budget")
                    else:
                        raise ValueError("symlink, hardlink or special file")
        return total

    def _admit_command(self):
        """Budget effects, while allowing full read-only postflight at the limit."""
        if self.jobs >= 20:
            raise ValueError("invocation budget")
        self.admit()

    def select(self, names):
        """Capture exact owned regular-file identities/bytes, never expand folders."""
        self.admit()
        if not isinstance(names, (list, tuple)) or not 1 <= len(names) <= 32:
            raise ValueError("selection count")
        encoded = 0
        for name in names:
            if (not isinstance(name, str) or not name or any(c in name for c in "\\:*?[]")
                    or any(unicodedata.category(c).startswith("C") for c in name)
                    or any(part in ("", ".", "..") for part in name.split("/"))
                    or len(name.split("/")) > 8):
                raise ValueError("unsafe source-relative selection")
            size = len(name.encode("utf-8"))
            encoded += size + 1
            if size > 256 or encoded > 2048:
                raise ValueError("selection byte budget")
        if len(set(names)) != len(names):
            raise ValueError("duplicate selection")
        snapshot = {}
        total = 0
        for name in names:
            path = self.source / name
            try:
                before = path.lstat()
            except FileNotFoundError as exc:
                raise ValueError("selected file missing") from exc
            if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
                raise ValueError("selection must name regular files")
            with path.open("rb") as source:
                raw = source.read(16385)
            after = path.lstat()
            def identity(info):
                return tuple(getattr(info, field) for field in (
                    "st_dev", "st_ino", "st_mode", "st_nlink", "st_uid", "st_gid",
                    "st_size", "st_mtime_ns", "st_ctime_ns"))
            total += len(raw)
            if total > 16384 or identity(before) != identity(after):
                raise ValueError("selected byte budget or changed source")
            snapshot[name] = (identity(after), hashlib.sha256(raw).hexdigest())
        return snapshot

    def run(self, operation, selection=None):
        if operation not in ("copy", "check"):
            raise ValueError("unsupported operation")
        self._admit_command()
        if selection is not None:
            if not isinstance(selection, dict) or self.select(list(selection)) != selection:
                raise ValueError("stale selection")
            # Small metadata only; reserve room for new destination bytes, not a
            # second staging tree. Existing whole-fixture bounds still apply.
            if self.admit() + sum(value[0][6] for value in selection.values()) + 2048 > 65536:
                raise ValueError("projected fixture budget")
            planned = set()
            if operation == "copy":
                history = self.history / f"job-{self.jobs + 1:02d}"
                planned.add(history)
                for name in selection:
                    parts = name.split("/")
                    if len(parts) + 1 > 8:
                        raise ValueError("projected history depth budget")
                    for base in (self.destination, history):
                        planned.update(base.joinpath(*parts[:i]) for i in range(1, len(parts) + 1))
            # Reserve metadata and one native temporary entry, plus worst-case
            # selected destination/history parents/files, without creating them.
            if (sum(1 for _ in self.root.rglob("*")) + sum(not p.exists() for p in planned)
                    + (2 if operation == "copy" else 1) > 100):
                raise ValueError("projected fixture entry budget")
            with tempfile.NamedTemporaryFile(dir=self.root, prefix=".selection-", mode="wb") as listing:
                listing.write(("\n".join(selection) + "\n").encode("utf-8"))
                listing.flush()
                if stat.S_IMODE(os.fstat(listing.fileno()).st_mode) != 0o600:
                    raise ValueError("selection metadata mode")
                self.admit()
                record = self._run(operation, listing.name)
                record["selection_verified"] = False
                if self.select(list(selection)) != selection:
                    raise ValueError("selected source changed during native command")
                if record["returncode"] == 0:
                    for name, (_, expected) in selection.items():
                        path = self.destination / name
                        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != expected:
                            raise ValueError("selected destination missing or mismatched")
                    record["selection_verified"] = True
                record["selected_names"] = list(selection)
                record["selected_sha256"] = {name: value[1] for name, value in selection.items()}
                record["verification_scope"] = "selected owned local files only"
                return record
        return self._run(operation)

    def _run(self, operation, listing=None):
        """Fixed native command; callers admit fixture/selection before effects."""
        if operation not in ("copy", "check"):
            raise ValueError("unsupported operation")
        self._admit_command()
        if listing is not None:
            path = Path(listing)
            if (path.parent != self.root or not path.name.startswith(".selection-")
                    or stat.S_IMODE(path.lstat().st_mode) != 0o600 or path.stat().st_size > 2048):
                raise ValueError("unowned selection metadata")
            raw = path.read_bytes()
            if not raw.endswith(b"\n"):
                raise ValueError("invalid selection metadata")
            self.select(raw.decode("utf-8").split("\n")[:-1])
        self.jobs += 1
        argv = ["/usr/bin/rclone", "--config", "/dev/null", operation,
                str(self.source), str(self.destination), "--checksum",
                "--transfers", "1", "--checkers", "1", "--retries", "1",
                "--low-level-retries", "1", "--stats", "0", "--log-level", "INFO"]
        if operation == "copy":
            argv += ["--backup-dir", str(self.history / f"job-{self.jobs:02d}")]
        else:
            argv += ["--one-way"]
        if listing is not None:
            argv += ["--files-from-raw", listing]
        started = time.monotonic()
        # Allowlist eliminates inherited RCLONE_*, proxy, hooks and credentials.
        result = subprocess.run(argv, env={"PATH": "/usr/bin:/bin", "LANG": "C"},
                                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, timeout=15, check=False,
                                shell=False)
        output = result.stdout[:32768].decode("utf-8", errors="replace").replace(
            str(self.root), "<fixture>")
        if len(result.stdout) > 32768:
            raise ValueError("unexpected native output budget")
        record = {"argv": [a.replace(str(self.root), "<fixture>") for a in argv],
                  "returncode": result.returncode, "output": output,
                  "elapsed_seconds": time.monotonic() - started}
        self.results.append(record)
        return record

    def hashes(self, directory):
        self.admit()
        if directory not in (self.source, self.destination, self.history):
            raise ValueError("unowned hash path")
        return {str(p.relative_to(directory)): hashlib.sha256(p.read_bytes()).hexdigest()
                for p in directory.rglob("*") if p.is_file()}


def main():
    fixture = Fixture()
    try:
        (fixture.source / "example.txt").write_bytes(b"synthetic ordinary file\n")
        before = fixture.hashes(fixture.source)
        fixture.run("copy")
        fixture.run("copy")
        fixture.run("check")
        print(json.dumps({"results": fixture.results, "sha256": before,
                          "source_unchanged": before == fixture.hashes(fixture.source)}, indent=2))
    finally:
        fixture.close()


if __name__ == "__main__":
    main()
