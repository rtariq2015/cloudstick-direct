#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$HOME/orca/workspaces/cloudstick-direct/unified-installer"
test "$(id -u)" != 0
test "$(git branch --show-current)" = rtariq2015/cloudstick-direct-manager
test "$(git rev-parse HEAD)" = e28cace2663cb6280888ccff9a631c3a0b3721b2
test -z "$(git status --porcelain)"
LOGDIR="$HOME/CloudStick-Development-Logs"
mkdir -p "$LOGDIR"
LOG="$LOGDIR/step-139-$(date +%Y%m%d-%H%M%S).log"
echo "STEP 139: Durable signed background job admission"
run_step() (
set -euo pipefail
cat > installer/agent/job_admission.py <<'PY'
"""Durable, single-use signed job admission; no installation execution.

Root deployment requires the fixed protected directory and trusted package
installation. The development constructor never confers root authorization.
"""
import hashlib
import os
import time
from pathlib import Path
from operation_store import OperationStore, OperationBlocked
from device_trust import load_device_policy
from trusted_request import verify_documents
from package_staging import PackageStaging

STATE = Path("/var/lib/cs-direct-trust-jobs")


class JobAdmission:
    def __init__(self, directory):
        self.store = OperationStore(directory)
        self.staging = PackageStaging(self.store.directory / "packages")
        with self.store.transaction() as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS admitted_jobs (
                    operation_id TEXT PRIMARY KEY,
                    nonce TEXT NOT NULL UNIQUE,
                    plan_digest TEXT NOT NULL,
                    release_sha256 TEXT NOT NULL,
                    release_size INTEGER NOT NULL,
                    expires INTEGER NOT NULL,
                    state TEXT NOT NULL
                )
            """)
            db.execute("""
                CREATE UNIQUE INDEX IF NOT EXISTS one_pending_admitted_job
                ON admitted_jobs ((1))
                WHERE state IN ('ADMITTED','REVIEW_REQUIRED')
            """)

    def admit(self, policy, operation_id, plan_text, approval_raw,
              approval_signature, release_raw, release_signature, source):
        # Verify signed documents independently of the user-owned queue.
        result = verify_documents(
            policy, plan_text, approval_raw, approval_signature,
            release_raw, release_signature, operation_id,
        )
        with self.store.transaction() as db:
            if db.execute(
                "SELECT 1 FROM admitted_jobs WHERE operation_id=? OR nonce=?",
                (operation_id, result["nonce"]),
            ).fetchone():
                raise OperationBlocked("Signed request already consumed")
            if db.execute(
                "SELECT 1 FROM admitted_jobs WHERE state IN "
                "('ADMITTED','REVIEW_REQUIRED')"
            ).fetchone():
                raise OperationBlocked("Existing admitted job requires review")
            if int(time.time()) >= result["expires"]:
                raise OperationBlocked("Approval expired")
            self.staging.stage(source, result["release_sha256"], result["release_size"])
            self.staging.verify_staged(result["release_sha256"], result["release_size"])
            if int(time.time()) >= result["expires"]:
                raise OperationBlocked("Approval expired during staging")
            db.execute(
                "INSERT INTO admitted_jobs VALUES (?, ?, ?, ?, ?, ?, 'ADMITTED')",
                (operation_id, result["nonce"], result["plan_digest"],
                 result["release_sha256"], result["release_size"], result["expires"]),
            )
        return self.status(operation_id)

    def status(self, operation_id):
        OperationStore.validate_id(operation_id)
        with self.store.transaction() as db:
            row = db.execute(
                "SELECT operation_id,plan_digest,release_sha256,state FROM "
                "admitted_jobs WHERE operation_id=?", (operation_id,)
            ).fetchone()
            if row is None:
                raise OperationBlocked("Unknown admitted job")
            return dict(row, installation_authorized=False,
                        installation_performed=False)

    def reconcile(self, operation_id):
        # No automatic execution after interruption. Preserve nonce forever.
        OperationStore.validate_id(operation_id)
        with self.store.transaction() as db:
            db.execute(
                "UPDATE admitted_jobs SET state='REVIEW_REQUIRED' "
                "WHERE operation_id=? AND state='ADMITTED'", (operation_id,)
            )
        return self.status(operation_id)


def open_protected_admission():
    # Not a privilege escalation mechanism. Only an existing root-owned,
    # independently provisioned directory is accepted. No directory creation
    # or permission changes to the host are performed here.
    if os.geteuid() != 0:
        raise OperationBlocked("Root-controlled admission required")
    import stat
    for path in (Path("/"), Path("/var"), Path("/var/lib"), STATE):
        info = path.lstat()
        if (not stat.S_ISDIR(info.st_mode) or info.st_uid != 0
                or info.st_mode & 0o022):
            raise OperationBlocked("Unprotected admission directory")
    if stat.S_IMODE(STATE.lstat().st_mode) != 0o700:
        raise OperationBlocked("Private admission directory required")
    return JobAdmission(STATE)


def admit_protected(operation_id, plan_text, approval_raw, approval_signature,
                    release_raw, release_signature, source):
    policy = load_device_policy()
    return open_protected_admission().admit(
        policy, operation_id, plan_text, approval_raw, approval_signature,
        release_raw, release_signature, source,
    )
PY
cat > installer/agent/test_job_admission.py <<'PY'
"""Exercise durable admission with actual disposable signed documents."""
import hashlib
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from installation_plan import InstallationPlan
from job_admission import JobAdmission, open_protected_admission
from operation_store import OperationBlocked
from test_trusted_request import SignedRequestTests


class AdmissionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        SignedRequestTests.setUpClass()
        cls.addClassCleanup(SignedRequestTests.doClassCleanups)

    def setUp(self):
        self.fixture = SignedRequestTests("test_valid_signed_request")
        self.fixture.setUp()
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source = self.root / "fixture.deb"
        self.source.write_bytes(b"disposable synthetic artifact")
        digest = hashlib.sha256(self.source.read_bytes()).hexdigest()
        self.fixture.plan = InstallationPlan(digest)
        self.fixture.release.update(sha256=digest, size=self.source.stat().st_size)
        self.fixture.approval.update(
            plan_digest=self.fixture.plan.digest(), release_sha256=digest
        )
        self.jobs = JobAdmission(self.root / "jobs")

    def admit(self):
        plan,a,s,r,t,op = self.fixture.arguments()
        return self.jobs.admit(self.fixture.policy,op,plan,a,s,r,t,self.source)

    def test_verified_admission(self):
        result = self.admit()
        self.assertEqual(result["state"],"ADMITTED")
        self.assertFalse(result["installation_authorized"])
        self.assertFalse(result["installation_performed"])

    def test_replay_rejected_after_reopen(self):
        self.admit()
        self.jobs = JobAdmission(self.root / "jobs")
        with self.assertRaises(OperationBlocked):
            self.admit()

    def test_duplicate_nonce_other_operation(self):
        self.admit()
        self.fixture.op = "e"*32
        self.fixture.approval["operation_id"] = self.fixture.op
        with self.assertRaises(OperationBlocked):
            self.admit()

    def test_other_job_requires_review(self):
        self.admit()
        self.fixture.op = "e"*32
        self.fixture.approval.update(operation_id=self.fixture.op,nonce="f"*32)
        with self.assertRaises(OperationBlocked):
            self.admit()

    def test_changed_artifact_rejected(self):
        self.source.write_bytes(b"x"*self.source.stat().st_size)
        with self.assertRaises(Exception):
            self.admit()
        with self.assertRaises(OperationBlocked):
            self.jobs.status(self.fixture.op)

    def test_expired_approval_rejected(self):
        self.fixture.approval.update(issued=int(time.time())-100,expires=int(time.time())-1)
        with self.assertRaises(RuntimeError):
            self.admit()

    def test_reconcile_preserves_consumed_nonce(self):
        self.admit()
        self.assertEqual(self.jobs.reconcile(self.fixture.op)["state"],"REVIEW_REQUIRED")
        with self.assertRaises(OperationBlocked):
            self.admit()

    def test_unknown_status_rejected(self):
        with self.assertRaises(OperationBlocked):
            self.jobs.status("f"*32)

    def test_nonroot_cannot_open_protected_store(self):
        with patch("job_admission.os.geteuid",return_value=1000):
            with self.assertRaises(OperationBlocked):
                open_protected_admission()


if __name__ == "__main__":
    unittest.main(verbosity=2)
PY
python3 -B - <<'PY'
from pathlib import Path
p=Path("installer/setup/test_all.sh")
s=p.read_text()
marker='echo "===== GIT VALIDATION ====="'
assert s.count(marker)==1
p.write_text(s.replace(marker,'echo "===== DURABLE SIGNED JOB ADMISSION ====="\npython3 -B installer/agent/test_job_admission.py\n\n'+marker))
PY
python3 -B installer/agent/test_job_admission.py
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
Path("docs/DURABLE-JOB-ADMISSION.json").write_text(json.dumps({
    "step":139,"baseline_commit":"e28cace2663cb6280888ccff9a631c3a0b3721b2",
    "new_tests":9,"durable_single_use_admission":True,
    "signed_package_custody_tested":True,
    "root_controlled_entrypoint_defined":True,
    "root_deployment_tested":False,"background_install_execution_enabled":False,
    "installation_performed":False,"production_qualified":False
},indent=2)+"\n")
PY
cat >> installer/setup/PROGRESS.md <<'EOF'

## Step 139 - Durable signed background job admission

- Independently validate signed request before admitting a job.
- Stage checksum-verified package in private custody.
- Atomically persist unique operation and nonce; reject concurrent jobs.
- Preserve consumed nonce and require review after interruption.
- Fixed protected root entry point; never create host trust directories.
- Nine local fixture tests, full regressions and package preflight.
- Admission only: privileged installation worker execution, root deployment,
  durable execution parameters and safe console/authentication integration
  remain pending. No Pi changes.
EOF
git add installer/agent/job_admission.py installer/agent/test_job_admission.py installer/setup/test_all.sh installer/setup/PROGRESS.md docs/DURABLE-JOB-ADMISSION.json
git diff --cached --check
git commit -m "Persist single-use signed installation admission and package custody"
if ! git push; then exit 75; fi
)
set +e
run_step >"$LOG" 2>&1
RESULT=$?
set -e
if [ "$RESULT" -eq 0 ]; then
    echo "STEP 139 COMPLETE"
    git log -1 --oneline
    echo "Working Pi: Untouched"
elif [ "$RESULT" -eq 75 ]; then
    echo "STEP 139 TESTS PASSED; PUSH PENDING"
    echo "Run git push when connectivity returns."
    git log -1 --oneline
else
    echo "STEP 139 FAILED"
    tail -n 40 "$LOG"
fi
echo "Full log: $LOG"
exit "$RESULT"
