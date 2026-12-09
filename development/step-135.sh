#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$HOME/orca/workspaces/cloudstick-direct/unified-installer"
test "$(id -u)" != 0
test "$(git branch --show-current)" = rtariq2015/cloudstick-direct-manager
test "$(git rev-parse HEAD)" = 0608c2c303205dd827a51311c4a71d65f35c3fe7
test -z "$(git status --porcelain)"
LOGDIR="$HOME/CloudStick-Development-Logs"
mkdir -p "$LOGDIR"
LOG="$LOGDIR/step-135-$(date +%Y%m%d-%H%M%S).log"
echo "STEP 135: Verified recovery continuation"
run_step() (
set -euo pipefail
# Keep ordinary state transitions closed. Recovery has a dedicated,
# guarded development-only transition, using the same execution lock.
python3 -B - <<'PY'
from pathlib import Path
p=Path("installer/agent/coordinator.py")
s=p.read_text()
marker='            for component in plan:\n'
assert s.count(marker)==1
prefix,body=s.split(marker)
# Extract existing execution loop into a shared locked implementation.
body=marker+body
body="".join(line[4:] if line.startswith("    ") else line for line in body.splitlines(keepends=True))
s=prefix+'''            return self._run_remaining(operation_id, plan)

    def _run_remaining(self, operation_id, plan):
        """Internal execution loop; caller must hold execution_lock."""
'''+body
compile(s,str(p),"exec")
p.write_text(s)
p=Path("installer/agent/operation_store.py")
s=p.read_text()
marker='    "REPAIR_FAILED",\n} | DIAGNOSTIC_EVENTS'
assert s.count(marker)==1
p.write_text(s.replace(marker,'    "REPAIR_FAILED",\n    "RECOVERY_CONTINUED",\n} | DIAGNOSTIC_EVENTS'))
PY
cat > installer/agent/continuation.py <<'PY'
"""Explicitly reviewed continuation of development component handlers.

A verified repair is not proof that a failed installation stage completed.
Recheck every completed stage and the repaired stage before moving forward.
No production handlers, remote authorization, or privilege are provided.
"""
import os

from installation_plan import PlanStore, InstallationPlan
from operation_store import OperationBlocked, timestamp


def reviewed_prefix(events, components):
    """Validate stage history and the latest repaired failure.

    Only exact ordered prefixes and a verified repair of the current failed
    stage qualify. Interrupted stages with no verified repair remain blocked.
    """
    verified = []
    pending = None
    failure = None
    repair_started = False
    repaired = False
    for event in events:
        code, component = event["code"], event["component"]
        if code == "STAGE_STARTED":
            if pending is not None or len(verified) >= len(components):
                raise OperationBlocked("Inconsistent stage history")
            if component != components[len(verified)]:
                raise OperationBlocked("Unexpected stage order")
            pending = component
            failure = None
            repair_started = repaired = False
        elif code == "STAGE_FAILED":
            if pending != component or failure is not None:
                raise OperationBlocked("Inconsistent failed stage")
            failure = component
        elif code == "RETRY_RESERVED" and failure is not None:
            repair_started = repaired = False
        elif code == "REPAIR_STARTED":
            if component != failure or repaired:
                raise OperationBlocked("Unexpected repair stage")
            repair_started = True
        elif code == "REPAIR_FAILED":
            if component != failure or not repair_started:
                raise OperationBlocked("Unexpected failed repair")
            repair_started = repaired = False
        elif code == "REPAIR_VERIFIED":
            if component != failure or not repair_started:
                raise OperationBlocked("Unexpected verified repair")
            repaired = True
        elif code == "STAGE_VERIFIED":
            if pending != component or (failure is not None and not repaired):
                raise OperationBlocked("Unverified stage completion")
            verified.append(component)
            pending = failure = None
            repair_started = repaired = False
    if pending is None or failure != pending or not repaired:
        raise OperationBlocked("Current failed stage lacks verified repair")
    return tuple(verified) + (pending,)


def continue_reviewed(coordinator, operation_id, *, expected_plan_digest,
                      approved):
    if os.geteuid() == 0 or approved is not True:
        raise OperationBlocked("Explicit unprivileged development review required")
    store = coordinator.store
    plans = PlanStore(store)
    with coordinator.execution_lock():
        record = store.get(operation_id)
        if (record["kind"], record["component"], record["state"]) != (
            "INSTALL", "CORE", "RECOVERY_REQUIRED"
        ):
            raise OperationBlocked("Core recovery required")
        plan = plans.load(operation_id)
        if plan.digest() != expected_plan_digest:
            raise OperationBlocked("Reviewed plan changed")
        components = coordinator.validate_plan(plan.components())
        events = store.history(operation_id)
        prefix = reviewed_prefix(events, components)

        # Verifiers must be read-only. Do not reexecute even the repaired stage.
        for name in prefix:
            try:
                ready = coordinator.handlers[name].verify() is True
            except Exception:
                ready = False
            if not ready:
                raise OperationBlocked("Stage re-verification failed")

        # Compare exact history and persisted plan inside the same transaction.
        # Ordinary transition() remains unable to resume recovery directly.
        with store.transaction() as db:
            current = store.read(db, operation_id)
            rows = [dict(row) for row in db.execute(
                "SELECT * FROM events WHERE operation_id=? ORDER BY sequence",
                (operation_id,),
            )]
            row = db.execute(
                "SELECT plan,digest FROM installation_plans WHERE operation_id=?",
                (operation_id,),
            ).fetchone()
            if (current != record or rows != events or row is None
                    or row["plan"] != plan.serialize()
                    or row["digest"] != plan.digest()):
                raise OperationBlocked("Recovery state changed")
            db.execute("UPDATE operations SET state='RUNNING', updated=? WHERE id=?",
                       (timestamp(), operation_id))
            store.event(db, operation_id, "CORE", "RECOVERY_CONTINUED")
            store.event(db, operation_id, prefix[-1], "STAGE_VERIFIED")

        # Crash after transition remains RUNNING and must be reviewed.
        # Retry budget remains unchanged across continuation.
        return coordinator._run_remaining(operation_id, components[len(prefix):])
PY
# Scope existing recovery success / interruption decisions to the latest
# failure, rather than permanently blocking repair after an earlier success.
python3 -B - <<'PY'
from pathlib import Path
p=Path("installer/agent/recovery_engine.py")
s=p.read_text()
marker='''            if any(
                event["code"]
                == "REPAIR_VERIFIED"
                for event in events
            ):'''
assert s.count(marker)==1
s=s.replace(marker,'''            failure_index = max(
                (index for index, event in enumerate(events)
                 if event["code"].startswith("DIAGNOSTIC_")),
                default=-1,
            )
            current_events = events[failure_index + 1:]

            if any(
                event["code"]
                == "REPAIR_VERIFIED"
                for event in current_events
            ):''')
marker='''                for event in events
                if event["code"] in {'''
assert s.count(marker)==1
s=s.replace(marker,'''                for event in current_events
                if event["code"] in {''')
p.write_text(s)
PY
cat > installer/agent/test_continuation.py <<'PY'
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
PY
python3 -B - <<'PY'
from pathlib import Path
p=Path("installer/setup/test_all.sh")
s=p.read_text()
marker='echo "===== GIT VALIDATION ====="'
assert s.count(marker)==1
p.write_text(s.replace(marker,'echo "===== REVIEWED RECOVERY CONTINUATION ====="\npython3 -B installer/agent/test_continuation.py\n\n'+marker))
PY
python3 -B installer/agent/test_continuation.py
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
Path("docs/RECOVERY-CONTINUATION.json").write_text(json.dumps({
    "step":135,"baseline_commit":"0608c2c303205dd827a51311c4a71d65f35c3fe7",
    "new_tests":10,"reviewed_continuation_synthetic_handlers":True,
    "completed_stages_reverified":True,"retry_budget_preserved":True,
    "generic_recovery_transition_blocked":True,
    "actual_power_loss_qualified":False,"production_handlers_connected":False,
    "installation_performed":False,"production_qualified":False
},indent=2)+"\n")
PY
cat >> installer/setup/PROGRESS.md <<'EOF'

## Step 135 - Explicitly reviewed recovery continuation

- Reuse the coordinator execution loop for remaining stages.
- Verify ordered stage history and current repaired failure.
- Reverify all completed stages and the repaired stage before continuing.
- Atomic guarded transition, unchanged two-attempt operation budget.
- Ordinary recovery-to-running transition remains prohibited.
- Latest-failure recovery scope prevents stale repair success from blocking
  later incidents.
- Ten synthetic-handler tests, full regression and actual package preflight.
- No production handlers, automatic authorization or real power-loss testing.
- H5.2 addressed at development coordinator level; actual local checkpoint
  recovery and privileged integration remain open.
- Working Pi untouched.
EOF
git add installer/agent/coordinator.py installer/agent/operation_store.py installer/agent/recovery_engine.py installer/agent/continuation.py installer/agent/test_continuation.py installer/setup/test_all.sh installer/setup/PROGRESS.md docs/RECOVERY-CONTINUATION.json
git diff --cached --check
git commit -m "Continue reviewed repaired operations without repeating verified stages"
if ! git push; then exit 75; fi
)
set +e
run_step >"$LOG" 2>&1
RESULT=$?
set -e
if [ "$RESULT" -eq 0 ]; then
    echo "STEP 135 COMPLETE"
    git log -1 --oneline
    echo "Working Pi: Untouched"
elif [ "$RESULT" -eq 75 ]; then
    echo "STEP 135 TESTS PASSED; PUSH PENDING"
    echo "Run git push when connectivity returns."
    git log -1 --oneline
else
    echo "STEP 135 FAILED"
    tail -n 40 "$LOG"
fi
echo "Full log: $LOG"
exit "$RESULT"
