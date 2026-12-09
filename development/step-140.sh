#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$HOME/orca/workspaces/cloudstick-direct/unified-installer"
test "$(id -u)" != 0
test "$(git branch --show-current)" = rtariq2015/cloudstick-direct-manager
test "$(git rev-parse HEAD)" = 2932c1b27c285b483b475d0851ced588223d01dc
test -z "$(git status --porcelain)"
LOGDIR="$HOME/CloudStick-Development-Logs"
mkdir -p "$LOGDIR"
LOG="$LOGDIR/step-140-$(date +%Y%m%d-%H%M%S).log"
echo "STEP 140: Durable background execution lifecycle"
run_step() (
set -euo pipefail
python3 -B - <<'PY'
from pathlib import Path
p=Path("installer/agent/job_admission.py")
s=p.read_text()
marker='''            db.execute("""
                CREATE UNIQUE INDEX IF NOT EXISTS one_pending_admitted_job'''
assert s.count(marker)==1
s=s.replace(marker,'''            db.execute("""
                CREATE TABLE IF NOT EXISTS admitted_requests (
                    operation_id TEXT PRIMARY KEY REFERENCES admitted_jobs(operation_id),
                    plan_text TEXT NOT NULL,
                    approval_raw BLOB NOT NULL,
                    approval_signature BLOB NOT NULL,
                    release_raw BLOB NOT NULL,
                    release_signature BLOB NOT NULL
                )
            """)
            db.execute("""
                CREATE UNIQUE INDEX IF NOT EXISTS one_pending_admitted_job''')
# Preserve old index, additionally enforce new running states.
marker='''    def admit(self, policy, operation_id, plan_text, approval_raw,'''
assert s.count(marker)==1
s=s.replace(marker,'''            db.execute("""
                CREATE UNIQUE INDEX IF NOT EXISTS one_live_execution_job
                ON admitted_jobs ((1))
                WHERE state IN ('ADMITTED','RUNNING','REVIEW_REQUIRED')
            """)

'''+marker)
s=s.replace('"('+"'ADMITTED','REVIEW_REQUIRED'"+')"','"('+"'ADMITTED','RUNNING','REVIEW_REQUIRED'"+')"')
marker='''        return self.status(operation_id)

    def status'''
assert s.count(marker)==1
s=s.replace(marker,'''            db.execute(
                "INSERT INTO admitted_requests VALUES (?, ?, ?, ?, ?, ?)",
                (operation_id, plan_text, approval_raw, approval_signature,
                 release_raw, release_signature),
            )
        return self.status(operation_id)

    def status''')
# Reconciliation must share the execution lock with the worker.
marker='''        with self.store.transaction() as db:
            db.execute(
                "UPDATE admitted_jobs SET state='REVIEW_REQUIRED' "
                "WHERE operation_id=? AND state='ADMITTED'", (operation_id,)
            )'''
assert s.count(marker)==1
s=s.replace(marker,'''        from coordinator import Coordinator
        with Coordinator(self.store, []).execution_lock():
            with self.store.transaction() as db:
                db.execute(
                    "UPDATE admitted_jobs SET state='REVIEW_REQUIRED' "
                    "WHERE operation_id=? AND state IN ('ADMITTED','RUNNING')",
                    (operation_id,),
                )''')
compile(s,str(p),"exec")
p.write_text(s)
PY
cat > installer/agent/admitted_worker.py <<'PY'
"""Unprivileged lifecycle qualification using a real durable job record.

No production installer callback is registered. Never execute as root.
A restart after RUNNING requires review, not automatic replay.
"""
import os
from pathlib import Path
from coordinator import Coordinator
from job_admission import JobAdmission
from operation_store import OperationStore, OperationBlocked
from trusted_request import verify_documents


class AdmittedWorker:
    def __init__(self, jobs):
        self.jobs = jobs
        self.store = jobs.store

    def run(self, operation_id, policy, verify_callback):
        if os.geteuid() == 0:
            raise OperationBlocked("Development worker cannot run as root")
        OperationStore.validate_id(operation_id)
        if not callable(verify_callback):
            raise OperationBlocked("Verification callback required")
        with Coordinator(self.store, []).execution_lock():
            with self.store.transaction() as db:
                job = db.execute(
                    "SELECT * FROM admitted_jobs WHERE operation_id=?",
                    (operation_id,),
                ).fetchone()
                request = db.execute(
                    "SELECT * FROM admitted_requests WHERE operation_id=?",
                    (operation_id,),
                ).fetchone()
                if job is None or job["state"] != "ADMITTED":
                    raise OperationBlocked("Job is not admitted")
                if request is None:
                    raise OperationBlocked("Legacy admission requires review")
                verified = verify_documents(
                    policy, request["plan_text"], request["approval_raw"],
                    request["approval_signature"], request["release_raw"],
                    request["release_signature"], operation_id,
                )
                for field in ("nonce","plan_digest","release_sha256",
                              "release_size","expires"):
                    if verified[field] != job[field]:
                        raise OperationBlocked("Stored job identity changed")
                self.jobs.staging.verify_staged(
                    job["release_sha256"], job["release_size"])
                package = self.jobs.staging.package_path(
                    job["release_sha256"], job["release_size"])
                db.execute(
                    "UPDATE admitted_jobs SET state='RUNNING' WHERE operation_id=?",
                    (operation_id,),
                )
            try:
                result = verify_callback(request["plan_text"], package)
                self.jobs.staging.verify_staged(
                    job["release_sha256"], job["release_size"])
                state = "DEVELOPMENT_VERIFIED" if result is True else "REVIEW_REQUIRED"
            except Exception:
                state = "REVIEW_REQUIRED"
            # BaseException deliberately leaves RUNNING, so the next worker
            # must reconcile rather than repeat an uncertain operation.
            with self.store.transaction() as db:
                changed = db.execute(
                    "UPDATE admitted_jobs SET state=? WHERE operation_id=? AND state='RUNNING'",
                    (state, operation_id),
                ).rowcount
                if changed != 1:
                    raise OperationBlocked("Worker state changed")
            return self.jobs.status(operation_id)

    def reconcile(self, operation_id):
        return self.jobs.reconcile(operation_id)
PY
cat > installer/agent/test_admitted_worker.py <<'PY'
"""Real signatures, persistent SQLite state and isolated fixture callbacks."""
import unittest
from unittest.mock import Mock, patch
from admitted_worker import AdmittedWorker
from job_admission import JobAdmission
from operation_store import OperationBlocked
from coordinator import Coordinator
import test_job_admission as fixtures


class WorkerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        fixtures.AdmissionTests.setUpClass()
        cls.addClassCleanup(fixtures.AdmissionTests.doClassCleanups)

    def setUp(self):
        self.fixture = fixtures.AdmissionTests("test_verified_admission")
        self.addCleanup(self.fixture.doCleanups)
        self.fixture.setUp()
        self.fixture.admit()
        self.op = self.fixture.fixture.op
        self.policy = self.fixture.fixture.policy
        self.jobs = self.fixture.jobs
        self.worker = AdmittedWorker(self.jobs)
        self.callback = Mock(return_value=True)

    def run_job(self):
        return self.worker.run(self.op,self.policy,self.callback)

    def test_durable_request_and_verified_lifecycle(self):
        self.worker = AdmittedWorker(JobAdmission(self.jobs.store.directory))
        result = self.run_job()
        self.assertEqual(result["state"],"DEVELOPMENT_VERIFIED")
        self.assertFalse(result["installation_performed"])
        plan,path = self.callback.call_args.args
        self.assertEqual(plan,self.fixture.fixture.plan.serialize())
        self.assertEqual(path.read_bytes(),self.fixture.source.read_bytes())

    def test_completed_job_never_repeats(self):
        self.run_job()
        with self.assertRaises(OperationBlocked):
            self.run_job()
        self.callback.assert_called_once()

    def test_failed_verification_requires_review(self):
        self.callback.return_value = False
        self.assertEqual(self.run_job()["state"],"REVIEW_REQUIRED")

    def test_interruption_reconciles_without_replay(self):
        self.callback.side_effect = KeyboardInterrupt()
        with self.assertRaises(KeyboardInterrupt):
            self.run_job()
        self.assertEqual(self.jobs.status(self.op)["state"],"RUNNING")
        self.worker = AdmittedWorker(JobAdmission(self.jobs.store.directory))
        self.assertEqual(self.worker.reconcile(self.op)["state"],"REVIEW_REQUIRED")
        with self.assertRaises(OperationBlocked):
            self.run_job()
        self.callback.assert_called_once()

    def test_active_worker_lock_blocks_reconciliation(self):
        with Coordinator(self.jobs.store,[]).execution_lock():
            with self.assertRaises(OperationBlocked):
                self.worker.reconcile(self.op)

    def test_corrupt_plan_rejected(self):
        with self.jobs.store.transaction() as db:
            db.execute("UPDATE admitted_requests SET plan_text='{}'")
        with self.assertRaises(RuntimeError):
            self.run_job()
        self.callback.assert_not_called()

    def test_corrupt_package_rejected(self):
        path=self.jobs.staging.package_path(
            self.fixture.fixture.plan.release_sha256,
            self.fixture.source.stat().st_size)
        path.chmod(0o600)
        path.write_bytes(b"changed")
        with self.assertRaises(Exception):
            self.run_job()
        self.callback.assert_not_called()

    def test_root_execution_blocked(self):
        with patch("admitted_worker.os.geteuid",return_value=0):
            with self.assertRaises(OperationBlocked):
                self.run_job()

    def test_missing_legacy_request_blocked(self):
        with self.jobs.store.transaction() as db:
            db.execute("DELETE FROM admitted_requests")
        with self.assertRaises(OperationBlocked):
            self.run_job()

    def test_running_job_blocks_new_admission(self):
        self.callback.side_effect = KeyboardInterrupt()
        with self.assertRaises(KeyboardInterrupt):
            self.run_job()
        f=self.fixture.fixture
        f.op="e"*32
        f.approval.update(operation_id=f.op,nonce="f"*32)
        with self.assertRaises(OperationBlocked):
            self.fixture.admit()


if __name__ == "__main__":
    unittest.main(verbosity=2)
PY
python3 -B - <<'PY'
from pathlib import Path
p=Path("installer/setup/test_all.sh")
s=p.read_text()
marker='echo "===== GIT VALIDATION ====="'
assert s.count(marker)==1
p.write_text(s.replace(marker,'echo "===== DURABLE BACKGROUND LIFECYCLE ====="\npython3 -B installer/agent/test_admitted_worker.py\n\n'+marker))
PY
python3 -B installer/agent/test_admitted_worker.py
CLOUDSTICK_REQUIRE_FULL=1 bash installer/setup/test_all.sh
WORK="$(mktemp -d)"
trap 'rm -rf -- "$WORK"' EXIT
HOME="$WORK" bash installer/packaging/build_deb.sh
PACKAGE="$WORK/CloudStick-Builds/cloudstick-installer_0.5.0~dev1_all.deb"
python3 -B installer/packaging/verify_deb.py "$PACKAGE"
python3 -B installer/agent/test_installer_preflight.py "$PACKAGE"
python3 -B - <<'PY'
import json
from pathlib import Path
Path("docs/BACKGROUND-LIFECYCLE.json").write_text(json.dumps({
    "step":140,"baseline_commit":"2932c1b27c285b483b475d0851ced588223d01dc",
    "new_tests":10,"durable_signed_parameters":True,
    "execution_lifecycle_fixture_tested":True,
    "interruption_reconciled_without_replay":True,
    "actual_reboot_tested":False,"production_executor_connected":False,
    "installation_performed":False,"production_qualified":False
},indent=2)+"\n")
PY
cat >> installer/setup/PROGRESS.md <<'EOF'

## Step 140 - Durable background execution lifecycle

- Persist exact signed request documents atomically with admitted job.
- Reverify signatures, policy, expiration and staged package before starting.
- Persistent RUNNING state; exclusive worker lock; interrupted jobs require review.
- Ten local lifecycle tests with real signatures and disposable package fixtures.
- Development callback only, explicitly unprivileged; no production executor.
- Actual systemd install service, remote privileged execution and reboot recovery
  remain unqualified. No Pi changes.
EOF
git add installer/agent/job_admission.py installer/agent/admitted_worker.py installer/agent/test_admitted_worker.py installer/setup/test_all.sh installer/setup/PROGRESS.md docs/BACKGROUND-LIFECYCLE.json
git diff --cached --check
git commit -m "Persist signed job parameters and reconcile interrupted worker lifecycle"
if ! git push; then exit 75; fi
)
set +e
run_step >"$LOG" 2>&1
RESULT=$?
set -e
if [ "$RESULT" -eq 0 ]; then
    echo "STEP 140 COMPLETE"
    git log -1 --oneline
    echo "Working Pi: Untouched"
elif [ "$RESULT" -eq 75 ]; then
    echo "STEP 140 TESTS PASSED; PUSH PENDING"
    echo "Run git push when connectivity returns."
    git log -1 --oneline
else
    echo "STEP 140 FAILED"
    tail -n 40 "$LOG"
fi
echo "Full log: $LOG"
exit "$RESULT"
