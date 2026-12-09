#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$HOME/orca/workspaces/cloudstick-direct/unified-installer"
test "$(id -u)" != 0
test "$(git branch --show-current)" = rtariq2015/cloudstick-direct-manager
test "$(git rev-parse HEAD)" = f5cd47309b715cf227eca9699c35d171bd9af63a
test -z "$(git status --porcelain)"
LOGDIR="$HOME/CloudStick-Development-Logs"
mkdir -p "$LOGDIR"
LOG="$LOGDIR/step-133-$(date +%Y%m%d-%H%M%S).log"
echo "STEP 133: Apply explicit local installer configuration choices"
run_step() (
set -euo pipefail
python3 -B - <<'PY'
from pathlib import Path

def change(path, replacements):
    p = Path(path)
    s = p.read_text()
    for old, new in replacements:
        assert s.count(old) == 1, (path, old)
        s = s.replace(old, new, 1)
    compile(s, str(p), "exec")
    p.write_text(s)

change("installer/setup/tailscale_activate.py", [
    ("def select_website_origin():", """def select_website_origin(mode=None):
    if mode not in (None, "local", "connect"):
        raise TailscaleActivationBlocked("Invalid Tailscale selection")
    if mode == "local":
        # Explicit local-only preference must not invoke account login.
        print("Local-only website selected")
        return None
"""),
    ('    if not answer:\n        print("Local-only website selected")', '''    if not answer:
        if mode == "connect":
            raise TailscaleActivationBlocked(
                "Requested Tailscale connection was not authorized"
            )
        print("Local-only website selected")'''),
])
change("installer/setup/local_install.py", [
    ("def prepare_local(folder):", "def prepare_local(folder, tailscale_mode=None):"),
    ("    origin = select_website_origin()", """    origin = (
        select_website_origin() if tailscale_mode is None
        else select_website_origin(tailscale_mode)
    )"""),
    ("def install_local(folder):", "def install_local(folder, tailscale_mode=None):"),
    ("    # Validate before making any system changes.", """    if tailscale_mode not in (None, "local", "connect"):
        raise LocalInstallBlocked("Invalid Tailscale selection")

    # Validate before making any system changes."""),
    ("        prepare_local,\n        commission_local,", """        lambda selected_folder: prepare_local(
            selected_folder, tailscale_mode
        ),
        commission_local,"""),
])
change("installer/setup/privileged_helper.py", [
    ("def execute(operation, folder=None):", "def execute(operation, folder=None, tailscale_mode=None):"),
    ("    verify_trusted_tree()\n\n    if not sys.stdin.isatty():", """    verify_trusted_tree()

    if tailscale_mode is not None and (
        operation not in ("install-local", "install-core")
        or tailscale_mode not in ("local", "connect")
    ):
        raise InstallationBlocked("Invalid Tailscale selection")

    if not sys.stdin.isatty():"""),
    ('''            "install_local(sys.argv[1])",
            folder,
        ]]

    else:''', '''            "install_local(sys.argv[1])" if tailscale_mode is None
            else "install_local(sys.argv[1], sys.argv[2])",
            folder,
        ]]
        if tailscale_mode is not None:
            commands[0].append(tailscale_mode)

    else:'''),
    ("    args = parser.parse_args()\n\n    if args.operation", '''    parser.add_argument("--tailscale-mode", choices=("local", "connect"))

    args = parser.parse_args()

    if args.operation'''),
    ("            args.shared_folder,\n        )", "            args.shared_folder,\n            args.tailscale_mode,\n        )"),
])
change("installer/agent/original_sequence.py", [
    ('    return {\n        "status": "ORIGINAL_SEQUENCE_PREVIEW",', '''    # Fixed local-console commands only. The helper retains all root,
    # physical console, fresh-host and USB safety checks.
    prefix = ["/usr/bin/sudo", "/usr/bin/python3", "-I", "-B",
              "/usr/lib/cloudstick-installer/setup/privileged_helper.py"]
    mode = "connect" if plan.enable_tailscale else "local"
    core = prefix + ["install-local", "--shared-folder", plan.shared_folder,
                     "--tailscale-mode", mode]
    filen = []
    if plan.enable_filen:
        filen = [
            prefix + ["configure-filen", "--shared-folder", plan.filen_destination],
            prefix + ["authenticate-filen"],
            prefix + ["activate-filen"],
        ]
    return {
        "local_console_core_command": core,
        "local_console_filen_commands": filen,
        "tailscale_mode": mode,
        "mode_change_requires_separate_review": plan.operating_mode != "preserve",
        "status": "ORIGINAL_SEQUENCE_PREVIEW",'''),
])
PY

cat > installer/setup/test_configured_local_install.py <<'PY'
"""Test explicit local options without network or privileged operations."""
import unittest
from unittest.mock import patch
import local_install
import tailscale_activate as activation
import privileged_helper as helper


class ConfiguredInstallTests(unittest.TestCase):
    def test_local_skips_login_and_prompt(self):
        with patch("builtins.input") as prompt, patch.object(activation, "read_status") as status:
            self.assertIsNone(activation.select_website_origin("local"))
            prompt.assert_not_called()
            status.assert_not_called()

    def test_connect_cannot_silently_become_local(self):
        with patch("builtins.input", return_value=""), patch.object(activation, "read_status") as status:
            with self.assertRaises(activation.TailscaleActivationBlocked):
                activation.select_website_origin("connect")
            status.assert_not_called()

    def test_connect_retains_native_confirmation(self):
        connected = {"BackendState": "Running", "Self": {
            "Online": True, "DNSName": "cloudstick-test.example.ts.net."}}
        with patch("builtins.input", return_value="CONNECT-TAILSCALE") as prompt, \
             patch.object(activation, "read_status", return_value=connected), \
             patch.object(activation, "require_empty_routes"), \
             patch.object(activation.subprocess, "run") as run:
            self.assertEqual(activation.select_website_origin("connect"),
                             "https://cloudstick-test.example.ts.net")
            prompt.assert_called_once()
            run.assert_not_called()

    def test_invalid_mode_rejected(self):
        with self.assertRaises(activation.TailscaleActivationBlocked):
            activation.select_website_origin("unexpected")

    def test_preparation_passes_explicit_mode(self):
        with patch.object(local_install, "verify_core_readiness"), \
             patch.object(local_install, "select_website_origin", return_value=None) as origin, \
             patch.object(local_install.subprocess, "run") as run:
            local_install.prepare_local("QA-Test", "local")
            origin.assert_called_once_with("local")
            self.assertIn("QA-Test", run.call_args.args[0])
            self.assertIn("https://cloudstick.invalid", run.call_args.args[0])

    def test_unprivileged_execution_remains_blocked(self):
        with patch.object(helper.os, "geteuid", return_value=1000), \
             patch.object(helper.subprocess, "run") as run:
            with self.assertRaises(helper.InstallationBlocked):
                helper.execute("install-local", "QA", "local")
            run.assert_not_called()

    def test_fixed_helper_dispatch_with_mode(self):
        with patch.object(helper.os, "geteuid", return_value=0), \
             patch.object(helper.sys, "flags") as flags, \
             patch.object(helper, "verify_trusted_tree"), \
             patch.object(helper.sys.stdin, "isatty", return_value=True), \
             patch.object(helper, "check_metadata"), \
             patch.object(helper, "check_recovery_state"), \
             patch.object(helper.os, "open", return_value=99), \
             patch.object(helper.os, "fstat") as info, \
             patch.object(helper.os, "close"), \
             patch.object(helper.fcntl, "flock"), \
             patch.object(helper.subprocess, "run") as run:
            flags.isolated = 1
            info.return_value.st_mode = 0o100600
            info.return_value.st_nlink = 1
            helper.execute("install-local", "QA", "local")
            command = run.call_args.args[0]
            self.assertIn("install_local(sys.argv[1], sys.argv[2])", command[4])
            self.assertEqual(command[5:], ["QA", "local"])

    def test_mode_rejected_for_unrelated_operation(self):
        with patch.object(helper.os, "geteuid", return_value=0), \
             patch.object(helper.sys, "flags") as flags, \
             patch.object(helper, "verify_trusted_tree"), \
             patch.object(helper.subprocess, "run") as run:
            flags.isolated = 1
            with self.assertRaises(helper.InstallationBlocked):
                helper.execute("activate-funnel", None, "connect")
            run.assert_not_called()


if __name__ == "__main__":
    unittest.main(verbosity=2)
PY

python3 -B - <<'PY'
from pathlib import Path
p=Path("installer/agent/test_original_sequence.py")
s=p.read_text()
marker='\n\nif __name__ == "__main__":'
assert s.count(marker)==1
s=s.replace(marker,'''

    def test_saved_config_maps_to_fixed_local_commands(self):
        result = self.preview(shared_folder="QA-Test", enable_tailscale=True,
                              enable_filen=True, filen_destination="/QA-Backup",
                              operating_mode="headless")
        self.assertEqual(result["local_console_core_command"][-5:],
                         ["install-local", "--shared-folder", "QA-Test",
                          "--tailscale-mode", "connect"])
        commands = result["local_console_filen_commands"]
        self.assertEqual(commands[0][-3:],
                         ["configure-filen", "--shared-folder", "/QA-Backup"])
        self.assertEqual([x[-1] for x in commands[1:]],
                         ["authenticate-filen", "activate-filen"])
        self.assertTrue(result["mode_change_requires_separate_review"])
        self.assertFalse(result["public_exposure_authorized"])

    def test_disabled_cloud_options(self):
        result = self.preview()
        self.assertEqual(result["local_console_core_command"][-1], "local")
        self.assertEqual(result["local_console_filen_commands"], [])
        self.assertFalse(result["mode_change_requires_separate_review"])
'''+marker)
p.write_text(s)
p=Path("installer/setup/test_all.sh")
s=p.read_text()
marker='echo "===== GIT VALIDATION ====="'
assert s.count(marker)==1
p.write_text(s.replace(marker,'echo "===== CONFIGURED LOCAL INSTALLATION ====="\npython3 -B installer/setup/test_configured_local_install.py\n\n'+marker))
PY
python3 -B installer/setup/test_configured_local_install.py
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
Path("docs/CONFIGURED-LOCAL-INSTALL.json").write_text(json.dumps({
    "step":133,"baseline_commit":"f5cd47309b715cf227eca9699c35d171bd9af63a",
    "new_tests":10,"explicit_tailscale_mode_local_dispatch":True,
    "saved_plan_fixed_console_commands":True,"filen_separate_consent_commands":True,
    "desktop_mode_applied":False,"remote_execution_enabled":False,
    "installation_performed":False,"production_qualified":False
},indent=2)+"\n")
PY
cat >> installer/setup/PROGRESS.md <<'EOF'

## Step 133 - Explicit local installation configuration

- Existing privileged helper supports an explicit local/connect Tailscale mode.
- Local-only skips account login; connect still requires native confirmation.
- Saved plan maps shared folder and cloud choices to fixed local-console commands.
- Filen remains a separate configure/authenticate/activate sequence; no automatic
  account access or public Funnel exposure.
- Desktop/headless change is explicitly flagged for separate review.
- Ten new tests (eight setup and two agent), full regressions and package checks.
- Existing console, administrator, host, USB and checkpoint guards retained.
- No live installation, remote privilege, or operational Raspberry Pi changes.
EOF
git add installer/setup/tailscale_activate.py installer/setup/local_install.py installer/setup/privileged_helper.py installer/agent/original_sequence.py installer/agent/test_original_sequence.py installer/setup/test_configured_local_install.py installer/setup/test_all.sh installer/setup/PROGRESS.md docs/CONFIGURED-LOCAL-INSTALL.json
git diff --cached --check
git commit -m "Apply explicit local installer Tailscale choice and map saved plan to fixed commands"
if ! git push; then
    echo "TESTS PASSED; LOCAL COMMIT SAVED; GITHUB PUSH PENDING"
    exit 75
fi
)
set +e
run_step >"$LOG" 2>&1
RESULT=$?
set -e
if [ "$RESULT" -eq 0 ]; then
    echo "STEP 133 COMPLETE"
    git log -1 --oneline
    echo "Working Pi: Untouched"
elif [ "$RESULT" -eq 75 ]; then
    echo "STEP 133 TESTS PASSED; PUSH PENDING"
    echo "Run git push when connectivity returns."
    git log -1 --oneline
else
    echo "STEP 133 FAILED"
    tail -n 40 "$LOG"
fi
echo "Full log: $LOG"
exit "$RESULT"
