"""Opt-in adapter for an isolated Filen test destination. No autostart or login."""

import contextlib
import fcntl
import hashlib
import json
import os
import re
import stat
import subprocess
import threading
import time
import unicodedata
from pathlib import Path

from protection import BLOCK, FLAGS, Deferred, RemoteConflict, fingerprint, stream


def unique_keys(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate directory field")
    return result


def canonical(name):
    return unicodedata.normalize("NFC", name).casefold()


def transfer_budget(size):
    # Five minutes of setup plus the entire FAT32 file at 64 KiB/s per direction.
    if not isinstance(size, int) or not 0 <= size < 2**32:
        raise Deferred("unsupported FAT32 size")
    return max(1800, 300 + (size + 65535) // 65536)


class Progress:
    """Bound stalled reads independently of the size-dependent wall clock limit."""

    def __init__(self, reader, clock=time.monotonic):
        self.reader = reader
        self.clock = clock
        self.last = clock()

    def read(self, size):
        chunk = self.reader.read(size)
        if chunk:
            self.last = self.clock()
        return chunk

    def stalled(self):
        return self.clock() - self.last >= 300


def watch(child, stop, reader, budget):
    end = time.monotonic() + budget
    while not stop.wait(min(5, max(0, end - time.monotonic()))):
        if time.monotonic() >= end or (reader and reader.stalled()):
            child.kill()
            return


@contextlib.contextmanager
def snapshot(path):
    # Both clients open this same immutable anonymous file. It never has a disk pathname.
    with os.fdopen(os.open(path, FLAGS), "rb") as src:
        info = os.fstat(src.fileno())
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid()
                or stat.S_IMODE(info.st_mode) != 0o600 or info.st_nlink != 1
                or not 0 < info.st_size <= 1048576):
            raise Deferred("invalid authentication file")
        data = src.read(info.st_size + 1)
        if len(data) != info.st_size or fingerprint(info) != fingerprint(os.fstat(src.fileno())):
            raise Deferred("authentication changed")
    fd = os.memfd_create("backup-session", os.MFD_ALLOW_SEALING | os.MFD_CLOEXEC)
    try:
        os.fchmod(fd, 0o600)
        if os.write(fd, data) != len(data):
            raise Deferred("short authentication read")
        os.lseek(fd, 0, os.SEEK_SET)
        fcntl.fcntl(fd, fcntl.F_ADD_SEALS, fcntl.F_SEAL_WRITE | fcntl.F_SEAL_SHRINK
                    | fcntl.F_SEAL_GROW | fcntl.F_SEAL_SEAL)
        yield fd
    finally:
        os.close(fd)


class Filen:
    def __init__(self, account_hash, destination):
        from filen_service import validate_destination

        if not re.fullmatch("[a-f0-9]{64}", account_hash):
            raise ValueError("missing approved account binding")
        self.account = account_hash
        self.destination = validate_destination(destination)
        self.binding = account_hash + ":" + self.destination

    def _check_client(self):
        from filen_activate import check_root_directory
        from filen_install import verify_binary
        from filen_service import BINARY

        if os.getuid() != 1000 or os.geteuid() != 1000:
            raise PermissionError("Pi user required")
        binary = Path(BINARY)
        for folder in (Path("/opt"), binary.parent):
            check_root_directory(folder)
        info = binary.lstat()
        if info.st_uid or info.st_mode & 0o022 or info.st_nlink != 1:
            raise PermissionError("unsafe client")
        verify_binary(binary)

    def _identity(self, fd):
        from account_events import unique_fields
        from filen_graphical import digest

        with self._process(fd, "--json", "whoami", reading=True, budget=60) as output:
            raw = output.read(1048577)
            if len(raw) > 1048576:
                raise Deferred("oversize account response")
        try:
            identity = json.loads(raw, object_pairs_hook=unique_fields)
        except (ValueError, RecursionError) as error:
            raise Deferred("identity unavailable") from error
        if (not isinstance(identity, dict) or set(identity) != {"email"}
                or not isinstance(identity["email"], str) or not identity["email"].isprintable()
                or not identity["email"] or digest(identity["email"]) != self.account):
            raise Deferred("account changed")

    @contextlib.contextmanager
    def _client(self, *args, reading=False, budget=300):
        from filen_service import AUTH

        self._check_client()
        with snapshot(AUTH) as fd:
            # The serial worker groups only mkdir/list/upload for one file.
            # Reopen and seal credentials and verify the binary on every command.
            proof = getattr(self, "_upload_proof", None)
            if proof is None:
                self._identity(fd)
            else:
                token = hashlib.sha256(os.pread(fd, 1048577, 0)).digest()
                if not proof:
                    self._identity(fd)
                    proof.append(token)
                elif token != proof[0]:
                    raise Deferred("authentication changed during upload")
            with self._process(fd, *args, reading=reading, budget=budget) as output:
                yield output

    @contextlib.contextmanager
    def _process(self, fd, *args, reading, budget):
        from filen_auth import authentication_environment
        from filen_service import BINARY, PROFILE

        argv = [BINARY, "--skip-update", "--no-input", "--no-log-file",
                "--config-dir", PROFILE + "/config", "--auth-config-path", f"/proc/self/fd/{fd}",
                "--concurrency", "1", "--connect-timeout-secs", "15",
                "--memory-budget-bytes", "4194304", "--requests-per-sec", "1", *args]
        with subprocess.Popen(argv, env=authentication_environment(), cwd="/", pass_fds=(fd,),
                              stdin=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                              stdout=subprocess.PIPE if reading else subprocess.DEVNULL) as proc:
            reader = Progress(proc.stdout) if reading else None
            stop = threading.Event()
            deadline = threading.Thread(target=watch, args=(proc, stop, reader, budget))
            deadline.start()
            try:
                yield reader
                if proc.wait() != 0:
                    raise Deferred("transfer failed")
            finally:
                stop.set()
                deadline.join()
                if proc.poll() is None:
                    proc.kill()

    def _version(self, key):
        if key == "Current":
            return self.destination + "/Current"
        if not re.fullmatch("[a-f0-9]{64}", key):
            raise ValueError("invalid version")
        return self.destination + "/History/" + key

    def _file_slot(self, path, *, existing=False):
        """Require one exact file or a free name in a known parent directory."""
        parent, name = path.rsplit("/", 1)
        if not existing:
            with self._client("mkdir", "--recursive", parent):
                pass
        with self._client("--json", "ls", parent, reading=True, budget=60) as output:
            raw = output.read(1048577)
            if len(raw) > 1048576:
                raise Deferred("oversize directory listing")
        try:
            rows = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_keys)
        except (ValueError, RecursionError) as error:
            raise Deferred("invalid directory listing") from error
        if not isinstance(rows, list):
            raise Deferred("invalid directory listing")
        found = False
        for row in rows:
            if (not isinstance(row, dict) or row.get("type") not in ("file", "directory")
                    or not isinstance(row.get("name"), str) or not row["name"] or "/" in row["name"]):
                raise Deferred("invalid directory entry")
            if canonical(row["name"]) == canonical(name):
                if found or row["name"] != name or row["type"] != "file":
                    raise RemoteConflict("remote name conflict")
                found = True
        if existing and not found:
            raise Deferred("archive source missing")
        # Destination is always the parent. A newly created directory at the
        # leaf must never be interpreted as an extra level of nesting.
        return parent + "/", found

    def archive(self, key, rel, size):
        source = self._version("Current") + "/" + rel
        parent, occupied = self._file_slot(self._version(key) + "/" + rel)
        if occupied:
            # The queue verifies History even when a previous attempt created it.
            return
        self._file_slot(source, existing=True)
        with self.download("Current", rel, size) as original:
            if stream(original, size) != key:
                raise RemoteConflict("Current changed before archival")
        with self._client("cp", source, parent, budget=transfer_budget(size)):
            pass

    def current_identity(self, rel, limit):
        """Read the exact, unambiguous Current slot after an uncertain write."""
        _, occupied = self._file_slot(self._version("Current") + "/" + rel)
        return self._remote_identity("Current", rel, limit) if occupied else None

    def _remote_identity(self, key, rel, limit):
        with self.download(key, rel, limit) as reader:
            digest = hashlib.sha256()
            length = 0
            while chunk := reader.read(min(BLOCK, limit + 1 - length)):
                length += len(chunk)
                if length > limit:
                    raise RemoteConflict("unrecognized remote file")
                digest.update(chunk)
        return digest.hexdigest(), length

    def _replaceable(self, item, key, rel, size, previous):
        # Only a verified archive of the tracked Current authorizes replacement.
        # The CLI offers separate list/read/write calls. Require one writer per
        # backup destination. Never infer ownership from a matching filename.
        limit = max(size, previous[1]) if previous else size
        found = self._remote_identity(key, rel, limit)
        if found[1] == size:
            with item.open("rb") as frozen:
                if stream(frozen, size) == found[0]:
                    return False  # Retry after an uncertain upload. Read back again.
        if key != "Current" or previous != found:
            raise RemoteConflict("unrecognized remote file")
        return True

    def upload(self, folder, key, size, *, previous=None, before_write=None):
        budget = transfer_budget(size)
        remote = self._version(key)
        # Upload exactly one named file. Directory sync could affect unrelated siblings.
        item, = (p for p in folder.rglob("*") if p.is_file())
        rel = item.relative_to(folder).as_posix()
        if any(c in rel for c in "*?[]{}"):
            raise Deferred("unsupported client pattern")
        self._upload_proof = []
        try:
            parent, occupied = self._file_slot(remote + "/" + rel)
            if occupied and not self._replaceable(item, key, rel, size, previous):
                return
            if before_write is not None:
                before_write(occupied)
            with self._client("--quiet", "upload", str(item), parent, budget=budget):
                pass
        finally:
            self._upload_proof = None

    def download(self, key, rel, size):
        return self._client("cat", self._version(key) + "/" + rel, reading=True, budget=transfer_budget(size))
