#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$HOME/orca/workspaces/cloudstick-direct/unified-installer"
test "$(id -u)" != 0
test "$(git branch --show-current)" = rtariq2015/cloudstick-direct-manager
test "$(git rev-parse HEAD)" = 3b1fd93714003824b2a9bfc735da90f1d386e119
test -z "$(git status --porcelain)"
LOGDIR="$HOME/CloudStick-Development-Logs"
mkdir -p "$LOGDIR"
LOG="$LOGDIR/step-144-$(date +%Y%m%d-%H%M%S).log"
echo "STEP 144: Verified service monitoring and restricted service control"
run_step() (
set -euo pipefail
python3 -B - <<'PY'
from pathlib import Path
p=Path("installer/manager/system_monitor.py")
s=p.read_text()
# The recovered website is cloudstick-direct-ui.service. The old
# cloudstick.service is masked; it is not the current website.
assert s.count('"cloudstick.service",')==2
s=s.replace('"cloudstick.service",','"cloudstick-direct-ui.service",\n    "cloudstick-filen-usb.service",\n    "cloudstick-direct-refresh.timer",\n    "cloudstick-guardian.timer",\n    "cloudstick-maintenance.socket",')
# Distinguish absent and masked services from inactive services.
old='''    value = command([
        "/usr/bin/systemctl",
        "show",
        "--property=ActiveState",
        "--value",
        unit,
    ])'''
assert s.count(old)==1
s=s.replace(old,'''    load = command([
        "/usr/bin/systemctl", "show", "--property=LoadState", "--value", unit,
    ])
    if load == "not-found":
        return "not-installed"
    if load == "masked":
        return "masked"
    if load != "loaded":
        return "unknown"
    value = command([
        "/usr/bin/systemctl",
        "show",
        "--property=ActiveState",
        "--value",
        unit,
    ])''')
old='''    "maintenance",
    "unknown",
})'''
assert s.count(old)==1
s=s.replace(old,'''    "maintenance",
    "not-installed",
    "masked",
    "unknown",
})''')
s=s.replace('timeout=35,','timeout=90,')
compile(s,str(p),"exec")
p.write_text(s)
p=Path("installer/manager/test_system_monitor.py")
s=p.read_text().replace('"cloudstick.service"','"cloudstick-direct-ui.service"')
# Allow the longer actual probe timeout (nine units, load and active states).
s=s.replace('timeout=25,','timeout=90,')
p.write_text(s)
PY
cat > installer/manager/service_control.py <<'PY'
"""Pinned-SSH, explicitly approved website restart only.

The website is a separate unprivileged service. All storage, backup,
network, SSH and maintenance units are monitor-only. No sudo or attempt
to defeat the host's existing systemd authorization. A lost connection
after dispatch is ambiguous and is never automatically retried.
"""
import shlex
import subprocess
from ssh_connection import ssh_arguments, ConnectionBlocked, classify_error

WEBSITE = "cloudstick-direct-ui.service"
ACTIONS = {"restart"}
REMOTE = r'''
import json
import subprocess
import sys
import urllib.request
import urllib.error
import time

def command(*args):
    return subprocess.run(
        ["/usr/bin/systemctl", *args], stdin=subprocess.DEVNULL,
        capture_output=True, text=True, timeout=20, check=False,
    )

unit = "cloudstick-direct-ui.service"
load = command("show", "--property=LoadState", "--value", unit)
if load.returncode or load.stdout.strip() != "loaded":
    print(json.dumps({"status":"WEBSITE_NOT_AVAILABLE","restart_requested":False}))
    sys.exit(0)
before = command("is-active", unit)
if before.returncode or before.stdout.strip() != "active":
    print(json.dumps({"status":"WEBSITE_REVIEW_REQUIRED","restart_requested":False}))
    sys.exit(0)
# Never invoke sudo or an interactive policy agent.
try:
    result = command("--no-ask-password", "restart", unit)
except (OSError, subprocess.TimeoutExpired):
    print(json.dumps({"status":"RESTART_OUTCOME_UNKNOWN","restart_requested":True}))
    sys.exit(0)
if result.returncode:
    print(json.dumps({"status":"RESTART_NOT_CONFIRMED","restart_requested":True}))
    sys.exit(0)

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

opener = urllib.request.build_opener(
    urllib.request.ProxyHandler({}), NoRedirect()
)
healthy = False
for _ in range(6):
    try:
        active = command("is-active", unit)
        if active.returncode == 0 and active.stdout.strip() == "active":
            try:
                with opener.open("http://127.0.0.1:8091/", timeout=3) as response:
                    pass
            except urllib.error.HTTPError as exc:
                with exc:
                    healthy = exc.code == 401
            except OSError:
                pass
        if healthy:
            break
    except (OSError, subprocess.TimeoutExpired):
        break
    time.sleep(1)
print(json.dumps({
    "status":"WEBSITE_RESTART_VERIFIED" if healthy else "RESTART_OUTCOME_UNKNOWN",
    "restart_requested":True,
}))
'''


def validate_action(unit, action):
    if unit != WEBSITE or action not in ACTIONS:
        raise ConnectionBlocked("Service is monitor-only or action unsupported")


def restart_website(routes, name, *, mode, approved):
    if approved is not True:
        raise ConnectionBlocked("Explicit website interruption approval required")
    if mode not in ("local", "tailscale"):
        raise ConnectionBlocked("Explicit connection route required")
    candidates = routes.candidates(name, mode)
    if len(candidates) != 1 or candidates[0][0] != mode:
        raise ConnectionBlocked("Ambiguous service route")

    def connect(device, known_hosts):
        import json
        if known_hosts is None:
            raise ConnectionBlocked("Enrolled host identity required")
        args = ssh_arguments(device, known_hosts=known_hosts)
        command = "/usr/bin/python3 -I -B -c " + shlex.quote(REMOTE)
        try:
            result = subprocess.run(
                args + [command], stdin=subprocess.DEVNULL,
                capture_output=True, text=True, timeout=210,
                shell=False, check=False,
            )
            if result.returncode != 0:
                return {"status":"RESTART_OUTCOME_UNKNOWN",
                        "transport_status":classify_error(result.stderr)}
            if len(result.stdout) > 2048:
                raise ValueError()
            data = json.loads(result.stdout)
            expected = {
                "WEBSITE_NOT_AVAILABLE": False,
                "WEBSITE_REVIEW_REQUIRED": False,
                "RESTART_NOT_CONFIRMED": True,
                "RESTART_OUTCOME_UNKNOWN": True,
                "WEBSITE_RESTART_VERIFIED": True,
            }
            if (not isinstance(data, dict)
                    or set(data) != {"status","restart_requested"}
                    or data["status"] not in expected
                    or data["restart_requested"] is not expected[data["status"]]):
                raise ValueError()
            return data
        except (OSError, subprocess.TimeoutExpired, ValueError, TypeError):
            return {"status":"RESTART_OUTCOME_UNKNOWN"}

    return routes.registry.inspect_with_endpoint(
        name, connect, endpoint=candidates[0][1],
    )
PY
cat > installer/manager/test_service_control.py <<'PY'
import json
import tempfile
import unittest
import subprocess
from pathlib import Path
from unittest.mock import patch
from connection_routes import ConnectionRoutes
from device_registry import Registry, fingerprint
from ssh_connection import Device, ConnectionBlocked
from test_device_registry import synthetic_key
import service_control as control
import system_monitor as monitor


class ServiceTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        registry=Registry(Path(self.temp.name)/"registry")
        key=synthetic_key()
        registry.enroll("Test",Device("pi-test.local"),key,fingerprint(key))
        self.routes=ConnectionRoutes(registry)

    def restart(self, approved=True, mode="local"):
        return control.restart_website(self.routes,"Test",mode=mode,approved=approved)

    def test_correct_service_inventory(self):
        self.assertIn(control.WEBSITE,monitor.UNITS)
        self.assertIn("cloudstick-filen-usb.service",monitor.UNITS)
        self.assertIn("cloudstick-direct-refresh.timer",monitor.UNITS)
        self.assertNotIn("cloudstick.service",monitor.UNITS)

    def test_storage_and_network_monitor_only(self):
        for unit in monitor.UNITS-{control.WEBSITE}:
            with self.assertRaises(ConnectionBlocked):
                control.validate_action(unit,"restart")

    def test_only_restart_supported(self):
        control.validate_action(control.WEBSITE,"restart")
        for action in ("stop","disable","enable","start","reboot"):
            with self.assertRaises(ConnectionBlocked):
                control.validate_action(control.WEBSITE,action)

    def test_explicit_approval(self):
        with patch("service_control.subprocess.run") as run:
            with self.assertRaises(ConnectionBlocked):
                self.restart(approved=False)
            run.assert_not_called()

    def test_explicit_route(self):
        with self.assertRaises(ConnectionBlocked):
            self.restart(mode="automatic")

    def test_verified_website_result(self):
        response={"status":"WEBSITE_RESTART_VERIFIED","restart_requested":True}
        with patch("service_control.subprocess.run",return_value=subprocess.CompletedProcess(
            [],0,json.dumps(response),"")) as run:
            self.assertEqual(self.restart(),response)
            args=run.call_args.args[0]
            self.assertIn("StrictHostKeyChecking=yes",args)
            self.assertIn("cloudstick-direct-ui.service",args[-1])
            self.assertIn("--no-ask-password",args[-1])
            self.assertNotIn("sudo",args[-1])
            self.assertFalse(run.call_args.kwargs["shell"])

    def test_permission_failure_not_retried(self):
        response={"status":"RESTART_NOT_CONFIRMED","restart_requested":True}
        with patch("service_control.subprocess.run",return_value=subprocess.CompletedProcess(
            [],0,json.dumps(response),"")) as run:
            self.assertEqual(self.restart(),response)
            run.assert_called_once()

    def test_disconnect_ambiguous_no_retry(self):
        with patch("service_control.subprocess.run",side_effect=subprocess.TimeoutExpired(
            "ssh",210)) as run:
            self.assertEqual(self.restart()["status"],"RESTART_OUTCOME_UNKNOWN")
            run.assert_called_once()

    def test_invalid_remote_result(self):
        with patch("service_control.subprocess.run",return_value=subprocess.CompletedProcess(
            [],0,'{"status":"WEBSITE_RESTART_VERIFIED","restart_requested":false}',"")):
            self.assertEqual(self.restart()["status"],"RESTART_OUTCOME_UNKNOWN")

    def test_absent_service_not_healthy(self):
        namespace={}
        # Load the actual service probe definitions without running the
        # full resource sampling code.
        exec(compile(monitor.PROBE.split("total_ram, available_ram = memory()")[0],
                     "monitor-definitions","exec"),namespace)
        for load,expected in (("not-found","not-installed"),("masked","masked"),("","unknown")):
            namespace["command"]=lambda args: load
            self.assertEqual(namespace["service_status"](control.WEBSITE),expected)


if __name__=="__main__":
    unittest.main(verbosity=2)
PY
python3 -B - <<'PY'
from pathlib import Path
p=Path("installer/setup/test_all.sh")
s=p.read_text()
marker='echo "===== GIT VALIDATION ====="'
assert s.count(marker)==1
p.write_text(s.replace(marker,'echo "===== RESTRICTED SERVICE MANAGEMENT ====="\npython3 -B installer/manager/test_service_control.py\n\n'+marker))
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
    "new_tests":10,"correct_website_service_inventory":True,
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
    echo "STEP 144 COMPLETE"
    git log -1 --oneline
    echo "Working Pi: Untouched"
elif [ "$RESULT" -eq 75 ]; then
    echo "STEP 144 TESTS PASSED; PUSH PENDING"
    echo "Run git push when connectivity returns."
    git log -1 --oneline
else
    echo "STEP 144 FAILED"
    tail -n 40 "$LOG"
fi
echo "Full log: $LOG"
exit "$RESULT"
