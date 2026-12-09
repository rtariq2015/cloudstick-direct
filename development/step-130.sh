#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$HOME/orca/workspaces/cloudstick-direct/unified-installer"
test "$(id -u)" != 0
test "$(git branch --show-current)" = rtariq2015/cloudstick-direct-manager
test "$(git rev-parse HEAD)" = 33643905fef0f84b72b1182f940524b16e96bb28
test -z "$(git status --porcelain)"
LOGDIR="$HOME/CloudStick-Development-Logs"
mkdir -p "$LOGDIR"
LOG="$LOGDIR/step-130-$(date +%Y%m%d-%H%M%S).log"
echo "STEP 130: Independent read-only background preflight worker"
run_step() (
set -euo pipefail
cat > installer/agent/background_worker.py <<'PY'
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

    def run(self, operation_id):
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
PY
# Isolated interpreter removes script directory from sys.path.
python3 -B - <<'PY'
from pathlib import Path
p=Path("installer/agent/background_worker.py")
s=p.read_text()
s=s.replace("from coordinator import Coordinator", "sys.path.insert(0, str(Path(__file__).resolve().parent))\n\nfrom coordinator import Coordinator",1)
p.write_text(s)
PY
cat > installer/agent/test_background_worker.py <<'PY'
"""Disposable worker state tests; no system services or installation."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from background_worker import BackgroundPreflight
from operation_store import OperationStore, OperationBlocked
from coordinator import Coordinator


class WorkerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.store = OperationStore(Path(self.temp.name) / "ops")
        self.op = self.store.create("INSTALL", "CORE")
        self.worker = BackgroundPreflight(self.store)

    def submit(self):
        self.worker.submit(self.op, "unused.deb", b"manifest", b"sig",
                           "fixture", "0.5.0~dev1", "a"*40)

    def test_duplicate_request_blocked(self):
        self.submit()
        with self.assertRaises(OperationBlocked):
            self.submit()

    def test_oversized_request_blocked(self):
        with self.assertRaises(OperationBlocked):
            self.worker.submit(self.op, "unused", b"x"*65536, b"sig", "key", "v", "c")

    def test_completed_preflight_not_installation(self):
        self.submit()
        with patch("background_worker.preflight", return_value={
            "status": "AUTHENTICATED_PREFLIGHT_COMPLETE",
            "installation_authorized": False, "installation_performed": False,
            "host": {"fresh_prepare_eligible": True},
        }):
            result = self.worker.run(self.op)
        self.assertEqual(result["state"], "PREFLIGHT_COMPLETE")
        self.assertFalse(result["installation_performed"])
        self.assertEqual(self.store.get(self.op)["state"], "QUEUED")
        with self.assertRaises(OperationBlocked):
            self.worker.run(self.op)

    def test_failure_persisted(self):
        self.submit()
        with patch("background_worker.preflight", side_effect=ValueError("private fixture")):
            self.assertEqual(self.worker.run(self.op)["state"], "PREFLIGHT_FAILED")
        self.assertEqual(BackgroundPreflight(OperationStore(self.store.directory))
                         .status(self.op)["state"], "PREFLIGHT_FAILED")

    def test_interruption_requires_review(self):
        self.submit()
        with patch("background_worker.preflight", side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                self.worker.run(self.op)
        self.assertEqual(self.worker.reconcile(self.op)["state"], "REVIEW_REQUIRED")
        with self.assertRaises(OperationBlocked):
            self.worker.run(self.op)

    def test_active_worker_excludes_reconcile(self):
        self.submit()
        with Coordinator(self.store, []).execution_lock():
            with self.assertRaises(OperationBlocked):
                self.worker.reconcile(self.op)

    def test_invalid_result_rejected(self):
        self.submit()
        with patch("background_worker.preflight", return_value={"installation_authorized": True}):
            self.assertEqual(self.worker.run(self.op)["state"], "PREFLIGHT_FAILED")

    def test_root_rejected(self):
        self.submit()
        with patch("background_worker.os.geteuid", return_value=0):
            with self.assertRaises(OperationBlocked):
                self.worker.run(self.op)


if __name__ == "__main__":
    unittest.main(verbosity=2)
PY
python3 -B - <<'PY'
from pathlib import Path
p=Path("installer/agent/test_installer_preflight.py")
s=p.read_text()
marker='\n\nif __name__ == "__main__":'
assert s.count(marker)==1
extra='''

    def test_detached_real_preflight_after_launcher_exit(self):
        import time
        from background_worker import BackgroundPreflight
        worker = BackgroundPreflight(self.store)
        worker.submit(self.op, self.received, self.raw, self.sig,
                      self.key, "0.5.0~dev1", COMMIT)
        # A separate launcher exits immediately after spawning the worker.
        code = (
            "import sys;sys.path.insert(0,sys.argv[1]);"
            "from operation_store import OperationStore;"
            "from background_worker import BackgroundPreflight;"
            "BackgroundPreflight(OperationStore(sys.argv[2])).launch(sys.argv[3])"
        )
        subprocess.run(
            [sys.executable, "-I", "-B", "-c", code,
             str(ROOT / "agent"), str(self.store.directory), self.op],
            check=True, timeout=15,
        )
        deadline = time.monotonic() + 45
        while time.monotonic() < deadline:
            status = worker.status(self.op)
            if status["state"] not in {"QUEUED", "RUNNING"}:
                break
            time.sleep(0.1)
        self.assertEqual(status["state"], "PREFLIGHT_COMPLETE")
        self.assertFalse(status["host_ready"])
        self.assertFalse(status["installation_performed"])
        self.assertEqual(self.store.get(self.op)["state"], "QUEUED")
'''
p.write_text(s.replace(marker,extra+marker))
p=Path("installer/setup/test_all.sh")
s=p.read_text()
marker='echo "===== GIT VALIDATION ====="'
assert s.count(marker)==1
p.write_text(s.replace(marker,'echo "===== BACKGROUND PREFLIGHT ====="\npython3 -B installer/agent/test_background_worker.py\n\n'+marker))
PY
python3 -B installer/agent/test_background_worker.py
WORK="$(mktemp -d)"
trap 'rm -rf -- "$WORK"' EXIT
HOME="$WORK" bash installer/packaging/build_deb.sh
PACKAGE="$WORK/CloudStick-Builds/cloudstick-installer_0.5.0~dev1_all.deb"
python3 -B installer/packaging/verify_deb.py "$PACKAGE"
python3 -B installer/agent/test_installer_preflight.py "$PACKAGE"
CLOUDSTICK_REQUIRE_FULL=1 bash installer/setup/test_all.sh
python3 -B - <<'PY'
import json
from pathlib import Path
Path("docs/BACKGROUND-PREFLIGHT.json").write_text(json.dumps({
    "step":130, "baseline_commit":"33643905fef0f84b72b1182f940524b16e96bb28",
    "new_tests":9, "real_detached_preflight_after_launcher_exit":True,
    "installation_performed":False, "privileged_execution_enabled":False,
    "systemd_hosting_tested":False, "reboot_recovery_tested":False,
    "production_qualified":False
},indent=2)+"\n")
PY
cat >> installer/setup/PROGRESS.md <<'EOF'

## Step 130 - Independent background preflight

- Detached unprivileged worker executes actual authenticated package preflight.
- Durable job state independent of installation state.
- Real subprocess launcher-exit integration with actual package and signature.
- Eight state tests and one package integration test.
- Interrupted running jobs require review; no automatic repetition.
- No systemd hosting, actual privileged installation, reboot continuation,
  production trust or remote-device qualification yet.
- Caller-supplied trust and same-user database remain development only.
- Original console guards and application payload preserved.
- Working Pi untouched.
EOF
git add installer/agent/background_worker.py installer/agent/test_background_worker.py installer/agent/test_installer_preflight.py installer/setup/test_all.sh installer/setup/PROGRESS.md docs/BACKGROUND-PREFLIGHT.json
git diff --cached --check
git commit -m "Run authenticated installer preflight in detached worker with durable status"
git push
)
set +e
run_step >"$LOG" 2>&1
RESULT=$?
set -e
if [ "$RESULT" -eq 0 ]; then
    echo "STEP 130 COMPLETE"
    git log -1 --oneline
    echo "Working Pi: Untouched"
else
    echo "STEP 130 FAILED"
    tail -n 40 "$LOG"
fi
echo "Full log: $LOG"
exit "$RESULT"
