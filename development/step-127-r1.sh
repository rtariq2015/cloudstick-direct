#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$HOME/orca/workspaces/cloudstick-direct/unified-installer"
test "$(id -u)" != 0
test "$(git branch --show-current)" = rtariq2015/cloudstick-direct-manager
test "$(git rev-parse HEAD)" = 7efe6bc1d834b7b113e8525fa308a156b9594c92
test "$(git status --porcelain --untracked-files=all | LC_ALL=C sort)" = "$(printf '%s\n' '?? installer/agent/installer_preflight.py' '?? installer/agent/test_installer_preflight.py' | LC_ALL=C sort)"
LOGDIR="$HOME/CloudStick-Development-Logs"
mkdir -p "$LOGDIR"
LOG="$LOGDIR/step-127-r1-$(date +%Y%m%d-%H%M%S).log"
echo "STEP 127 R1: Correct provisioner output parsing"
run_step() (
set -euo pipefail
python3 -B - <<'PY'
from pathlib import Path
p=Path("installer/agent/installer_preflight.py")
text=p.read_text()
old="        try:\n            host = json.loads(output[:-len(suffix)])\n        except ValueError:"
new="        prefix = \"PASS: payload inventory, checksums, syntax and engine pins\\n\"\n        if not output.startswith(prefix):\n            raise ReleaseRejected(\"Missing payload verification confirmation\")\n        try:\n            host = json.loads(output[len(prefix):-len(suffix)])\n        except ValueError:"
assert text.count(old)==1, "Unexpected failed candidate; preserve for review"
text=text.replace(old,new,1)
compile(text,str(p),"exec")
p.write_text(text)
print("PASS: Strict provisioner output framing corrected")
PY
WORK="$(mktemp -d)"
trap 'rm -rf -- "$WORK"' EXIT
HOME="$WORK" bash installer/packaging/build_deb.sh
PACKAGE="$WORK/CloudStick-Builds/cloudstick-installer_0.5.0~dev1_all.deb"
python3 -B installer/packaging/verify_deb.py "$PACKAGE"
python3 -B installer/agent/test_installer_preflight.py "$PACKAGE"
echo "PASS: Authenticated package connected to original read-only provisioning planner"
CLOUDSTICK_REQUIRE_FULL=1 bash installer/setup/test_all.sh
python3 -B - "$PACKAGE" <<'PY'
import hashlib, json, sys
from pathlib import Path
p = Path(sys.argv[1])
with p.open("rb") as f:
    digest = hashlib.file_digest(f, "sha256").hexdigest()
Path("docs/INSTALLER-PREFLIGHT.json").write_text(json.dumps({
    "step": 127,
    "candidate_includes_uncommitted_preflight_fix": True,
    "package_base_commit": "7efe6bc1d834b7b113e8525fa308a156b9594c92",
    "package_sha256": digest,
    "package_size": p.stat().st_size,
    "integration_tests": 6,
    "real_debian_package": True,
    "original_read_only_planner_executed": True,
    "disposable_signing_key": True,
    "local_only": True,
    "installation_authorized": False,
    "installation_performed": False,
    "production_qualified": False
}, indent=2) + "\n")
PY
cat >> installer/setup/PROGRESS.md <<'EOF'

## Step 127 - Authenticated original installer preflight integration

- Build and inspect the Step 126 baseline plus Step 127 preflight candidate.
- R1: Correct strict framing of payload verification message and JSON report.
- Connect incoming receiver, signed manifest, protected staging, persisted
  installation plan and original read-only provisioning engine.
- Six actual package integration tests, including rejection cases.
- Run integration explicitly with a real package; not part of test_all.sh yet.
- No privileged actions, remote access, or production installation.
- Existing local-console guards preserved.
- Optional component settings and operating mode not applied.
- Temporary test trust only; no permanent production trust or remote execution.
- Preflight module will be included in a subsequent rebuilt package.
- Working Pi untouched.
EOF
git add installer/agent/installer_preflight.py installer/agent/test_installer_preflight.py docs/INSTALLER-PREFLIGHT.json installer/setup/PROGRESS.md
git diff --cached --check
git commit -m "Connect authenticated incoming package to original installer read-only preflight"
git push
)

set +e
run_step >"$LOG" 2>&1
RESULT=$?
set -e
if [ "$RESULT" -eq 0 ]; then
    echo "STEP 127 COMPLETE"
    grep -E '^PASS: Strict provisioner|^PASS: Authenticated package connected|^SUCCESS: Consolidated' "$LOG" || true
    git log -1 --oneline
    echo "Working Pi: Untouched"
else
    echo "STEP 127 R1 FAILED"
    tail -n 40 "$LOG"
fi
echo "Full log: $LOG"
exit "$RESULT"
