#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$HOME/orca/workspaces/cloudstick-direct/unified-installer"
test "$(id -u)" != 0
test "$(git branch --show-current)" = rtariq2015/cloudstick-direct-manager
test "$(git rev-parse HEAD)" = 3b1fd93714003824b2a9bfc735da90f1d386e119
LOGDIR="$HOME/CloudStick-Development-Logs"
mkdir -p "$LOGDIR"
LOG="$LOGDIR/step-144-r1-$(date +%Y%m%d-%H%M%S).log"
echo "STEP 144 R1: Correct comment-sensitive security test"
run_step() (
set -euo pipefail
python3 -B - <<'PY'
from pathlib import Path
import subprocess
expected = {
    "installer/manager/system_monitor.py",
    "installer/manager/test_system_monitor.py",
    "installer/manager/service_control.py",
    "installer/manager/test_service_control.py",
    "installer/setup/test_all.sh",
}
raw=subprocess.check_output(["git","status","--porcelain","-z"]).decode()
actual=set()
for entry in raw.split("\0"):
    if not entry:
        continue
    if entry[:2] not in (" M","??"):
        raise SystemExit("Unexpected staged or renamed file; review required")
    actual.add(entry[3:])
if actual != expected:
    raise SystemExit("Unexpected working tree; preserve files and review")
p=Path("installer/manager/test_service_control.py")
s=p.read_text()
old='            self.assertNotIn("sudo",args[-1])'
new='''            # Inspect executable tokens, not comments or descriptive text.
            import ast
            import shlex
            source = shlex.split(args[-1])
            self.assertEqual(source[:4], ["/usr/bin/python3", "-I", "-B", "-c"])
            self.assertEqual(len(source), 5)
            tree = ast.parse(source[4])
            for node in ast.walk(tree):
                if isinstance(node, ast.Constant) and isinstance(node.value, str):
                    self.assertNotIn("sudo", node.value)
            calls = [
                node for node in ast.walk(tree)
                if isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and isinstance(node.func.value, ast.Name)
                and node.func.value.id == "subprocess"
                and node.func.attr == "run"
            ]
            self.assertEqual(len(calls), 1)
            argv = calls[0].args[0]
            self.assertIsInstance(argv, ast.List)
            self.assertEqual(argv.elts[0].value, "/usr/bin/systemctl")
            self.assertEqual(len(argv.elts), 2)
            self.assertIsInstance(argv.elts[1], ast.Starred)
            self.assertEqual(argv.elts[1].value.id, "args")'''
assert s.count(old)==1
s=s.replace(old,new)
compile(s,str(p),"exec")
p.write_text(s)
PY
python3 -B installer/manager/test_service_control.py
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
Path("docs/REMOTE-SERVICE-MANAGEMENT.json").write_text(json.dumps({
    "step":144,"baseline_commit":"3b1fd93714003824b2a9bfc735da90f1d386e119",
    "new_tests":10,"correction":"R1 AST-based security assertion","correct_website_service_inventory":True,
    "missing_and_masked_service_distinction":True,
    "restricted_website_restart_transport":True,
    "storage_and_network_monitor_only":True,
    "live_restart_tested":False,"systemd_authorization_configured":False,
    "installation_performed":False,"production_qualified":False
},indent=2)+"\n")
PY
cat >> installer/setup/PROGRESS.md <<'EOF'

## Step 144 - Restricted remote service management

- Monitor the actual website service, native Filen, refresh and guardian timers,
  maintenance socket, USB, SSH and Tailscale.
- Distinguish missing and masked services from inactive services.
- Explicitly approved website restart only, using pinned SSH and existing
  systemd permissions; no sudo, credential collection or policy changes.
- Verify service and protected HTTP response after restart.
- Ambiguous outcome never automatically retried.
- Storage, backup, SSH and networking remain monitor-only.
- Ten focused tests and full regressions; live restart and permission setup
  remain unqualified. No working Pi changes.
EOF
git add installer/manager/system_monitor.py installer/manager/test_system_monitor.py installer/manager/service_control.py installer/manager/test_service_control.py installer/setup/test_all.sh installer/setup/PROGRESS.md docs/REMOTE-SERVICE-MANAGEMENT.json
git diff --cached --check
git commit -m "Correct service inventory and restrict remote website restart"
if ! git push; then exit 75; fi
)
set +e
run_step >"$LOG" 2>&1
RESULT=$?
set -e
if [ "$RESULT" -eq 0 ]; then
    echo "STEP 144 R1 COMPLETE"
    git log -1 --oneline
    echo "Working Pi: Untouched"
elif [ "$RESULT" -eq 75 ]; then
    echo "STEP 144 TESTS PASSED; PUSH PENDING"
    echo "Run git push when connectivity returns."
    git log -1 --oneline
else
    echo "STEP 144 R1 FAILED"
    tail -n 40 "$LOG"
fi
echo "Full log: $LOG"
exit "$RESULT"
