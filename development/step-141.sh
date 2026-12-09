#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$HOME/orca/workspaces/cloudstick-direct/unified-installer"
test "$(id -u)" != 0
test "$(git branch --show-current)" = rtariq2015/cloudstick-direct-manager
test "$(git rev-parse HEAD)" = b4e9ed161785e0a97348bbe7b619135d3e7f4be4
test -z "$(git status --porcelain)"
LOGDIR="$HOME/CloudStick-Development-Logs"
mkdir -p "$LOGDIR"
LOG="$LOGDIR/step-141-$(date +%Y%m%d-%H%M%S).log"
echo "STEP 141: Connect graphical cloud configuration"
run_step() (
set -euo pipefail
python3 -B - <<'PY'
from pathlib import Path
def change(path, old, new):
    p=Path(path)
    s=p.read_text()
    assert s.count(old)==1,(path,old)
    s=s.replace(old,new)
    compile(s,str(p),"exec")
    p.write_text(s)

w="installer/setup/wizard.py"
change(w,'''                    "install-local",
                    "--shared-folder",
                    config.folder,
''','''                    "install-local",
                    "--shared-folder",
                    config.folder,
                    "--tailscale-mode",
                    "connect" if config.remote else "local",
''')
change(w,'''                text="Enable Tailscale remote access",''',
         '''                text="Connect Tailscale account (private access)",''')
change(w,'''    def cloud_setup_commands(self):''',
         '''    def cloud_setup_commands(self, *, public_website=False):''')
change(w,'''        if config.remote:
            commands.append((
                "Enable Tailscale public test access",''',
         '''        if type(public_website) is not bool:
            raise ValueError("Invalid public website selection")
        if public_website and not config.remote:
            raise ValueError("Tailscale connection required for public website")
        if public_website:
            commands.append((
                "Enable Tailscale public test access (separate authorization)",''')
change(w,'''            commands = self.cloud_setup_commands()

            if not commands:''',
         '''            config = self.config()
            public_website = False
            if config.remote:
                public_website = messagebox.askyesno(
                    "Optional public website",
                    "Include a separate public Funnel activation command? "
                    "Private Tailscale access does not require Funnel. "
                    "The public website must contain synthetic test files only. "
                    "This does not activate Funnel."
                )
            commands = self.cloud_setup_commands(public_website=public_website)

            if not commands:''')
change(w,'''                    "No optional cloud features selected."''',
         '''                    "No additional cloud commands selected. "
                    "Private Tailscale login is part of the selected local setup."''')
change(w,'''                    "Cloud account activation is not included."''',
         '''                    "Tailscale login follows the selected setting. "
                    "Filen authentication and public Funnel activation "
                    "require separate approval."''')
c="installer/setup/console_launcher.py"
change(c,'''            len(remaining) != 3
            or remaining[1] != "--shared-folder"''',
         '''            len(remaining) not in ((3, 5) if operation == "install-local" else (3,))
            or remaining[1] != "--shared-folder"''')
change(c,'''            build_command("prepare-device", value)
        else:''',
         '''            build_command("prepare-device", value)
            if len(remaining) == 5 and (
                remaining[3] != "--tailscale-mode"
                or remaining[4] not in ("local", "connect")
            ):
                raise ConsoleLaunchBlocked("Invalid Tailscale mode")
        else:''')
# Existing GUI tests must reflect intentional new behavior, not remove coverage.
p=Path("installer/setup/test_install_gui.py")
s=p.read_text().replace('"install-local --shared-folder QA"','"install-local --shared-folder QA --tailscale-mode local"')
p.write_text(s)
p=Path("installer/setup/test_cloud_gui.py")
s=p.read_text().replace("import unittest\n","import unittest\nfrom unittest.mock import patch\n")
s=s.replace('["activate-funnel"],','[],')
s=s.replace('                "activate-funnel",\n','')
s=s.replace('        self.app.show_cloud_setup()','        with patch("wizard.messagebox.askyesno", return_value=True):\n            self.app.show_cloud_setup()')
p.write_text(s)
PY
cat > installer/setup/test_cloud_configuration.py <<'PY'
"""Graphical cloud preferences and restricted command integration."""
import shlex
import tkinter as tk
import unittest
from unittest.mock import patch
import wizard
import privileged_helper
from console_launcher import validate_command

PREFIX = "sudo /usr/bin/python3 -I -B /usr/lib/cloudstick-installer/setup/privileged_helper.py "


class CloudConfigurationTests(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.addCleanup(self.root.destroy)
        self.app = wizard.Wizard(self.root)
        self.app.folder.set("QA")

    def test_private_connection_does_not_include_funnel(self):
        self.app.remote.set(True)
        self.app.filen.set(False)
        self.assertEqual(self.app.cloud_setup_commands(), [])

    def test_public_funnel_separate_selection(self):
        self.app.remote.set(True)
        self.app.filen.set(False)
        commands = self.app.cloud_setup_commands(public_website=True)
        self.assertEqual(len(commands),1)
        self.assertEqual(validate_command(commands[0][1])[-1],"activate-funnel")

    def test_public_without_tailscale_rejected(self):
        self.app.remote.set(False)
        with self.assertRaises(ValueError):
            self.app.cloud_setup_commands(public_website=True)

    def test_filen_independent(self):
        self.app.remote.set(False)
        self.app.filen.set(True)
        self.app.destination.set("/QA-Backup")
        commands=self.app.cloud_setup_commands()
        self.assertEqual([shlex.split(c)[5] for _,c in commands],
                         ["configure-filen","authenticate-filen","activate-filen"])
        self.assertEqual(validate_command(commands[0][1])[-1],"/QA-Backup")

    def test_explicit_mode_commands(self):
        for mode in ("local","connect"):
            command=PREFIX+"install-local --shared-folder QA --tailscale-mode "+mode
            self.assertEqual(validate_command(command)[-2:],["--tailscale-mode",mode])

    def test_invalid_mode_commands(self):
        for suffix in ("--tailscale-mode public","--tailscale-mode local extra",
                       "--other local","--tailscale-mode 'connect; bash'"):
            with self.subTest(suffix=suffix):
                with self.assertRaises(Exception):
                    validate_command(PREFIX+"install-local --shared-folder QA "+suffix)

    def test_filen_rejects_tailscale_arguments(self):
        with self.assertRaises(Exception):
            validate_command(PREFIX+"configure-filen --shared-folder /QA --tailscale-mode local")

    def test_wizard_connect_selection_reaches_real_command(self):
        self.app.remote.set(True)
        checks = {name:True for name in (
            "Supported Raspberry Pi","Supported operating system",
            "Required Pi account","Maintenance account available",
            "Fresh installation","Sufficient storage","Systemd available")}
        with (
            patch.object(wizard,"inspect_host",return_value={"checks":checks}),
            patch.object(wizard,"inspect_boot_readiness",return_value={"state":"READY","ready":True}),
            patch.object(type(privileged_helper.HELPER),"is_file",return_value=True),
            patch.object(privileged_helper,"RECOVERY_PATHS",()),
            patch.object(wizard.messagebox,"showerror") as error,
        ):
            self.app.start_actual_installation()
            error.assert_not_called()
            self.assertEqual(validate_command(self.app.installation_command)[-2:],
                             ["--tailscale-mode","connect"])


if __name__=="__main__":
    unittest.main(verbosity=2)
PY
python3 -B - <<'PY'
from pathlib import Path
p=Path("installer/setup/test_all.sh")
s=p.read_text()
marker='echo "===== GIT VALIDATION ====="'
assert s.count(marker)==1
p.write_text(s.replace(marker,'echo "===== GRAPHICAL CLOUD CONFIGURATION ====="\nrun_gui_test python3 -B installer/setup/test_cloud_configuration.py\n\n'+marker))
PY
xvfb-run -a python3 -B installer/setup/test_cloud_configuration.py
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
Path("docs/GRAPHICAL-CLOUD-CONFIGURATION.json").write_text(json.dumps({
    "step":141,"baseline_commit":"b4e9ed161785e0a97348bbe7b619135d3e7f4be4",
    "new_tests":8,"wizard_explicit_tailscale_mode":True,
    "public_funnel_separate_opt_in":True,"filen_independent_commands":True,
    "physical_console_guards_preserved":True,
    "live_cloud_authentication_tested":False,"remote_execution_enabled":False,
    "installation_performed":False,"production_qualified":False
},indent=2)+"\n")
PY
cat >> installer/setup/PROGRESS.md <<'EOF'

## Step 141 - Graphical cloud configuration integration

- Existing setup wizard passes explicit local/connect choice to original helper.
- Restricted console launcher validates the new argument without shell execution.
- Public Funnel command requires separate opt-in; private access does not imply public exposure.
- Native Filen commands remain independent and preserve the selected destination.
- Eight graphical tests, full regression suite and package preflight.
- No live account login, public exposure, privileged execution or Pi changes.
EOF
git add installer/setup/wizard.py installer/setup/console_launcher.py installer/setup/test_install_gui.py installer/setup/test_cloud_gui.py installer/setup/test_cloud_configuration.py installer/setup/test_all.sh installer/setup/PROGRESS.md docs/GRAPHICAL-CLOUD-CONFIGURATION.json
git diff --cached --check
git commit -m "Connect wizard cloud preferences and separate public Funnel consent"
if ! git push; then exit 75; fi
)
set +e
run_step >"$LOG" 2>&1
RESULT=$?
set -e
if [ "$RESULT" -eq 0 ]; then
    echo "STEP 141 COMPLETE"
    git log -1 --oneline
    echo "Working Pi: Untouched"
elif [ "$RESULT" -eq 75 ]; then
    echo "STEP 141 TESTS PASSED; PUSH PENDING"
    echo "Run git push when connectivity returns."
    git log -1 --oneline
else
    echo "STEP 141 FAILED"
    tail -n 40 "$LOG"
fi
echo "Full log: $LOG"
exit "$RESULT"
