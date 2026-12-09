#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$HOME/orca/workspaces/cloudstick-direct/unified-installer"
test "$(id -u)" != 0
test "$(git branch --show-current)" = rtariq2015/cloudstick-direct-manager
test "$(git rev-parse HEAD)" = 0ef8266ffdbd6fe1a30eb8dc9f38527bdcbf045c
test -z "$(git status --porcelain)"
LOGDIR="$HOME/CloudStick-Development-Logs"
mkdir -p "$LOGDIR"
LOG="$LOGDIR/step-142-$(date +%Y%m%d-%H%M%S).log"
echo "STEP 142: Desktop and headless configuration"
run_step() (
set -euo pipefail
cat > installer/setup/boot_mode.py <<'PY'
"""Protected local boot-target selection, not desktop package installation.

Never reboot, isolate a target, stop services, remove software or change
network settings. Existing physical-console and commissioning checks apply.
"""
import os
import sys
import subprocess
from pathlib import Path

TARGETS = {"desktop": "graphical.target", "headless": "multi-user.target"}
ENV = {"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "HOME": "/root", "LANG": "C.UTF-8"}


class ModeBlocked(RuntimeError):
    pass


def systemctl(*args):
    return subprocess.run(
        ["/usr/bin/systemctl", *args], check=True, text=True,
        capture_output=True, stdin=subprocess.DEVNULL, timeout=30, env=ENV,
    ).stdout.strip()


def assess(mode):
    if mode not in TARGETS:
        raise ModeBlocked("Invalid boot mode")
    current = systemctl("get-default")
    if current not in TARGETS.values():
        raise ModeBlocked("Existing boot target requires review")
    target = TARGETS[mode]
    if mode == "desktop":
        if systemctl("show", "--property=LoadState", "--value",
                     "display-manager.service") != "loaded":
            raise ModeBlocked("Desktop unavailable; separate package setup required")
    return current, target


def configure(mode):
    if os.geteuid() != 0 or not sys.flags.isolated:
        raise ModeBlocked("Protected administrator console required")
    if Path(__file__).resolve().parent != Path("/usr/lib/cloudstick-installer/setup"):
        raise ModeBlocked("Trusted installed package required")
    from privileged_helper import verify_trusted_tree
    from filen_activate import verify_local_installation
    verify_trusted_tree()
    verify_local_installation()
    before, target = assess(mode)
    if before == target:
        print("Requested boot target already configured")
        return
    print("Current boot target:", before)
    print("Requested boot target:", target)
    print("No desktop packages will be removed. No reboot will occur.")
    if input("Type SET-CLOUDSTICK-BOOT-MODE: ").strip() != "SET-CLOUDSTICK-BOOT-MODE":
        raise ModeBlocked("Boot mode change not approved")
    verify_local_installation()
    if assess(mode) != (before, target):
        raise ModeBlocked("Boot environment changed; review required")
    systemctl("set-default", target)
    if systemctl("get-default") != target:
        raise ModeBlocked("Boot target verification failed; review required")
    print("Boot target verified. Changes take effect at the next manual reboot.")
PY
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
change(w,'    destination: str = "/CloudStick-02-Backup"','    destination: str = "/CloudStick-02-Backup"\n    operating_mode: str = "preserve"')
change(w,'def validate(config):\n','''def validate(config):
    if config.operating_mode not in ("preserve", "desktop", "headless"):
        raise ValueError("Invalid operating mode")
''')
# Schema 2 adds mode; old schema 1 always preserves the existing environment.
change(w,'        "version": 1,','        "version": 2,')
change(w,'or document["version"] != 1','or document["version"] not in (1, 2)')
change(w,'''    if set(values) != expected:
        raise ValueError("Unexpected configuration fields")''','''    if document["version"] == 2:
        expected.add("operating_mode")
    if set(values) != expected:
        raise ValueError("Unexpected configuration fields")
    values = dict(values)
    if document["version"] == 1:
        values["operating_mode"] = "preserve"''')
change(w,'"device", "capacity", "folder", "destination"\n','"device", "capacity", "folder", "destination", "operating_mode"\n')
change(w,'        self.remote = tk.BooleanVar(value=False)','        self.operating_mode = tk.StringVar(value="preserve")\n        self.remote = tk.BooleanVar(value=False)')
change(w,'            self.destination.set(config.destination)','            self.destination.set(config.destination)\n            self.operating_mode.set(config.operating_mode)')
change(w,'            destination=self.destination.get()','            destination=self.destination.get(),\n            operating_mode=self.operating_mode.get()')
change(w,'''                "Give each CloudStick its own unique name."
            )''','''                "Give each CloudStick its own unique name."
            )
            self.paragraph("Operating environment (next boot)")
            ttk.Combobox(
                self.content, textvariable=self.operating_mode,
                values=("preserve", "desktop", "headless"), state="readonly",
            ).pack(fill="x", pady=10)
            self.paragraph(
                "Preserve is the default. Desktop requires an existing graphical "
                "environment. Headless does not uninstall desktop software. "
                "Any boot change requires separate local approval after setup."
            )''')
change(w,'                f"Device: {c.device}",','                f"Device: {c.device}",\n                f"Operating environment: {c.operating_mode}",')
change(w,'''                text="Optional cloud setup",
                command=self.show_cloud_setup,
            ).pack(anchor="w", pady=10)''','''                text="Optional cloud setup",
                command=self.show_cloud_setup,
            ).pack(anchor="w", pady=10)
            ttk.Button(
                self.content, text="Review boot mode command",
                command=self.show_boot_mode_command,
            ).pack(anchor="w", pady=5)''')
change(w,'    def cloud_setup_commands(self, *, public_website=False):','''    def boot_mode_command(self):
        from privileged_helper import HELPER
        config = self.config()
        validate(config)
        if config.operating_mode == "preserve":
            return None
        return shlex.join([
            "sudo", "/usr/bin/python3", "-I", "-B", str(HELPER),
            "boot-" + config.operating_mode,
        ])

    def show_boot_mode_command(self):
        try:
            command = self.boot_mode_command()
            if command is None:
                messagebox.showinfo("Boot mode", "Existing environment preserved.")
                return
            window = tk.Toplevel(self.root)
            window.title("Separate boot mode approval")
            ttk.Label(window, text=(
                "After successful local commissioning, use the physical Pi "
                "console with the USB disconnected. No automatic reboot. "
                "Desktop requires an already installed graphical environment."
            ), wraplength=520).pack(padx=20,pady=15)
            output = tk.Text(window,height=4,width=70,wrap="word")
            output.pack(padx=20,pady=10)
            output.insert("1.0",command)
            output.configure(state="disabled")
            ttk.Button(window,text="Close",command=window.destroy).pack(pady=10)
        except Exception as error:
            messagebox.showerror("Boot mode blocked",str(error))

    def cloud_setup_commands(self, *, public_website=False):''')
h="installer/setup/privileged_helper.py"
change(h,'''    elif operation == "activate-funnel":''','''    elif operation in ("boot-desktop", "boot-headless"):
        if folder is not None:
            raise InstallationBlocked("Boot mode takes no folder")
        commands = [[
            "/usr/bin/python3", "-I", "-B", "-c",
            "import sys; sys.path.insert(0, "
            "'/usr/lib/cloudstick-installer/setup'); "
            "from boot_mode import configure; configure(sys.argv[1])",
            operation.removeprefix("boot-"),
        ]]

    elif operation == "activate-funnel":''')
change(h,'''            "activate-funnel",
        ):
            if os.path.lexists''','''            "activate-funnel",
            "boot-desktop",
            "boot-headless",
        ):
            if os.path.lexists''')
change(h,'''            "activate-funnel",
        ),
    )''','''            "activate-funnel",
            "boot-desktop",
            "boot-headless",
        ),
    )''')
change("installer/setup/admin.py",'''    "configure-filen",
})''','''    "configure-filen",
    "boot-desktop",
    "boot-headless",
})''')
change("installer/setup/console_launcher.py",'''        "activate-funnel",
    ):''','''        "activate-funnel",
        "boot-desktop",
        "boot-headless",
    ):''')
change("installer/setup/test_configuration_persistence.py",'        document["version"] = 2','        document["version"] = 99')
PY
cat > installer/setup/test_boot_mode_selection.py <<'PY'
import unittest
from unittest.mock import patch
import tkinter as tk
import wizard
import boot_mode
from console_launcher import validate_command


class ModeTests(unittest.TestCase):
    def test_default_preserves(self):
        self.assertEqual(wizard.Configuration().operating_mode,"preserve")

    def test_all_modes_round_trip(self):
        for mode in ("preserve","desktop","headless"):
            c=wizard.Configuration(operating_mode=mode)
            self.assertEqual(wizard.parse_configuration(wizard.configuration_document(c)),c)

    def test_legacy_configuration_preserves(self):
        d=wizard.configuration_document(wizard.Configuration())
        d["version"]=1
        del d["configuration"]["operating_mode"]
        self.assertEqual(wizard.parse_configuration(d).operating_mode,"preserve")

    def test_invalid_mode_rejected(self):
        with self.assertRaises(ValueError):
            wizard.validate(wizard.Configuration(operating_mode="reboot"))

    def test_headless_target(self):
        with patch("boot_mode.systemctl",return_value="graphical.target") as ctl:
            self.assertEqual(boot_mode.assess("headless"),
                             ("graphical.target","multi-user.target"))
            ctl.assert_called_once_with("get-default")

    def test_existing_desktop_target(self):
        with patch("boot_mode.systemctl",side_effect=["multi-user.target","loaded"]):
            self.assertEqual(boot_mode.assess("desktop"),
                             ("multi-user.target","graphical.target"))

    def test_missing_desktop_blocked(self):
        with patch("boot_mode.systemctl",side_effect=["multi-user.target","not-found"]):
            with self.assertRaises(boot_mode.ModeBlocked):
                boot_mode.assess("desktop")

    def test_unknown_target_blocked(self):
        with patch("boot_mode.systemctl",return_value="rescue.target"):
            with self.assertRaises(boot_mode.ModeBlocked):
                boot_mode.assess("headless")

    def test_unprivileged_configuration_blocked(self):
        with patch("boot_mode.os.geteuid",return_value=1000), \
             patch("boot_mode.systemctl") as ctl:
            with self.assertRaises(boot_mode.ModeBlocked):
                boot_mode.configure("headless")
            ctl.assert_not_called()

    def test_gui_commands_are_separate(self):
        root=tk.Tk()
        self.addCleanup(root.destroy)
        app=wizard.Wizard(root)
        self.assertIsNone(app.boot_mode_command())
        for mode in ("desktop","headless"):
            app.operating_mode.set(mode)
            self.assertEqual(app.config().operating_mode,mode)
            self.assertEqual(validate_command(app.boot_mode_command())[-1],"boot-"+mode)
            with self.assertRaises(Exception):
                validate_command(app.boot_mode_command()+" extra")


if __name__=="__main__":
    unittest.main(verbosity=2)
PY
python3 -B - <<'PY'
from pathlib import Path
p=Path("installer/setup/test_all.sh")
s=p.read_text()
marker='echo "===== GIT VALIDATION ====="'
assert s.count(marker)==1
p.write_text(s.replace(marker,'echo "===== DESKTOP AND HEADLESS SELECTION ====="\nrun_gui_test python3 -B installer/setup/test_boot_mode_selection.py\n\n'+marker))
PY
xvfb-run -a python3 -B installer/setup/test_boot_mode_selection.py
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
Path("docs/BOOT-MODE-SELECTION.json").write_text(json.dumps({
    "step":142,"baseline_commit":"0ef8266ffdbd6fe1a30eb8dc9f38527bdcbf045c",
    "new_tests":10,"wizard_mode_persistence":True,
    "legacy_configuration_preserves_mode":True,
    "protected_local_boot_target_command":True,
    "desktop_package_installation_enabled":False,
    "actual_mode_switch_tested":False,"remote_execution_enabled":False,
    "installation_performed":False,"production_qualified":False
},indent=2)+"\n")
PY
cat >> installer/setup/PROGRESS.md <<'EOF'

## Step 142 - Desktop and headless selection

- Preserve existing mode by default; schema 1 migrates safely to preserve.
- GUI stores requested mode and presents separate local boot target command.
- Protected local command requires commissioned device, physical console,
  detached USB, typed approval and fresh environment checks.
- Only systemd default boot target changes; no reboot, target isolation,
  service stop, software removal or desktop package installation.
- Ten focused tests, full regressions and package preflight.
- Physical boot-mode switching and remote execution remain unqualified.
- Working Pi untouched.
EOF
git add installer/setup/boot_mode.py installer/setup/wizard.py installer/setup/privileged_helper.py installer/setup/admin.py installer/setup/console_launcher.py installer/setup/test_configuration_persistence.py installer/setup/test_boot_mode_selection.py installer/setup/test_all.sh installer/setup/PROGRESS.md docs/BOOT-MODE-SELECTION.json
git diff --cached --check
git commit -m "Persist boot environment preference and add protected local target selection"
if ! git push; then exit 75; fi
)
set +e
run_step >"$LOG" 2>&1
RESULT=$?
set -e
if [ "$RESULT" -eq 0 ]; then
    echo "STEP 142 COMPLETE"
    git log -1 --oneline
    echo "Working Pi: Untouched"
elif [ "$RESULT" -eq 75 ]; then
    echo "STEP 142 TESTS PASSED; PUSH PENDING"
    echo "Run git push when connectivity returns."
    git log -1 --oneline
else
    echo "STEP 142 FAILED"
    tail -n 40 "$LOG"
fi
echo "Full log: $LOG"
exit "$RESULT"
