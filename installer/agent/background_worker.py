"""Detached development preflight worker; no installation or privilege.

The worker executes only the fixed authenticated preflight path. Job status
is separate from installation operation status, which remains QUEUED.
A detached local process survives its parent exiting, not a reboot or
a login manager killing the session cgroup. Production systemd hosting is pending.
"""
import base64
import json
import os
import stat
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from coordinator import Coordinator
from operation_store import OperationStore, OperationBlocked
from installer_preflight import preflight

FIELDS = {"operation_id", "received", "release_raw", "release_signature",
          "publisher_key", "expected_version", "expected_commit"}
MAX_REQUEST = 65536


class BackgroundPreflight:
    def __init__(self, store):
        self.store = store
        with store.transaction() as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS background_preflight (
                    operation_id TEXT PRIMARY KEY REFERENCES operations(id),
                    request TEXT NOT NULL,
                    state TEXT NOT NULL,
                    ready INTEGER
                )
            """)

    def submit(self, operation_id, received, release_raw, release_signature,
               publisher_key, expected_version, expected_commit):
        request = json.dumps(dict(
            operation_id=operation_id, received=str(Path(received).absolute()),
            release_raw=base64.b64encode(release_raw).decode("ascii"),
            release_signature=base64.b64encode(release_signature).decode("ascii"),
            publisher_key=publisher_key, expected_version=expected_version,
            expected_commit=expected_commit,
        ), sort_keys=True)
        if len(request.encode()) > MAX_REQUEST:
            raise OperationBlocked("Preflight request too large")
        with self.store.transaction() as db:
            record = self.store.read(db, operation_id)
            if (record["kind"], record["component"], record["state"]) != (
                "INSTALL", "CORE", "QUEUED"
            ):
                raise OperationBlocked("Queued core installation required")
            if db.execute("SELECT 1 FROM background_preflight WHERE operation_id=?",
                          (operation_id,)).fetchone():
                raise OperationBlocked("Background request already exists")
            db.execute("INSERT INTO background_preflight VALUES (?, ?, 'QUEUED', NULL)",
                       (operation_id, request))

    def status(self, operation_id):
        with self.store.transaction() as db:
            self.store.read(db, operation_id)
            row = db.execute(
                "SELECT state, ready FROM background_preflight WHERE operation_id=?",
                (operation_id,),
            ).fetchone()
            if row is None:
                raise OperationBlocked("Background request missing")
            return dict(operation_id=operation_id, state=row["state"],
                        host_ready=None if row["ready"] is None else bool(row["ready"]),
                        installation_authorized=False, installation_performed=False)

    def run(self, operation_id, *, trust_policy=None):
        if os.geteuid() == 0:
            raise OperationBlocked("Unprivileged worker only")
        with Coordinator(self.store, []).execution_lock():
            with self.store.transaction() as db:
                row = db.execute(
                    "SELECT request, state FROM background_preflight WHERE operation_id=?",
                    (operation_id,),
                ).fetchone()
                record = self.store.read(db, operation_id)
                if row is None or row["state"] != "QUEUED" or record["state"] != "QUEUED":
                    raise OperationBlocked("Background request not queued")
                db.execute("UPDATE background_preflight SET state='RUNNING' WHERE operation_id=?",
                           (operation_id,))
                raw = row["request"]
            try:
                if len(raw.encode()) > MAX_REQUEST:
                    raise ValueError("Oversized request")
                args = json.loads(raw)
                if set(args) != FIELDS or args["operation_id"] != operation_id:
                    raise ValueError("Invalid request")
                if trust_policy is not None:
                    from device_trust import verify_request_policy
                    verify_request_policy(
                        trust_policy, args["publisher_key"],
                        args["expected_version"], args["expected_commit"],
                    )
                result = preflight(
                    self.store, operation_id, args["received"],
                    base64.b64decode(args["release_raw"], validate=True),
                    base64.b64decode(args["release_signature"], validate=True),
                    args["publisher_key"], args["expected_version"], args["expected_commit"],
                )
                if (result["status"] != "AUTHENTICATED_PREFLIGHT_COMPLETE"
                        or result["installation_authorized"] is not False
                        or result["installation_performed"] is not False
                        or type(result["host"]["fresh_prepare_eligible"]) is not bool):
                    raise ValueError("Invalid preflight result")
                ready = int(result["host"]["fresh_prepare_eligible"])
                state = "PREFLIGHT_COMPLETE"
            except Exception:
                ready = None
                state = "PREFLIGHT_FAILED"
            with self.store.transaction() as db:
                record = self.store.read(db, operation_id)
                if record["state"] != "QUEUED":
                    state, ready = "REVIEW_REQUIRED", None
                db.execute(
                    "UPDATE background_preflight SET state=?, ready=? WHERE operation_id=?",
                    (state, ready, operation_id),
                )
            return self.status(operation_id)

    def reconcile(self, operation_id):
        # Only when no worker holds the existing execution lock.
        with Coordinator(self.store, []).execution_lock():
            with self.store.transaction() as db:
                self.store.read(db, operation_id)
                db.execute(
                    "UPDATE background_preflight SET state='REVIEW_REQUIRED', ready=NULL "
                    "WHERE operation_id=? AND state='RUNNING'", (operation_id,),
                )
        return self.status(operation_id)

    def launch(self, operation_id):
        if os.geteuid() == 0 or self.status(operation_id)["state"] != "QUEUED":
            raise OperationBlocked("Unprivileged queued request required")
        # No inherited terminal, no shell, no arbitrary command.
        return subprocess.Popen(
            ["/usr/bin/python3", "-I", "-B", str(Path(__file__).resolve()),
             str(self.store.directory.resolve()), operation_id],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL, start_new_session=True, close_fds=True,
            env={"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "LANG": "C.UTF-8"},
        )


def main():
    if len(sys.argv) != 3 or os.geteuid() == 0:
        return 2
    try:
        result = BackgroundPreflight(OperationStore(sys.argv[1])).run(sys.argv[2])
        return 0 if result["state"] == "PREFLIGHT_COMPLETE" else 1
    except Exception:
        return 1


if __name__ == "__main__":
    sys.exit(main())
