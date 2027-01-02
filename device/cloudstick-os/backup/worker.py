"""Account-bound, unprivileged worker for the protected fresh installer."""
import contextlib
import json
import os
import select
import signal
import socket
import sqlite3
import struct
import sys
import tempfile
import threading
import time
from pathlib import Path


class Progress:
    """Best-effort local display only. Never read this file to make queue decisions."""

    def __init__(self, state):
        self.state = state
        self.waiting = self.blocked = 0
        self.unavailable = False
        self.lock = threading.Lock()
        self.latest = None
        self.written_at = None

    def refresh(self, stop):
        # Keep long uploads visible without touching SQLite from this thread.
        while not stop.wait(30):
            with self.lock:
                if self.latest and self.latest["stage"] in ("uploading", "checking", "archiving"):
                    self._write()

    def __call__(self, stage, counts, stats=None):
        if stats is not None:
            self.waiting = stats.get("waiting", 0)
            self.blocked = sum(stats.get(k, 0) for k in ("deferred", "skipped", "full"))
            self.unavailable = stage == "unavailable"
        # An unrelated transfer or a scan without the original cannot clear a fault.
        # A damaged job in this scan is already included in the durable count.
        damaged = counts.get("damaged", 0)
        with self.lock:
            current = dict(counts, stage=stage, waiting=self.waiting, blocked=self.blocked + damaged,
                           unavailable=self.unavailable)
            # Identical progress bursts need no repeated file replacements.
            # Publish every transition and keep the independent heartbeat.
            if (current == self.latest and self.written_at is not None
                    and 0 <= time.monotonic() - self.written_at < 5):
                return
            self.latest = current
            self._write()

    def _write(self):
        try:
            data = dict(self.latest, tick=int(time.monotonic()),
                        boot=Path("/proc/sys/kernel/random/boot_id").read_text().strip())
            with tempfile.NamedTemporaryFile(dir=self.state, delete=False, mode="w") as out:
                try:
                    json.dump(data, out)
                    out.close()
                    os.replace(out.name, self.state / "activity.json")
                    self.written_at = time.monotonic()
                finally:
                    Path(out.name).unlink(missing_ok=True)
        except OSError:
            self.written_at = None


def update_pause(stop):
    checkpoint(stop, "/run/cloudstick-update.sock", b"P")


def restart_pause(stop, queue):
    # Separate from update admission. A queued backup can outlast an outage.
    # An abstract Linux address vanishes even on SIGKILL. Neither endpoint
    # trusts the address. The main worker must meet the root peer first.
    checkpoint(stop, f"\0cloudstick-restart-{os.getpid()}", b"S", queue)


def checkpoint(stop, path, signal_byte, queue=None):
    """Only the main work loop calls this, between a clean scan and the next job."""
    try:
        with socket.socket(socket.AF_UNIX) as peer:
            peer.settimeout(0.25)
            peer.connect(path)
            if struct.unpack("3i", peer.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))[1] != 0:
                return
            if queue is not None:
                peer.settimeout(4)
                if peer.recv(1) != b"V":
                    return
                # EOF, unexpected input or termination cancels the check.
                def cancelled():
                    return stop.is_set() or bool(select.select([peer], [], [], 0)[0])

                try:
                    if not queue.restart_ready(cancelled) or cancelled():
                        return
                except (OSError, ValueError, sqlite3.Error):
                    return
                peer.settimeout(0.25)
            peer.sendall(signal_byte)
            # No further work while the updater holds this connection.
            while not stop.is_set():
                try:
                    if not peer.recv(1):
                        return
                except TimeoutError:
                    continue
    except OSError:
        return


def ready_endpoint():
    """Advertise only this service invocation. No file survives a process exit."""
    return "\0cloudstick-ready-" + os.environ["INVOCATION_ID"] + "-" + str(os.getpid())


def answer_ready(listener, stop):
    while not stop.is_set():
        try:
            peer, _ = listener.accept()
            with peer:
                peer.settimeout(1)
                if struct.unpack("3i", peer.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))[1] == 0:
                    peer.sendall(b"R")
        except TimeoutError:
            continue
        except OSError:
            if listener.fileno() == -1:
                return


@contextlib.contextmanager
def queue_ready(stop):
    """Only enter with the account-bound queue open. Updates can check again after a restart."""
    with socket.socket(socket.AF_UNIX) as listener:
        try:
            listener.settimeout(2)
            listener.bind(ready_endpoint())
            listener.listen(4)
            threading.Thread(target=answer_ready, args=(listener, stop), daemon=True).start()
        except (OSError, KeyError, RuntimeError):
            # Keep backing up if the local handshake is unavailable. Updates fail closed.
            listener.close()
        yield


def main():
    if not sys.flags.isolated or os.getuid() != 1000 or os.geteuid() != 1000 or len(sys.argv) != 2:
        raise PermissionError("isolated Pi service required")
    here = Path(__file__).resolve().parent
    sys.path[:0] = [str(here), str(here.parent)]
    from filen_transport import Filen
    from protection import Backup, run
    from source import SOURCE, ReleasedView

    account = (Path(os.environ["CREDENTIALS_DIRECTORY"]) / "account").read_text(encoding="ascii")
    transport = Filen(account, sys.argv[1])
    stop = threading.Event()

    def halt(*_):
        stop.set()

    signal.signal(signal.SIGINT, halt)
    signal.signal(signal.SIGTERM, halt)
    with contextlib.closing(Backup("/var/lib/cloudstick-backup", transport.binding)) as queue:
        queue.update_pause = update_pause
        queue.restart_pause = restart_pause
        queue.reporter = Progress(Path("/run/cloudstick-backup"))
        threading.Thread(target=queue.reporter.refresh, args=(stop,), daemon=True).start()
        view = ReleasedView()
        with queue_ready(stop):
            run(queue, SOURCE, view, transport, stop)


if __name__ == "__main__":
    main()
