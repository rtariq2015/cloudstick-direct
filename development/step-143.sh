#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$HOME/orca/workspaces/cloudstick-direct/unified-installer"
test "$(id -u)" != 0
test "$(git branch --show-current)" = rtariq2015/cloudstick-direct-manager
test "$(git rev-parse HEAD)" = 4aaa6838f961beb03b3b3fc8eea3d686fab96904
test -z "$(git status --porcelain)"
LOGDIR="$HOME/CloudStick-Development-Logs"
mkdir -p "$LOGDIR"
LOG="$LOGDIR/step-143-$(date +%Y%m%d-%H%M%S).log"
echo "STEP 143: Verified SSH terminal and SFTP sessions"
run_step() (
set -euo pipefail
cat > installer/manager/remote_session.py <<'PY'
"""Explicit interactive OpenSSH and SFTP sessions to an enrolled device.

Run in an existing local terminal. No shell interpolation, automatic sudo,
password storage, forwarding, automatic reconnect or public Funnel routing.
The trust file survives until the interactive child exits. Remote permissions
are those of the enrolled SSH account; SFTP is not an application sandbox.
"""
import os
import subprocess
import sys

from ssh_connection import ssh_arguments, ConnectionBlocked


def session_arguments(device, known_hosts, kind):
    if known_hosts is None:
        raise ConnectionBlocked("Enrolled host key required")
    args = ssh_arguments(device, known_hosts=known_hosts)
    if kind == "terminal":
        args[args.index("-T")] = "-tt"
        return args
    if kind == "files":
        # OpenSSH sftp accepts the same -o options; omit ssh's terminal flag.
        # Its port option is uppercase P, unlike ssh.
        args[0] = "/usr/bin/sftp"
        args.remove("-T")
        args[args.index("-p")] = "-P"
        return args
    raise ConnectionBlocked("Unsupported session type")


def open_session(routes, name, kind, *, mode, approved):
    if os.geteuid() == 0 or approved is not True:
        raise ConnectionBlocked("Explicit unprivileged session approval required")
    if kind not in ("terminal", "files"):
        raise ConnectionBlocked("Unsupported session type")
    if mode not in ("local", "tailscale"):
        raise ConnectionBlocked("Explicit connection route required")
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        raise ConnectionBlocked("Interactive local terminal required")
    candidates = routes.candidates(name, mode)
    if len(candidates) != 1 or candidates[0][0] != mode:
        raise ConnectionBlocked("Ambiguous session route")

    def connect(device, known_hosts):
        result = subprocess.run(
            session_arguments(device, known_hosts, kind),
            check=False, shell=False, close_fds=True,
        )
        return {"status": "SESSION_EXITED", "returncode": result.returncode,
                "route": mode, "session_type": kind}

    return routes.registry.inspect_with_endpoint(
        name, connect, endpoint=candidates[0][1],
    )
PY
cat > installer/manager/test_remote_session.py <<'PY'
"""Session argument, identity pinning and permission boundary tests."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, Mock

from connection_routes import ConnectionRoutes
from device_registry import Registry, fingerprint
from ssh_connection import Device, ConnectionBlocked
from remote_session import open_session, session_arguments
from test_device_registry import synthetic_key


class SessionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.registry = Registry(Path(self.temp.name)/"registry")
        self.key = synthetic_key()
        self.registry.enroll("Test", Device("pi-test.local", "pi", 2222),
                             self.key, fingerprint(self.key))
        self.routes = ConnectionRoutes(self.registry)
        self.routes.register_tailscale("Test","100.64.10.20")
        self.tty_in = patch("remote_session.sys.stdin.isatty",return_value=True)
        self.tty_out = patch("remote_session.sys.stdout.isatty",return_value=True)
        self.tty_in.start()
        self.tty_out.start()
        self.addCleanup(self.tty_in.stop)
        self.addCleanup(self.tty_out.stop)

    def invoke(self, kind="terminal", mode="local", approved=True):
        return open_session(self.routes,"Test",kind,mode=mode,approved=approved)

    def test_terminal_pinned_session(self):
        def run(args,**kwargs):
            self.assertEqual(args[0],"/usr/bin/ssh")
            self.assertIn("-tt",args)
            self.assertNotIn("-T",args)
            self.assertEqual(args[-1],"pi@pi-test.local")
            self.assertIn("StrictHostKeyChecking=yes",args)
            self.assertIn("ForwardAgent=no",args)
            self.assertIn("ClearAllForwardings=yes",args)
            path=Path(next(a.split("=",1)[1] for a in args
                           if a.startswith("UserKnownHostsFile=")))
            self.assertEqual(path.read_text(),"cloudstick-enrolled "+self.key+"\n")
            self.trust=path
            self.assertFalse(kwargs["shell"])
            return Mock(returncode=0)
        with patch("remote_session.subprocess.run",side_effect=run):
            self.assertEqual(self.invoke()["returncode"],0)
        self.assertFalse(self.trust.exists())

    def test_sftp_private_route_and_port(self):
        with patch("remote_session.subprocess.run",return_value=Mock(returncode=0)) as run:
            self.invoke("files","tailscale")
            args=run.call_args.args[0]
            self.assertEqual(args[0],"/usr/bin/sftp")
            self.assertEqual(args[-1],"pi@100.64.10.20")
            self.assertEqual(args[args.index("-P")+1],"2222")
            self.assertNotIn("-T",args)
            self.assertIn("HostKeyAlgorithms=ssh-ed25519",args)

    def test_no_automatic_route(self):
        with patch("remote_session.subprocess.run") as run:
            with self.assertRaises(ConnectionBlocked):
                self.invoke(mode="automatic")
            run.assert_not_called()

    def test_approval_required(self):
        with patch("remote_session.subprocess.run") as run:
            with self.assertRaises(ConnectionBlocked):
                self.invoke(approved=False)
            run.assert_not_called()

    def test_noninteractive_blocked(self):
        with patch("remote_session.sys.stdin.isatty",return_value=False):
            with self.assertRaises(ConnectionBlocked):
                self.invoke()

    def test_root_blocked(self):
        with patch("remote_session.os.geteuid",return_value=0):
            with self.assertRaises(ConnectionBlocked):
                self.invoke()

    def test_untrusted_session_rejected(self):
        with self.assertRaises(ConnectionBlocked):
            session_arguments(Device("pi-test.local"),None,"terminal")

    def test_no_retry_after_failure(self):
        with patch("remote_session.subprocess.run",return_value=Mock(returncode=255)) as run:
            self.assertEqual(self.invoke()["returncode"],255)
            run.assert_called_once()

    def test_invalid_session_type(self):
        with self.assertRaises(ConnectionBlocked):
            self.invoke(kind="arbitrary command")


if __name__=="__main__":
    unittest.main(verbosity=2)
PY
# Provide a practical command-line entry point for the manager until the GUI
# launches these sessions from a terminal window.
cat > installer/manager/session_cli.py <<'PY'
"""Open an explicitly selected enrolled session in a local terminal."""
import argparse
from pathlib import Path
from device_registry import Registry
from connection_routes import ConnectionRoutes
from remote_session import open_session


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("device")
    parser.add_argument("kind",choices=("terminal","files"))
    parser.add_argument("--route",choices=("local","tailscale"),required=True)
    args=parser.parse_args()
    registry=Registry(Path.home()/".cloudstick-manager")
    if input("Open enrolled SSH session? Type CONNECT: ").strip()!="CONNECT":
        return 1
    return open_session(ConnectionRoutes(registry),args.device,args.kind,
                        mode=args.route,approved=True)["returncode"]


if __name__=="__main__":
    raise SystemExit(main())
PY
python3 -B - <<'PY'
from pathlib import Path
p=Path("installer/setup/test_all.sh")
s=p.read_text()
marker='echo "===== GIT VALIDATION ====="'
assert s.count(marker)==1
p.write_text(s.replace(marker,'echo "===== VERIFIED INTERACTIVE SESSIONS ====="\npython3 -B installer/manager/test_remote_session.py\n\n'+marker))
PY
python3 -B installer/manager/test_remote_session.py
python3 -B installer/manager/session_cli.py --help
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
Path("docs/REMOTE-INTERACTIVE-SESSIONS.json").write_text(json.dumps({
    "step":143,"baseline_commit":"4aaa6838f961beb03b3b3fc8eea3d686fab96904",
    "new_tests":9,"pinned_interactive_ssh_arguments":True,
    "pinned_sftp_arguments":True,"explicit_route_and_approval":True,
    "live_ssh_sftp_session_tested":False,"graphical_file_manager_completed":False,
    "installation_performed":False,"production_qualified":False
},indent=2)+"\n")
PY
cat >> installer/setup/PROGRESS.md <<'EOF'

## Step 143 - Verified interactive SSH and SFTP sessions

- Reuse the enrolled host identity and explicit local/private Tailscale route.
- Interactive terminal and native SFTP client; no automatic sudo or forwarding.
- Trust file remains available for the duration of the child process.
- SFTP permissions follow the SSH account, not an application sandbox.
- Nine focused mock-transport tests, full regression and package preflight.
- CLI entry point only; graphical file manager, live transport and actual
  remote installation remain unqualified. No working Pi changes.
EOF
git add installer/manager/remote_session.py installer/manager/session_cli.py installer/manager/test_remote_session.py installer/setup/test_all.sh installer/setup/PROGRESS.md docs/REMOTE-INTERACTIVE-SESSIONS.json
git diff --cached --check
git commit -m "Add enrolled interactive SSH and SFTP sessions with explicit route selection"
if ! git push; then exit 75; fi
)
set +e
run_step >"$LOG" 2>&1
RESULT=$?
set -e
if [ "$RESULT" -eq 0 ]; then
    echo "STEP 143 COMPLETE"
    git log -1 --oneline
    echo "Working Pi: Untouched"
elif [ "$RESULT" -eq 75 ]; then
    echo "STEP 143 TESTS PASSED; PUSH PENDING"
    echo "Run git push when connectivity returns."
    git log -1 --oneline
else
    echo "STEP 143 FAILED"
    tail -n 40 "$LOG"
fi
echo "Full log: $LOG"
exit "$RESULT"
