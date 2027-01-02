"""Offline candidate. Only a private, single-writer queue may feed the uploader."""

import contextlib
import fcntl
import hashlib
import os
import re
import secrets
import shutil
import sqlite3
import stat
import time
from pathlib import Path

QUIET = 300
POLL = 30
MAX_SENDS_PER_SCAN = 8
MAX_FRESH_BEFORE_RETRY = 3
RESCAN = 300
# Allow a one-minute watchdog tick, timer slack, polling and a scan.
# A stalled or abandoned restart must eventually give uploads a turn.
CHECKPOINT_GRACE = 150
CHECKPOINT_CAP = 30 * 60
RESERVE = 10 * 1024**3 + 256 * 1024**2
BLOCK = 256 * 1024
FLAGS = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
FENCE = Path("/run/cloudstick-radio-shutdown")


class Deferred(Exception):
    """Keep the last good version. Retry after the source or transport settles."""


class RemoteConflict(Deferred):
    """Keep the local payload and wait for the owner to resolve a remote file."""


class AwaitEject(Deferred):
    """A writable host still has the medium, or its view has not refreshed."""


class ViewLost(Deferred):
    """Abort the entire walk when the trusted view changes."""


class MountGap(Deferred):
    """The read-only USB mount is absent, possibly between refresh steps."""


def open_view(source, validate):
    # Retry only before the first read. Release the old directory before waiting.
    for attempt in range(2):
        if os.path.lexists(FENCE):
            raise Deferred("shutdown")
        root = os.open(source, FLAGS | os.O_DIRECTORY)
        try:
            validate(root)
        except MountGap:
            os.close(root)
            if attempt:
                raise
            time.sleep(1)
        except BaseException:
            os.close(root)
            raise
        else:
            return root


def sync_dir(path):
    fd = os.open(path, FLAGS | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def fingerprint(info):
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns


def stream(reader, size, output=None):
    remaining = size
    digest = hashlib.sha256()
    while remaining:
        chunk = reader.read(min(remaining, BLOCK))
        if not chunk:
            raise Deferred("short read")
        remaining -= len(chunk)
        digest.update(chunk)
        if output is not None:
            output.write(chunk)
    if reader.read(1):
        raise Deferred("grew during read")
    return digest.hexdigest()


def safe_name(name):
    return (name.isprintable() and not name.startswith((".", "~$"))
            and not name.endswith((" ", ".")) and not any(c in name for c in ":/\\")
            and not name.lower().endswith((".tmp", ".part", ".crdownload", ".partial")))


def files(directory, device, stats, prefix=()):
    # Never follow links or cross a filesystem boundary during traversal.
    with os.scandir(directory) as children:
        for item in children:
            name = item.name
            if not safe_name(name) or len(prefix) >= 32:
                stats["skipped"] += 1
                continue
            try:
                info = os.stat(name, dir_fd=directory, follow_symlinks=False)
                if info.st_dev != device:
                    raise Deferred
                if stat.S_ISDIR(info.st_mode):
                    fd = os.open(name, FLAGS | os.O_DIRECTORY, dir_fd=directory)
                    try:
                        if os.fstat(fd).st_dev != device:
                            raise Deferred
                        yield from files(fd, device, stats, (*prefix, name))
                    finally:
                        os.close(fd)
                elif stat.S_ISREG(info.st_mode) and info.st_nlink == 1:
                    yield directory, name, "/".join((*prefix, name)), info
                else:
                    stats["skipped"] += 1
            except (OSError, Deferred):
                stats["deferred"] += 1


def observe(parent, name, info, target=None):
    before = fingerprint(info)
    fd = os.open(name, FLAGS, dir_fd=parent)
    with os.fdopen(fd, "rb") as src:
        if fingerprint(os.fstat(fd)) != before:
            raise Deferred
        value = stream(src, info.st_size, target)
        if (fingerprint(os.fstat(fd)) != before or
                fingerprint(os.stat(name, dir_fd=parent, follow_symlinks=False)) != before):
            raise Deferred
        return value


def observe_at(directory, name, info):
    parent = os.open(directory, FLAGS | os.O_DIRECTORY)
    try:
        return observe(parent, name, info)
    finally:
        os.close(parent)


class Backup:
    """One instance per private state directory and fixed account/destination."""

    def __init__(self, state, binding, reserve=RESERVE, clock=time.monotonic, *, quiet=QUIET):
        self.state = Path(state).absolute()
        info = self.state.lstat()
        if (not stat.S_ISDIR(info.st_mode) or self.state.resolve() != self.state
                or info.st_uid != os.geteuid() or info.st_mode & 0o077 or not binding):
            raise PermissionError("private state required")
        self.lock = os.open(self.state / "lock", os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
        self.db = None
        try:
            fcntl.flock(self.lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            index = self.state / "queue.db"
            existing = os.path.lexists(index)
            if existing:
                meta = index.lstat()
                if (not stat.S_ISREG(meta.st_mode) or meta.st_size == 0
                        or meta.st_uid != os.geteuid() or meta.st_nlink != 1):
                    raise Deferred("unsafe or empty queue index")
            elif any(item.name.startswith(("copy-", "send-", "queue.db-", "initialized"))
                     for item in self.state.iterdir()):
                raise Deferred("missing queue index, preserve payloads for recovery")
            self.db = sqlite3.connect(index.as_uri() + ("?mode=rw" if existing else "?mode=rwc"), uri=True)
            # A stale rollback journal can undo a completed enqueue after power loss.
            # EXTRA also syncs the directory after DELETE removes that journal.
            self.db.execute("PRAGMA synchronous=EXTRA")
            if (self.db.execute("PRAGMA synchronous").fetchone() != (3,)
                    or self.db.execute("PRAGMA journal_mode").fetchone() != ("delete",)):
                raise Deferred("queue requires durable rollback journal settings")
            if existing:
                if self.db.execute("PRAGMA quick_check").fetchone() != ("ok",):
                    raise Deferred("queue integrity check failed")
                tables = {r[0] for r in self.db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
                if not {"destination", "jobs"} <= tables:
                    raise Deferred("incomplete queue index")
            self.db.executescript("""
                CREATE TABLE IF NOT EXISTS destination (id TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS latest (path TEXT PRIMARY KEY, digest TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS published (path TEXT PRIMARY KEY, digest TEXT NOT NULL, size INTEGER);
                CREATE TABLE IF NOT EXISTS current_writes (
                    path TEXT PRIMARY KEY, job INTEGER NOT NULL, occupied INTEGER NOT NULL,
                    prior_digest TEXT, prior_size INTEGER);
                CREATE TABLE IF NOT EXISTS faults (
                    job INTEGER PRIMARY KEY, damaged INTEGER NOT NULL, repairs INTEGER NOT NULL);
                CREATE TABLE IF NOT EXISTS jobs (
                    id INTEGER PRIMARY KEY, path TEXT NOT NULL, digest TEXT NOT NULL,
                    size INTEGER NOT NULL, blob TEXT, attempts INTEGER DEFAULT 0,
                    UNIQUE(path,digest));
            """)
            if not existing:
                with self.db:
                    self.db.execute("INSERT INTO destination VALUES (?)", (binding,))
            if self.db.execute("SELECT id FROM destination").fetchall() != [(binding,)]:
                raise Deferred("account or destination changed")
            self._restart_verified = {}
            self._restart_partial = None
            self._restart_until = self._restart_limit = None
            self._defer_retry_scan = False
            self.binding = binding
            self.clock = clock
            self.quiet = quiet
            self.reserve = reserve
            self.observed = {}
            self.retry = {}
            self.fresh_streak = 0
            self.epoch = 0
            self.last_warning = (0, 0)
            # Record only our own frozen payloads. Old untracked files remain private.
            self.db.execute("""CREATE TABLE IF NOT EXISTS scratch (
                blob TEXT PRIMARY KEY, path TEXT, digest TEXT, size INTEGER, inode INTEGER)""")
            self.db.execute("CREATE INDEX IF NOT EXISTS scratch_lookup ON scratch(path,digest,size)")
            # Never infer that unindexed files are expendable after a partial restore.
            marker = self.state / "initialized"
            if not marker.exists():
                marker.touch(mode=0o600, exist_ok=False)
                sync_dir(self.state)
            self._recover_scratch()
            self.retained = self.unindexed
        except BaseException:
            self.close()
            raise

    @property
    def unindexed(self):
        pending = {row[0] for row in self.db.execute("SELECT blob FROM jobs WHERE blob IS NOT NULL")}
        return (sum(entry.name not in pending for entry in self.state.glob("copy-*"))
                + sum(1 for _ in self.state.glob("send-*")))

    def _reusable(self, rel, digest, size):
        # A crash after durable link creation can leave a complete copy without
        # a committed job. Only adopt it after an independent stable source match.
        rows = self.db.execute(
            "SELECT blob,inode FROM scratch WHERE path=? AND digest=? AND size=? "
            "AND NOT EXISTS (SELECT 1 FROM jobs WHERE jobs.blob=scratch.blob)",
            (rel, digest, size))
        for name, inode in rows:
            if not isinstance(name, str) or not re.fullmatch(r"copy-[a-f0-9]{32}", name):
                continue
            blob = self.state / name
            try:
                info = blob.lstat()
                if (stat.S_ISREG(info.st_mode) and info.st_ino == inode and info.st_nlink == 1
                        and info.st_size == size and info.st_uid == os.geteuid()
                        and not info.st_mode & 0o077
                        and not os.path.lexists(self.state / ("send-" + name))
                        and observe_at(self.state, name, info) == digest):
                    return blob
            except (OSError, Deferred):
                continue
        return None

    def close(self):
        if self.db is not None:
            self.db.close()
        os.close(self.lock)

    def _drop_link(self, blob, path):
        # Walk only the exact transfer path. Never recursively delete a directory.
        folder = self.state / ("send-" + blob.name)
        if not os.path.lexists(folder):
            return
        with contextlib.ExitStack() as stack:
            parent = os.open(folder, FLAGS | os.O_DIRECTORY)
            stack.callback(os.close, parent)
            for part in path.parts[:-1]:
                try:
                    child = os.open(part, FLAGS | os.O_DIRECTORY, dir_fd=parent)
                except FileNotFoundError:
                    break
                stack.callback(os.rmdir, part, dir_fd=parent)
                stack.callback(os.close, child)
                parent = child
            else:
                try:
                    target = os.stat(path.name, dir_fd=parent, follow_symlinks=False)
                except FileNotFoundError:
                    pass
                else:
                    if not stat.S_ISREG(target.st_mode) or not os.path.samestat(target, blob.lstat()):
                        raise Deferred("unexpected transfer entry")
                    os.unlink(path.name, dir_fd=parent)
        folder.rmdir()
        sync_dir(self.state)

    def _recover_scratch(self, rel=None, digest=None):
        # Called under the account-bound writer lock, also after a successful replay.
        query = "SELECT blob,path,digest,size,inode FROM scratch"
        rows = (self.db.execute(query) if rel is None else
                self.db.execute(query + " WHERE path=? AND digest=?", (rel, digest)))
        for name, relative, expected, size, inode in rows.fetchall():
            if not isinstance(relative, str) or not isinstance(name, str):
                continue
            path = Path(relative)
            if (not name.startswith("copy-") or Path(name).name != name or path.is_absolute()
                    or not path.parts or not all(map(safe_name, path.parts))):
                continue
            blob = self.state / name
            try:
                pending = self.db.execute("SELECT 1 FROM jobs WHERE blob=?", (name,)).fetchone()
                if os.path.lexists(blob):
                    info = blob.lstat()
                    if (not stat.S_ISREG(info.st_mode) or info.st_ino != inode
                            or info.st_uid != os.geteuid() or info.st_size != size):
                        continue
                    self._drop_link(blob, path)
                    if pending or not self.db.execute(
                            "SELECT 1 FROM jobs WHERE path=? AND digest=? AND size=? AND blob IS NULL",
                            (relative, expected, size)).fetchone():
                        continue
                    if observe_at(self.state, name, blob.lstat()) != expected:
                        continue
                    blob.unlink()
                    sync_dir(self.state)
                elif pending:
                    continue
                with self.db:
                    self.db.execute("DELETE FROM scratch WHERE blob=?", (name,))
            except (OSError, Deferred):
                continue

    reporter = None

    def progress(self, stage, stats=None):
        if self.reporter:
            # Reuse the directory inventory for intermediate progress. A full
            # storage walk per transfer can dominate work on a small Pi.
            counts = {**self.counts(), **self.fault_counts(), "unindexed": self.retained}
            self.reporter(stage, counts, stats)

    def scan(self, source, validate, expected=None):
        """validate(fd) verifies the mount. expected is optional trusted host evidence."""
        with getattr(validate, "window", contextlib.nullcontext)():
            return self._scan(source, validate, expected)

    def _scan(self, source, validate, expected):
        stats = {"waiting": 0, "queued": 0, "known": 0, "skipped": 0, "deferred": 0, "full": 0, "damaged": 0}
        self.epoch += 1
        epoch = self.epoch
        root = open_view(source, validate)

        def guard():
            try:
                validate(root)
            except (OSError, Deferred) as error:
                raise ViewLost("USB acquisition interrupted") from error

        try:
            dev = os.fstat(root).st_dev
            for parent, name, rel, info in files(root, dev, stats):
                if os.path.lexists(FENCE):
                    raise Deferred("shutdown")
                try:
                    result = self._sample(parent, name, rel, info, expected, guard)
                    stats[result] += 1
                except ViewLost:
                    raise
                except (OSError, Deferred):
                    self.observed.pop(rel, None)
                    stats["deferred"] += 1
            validate(root)
        finally:
            os.close(root)
        self.observed = {k: v for k, v in self.observed.items() if v[0] == epoch}
        self.retained = self.unindexed
        warning = (self.retained, stats["full"])
        if warning != self.last_warning:
            print(f"Backup storage: retained entries={warning[0]}, waiting for space={warning[1]}", flush=True)
            self.last_warning = warning
        self.progress("idle", stats)
        return stats

    def _sample(self, parent, name, rel, info, expected, validate):
        # FAT timestamps are coarse. Rehash even unchanged metadata periodically.
        signature = (info.st_size, info.st_mtime_ns)
        prev = self.observed.get(rel)
        now = self.clock()
        if prev and prev[0] == self.epoch - 1 and prev[1] == signature:
            _, _, digest, since, known, last = prev
            # Recheck pending bytes on retry even if FAT metadata is unchanged.
            retry = known and self.db.execute(
                "SELECT id FROM jobs WHERE path=? AND digest=? AND blob IS NOT NULL AND attempts>0",
                (rel, digest)).fetchone()
            due = retry and not self._defer_retry_scan and self.retry.get(retry[0], 0) <= now
            if not due and now - last < (RESCAN if known else min(60, self.quiet)):
                self.observed[rel] = (self.epoch, signature, digest, since, known, last)
                return "known" if known else "waiting"
        else:
            prev = None
        validate()
        current = observe(parent, name, info)
        validate()
        if not prev or current != prev[2]:
            # Persist supersession before a due retry, even during settling.
            # The frozen version remains eligible for verified History upload.
            with self.db:
                self.db.execute(
                    "UPDATE latest SET digest='' WHERE path=? AND digest<>? AND EXISTS "
                    "(SELECT 1 FROM jobs WHERE path=latest.path AND digest=latest.digest AND blob IS NOT NULL)",
                    (rel, current))
        if expected is not None and expected.get(rel) != current:
            raise Deferred("host digest pending")
        if not prev or current != prev[2]:
            stamp = self.clock()
            self.observed[rel] = (self.epoch, signature, current, stamp, False, stamp)
            return "waiting"
        # A long gap between polls cannot substitute for an intermediate digest.
        if not prev[4] and (now - prev[3] < self.quiet or (self.quiet > 60 and prev[5] == prev[3])):
            self.observed[rel] = (self.epoch, signature, current, prev[3], False, self.clock())
            return "waiting"
        row = self.db.execute(
            "SELECT id,blob,damaged,repairs FROM jobs LEFT JOIN faults ON jobs.id=faults.job "
            "WHERE path=? AND digest=?", (rel, current)).fetchone()
        if row and row[2] and row[3] >= 1:
            return "damaged"
        changed = self.db.execute("SELECT digest FROM latest WHERE path=?", (rel,)).fetchone() != (current,)
        stage = row is None or row[2] or (changed and row[1] is None)
        if stage:
            if row and row[2] and (not row[1] or not row[1].startswith("copy-") or Path(row[1]).name != row[1]):
                raise Deferred("invalid damaged record")
            blob = self._reusable(rel, current, info.st_size)
            required = self.reserve + (info.st_size if blob is None else 0)
            if shutil.disk_usage(self.state).free < required:
                self.observed.pop(rel, None)
                return "full"
            validate()
            if blob is not None:
                if observe(parent, name, info) != current:
                    raise Deferred
                validate()
                if os.path.lexists(FENCE):
                    raise Deferred
                sync_dir(self.state)
            else:
                # Linux ext4 drops an unnamed partial copy automatically on process exit.
                blob = self.state / ("copy-" + secrets.token_hex(16))
                with os.fdopen(os.open(self.state, os.O_TMPFILE | os.O_RDWR, 0o600), "wb") as out:
                    if observe(parent, name, info, out) != current:
                        raise Deferred
                    out.flush()
                    os.fsync(out.fileno())
                    validate()
                    if os.path.lexists(FENCE):
                        raise Deferred
                    with self.db:
                        self.db.execute("INSERT INTO scratch VALUES(?,?,?,?,?)",
                                        (blob.name, rel, current, info.st_size, os.fstat(out.fileno()).st_ino))
                    parent_fd = os.open(self.state, FLAGS | os.O_DIRECTORY)
                    try:
                        os.link(f"/proc/self/fd/{out.fileno()}", blob.name, dst_dir_fd=parent_fd)
                        os.fsync(parent_fd)
                    finally:
                        os.close(parent_fd)
            with self.db:
                if row is None:
                    self.db.execute("INSERT INTO jobs(path,digest,size,blob) VALUES(?,?,?,?)",
                                    (rel, current, info.st_size, blob.name))
                else:
                    self.db.execute("UPDATE jobs SET blob=?,size=?,attempts=0 WHERE id=?",
                                    (blob.name, info.st_size, row[0]))
                    if row[2]:
                        self.db.execute("UPDATE faults SET damaged=0,repairs=repairs+1 WHERE job=?", (row[0],))
                self.db.execute("INSERT OR REPLACE INTO latest VALUES(?,?)", (rel, current))
            if row:
                self.retry.pop(row[0], None)
                if row[1]:
                    (self.state / row[1]).unlink(missing_ok=True)
        elif changed:
            # A previously queued version became current again.
            with self.db:
                self.db.execute("INSERT OR REPLACE INTO latest VALUES(?,?)", (rel, current))
        stamp = self.clock()
        self.observed[rel] = (self.epoch, signature, current, stamp, True, stamp)
        return "queued" if stage else "known"

    def fault_counts(self):
        damaged, exhausted = self.db.execute(
            "SELECT count(*),count(CASE WHEN repairs>=1 THEN 1 END) FROM faults WHERE damaged=1"
        ).fetchone()
        return {"damaged": damaged, "repair_exhausted": exhausted}

    def recovery_status(self):
        return {**self.fault_counts(), "unindexed": self.unindexed}

    def counts(self):
        total, queued = self.db.execute("SELECT count(*), count(blob) FROM jobs").fetchone()
        return {"pending_versions": queued, "verified_versions": total - queued}

    def _defer_uploads(self):
        # Only a progressing check can extend a live window. An expired
        # window must yield a normal scan and upload turn before renewal.
        now = self.clock()
        if self._restart_limit is None:
            self._restart_limit = now + CHECKPOINT_CAP
        elif now >= self._restart_until:
            return
        self._restart_until = min(now + CHECKPOINT_GRACE, self._restart_limit)

    def _upload_delay(self):
        if self._restart_until is None:
            return 0
        return max(0, self._restart_until - self.clock())

    def _checkpoint_file(self, name, key, expired):
        """Resume only a matching frozen file. Partial hashes are never proof."""
        identity, expected = key
        progress, self._restart_partial = self._restart_partial, None
        offset, digest = 0, hashlib.sha256()
        if progress and progress[:2] == (name, key):
            _, _, offset, digest = progress
        with os.fdopen(os.open(self.state / name, FLAGS), 'rb') as src:
            if fingerprint(os.fstat(src.fileno())) != identity:
                return False
            start = offset
            src.seek(offset)
            while offset < identity[2]:
                if expired():
                    break
                chunk = src.read(min(BLOCK, identity[2] - offset))
                if not chunk:
                    return False
                digest.update(chunk)
                offset += len(chunk)
            if offset < identity[2] or expired():
                if (fingerprint(os.fstat(src.fileno())) == identity
                        and fingerprint((self.state / name).lstat()) == identity):
                    self._restart_partial = (name, key, offset, digest)
                    if offset > start:
                        # A normal retry makes a temporary hard link, changing
                        # ctime. Keep the identity check strict and defer that
                        # operation while this checkpoint is making progress.
                        self._defer_uploads()
                return False
            return (not src.read(1) and digest.hexdigest() == expected
                    and fingerprint(os.fstat(src.fileno())) == identity
                    and fingerprint((self.state / name).lstat()) == identity)

    def restart_ready(self, cancelled=None):
        """Only the queue owner can validate a durable offline checkpoint."""
        until = time.monotonic() + 35

        def expired():
            return time.monotonic() >= until or (cancelled is not None and cancelled())

        if self.db.in_transaction or expired():
            return False
        self.db.set_progress_handler(lambda: int(expired()), 1000)
        try:
            if (any(self.recovery_status().values())
                    or self.db.execute("PRAGMA quick_check").fetchall() != [("ok",)]
                    or self.db.execute("SELECT id FROM destination").fetchall() != [(self.binding,)]):
                return False
            seen = {}
            for name, size, digest in self.db.execute("SELECT blob,size,digest FROM jobs WHERE blob IS NOT NULL"):
                if expired() or not isinstance(name, str) or not re.fullmatch(r"copy-[a-f0-9]{32}", name):
                    return False
                info = (self.state / name).lstat()
                if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid()
                        or info.st_mode & 0o077 or info.st_size != size or info.st_nlink != 1
                        or name in seen):
                    return False
                key = (fingerprint(info), digest)
                if self._restart_verified.get(name) != key:
                    if not self._checkpoint_file(name, key, expired):
                        return False
                    self._restart_verified[name] = key
                seen[name] = key
            self._restart_verified = seen
            self._restart_partial = None
            ready = all(not expired() and fingerprint((self.state / name).lstat()) == key[0]
                        for name, key in seen.items()) and not expired()
            if ready:
                self._restart_until = self._restart_limit = None
            return ready
        except (OSError, sqlite3.Error):
            return False
        finally:
            self.db.set_progress_handler(None, 0)

    def _next_job(self):
        # Keep the quota across scan boundaries, even for one slow send per scan.
        # Within retries, oldest deadline wins. Reopened jobs tie-break by id.
        now = self.clock()
        eligible = (" FROM jobs WHERE blob IS NOT NULL "
                    "AND id NOT IN (SELECT job FROM faults WHERE damaged=1) ")
        fresh = self.db.execute("SELECT min(id)" + eligible + "AND attempts=0").fetchone()[0]
        if fresh is None or self.fresh_streak >= MAX_FRESH_BEFORE_RETRY:
            rows = self.db.execute("SELECT id" + eligible + "AND attempts>0")
            retries = ((self.retry.get(job, 0), job) for (job,) in rows)
            earliest = min(retries, default=None)
            if earliest is not None and earliest[0] <= now:
                self.fresh_streak = 0
                return earliest[1]
        if fresh is not None:
            self.fresh_streak = min(MAX_FRESH_BEFORE_RETRY, self.fresh_streak + 1)
        return fresh

    def _reconcile_current(self, transport, rel):
        """Resolve a lost acknowledgement before any job for this path can finish.

        The private queue is bound to one destination. Job IDs and their digests
        survive supersession. Neither a retry count nor a History file proves
        that a previous attempt actually wrote Current.
        """
        row = self.db.execute(
            "SELECT j.digest,j.size,w.occupied,w.prior_digest,w.prior_size FROM current_writes w "
            "LEFT JOIN jobs j ON j.id=w.job AND j.path=w.path WHERE w.path=?", (rel,)).fetchone()
        if row is None:
            return
        digest, size, occupied, prior, length = row
        previous = (prior, length) if prior is not None else None
        published = self.db.execute("SELECT digest,size FROM published WHERE path=?", (rel,)).fetchone()
        if digest is None or previous != published:
            raise RemoteConflict("inconsistent pending write")
        found = transport.current_identity(rel, max(size, length or 0))
        if found == (digest, size):
            if previous and prior != digest:
                with transport.download(prior, rel, length) as archived:
                    if stream(archived, length) != prior:
                        raise RemoteConflict("previous archive changed")
        elif (found is None and occupied) or (found is not None and found != previous):
            raise RemoteConflict("Current changed during recovery")
        # If the write never landed, retain the old ownership record. The
        # normal upload still has to verify the slot immediately before writing.
        with self.db:
            if found == (digest, size):
                self.db.execute("INSERT OR REPLACE INTO published VALUES(?,?,?)", (rel, digest, size))
            self.db.execute("DELETE FROM current_writes WHERE path=?", (rel,))

    def send_one(self, transport):
        """Upload a frozen version and compare an independent download before release."""
        if transport.binding != self.binding or os.path.lexists(FENCE):
            raise Deferred("destination or shutdown")
        job = self._next_job()
        if job is None:
            return "idle"
        rel, digest, size, name, attempts = self.db.execute(
            "SELECT path,digest,size,blob,attempts FROM jobs WHERE id=?", (job,)).fetchone()
        path = Path(rel)
        if (path.is_absolute() or not path.parts or not all(map(safe_name, path.parts))
                or not name.startswith("copy-") or Path(name).name != name):
            raise Deferred("invalid record")
        blob = self.state / name
        latest = self.db.execute("SELECT digest FROM latest WHERE path=?", (rel,)).fetchone()
        if latest is None:
            raise Deferred("missing version record")
        version = "Current" if latest == (digest,) else digest
        try:
            with os.fdopen(os.open(blob, FLAGS), "rb") as src:
                frozen = os.fstat(src.fileno())
                if stream(src, size) != digest:
                    raise Deferred("local copy mismatch")
        except (OSError, Deferred):
            with self.db:
                self.db.execute("INSERT INTO faults VALUES(?,1,0) "
                                "ON CONFLICT(job) DO UPDATE SET damaged=1", (job,))
            self.observed.pop(rel, None)
            self.progress("damaged")
            return "damaged"
        try:
            self._reconcile_current(transport, rel)
            previous = None
            if version == "Current":
                previous = self.db.execute("SELECT digest,size FROM published WHERE path=?", (rel,)).fetchone()
                if previous and previous[0] != digest:
                    # Finish and verify cloud-side archival before replacing Current.
                    old, length = previous
                    self.progress("archiving")
                    transport.archive(old, rel, length)
                    with transport.download(old, rel, length) as archived:
                        if stream(archived, length) != old:
                            raise RemoteConflict("archive mismatch")
                else:
                    previous = None
            folder = self.state / ("send-" + name)
            self._drop_link(blob, path)
            folder.mkdir(mode=0o700)
            try:
                target = Path(folder) / path
                target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
                os.link(blob, target)
                self.progress("uploading")
                if version == "Current":
                    def remember(occupied):
                        # A separate durable commit before the client can change
                        # Current. A rejected name or file never gets a record.
                        with self.db:
                            self.db.execute(
                                "INSERT INTO current_writes VALUES(?,?,?,"
                                "(SELECT digest FROM published WHERE path=?),"
                                "(SELECT size FROM published WHERE path=?))",
                                (rel, job, occupied, rel, rel))

                    transport.upload(folder, version, size, previous=previous, before_write=remember)
                else:
                    transport.upload(folder, version, size)
                self.progress("checking")
                with transport.download(version, rel, size) as remote:
                    if stream(remote, size) != digest:
                        raise Deferred("download mismatch")
            finally:
                self._drop_link(blob, path)
        except (OSError, Deferred, TimeoutError) as error:
            with self.db:
                self.db.execute("UPDATE jobs SET attempts=attempts+1 WHERE id=?", (job,))
            self.retry[job] = self.clock() + min(RESCAN, POLL * 2 ** min(4, attempts))
            self.progress("conflict" if isinstance(error, RemoteConflict) else "retry")
            return "retry"
        with self.db:
            if version == "Current":
                self.db.execute("INSERT OR REPLACE INTO published VALUES(?,?,?)", (rel, digest, size))
                self.db.execute("DELETE FROM current_writes WHERE path=? AND job=?", (rel, job))
            self.db.execute("UPDATE jobs SET blob=NULL WHERE id=?", (job,))
        self.retry.pop(job, None)
        self._restart_verified.pop(name, None)
        if os.path.samestat(blob.lstat(), frozen):
            blob.unlink()
            sync_dir(self.state)
        self._recover_scratch(rel, digest)
        self.progress("verified")
        return "verified"


def run(backup, source, validate, transport, stop):
    while not stop.is_set():
        if isinstance(backup, Backup):
            # Keep ordinary scans and mount checks running. Skip only the
            # extra rehash for a retry we will not send on this pass.
            scan_started = backup.clock()
            backup._defer_retry_scan = bool(backup._upload_delay())
        try:
            stats = backup.scan(source, validate)
            if stats is not None and not any(stats[k] for k in ("waiting", "deferred", "full", "damaged")):
                captured = getattr(validate, "captured", None)
                if captured:
                    captured()
                pause = getattr(backup, "update_pause", None)
                if not stats["skipped"]:
                    if isinstance(backup, Backup) and backup._defer_retry_scan:
                        # While verifying the source we cannot answer a checkpoint
                        # request. Exclude that time from the grace period only.
                        elapsed = max(0, backup.clock() - scan_started)
                        backup._restart_until = min(backup._restart_until + elapsed, backup._restart_limit)
                    restart = getattr(backup, "restart_pause", None)
                    if restart:
                        restart(stop, backup)
                    if pause and not stop.is_set() and not backup.counts()["pending_versions"]:
                        pause(stop)
        except AwaitEject:
            backup.observed.clear()
            backup.progress("eject", {})
            # A detached but loaded gadget must never be scanned. The idle
            # updater still needs the worker handshake while disconnected.
            pause = getattr(backup, "update_pause", None)
            if validate.detached:
                restart = getattr(backup, "restart_pause", None)
                if restart:
                    restart(stop, backup)
                if pause and not stop.is_set() and not backup.counts()["pending_versions"]:
                    pause(stop)
        except (OSError, Deferred):
            backup.observed.clear()
            if isinstance(backup, Backup):
                backup.progress("unavailable", {})
        if isinstance(backup, Backup):
            delay = backup._upload_delay()
            if delay:
                stop.wait(min(POLL, delay))
                continue
            if backup._defer_retry_scan:
                # The window ended during this scan. Revalidate any due
                # retry before giving it an upload opportunity.
                continue
            backup._restart_until = backup._restart_limit = None
        # Retries can become due while another transfer runs. Never wait for
        # the whole queue to become idle before looking for new source files.
        deadline = backup.clock() + POLL
        for _ in range(MAX_SENDS_PER_SCAN):
            if stop.is_set() or backup.clock() >= deadline:
                break
            if backup.send_one(transport) == "idle":
                remaining = deadline - backup.clock()
                if remaining > 0 and not stop.is_set():
                    stop.wait(remaining)
                break
