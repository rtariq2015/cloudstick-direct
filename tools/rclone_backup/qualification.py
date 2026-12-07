"""Developer-only owned-fixture qualification; no arbitrary-path upload interface."""

import hashlib
import json
import os
import stat
import subprocess
import tempfile
import time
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
        if os.getpid() != self.owner or self.jobs >= 20:
            raise ValueError("fixture owner or invocation budget")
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

    def run(self, operation):
        if operation not in ("copy", "check"):
            raise ValueError("unsupported operation")
        self.admit()
        self.jobs += 1
        argv = ["/usr/bin/rclone", "--config", "/dev/null", operation,
                str(self.source), str(self.destination), "--checksum",
                "--transfers", "1", "--checkers", "1", "--retries", "1",
                "--low-level-retries", "1", "--stats", "0", "--log-level", "INFO"]
        if operation == "copy":
            argv += ["--backup-dir", str(self.history / f"job-{self.jobs:02d}")]
        else:
            argv += ["--one-way"]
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
