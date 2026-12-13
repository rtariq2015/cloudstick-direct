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
