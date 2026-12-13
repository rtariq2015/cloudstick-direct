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
                CREATE UNIQUE INDEX IF NOT EXISTS one_pending_admitted_job
                ON admitted_jobs ((1))
                WHERE state IN ('ADMITTED','REVIEW_REQUIRED')
            """)

            db.execute("""
                CREATE UNIQUE INDEX IF NOT EXISTS one_live_execution_job
                ON admitted_jobs ((1))
                WHERE state IN ('ADMITTED','RUNNING','REVIEW_REQUIRED')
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
                "('ADMITTED','RUNNING','REVIEW_REQUIRED')"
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
            db.execute(
                "INSERT INTO admitted_requests VALUES (?, ?, ?, ?, ?, ?)",
                (operation_id, plan_text, approval_raw, approval_signature,
                 release_raw, release_signature),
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
        from coordinator import Coordinator
        with Coordinator(self.store, []).execution_lock():
            with self.store.transaction() as db:
                db.execute(
                    "UPDATE admitted_jobs SET state='REVIEW_REQUIRED' "
                    "WHERE operation_id=? AND state IN ('ADMITTED','RUNNING')",
                    (operation_id,),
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
