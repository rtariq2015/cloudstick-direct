#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$HOME/orca/workspaces/cloudstick-direct/unified-installer"
test "$(id -u)" != 0
test "$(git branch --show-current)" = rtariq2015/cloudstick-direct-manager
test "$(git rev-parse HEAD)" = f8f31ce5c2e86dd17cc857d86e8b88e60752a61d
test -z "$(git status --porcelain)"
LOGDIR="$HOME/CloudStick-Development-Logs"
mkdir -p "$LOGDIR"
LOG="$LOGDIR/step-134-$(date +%Y%m%d-%H%M%S).log"
echo "STEP 134: Headless package support and memory assessment"
run_step() (
set -euo pipefail
python3 -B - <<'PY'
from pathlib import Path

def change(path, old, new):
    p = Path(path)
    s = p.read_text()
    assert s.count(old) == 1, (path, old)
    s = s.replace(old, new, 1)
    if p.suffix == ".py":
        compile(s, str(p), "exec")
    p.write_text(s)

# The core services and original provisioner do not import tkinter.
# Keep the graphical launcher available, but do not force GUI packages
# onto a headless Pi. Do not uninstall any existing desktop packages.
change("installer/packaging/build_deb.sh",
       "Depends: python3, python3-tk",
       "Depends: python3, openssh-client\nRecommends: python3-tk")
change("installer/setup/dependencies.py",
       '        "python3-tk",\n        "python3-requests",',
       '        "openssh-client",\n        "python3-requests",')

# Use the existing measured memory field. A qualification-derived
# minimum may be supplied by a trusted policy in the future. Until then,
# explicitly report that admission is unqualified, not that RAM is safe.
change("installer/agent/operating_mode.py",
       "    available_memory,\n):",
       "    available_memory,\n    *, qualified_minimum_bytes=None,\n):")
change("installer/agent/operating_mode.py",
       '    result = {',
       '''    if qualified_minimum_bytes is not None and (
        type(qualified_minimum_bytes) is not int
        or not 0 < qualified_minimum_bytes < 2**63
    ):
        raise OperationBlocked("Invalid qualified memory threshold")

    if available_memory == 0:
        memory_status = "MEMORY_UNAVAILABLE"
    elif qualified_minimum_bytes is None:
        memory_status = "MEMORY_QUALIFICATION_REQUIRED"
    elif available_memory < qualified_minimum_bytes:
        memory_status = "BELOW_QUALIFIED_MINIMUM"
    else:
        memory_status = "MEETS_SUPPLIED_MINIMUM"

    result = {
        "memory_status": memory_status,
        "qualified_minimum_bytes": qualified_minimum_bytes,
        "memory_admission_passed": memory_status == "MEETS_SUPPLIED_MINIMUM",
'''.rstrip("\n"))
# Do not change the actual boot target, install desktop packages,
# or treat a supplied number as production authorization.
change("installer/agent/operating_mode.py",
       '        or available_memory < 0',
       '        or not 0 <= available_memory < 2**63')
PY

cat > installer/agent/test_mode_dependencies.py <<'PY'
"""Headless packaging and resource-policy tests; no mode changes."""
import subprocess
import sys
import unittest
from pathlib import Path
from operating_mode import assess_environment
from operation_store import OperationBlocked

ROOT = Path(__file__).resolve().parents[1]


class ModeDependencyTests(unittest.TestCase):
    def test_unqualified_memory_not_admitted(self):
        for mode in ("preserve", "headless", "desktop"):
            with self.subTest(mode=mode):
                report = assess_environment(mode, "multi-user.target", True, 250*1024**2)
                self.assertEqual(report["memory_status"], "MEMORY_QUALIFICATION_REQUIRED")
                self.assertFalse(report["memory_admission_passed"])
                self.assertFalse(report["execution_authorized"])

    def test_zero_memory_unknown(self):
        report = assess_environment("headless", "multi-user.target", False, 0,
                                    qualified_minimum_bytes=100)
        self.assertEqual(report["memory_status"], "MEMORY_UNAVAILABLE")
        self.assertFalse(report["memory_admission_passed"])

    def test_supplied_threshold_boundaries(self):
        # Synthetic numbers only; these are not recommended Pi thresholds.
        for available, expected in ((99, False), (100, True), (101, True)):
            with self.subTest(available=available):
                report = assess_environment("desktop", "multi-user.target", True,
                                            available, qualified_minimum_bytes=100)
                self.assertEqual(report["memory_admission_passed"], expected)
                self.assertFalse(report["execution_authorized"])
                self.assertFalse(report["changes_performed"])

    def test_invalid_threshold(self):
        for value in (0, -1, True, "100", 2**63):
            with self.subTest(value=value):
                with self.assertRaises(OperationBlocked):
                    assess_environment("preserve", "multi-user.target", False, 100,
                                       qualified_minimum_bytes=value)

    def test_out_of_range_memory(self):
        with self.assertRaises(OperationBlocked):
            assess_environment("headless", "multi-user.target", False, 2**63)

    def test_core_dependency_plan_excludes_tk(self):
        code = """
import sys
sys.path.insert(0, sys.argv[1])
from dependencies import REQUIRED_PACKAGES, build_plan
from executor import dependency_commands
assert "python3-tk" not in REQUIRED_PACKAGES
assert "openssh-client" in REQUIRED_PACKAGES
plan = build_plan([], set())
assert "python3-tk" not in plan["debian_packages"]
assert "openssh-client" in plan["debian_packages"]
assert "openssh-client" in dependency_commands(plan["debian_packages"])[-1]
"""
        subprocess.run([sys.executable, "-I", "-B", "-c", code,
                        str(ROOT / "setup")], check=True, timeout=30)

    def test_core_dependency_plan_preserves_desktop(self):
        code = """
import sys
sys.path.insert(0, sys.argv[1])
from dependencies import REQUIRED_PACKAGES, build_plan
from executor import dependency_commands
installed = set(REQUIRED_PACKAGES) | {"python3-tk"}
assert not build_plan([], installed)["missing_packages"]
assert not dependency_commands([])
"""
        subprocess.run([sys.executable, "-I", "-B", "-c", code,
                        str(ROOT / "setup")], check=True, timeout=30)


if __name__ == "__main__":
    unittest.main(verbosity=2)
PY
python3 -B - <<'PY'
from pathlib import Path
p=Path("installer/setup/test_all.sh")
s=p.read_text()
marker='echo "===== GIT VALIDATION ====="'
assert s.count(marker)==1
p.write_text(s.replace(marker,'echo "===== HEADLESS DEPENDENCIES AND MEMORY ====="\npython3 -B installer/agent/test_mode_dependencies.py\n\n'+marker))
p=Path("installer/packaging/verify_deb.py")
s=p.read_text()
marker='    with tempfile.TemporaryDirectory('
assert s.count(marker)==1
s=s.replace(marker,'''    require(
        command("dpkg-deb", "-f", str(package), "Depends")
        == "python3, openssh-client",
        "Unexpected core package dependencies",
    )
    require(
        command("dpkg-deb", "-f", str(package), "Recommends")
        == "python3-tk",
        "Unexpected graphical package recommendation",
    )

'''+marker)
p.write_text(s)
PY
python3 -B installer/agent/test_mode_dependencies.py
CLOUDSTICK_REQUIRE_FULL=1 bash installer/setup/test_all.sh
WORK="$(mktemp -d)"
trap 'rm -rf -- "$WORK"' EXIT
HOME="$WORK" bash installer/packaging/build_deb.sh
PACKAGE="$WORK/CloudStick-Builds/cloudstick-installer_0.5.0~dev1_all.deb"
python3 -B installer/packaging/verify_deb.py "$PACKAGE"
python3 -B installer/agent/test_installer_preflight.py "$PACKAGE"
# Prove the extracted headless configuration path works with tkinter
# unavailable, without removing any packages from the laptop.
dpkg-deb -x "$PACKAGE" "$WORK/extracted"
python3 -I -B - "$WORK/extracted/usr/lib/cloudstick-installer" <<'PY'
import builtins
import runpy
import sys
from pathlib import Path
app=Path(sys.argv[1])
original=builtins.__import__
def guarded(name,*args,**kwargs):
    if name == "tkinter" or name.startswith("tkinter."):
        raise ImportError("Synthetic unavailable GUI")
    return original(name,*args,**kwargs)
builtins.__import__=guarded
sys.argv=[str(app/"setup/launcher.py"),"--self-test"]
try:
    runpy.run_path(sys.argv[0],run_name="__main__")
finally:
    builtins.__import__=original
print("PASS: Extracted package headless self-test")
PY
python3 -B - <<'PY'
import json
from pathlib import Path
Path("docs/MODE-DEPENDENCIES.json").write_text(json.dumps({
    "step":134,"baseline_commit":"f8f31ce5c2e86dd17cc857d86e8b88e60752a61d",
    "new_tests":7,"headless_core_dependency_separation":True,
    "extracted_package_without_tkinter_tested":True,
    "memory_policy_boundary_tests":True,
    "production_memory_threshold_qualified":False,
    "actual_mode_switch_tested":False,"installation_performed":False,
    "production_qualified":False
},indent=2)+"\n")
PY
cat >> installer/setup/PROGRESS.md <<'EOF'

## Step 134 - Headless dependencies and memory assessment

- Tkinter is a graphical recommendation rather than a mandatory core dependency.
- Explicit no-recommends installation is needed for a minimal headless package.
- OpenSSH client is declared for signature verification and transport.
- Existing desktop packages are never removed by this change.
- Seven focused tests, extracted package headless self-test, full regressions.
- Memory assessment compares measured available memory against a supplied
  qualification threshold; no invented production threshold.
- L7.5 addressed in policy code; physical resource qualification remains open.
- No boot target changes, package installation or privileged execution.
- Working Pi untouched.
EOF
git add installer/packaging/build_deb.sh installer/packaging/verify_deb.py installer/setup/dependencies.py installer/agent/operating_mode.py installer/agent/test_mode_dependencies.py installer/setup/test_all.sh installer/setup/PROGRESS.md docs/MODE-DEPENDENCIES.json
git diff --cached --check
git commit -m "Separate headless dependencies and assess memory against qualified policy"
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
    echo "STEP 134 COMPLETE"
    git log -1 --oneline
    echo "Working Pi: Untouched"
elif [ "$RESULT" -eq 75 ]; then
    echo "STEP 134 TESTS PASSED; PUSH PENDING"
    echo "Run git push when connectivity returns."
    git log -1 --oneline
else
    echo "STEP 134 FAILED"
    tail -n 40 "$LOG"
fi
echo "Full log: $LOG"
exit "$RESULT"
