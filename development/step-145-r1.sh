#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$HOME/orca/workspaces/cloudstick-direct/unified-installer"
test "$(id -u)" != 0
test "$(git branch --show-current)" = rtariq2015/cloudstick-direct-manager
test "$(git rev-parse HEAD)" = 69494c4313b5023b0bf07d2b28e99266a14a03d5
LOGDIR="$HOME/CloudStick-Development-Logs"
mkdir -p "$LOGDIR"
LOG="$LOGDIR/step-145-r1-$(date +%Y%m%d-%H%M%S).log"
echo "STEP 145 R1: Correct disposable Debian package permissions"
run_step() (
set -euo pipefail
python3 -B - <<'PY'
from pathlib import Path
import subprocess
expected={"installer/agent/release_history.py","installer/agent/test_release_history.py","installer/setup/test_all.sh"}
actual=set()
for entry in subprocess.check_output(["git","status","--porcelain","-z"]).decode().split("\0"):
    if not entry:
        continue
    if entry[:2] not in (" M","??"):
        raise SystemExit("Unexpected staged or renamed file; review required")
    actual.add(entry[3:])
if actual != expected:
    raise SystemExit("Unexpected working tree; preserve files and review")
p=Path("installer/agent/test_release_history.py")
s=p.read_text()
old='''            (tree/"DEBIAN").mkdir(parents=True)
'''
new='''            (tree/"DEBIAN").mkdir(parents=True)
            # Debian requires a 0755 control directory even under a private umask.
            # The enclosing TemporaryDirectory remains private (0700).
            tree.chmod(0o755)
            (tree/"DEBIAN").chmod(0o755)
'''
assert s.count(old)==1
s=s.replace(old,new)
old='''            filename="cloudstick-installer_"+version+"_all.deb"
'''
new='''            (tree/"DEBIAN/control").chmod(0o644)
            filename="cloudstick-installer_"+version+"_all.deb"
'''
assert s.count(old)==1
s=s.replace(old,new)
compile(s,str(p),"exec")
p.write_text(s)
PY
python3 -B installer/agent/test_release_history.py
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
Path("docs/RELEASE-ROLLBACK-HISTORY.json").write_text(json.dumps({
    "step":145,"baseline_commit":"69494c4313b5023b0bf07d2b28e99266a14a03d5",
    "new_tests":10,"correction":"R1 explicit disposable Debian control permissions","authenticated_release_retention":True,
    "actual_disposable_debian_packages_tested":True,
    "atomic_previous_release_selection":True,
    "live_component_update_enabled":False,"live_rollback_enabled":False,
    "usb_or_system_backup_performed":False,
    "installation_performed":False,"production_qualified":False
},indent=2)+"\n")
PY
cat >> installer/setup/PROGRESS.md <<'EOF'

## Step 145 - Authenticated release retention and rollback selection

- Preserve signed installer packages in verified private content-addressed custody.
- Verify both current and candidate artifact before atomic selection.
- Preserve the previous verified selection and reject stale or failed changes.
- Ten tests with real disposable Debian packages and OpenSSH signatures.
- Development artifact selection only. Not a live component update, system
  backup, SD image backup, or live rollback. Privileged deployment and
  per-component recovery remain pending.
- No scanner files, credentials, services or working Pi touched.
EOF
git add installer/agent/release_history.py installer/agent/test_release_history.py installer/setup/test_all.sh installer/setup/PROGRESS.md docs/RELEASE-ROLLBACK-HISTORY.json
git diff --cached --check
git commit -m "Retain authenticated releases and verify reversible artifact selection"
if ! git push; then exit 75; fi
)
set +e
run_step >"$LOG" 2>&1
RESULT=$?
set -e
if [ "$RESULT" -eq 0 ]; then
    echo "STEP 145 R1 COMPLETE"
    git log -1 --oneline
    echo "Working Pi: Untouched"
elif [ "$RESULT" -eq 75 ]; then
    echo "STEP 145 TESTS PASSED; PUSH PENDING"
    echo "Run git push when connectivity returns."
    git log -1 --oneline
else
    echo "STEP 145 R1 FAILED"
    tail -n 40 "$LOG"
fi
echo "Full log: $LOG"
exit "$RESULT"
