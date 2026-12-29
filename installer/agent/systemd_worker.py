"""Fixed-location system service entry point for read-only preflight.

This development unit is packaged as an inert reference, not enabled or
registered with systemd. A production trust policy and root-controlled
bootstrap are prerequisites. Never performs an installation.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from operation_store import OperationStore, OperationBlocked
from background_worker import BackgroundPreflight

STATE = Path("/var/lib/cs-direct-agent/operations")
APP = Path("/usr/lib/cloudstick-installer/agent/systemd_worker.py")


def dispatch(worker, operation_id, *, trust_policy=None):
    """Reconcile interrupted jobs, never repeat completed or failed jobs."""
    worker.store.validate_id(operation_id)
    result = worker.status(operation_id)
    if result["state"] == "RUNNING":
        # The existing lock prevents reconciling a live worker.
        return worker.reconcile(operation_id)
    if result["state"] == "QUEUED":
        return worker.run(operation_id, trust_policy=trust_policy)
    return result


def main():
    if len(sys.argv) != 2 or os.geteuid() == 0:
        return 2
    try:
        OperationStore.validate_id(sys.argv[1])
        if Path(__file__).resolve() != APP or not STATE.is_dir():
            return 2
        worker = BackgroundPreflight(OperationStore(STATE))
        from device_trust import load_device_policy
        result = dispatch(worker, sys.argv[1], trust_policy=load_device_policy())
        return 0 if result["state"] == "PREFLIGHT_COMPLETE" else 1
    except Exception:
        return 1


if __name__ == "__main__":
    sys.exit(main())
