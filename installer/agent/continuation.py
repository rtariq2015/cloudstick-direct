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
