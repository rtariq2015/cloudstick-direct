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
