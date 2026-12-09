#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$HOME/orca/workspaces/cloudstick-direct/unified-installer"
test "$(id -u)" != 0
test "$(git branch --show-current)" = rtariq2015/cloudstick-direct-manager
test "$(git rev-parse HEAD)" = ba469824db34f397070047bcac645151df6059ab
test -z "$(git status --porcelain)"
LOGDIR="$HOME/CloudStick-Development-Logs"
mkdir -p "$LOGDIR"
LOG="$LOGDIR/step-132-$(date +%Y%m%d-%H%M%S).log"
echo "STEP 132: Original installation sequence integration"
run_step() (
set -euo pipefail
# Reuse the original sequence and checkpoint implementation, without
# creating a new installation engine or weakening its console guard.
python3 -B - <<'PY'
from pathlib import Path
p=Path("installer/setup/local_install.py")
s=p.read_text()
old='''    stages = (
        ("dependencies", dependency_step),
        ("tailscale", tailscale_step),
        ("prepare", lambda: prepare_step(folder)),
        ("commission", commission_step),
    )'''
assert s.count(old)==1
s=s.replace(old,'''    stages = installation_stages(
        folder, dependency_step, tailscale_step,
        prepare_step, commission_step,
    )''')
marker='def run_checkpointed_sequence('
assert s.count(marker)==1
s=s.replace(marker,'''def installation_stages(
    folder, dependency_step, tailscale_step,
    prepare_step, commission_step,
):
    # Tailscale client availability is currently a core prerequisite
    # of the recovered provisioner, even when public access is disabled.
    # Do not confuse client installation with account login or Funnel.
    build_command("prepare", folder=folder)
    return (
        ("dependencies", dependency_step),
        ("tailscale", tailscale_step),
        ("prepare", lambda: prepare_step(folder)),
        ("commission", commission_step),
    )


'''+marker)
compile(s,str(p),"exec")
p.write_text(s)
PY

cat > installer/agent/original_sequence.py <<'PY'
"""Read-only mapping to the original installer, not a privilege grant.

The actual local installer still owns execution, checkpoints, console consent,
USB detachment and host checks. Unsupported remote settings are disclosed
rather than silently applied.
"""
from pathlib import Path
import subprocess
import sys
import json

from installation_plan import PlanStore

ROOT = Path(__file__).resolve().parents[1]


def preview_original_sequence(store, operation_id):
    record = store.get(operation_id)
    if (record["kind"], record["component"], record["state"]) != (
        "INSTALL", "CORE", "QUEUED"
    ):
        raise ValueError("Queued core installation required")
    plan = PlanStore(store).load(operation_id)
    # A fixed isolated subprocess imports the real original stage builder.
    # No callback is executed. Keep setup and agent namespaces separate.
    code = """
import sys,json
sys.path.insert(0,sys.argv[1])
from local_install import installation_stages
def forbidden(*args):
    raise RuntimeError("Preview cannot execute")
stages=installation_stages(sys.argv[2], forbidden, forbidden, forbidden, forbidden)
print(json.dumps([name for name, callback in stages]))
"""
    output = subprocess.run(
        ["/usr/bin/python3", "-I", "-B", "-c", code,
         str(ROOT / "setup"), plan.shared_folder],
        stdin=subprocess.DEVNULL, capture_output=True,
        text=True, timeout=30, check=True,
        env={"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "LANG": "C.UTF-8"},
    ).stdout
    stages = json.loads(output)
    if stages != ["dependencies", "tailscale", "prepare", "commission"]:
        raise ValueError("Unexpected original installer sequence")

    return {
        "status": "ORIGINAL_SEQUENCE_PREVIEW",
        "operation_id": operation_id,
        "plan_digest": plan.digest(),
        "release_sha256": plan.release_sha256,
        "shared_folder": plan.shared_folder,
        "original_core_stages": stages,
        "boot_configuration_required_before_core": True,
        "tailscale_client_required_by_existing_core": True,
        "tailscale_account_selection_applied": False,
        "filen_requested": plan.enable_filen,
        "filen_destination": plan.filen_destination,
        "filen_in_core_sequence": False,
        "operating_mode_requested": plan.operating_mode,
        "operating_mode_applied": False,
        "public_exposure_authorized": False,
        "physical_console_required": True,
        "installation_authorized": False,
        "installation_performed": False,
    }
PY
cat > installer/agent/test_original_sequence.py <<'PY'
"""Real original sequence construction; never invokes installation callbacks."""
import tempfile
import unittest
from pathlib import Path

from operation_store import OperationStore
from installation_plan import InstallationPlan, PlanStore
from original_sequence import preview_original_sequence


class SequenceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.store = OperationStore(Path(self.temp.name) / "operations")
        self.op = self.store.create("INSTALL", "CORE")

    def preview(self, **kwargs):
        plan = InstallationPlan("a" * 64, **kwargs)
        PlanStore(self.store).bind(self.op, plan)
        result = preview_original_sequence(self.store, self.op)
        self.assertEqual(result["plan_digest"], plan.digest())
        self.assertFalse(result["installation_authorized"])
        self.assertFalse(result["installation_performed"])
        self.assertEqual(self.store.get(self.op)["state"], "QUEUED")
        return result

    def test_real_original_stages(self):
        result = self.preview(shared_folder="QA-Test")
        self.assertEqual(result["shared_folder"], "QA-Test")
        self.assertEqual(result["original_core_stages"],
                         ["dependencies", "tailscale", "prepare", "commission"])
        self.assertTrue(result["physical_console_required"])
        self.assertTrue(result["boot_configuration_required_before_core"])

    def test_client_not_confused_with_account_activation(self):
        result = self.preview(enable_tailscale=False)
        self.assertTrue(result["tailscale_client_required_by_existing_core"])
        self.assertFalse(result["tailscale_account_selection_applied"])
        self.assertFalse(result["public_exposure_authorized"])

    def test_optional_filen_not_silently_applied(self):
        result = self.preview(enable_filen=True, filen_destination="/QA-Backup")
        self.assertTrue(result["filen_requested"])
        self.assertEqual(result["filen_destination"], "/QA-Backup")
        self.assertFalse(result["filen_in_core_sequence"])

    def test_headless_not_silently_applied(self):
        result = self.preview(operating_mode="headless")
        self.assertEqual(result["operating_mode_requested"], "headless")
        self.assertFalse(result["operating_mode_applied"])

    def test_failed_operation_blocked(self):
        PlanStore(self.store).bind(self.op, InstallationPlan("a" * 64))
        self.store.transition(self.op, "FAILED")
        with self.assertRaises(ValueError):
            preview_original_sequence(self.store, self.op)


if __name__ == "__main__":
    unittest.main(verbosity=2)
PY

python3 -B - <<'PY'
from pathlib import Path
p=Path("installer/setup/test_all.sh")
s=p.read_text()
marker='echo "===== GIT VALIDATION ====="'
assert s.count(marker)==1
p.write_text(s.replace(marker,'echo "===== ORIGINAL INSTALLATION SEQUENCE ====="\npython3 -B installer/agent/test_original_sequence.py\n\n'+marker))
PY
python3 -B installer/agent/test_original_sequence.py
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
Path("docs/ORIGINAL-SEQUENCE.json").write_text(json.dumps({
    "step":132,"baseline_commit":"ba469824db34f397070047bcac645151df6059ab",
    "new_tests":5,"original_stage_builder_reused":True,
    "local_checkpoint_regression":True,"actual_package_preflight_regression":True,
    "tailscale_client_required_by_current_core":True,
    "remote_execution_enabled":False,"optional_settings_applied":False,
    "installation_performed":False,"production_qualified":False
},indent=2)+"\n")
PY
cat >> installer/setup/PROGRESS.md <<'EOF'

## Step 132 - Original installation stage reconciliation

- Reuse the original local installer's stage builder in its checkpointed
  execution path and in the manager/agent saved-plan preview.
- Real isolated subprocess constructs the original stage sequence.
- Five new tests, original checkpoint tests, package and preflight regressions.
- Explicitly distinguish required Tailscale client from optional account/Funnel.
- Filen and operating-mode selections are not silently applied.
- No privileged execution, actual remote installation, or automatic continuation.
- Next integration must resolve real configuration application, bootstrap trust,
  root authorization and hardware qualification, not add another planning layer.
- Working Pi untouched.
EOF
git add installer/setup/local_install.py installer/agent/original_sequence.py installer/agent/test_original_sequence.py installer/setup/test_all.sh installer/setup/PROGRESS.md docs/ORIGINAL-SEQUENCE.json
git diff --cached --check
git commit -m "Reuse original checkpointed installer stage sequence in saved plan preview"
git push
)
set +e
run_step >"$LOG" 2>&1
RESULT=$?
set -e
if [ "$RESULT" -eq 0 ]; then
    echo "STEP 132 COMPLETE"
    git log -1 --oneline
    echo "Working Pi: Untouched"
else
    echo "STEP 132 FAILED"
    tail -n 40 "$LOG"
fi
echo "Full log: $LOG"
exit "$RESULT"
