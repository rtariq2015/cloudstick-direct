#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$HOME/orca/workspaces/cloudstick-direct/unified-installer"
test "$(id -u)" != 0
test "$(git branch --show-current)" = rtariq2015/cloudstick-direct-manager
test "$(git rev-parse HEAD)" = ce73105ff1e9232b4002e82aa41e779aceb22149
test -z "$(git status --porcelain)"
LOGDIR="$HOME/CloudStick-Development-Logs"
mkdir -p "$LOGDIR"
LOG="$LOGDIR/step-131-$(date +%Y%m%d-%H%M%S).log"
echo "STEP 131: Systemd preflight worker integration"
run_step() (
set -euo pipefail
mkdir -p installer/packaging/systemd
cat > installer/packaging/systemd/cloudstick-preflight@.service <<'UNIT'
[Unit]
Description=CloudStick authenticated preflight development job %i
ConditionPathIsDirectory=/var/lib/cs-direct-agent/operations

[Service]
Type=oneshot
User=pi
Group=pi
UMask=0077
ExecStart=/usr/bin/python3 -I -B /usr/lib/cloudstick-installer/agent/systemd_worker.py %i
TimeoutStartSec=600
TimeoutStopSec=20
KillMode=control-group
Restart=no
NoNewPrivileges=yes
PrivateTmp=yes
ProtectSystem=strict
ProtectHome=read-only
ReadWritePaths=/var/lib/cs-direct-agent/operations
CapabilityBoundingSet=
AmbientCapabilities=
RestrictSUIDSGID=yes
StandardInput=null
StandardOutput=null
StandardError=null
UNIT

cat > installer/agent/systemd_worker.py <<'PY'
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


def dispatch(worker, operation_id):
    """Reconcile interrupted jobs, never repeat completed or failed jobs."""
    worker.store.validate_id(operation_id)
    result = worker.status(operation_id)
    if result["state"] == "RUNNING":
        # The existing lock prevents reconciling a live worker.
        return worker.reconcile(operation_id)
    if result["state"] == "QUEUED":
        return worker.run(operation_id)
    return result


def main():
    if len(sys.argv) != 2 or os.geteuid() == 0:
        return 2
    try:
        OperationStore.validate_id(sys.argv[1])
        if Path(__file__).resolve() != APP or not STATE.is_dir():
            return 2
        worker = BackgroundPreflight(OperationStore(STATE))
        result = dispatch(worker, sys.argv[1])
        return 0 if result["state"] == "PREFLIGHT_COMPLETE" else 1
    except Exception:
        return 1


if __name__ == "__main__":
    sys.exit(main())
PY
cat > installer/agent/test_systemd_worker.py <<'PY'
"""Service-dispatch behavior and actual systemd unit syntax checks."""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import systemd_worker
from background_worker import BackgroundPreflight
from coordinator import Coordinator
from operation_store import OperationStore, OperationBlocked

ROOT = Path(__file__).resolve().parents[1]
UNIT = ROOT / "packaging/systemd/cloudstick-preflight@.service"


class WorkerServiceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.store = OperationStore(Path(self.temp.name) / "ops")
        self.op = self.store.create("INSTALL", "CORE")
        self.worker = BackgroundPreflight(self.store)
        self.worker.submit(self.op, "unused.deb", b"manifest", b"signature",
                           "fixture", "0.5.0~dev1", "a"*40)

    def ready(self):
        return {"status": "AUTHENTICATED_PREFLIGHT_COMPLETE",
                "installation_authorized": False, "installation_performed": False,
                "host": {"fresh_prepare_eligible": False}}

    def test_queued_dispatch_and_completed_reentry(self):
        with patch("background_worker.preflight", return_value=self.ready()) as probe:
            self.assertEqual(systemd_worker.dispatch(self.worker, self.op)["state"],
                             "PREFLIGHT_COMPLETE")
            self.assertEqual(systemd_worker.dispatch(self.worker, self.op)["state"],
                             "PREFLIGHT_COMPLETE")
            self.assertEqual(probe.call_count, 1)
        self.assertEqual(self.store.get(self.op)["state"], "QUEUED")

    def test_interrupted_dispatch_not_repeated(self):
        with patch("background_worker.preflight", side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                self.worker.run(self.op)
        reopened = BackgroundPreflight(OperationStore(self.store.directory))
        with patch("background_worker.preflight") as probe:
            self.assertEqual(systemd_worker.dispatch(reopened, self.op)["state"],
                             "REVIEW_REQUIRED")
            self.assertEqual(systemd_worker.dispatch(reopened, self.op)["state"],
                             "REVIEW_REQUIRED")
            probe.assert_not_called()

    def test_live_worker_not_reconciled(self):
        with patch("background_worker.preflight", side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                self.worker.run(self.op)
        with Coordinator(self.store, []).execution_lock():
            with self.assertRaises(OperationBlocked):
                systemd_worker.dispatch(self.worker, self.op)
        self.assertEqual(self.worker.status(self.op)["state"], "RUNNING")

    def test_failed_dispatch_not_repeated(self):
        with patch("background_worker.preflight", side_effect=ValueError("fixture")) as probe:
            for _ in range(2):
                self.assertEqual(systemd_worker.dispatch(self.worker, self.op)["state"],
                                 "PREFLIGHT_FAILED")
            self.assertEqual(probe.call_count, 1)

    def test_invalid_instance(self):
        with self.assertRaises(OperationBlocked):
            systemd_worker.dispatch(self.worker, "../bad")

    def test_development_cli_cannot_launch_service(self):
        result = subprocess.run(
            ["/usr/bin/python3", "-I", "-B", str(Path(systemd_worker.__file__)), self.op],
            capture_output=True, timeout=15,
        )
        self.assertEqual(result.returncode, 2)

    def test_unit_syntax_and_restrictions(self):
        text = UNIT.read_text()
        for line in (
            "User=pi", "Group=pi", "Restart=no", "KillMode=control-group",
            "NoNewPrivileges=yes", "ProtectSystem=strict", "ProtectHome=read-only",
            "ReadWritePaths=/var/lib/cs-direct-agent/operations",
            "CapabilityBoundingSet=", "StandardInput=null", "TimeoutStartSec=600",
        ):
            self.assertIn(line + "\n", text)
        self.assertNotIn("[Install]", text)
        self.assertNotIn("ExecStartPre=", text)
        self.assertNotIn("ExecStop=", text)
        # Verify syntax against real systemd-analyze, with the fixed packaged
        # Python path replaced only by its existing source counterpart.
        fixture = Path(self.temp.name) / "cloudstick-preflight@.service"
        fixture.write_text(text)
        result = subprocess.run(
            ["/usr/bin/systemd-analyze", "verify", str(fixture)],
            capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)
PY

python3 -B - <<'PY'
from pathlib import Path
p=Path("installer/setup/test_all.sh")
s=p.read_text()
marker='echo "===== GIT VALIDATION ====="'
assert s.count(marker)==1
p.write_text(s.replace(marker,'echo "===== SYSTEMD PREFLIGHT DISPATCH ====="\npython3 -B installer/agent/test_systemd_worker.py\n\n'+marker))
p=Path("installer/packaging/build_deb.sh")
s=p.read_text()
marker='echo "===== PACKAGE METADATA ====="'
assert s.count(marker)==1
p.write_text(s.replace(marker,'''# Inert service reference: do not install into systemd's search path.
mkdir -p "$APP/systemd-reference"
cp installer/packaging/systemd/cloudstick-preflight@.service "$APP/systemd-reference/"
 
'''.replace(" \n","\n")+marker))
p=Path("installer/packaging/verify_deb.py")
s=p.read_text()
marker='        launcher = ('
assert s.count(marker)==1
p.write_text(s.replace(marker,'''        unit = "cloudstick-preflight@.service"
        require(
            digest(app / "systemd-reference" / unit)
            == digest(ROOT / "installer/packaging/systemd" / unit),
            "Systemd reference mismatch",
        )
        for directory in ("etc/systemd/system", "lib/systemd/system",
                          "usr/lib/systemd/system"):
            require(not (extracted / directory).exists(),
                    "Unexpected active systemd installation path")

'''+marker))
PY
python3 -B installer/agent/test_systemd_worker.py
WORK="$(mktemp -d)"
trap 'rm -rf -- "$WORK"' EXIT
HOME="$WORK" bash installer/packaging/build_deb.sh
PACKAGE="$WORK/CloudStick-Builds/cloudstick-installer_0.5.0~dev1_all.deb"
python3 -B installer/packaging/verify_deb.py "$PACKAGE"
python3 -B installer/agent/test_installer_preflight.py "$PACKAGE"
CLOUDSTICK_REQUIRE_FULL=1 bash installer/setup/test_all.sh
python3 -B - <<'PY'
import json
from pathlib import Path
Path("docs/SYSTEMD-PREFLIGHT.json").write_text(json.dumps({
    "step":131, "baseline_commit":"ce73105ff1e9232b4002e82aa41e779aceb22149",
    "new_tests":7, "systemd_analyze_verify":True,
    "inert_unit_packaged_and_verified":True,
    "persistent_dispatch_and_interruption_review_tested":True,
    "live_systemd_service_started":False, "reboot_tested":False,
    "installation_performed":False, "production_qualified":False
},indent=2)+"\n")
PY
cat >> installer/setup/PROGRESS.md <<'EOF'

## Step 131 - Systemd preflight worker reference

- Fixed unprivileged service entry point and hardened oneshot template.
- Persistent dispatch reconciles interrupted work without automatic reexecution.
- Seven tests, including real systemd-analyze syntax validation.
- Unit packaged only as an inert reference, not in a systemd search path.
- No services registered, enabled, started, or installed.
- Root-controlled state bootstrap, production trust, actual service sandbox
  runtime qualification, remote start/status transport, privileged installation
  and reboot continuation remain pending.
- Original payload and working Raspberry Pi unchanged.
EOF
git add installer/agent/systemd_worker.py installer/agent/test_systemd_worker.py installer/packaging/systemd/cloudstick-preflight@.service installer/packaging/build_deb.sh installer/packaging/verify_deb.py installer/setup/test_all.sh installer/setup/PROGRESS.md docs/SYSTEMD-PREFLIGHT.json
git diff --cached --check
git commit -m "Package protected systemd preflight reference and persistent dispatch"
git push
)
set +e
run_step >"$LOG" 2>&1
RESULT=$?
set -e
if [ "$RESULT" -eq 0 ]; then
    echo "STEP 131 COMPLETE"
    git log -1 --oneline
    echo "Working Pi: Untouched"
else
    echo "STEP 131 FAILED"
    tail -n 40 "$LOG"
fi
echo "Full log: $LOG"
exit "$RESULT"
