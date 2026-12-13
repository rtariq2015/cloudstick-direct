"""Synthetic continuation tests; no production installation handlers."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock
from continuation import continue_reviewed
from coordinator import Coordinator, ComponentHandler
from diagnostics import ComponentFailure
from installation_plan import InstallationPlan, PlanStore
from operation_store import OperationStore, OperationBlocked
from recovery_engine import RecoveryEngine, RecoveryHandler


class ContinuationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.store = OperationStore(Path(self.temp.name) / "ops")
        self.op = self.store.create("INSTALL", "CORE")
        self.plan = InstallationPlan("a"*64)
        PlanStore(self.store).bind(self.op, self.plan)
        self.execute = {name: Mock() for name in self.plan.components()}
        self.verify = {name: Mock(return_value=True) for name in self.plan.components()}
        self.execute["BOOT"].side_effect = ComponentFailure("SERVICE_UNAVAILABLE")
        self.coordinator = Coordinator(self.store, [
            ComponentHandler(name, self.execute[name], self.verify[name])
            for name in self.plan.components()
        ])
        self.coordinator.run(self.op, self.plan.components())
        self.repair = Mock()
        self.engine = RecoveryEngine(self.coordinator, [
            RecoveryHandler("BOOT", "SERVICE_UNAVAILABLE", lambda: True,
                            self.repair, lambda: True),
            RecoveryHandler("USB", "SERVICE_UNAVAILABLE", lambda: True,
                            self.repair, lambda: True),
        ])

    def resume(self, approved=True, digest=None):
        return continue_reviewed(self.coordinator, self.op,
                                 expected_plan_digest=digest or self.plan.digest(),
                                 approved=approved)

    def test_verified_repair_continues_only_remaining(self):
        self.engine.recover(self.op)
        result = self.resume()
        self.assertEqual(result["state"], "COMPLETED")
        self.assertEqual(result["retries"], 1)
        for callback in self.execute.values():
            callback.assert_called_once()
        self.assertGreaterEqual(self.verify["DEPENDENCIES"].call_count, 2)
        self.verify["BOOT"].assert_called_once()

    def test_explicit_review_required(self):
        self.engine.recover(self.op)
        with self.assertRaises(OperationBlocked):
            self.resume(approved=False)
        self.execute["USB"].assert_not_called()

    def test_unrepaired_failure_blocked(self):
        with self.assertRaises(OperationBlocked):
            self.resume()

    def test_stale_completed_stage_blocks(self):
        self.engine.recover(self.op)
        self.verify["DEPENDENCIES"].return_value = False
        with self.assertRaises(OperationBlocked):
            self.resume()
        self.execute["USB"].assert_not_called()

    def test_repaired_stage_must_verify(self):
        self.engine.recover(self.op)
        self.verify["BOOT"].return_value = False
        with self.assertRaises(OperationBlocked):
            self.resume()

    def test_wrong_plan_digest_blocked(self):
        self.engine.recover(self.op)
        with self.assertRaises(OperationBlocked):
            self.resume(digest="b"*64)

    def test_reopen_and_continue(self):
        self.engine.recover(self.op)
        self.coordinator = Coordinator(OperationStore(self.store.directory),
                                       list(self.coordinator.handlers.values()))
        self.assertEqual(self.resume()["state"], "COMPLETED")
        with self.assertRaises(OperationBlocked):
            self.resume()

    def test_second_incident_preserves_total_retry_budget(self):
        self.engine.recover(self.op)
        self.execute["USB"].side_effect = ComponentFailure("SERVICE_UNAVAILABLE")
        self.assertEqual(self.resume()["state"], "RECOVERY_REQUIRED")
        self.assertEqual(self.engine.recover(self.op)["status"], "REPAIR_VERIFIED")
        self.assertEqual(self.resume()["state"], "COMPLETED")
        self.assertEqual(self.store.get(self.op)["retries"], 2)
        self.repair.assert_called()
        self.assertEqual(self.repair.call_count, 2)

    def test_generic_transition_still_blocked(self):
        self.engine.recover(self.op)
        with self.assertRaises(OperationBlocked):
            self.store.transition(self.op, "RUNNING")

    def test_interrupted_repair_blocked(self):
        self.store.reserve_retry(self.op)
        self.store.record_recovery(self.op, "BOOT", "REPAIR_STARTED")
        with self.assertRaises(OperationBlocked):
            self.resume()


if __name__ == "__main__":
    unittest.main(verbosity=2)
