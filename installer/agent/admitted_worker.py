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
