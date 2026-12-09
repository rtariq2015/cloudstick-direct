#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$HOME/orca/workspaces/cloudstick-direct/unified-installer"
test "$(id -u)" != 0
test "$(git branch --show-current)" = rtariq2015/cloudstick-direct-manager
test "$(git rev-parse HEAD)" = 4a84c3f7753ac035474b418c3a7e6b8d003cd4f5
test -z "$(git status --porcelain)"
LOGDIR="$HOME/CloudStick-Development-Logs"
mkdir -p "$LOGDIR"
LOG="$LOGDIR/step-136-$(date +%Y%m%d-%H%M%S).log"
echo "STEP 136: Original installer execution verification"
run_step() (
set -euo pipefail
# Add real postconditions to the existing local installation execution
# path. Do not replace its authority or invoke it on the laptop.
cat > installer/setup/local_postconditions.py <<'PY'
"""Read-only postconditions for the original local-console installer.

The live functions are intended only for the existing protected local path.
No remote privilege or repair capability is granted.
"""
import hashlib
import json
import os
import runpy
import stat
import subprocess
from pathlib import Path

from dependencies import inspect_dependencies, package_installed

APP = Path("/usr/lib/cloudstick-installer")
ROOT = Path("/")
ENV = {"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "HOME": "/root", "LANG": "C.UTF-8"}


class PostconditionBlocked(RuntimeError):
    pass


def require(condition, message):
    if not condition:
        raise PostconditionBlocked(message)


def verify_dependencies():
    report = inspect_dependencies()
    require(not report["debian_packages"], "Debian dependencies incomplete")


def verify_tailscale_client():
    require(package_installed("tailscale"), "Tailscale package incomplete")
    subprocess.run(["/usr/bin/tailscale", "version"], check=True,
                   stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                   stderr=subprocess.DEVNULL, timeout=15, env=ENV)


def read_record(root):
    marker = root / "var/lib/cloudstick-provision"
    # Check every ancestor inside the supplied root, including the root.
    for p in (root, root / "var", root / "var/lib", marker):
        info = p.lstat()
        require(stat.S_ISDIR(info.st_mode) and info.st_uid == os.geteuid()
                and not info.st_mode & 0o022, "Unsafe provisioning directory")
    require(stat.S_IMODE(marker.lstat().st_mode) == 0o700, "Unsafe marker mode")
    fd = os.open(marker / "state.json", os.O_RDONLY | os.O_NOFOLLOW |
                 os.O_NONBLOCK | os.O_CLOEXEC)
    with os.fdopen(fd, "rb") as stream:
        info = os.fstat(stream.fileno())
        require(stat.S_ISREG(info.st_mode) and info.st_uid == os.geteuid()
                and info.st_nlink == 1 and not info.st_mode & 0o077
                and info.st_size <= 1048576, "Unsafe provisioning record")
        raw = stream.read(1048577)
    require(len(raw) <= 1048576, "Oversized provisioning record")
    record = json.loads(raw)
    require(isinstance(record, dict), "Invalid provisioning record")
    return record


def verify_record(root, expected_state, folder, expected_hashes, capacity):
    """Validate the saved state, source hashes and image metadata.

    The expected hashes are independently derived from the trusted payload.
    This is not a complete filesystem or USB hardware qualification.
    """
    record = read_record(root)
    require(record.get("state") == expected_state, "Unexpected provisioning state")
    require(record.get("shared_folder") == folder, "Shared folder mismatch")
    require(record.get("installed_hashes") == expected_hashes,
            "Provisioning source inventory mismatch")
    for name, checksum in expected_hashes.items():
        path = root / name
        require(path.resolve() == path and path.is_file(),
                "Installed payload path mismatch")
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
        with os.fdopen(fd, "rb") as handle:
            info = os.fstat(handle.fileno())
            require(stat.S_ISREG(info.st_mode) and info.st_uid == os.geteuid()
                    and not info.st_mode & 0o022, "Unsafe installed payload")
            digest = hashlib.file_digest(handle, "sha256").hexdigest()
        require(digest == checksum, "Installed payload checksum mismatch")
    image = (root / "piusb.img").lstat()
    require(stat.S_ISREG(image.st_mode) and image.st_uid == os.geteuid()
            and image.st_nlink == 1 and image.st_size == capacity
            and not image.st_mode & 0o077, "Unexpected USB image")
    return record


def verify_provisioned(state, folder, tailscale_mode):
    require(os.geteuid() == 0, "Protected local installer required")
    require(Path(__file__).resolve().parent == APP / "setup",
            "Trusted package location required")
    provision = runpy.run_path(str(APP / "provision.py"))
    record = read_record(ROOT)
    origin = provision["origin_value"](record.get("origin"))
    if tailscale_mode == "local":
        require(origin == provision["DEFAULT_ORIGIN"], "Local origin mismatch")
    elif tailscale_mode == "connect":
        from tailscale_activate import read_status, verified_origin
        require(origin == verified_origin(read_status()), "Tailscale origin mismatch")
    manifest = provision["verify_payload"]()
    expected = {name: hashlib.sha256(
        provision["payload_bytes"](name, origin, folder)).hexdigest()
        for name in manifest}
    verify_record(ROOT, state, folder, expected, provision["CAPACITY"])
    if state == "LOCAL_COMMISSIONED":
        require(provision["http_status"](8091) == 401
                and provision["http_status"](8092) == 200, "Website health mismatch")
        from filen_activate import verify_usb_source
        verify_usb_source()
        for unit in provision["ENABLE"]:
            subprocess.run(["/usr/bin/systemctl", "is-enabled", "--quiet", unit],
                           check=True, timeout=15, env=ENV)
    provision["detached"](allow_no_udc=(state == "PREPARED"))
PY
python3 -B - <<'PY'
from pathlib import Path
p=Path("installer/setup/local_install.py")
s=p.read_text()
old="""    commission_step,
):
    if load_checkpoint(directory) is not None:"""
new="""    commission_step,
    *, postconditions=None,
):
    if load_checkpoint(directory) is not None:"""
assert s.count(old)==1
s=s.replace(old,new)
old="""    for stage, operation in stages:
        save_checkpoint("""
new="""    if postconditions is not None and (
        set(postconditions) != {name for name, _ in stages}
        or not all(callable(check) for check in postconditions.values())
    ):
        raise LocalInstallBlocked("Complete postcondition map required")

    for stage, operation in stages:
        save_checkpoint("""
assert s.count(old)==1
s=s.replace(old,new)
old="""            operation()
        except BaseException:"""
new="""            operation()
            if postconditions is not None:
                postconditions[stage]()
        except BaseException:"""
assert s.count(old)==1
s=s.replace(old,new)
old="""    run_checkpointed_sequence(
        checkpoint,
        folder,
        install_packages,"""
new="""    from local_postconditions import (
        verify_dependencies, verify_tailscale_client, verify_provisioned,
    )

    run_checkpointed_sequence(
        checkpoint,
        folder,
        install_packages,"""
assert s.count(old)==1
s=s.replace(old,new)
old="""        commission_local,
    )

    print("Local installation sequence completed")"""
new="""        commission_local,
        postconditions={
            "dependencies": verify_dependencies,
            "tailscale": verify_tailscale_client,
            "prepare": lambda: verify_provisioned("PREPARED", folder, tailscale_mode),
            "commission": lambda: verify_provisioned(
                "LOCAL_COMMISSIONED", folder, tailscale_mode
            ),
        },
    )

    print("Local installation sequence completed")"""
assert s.count(old)==1
s=s.replace(old,new)
compile(s,str(p),"exec")
p.write_text(s)
PY
cat > installer/setup/test_local_postconditions.py <<'PY'
"""Real disposable file verification and original checkpoint integration."""
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from local_install import run_checkpointed_sequence, LocalInstallBlocked
from local_postconditions import (
    PostconditionBlocked, verify_record, verify_dependencies,
)
from recovery import load_checkpoint


class LocalPostconditionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.marker = self.root / "var/lib/cloudstick-provision"
        self.marker.mkdir(parents=True, mode=0o700)
        self.marker.chmod(0o700)
        self.payload = self.root / "opt/example.py"
        self.payload.parent.mkdir()
        self.payload.write_bytes(b"synthetic payload")
        self.hashes = {"opt/example.py": hashlib.sha256(
            self.payload.read_bytes()).hexdigest()}
        self.image = self.root / "piusb.img"
        self.image.write_bytes(b"synthetic image")
        self.image.chmod(0o600)
        self.record = dict(state="PREPARED", shared_folder="QA",
                           installed_hashes=self.hashes)
        self.save()
        self.checkpoint = self.root / "checkpoint"
        self.checkpoint.mkdir(mode=0o700)

    def save(self):
        path = self.marker / "state.json"
        path.write_text(json.dumps(self.record))
        path.chmod(0o600)

    def verify(self):
        return verify_record(self.root, "PREPARED", "QA", self.hashes, 15)

    def test_real_fixture(self):
        self.assertEqual(self.verify()["state"], "PREPARED")

    def test_wrong_folder(self):
        self.record["shared_folder"] = "Other"
        self.save()
        with self.assertRaises(PostconditionBlocked):
            self.verify()

    def test_wrong_state(self):
        self.record["state"] = "PREPARING"
        self.save()
        with self.assertRaises(PostconditionBlocked):
            self.verify()

    def test_payload_modified(self):
        self.payload.write_bytes(b"changed")
        with self.assertRaises(PostconditionBlocked):
            self.verify()

    def test_wrong_inventory(self):
        self.record["installed_hashes"] = {}
        self.save()
        with self.assertRaises(PostconditionBlocked):
            self.verify()

    def test_wrong_image_size(self):
        self.image.write_bytes(b"short")
        with self.assertRaises(PostconditionBlocked):
            self.verify()

    def test_symlink_payload(self):
        target = self.payload.with_name("other")
        self.payload.rename(target)
        self.payload.symlink_to(target)
        with self.assertRaises(PostconditionBlocked):
            self.verify()

    def test_dependency_postcondition(self):
        with patch("local_postconditions.inspect_dependencies",
                   return_value={"debian_packages":["mtools"]}):
            with self.assertRaises(PostconditionBlocked):
                verify_dependencies()

    def test_failed_verification_stops_real_checkpoint_loop(self):
        steps = [Mock() for _ in range(4)]
        checks = dict(dependencies=Mock(), tailscale=Mock(),
                      prepare=Mock(side_effect=PostconditionBlocked("fixture")),
                      commission=Mock())
        with self.assertRaises(PostconditionBlocked):
            run_checkpointed_sequence(self.checkpoint, "QA", *steps,
                                      postconditions=checks)
        self.assertEqual(load_checkpoint(self.checkpoint)["state"], "FAILED")
        self.assertEqual(load_checkpoint(self.checkpoint)["stage"], "prepare")
        steps[3].assert_not_called()
        checks["commission"].assert_not_called()

    def test_successful_verification_order(self):
        calls = []
        names = ("dependencies", "tailscale", "prepare", "commission")
        def step(name):
            return lambda *args: calls.append(("execute", name))
        def check(name):
            return lambda: calls.append(("verify", name))
        run_checkpointed_sequence(self.checkpoint, "QA",
                                  *(step(name) for name in names),
                                  postconditions={name:check(name) for name in names})
        self.assertEqual(calls, [(action,name) for name in names
                                for action in ("execute","verify")])
        self.assertEqual(load_checkpoint(self.checkpoint)["state"], "COMPLETED")

    def test_incomplete_verifier_map_blocked(self):
        step = Mock()
        with self.assertRaises(LocalInstallBlocked):
            run_checkpointed_sequence(self.checkpoint, "QA", step, step,
                                      step, step, postconditions={})
        step.assert_not_called()


if __name__ == "__main__":
    unittest.main(verbosity=2)
PY
python3 -B - <<'PY'
from pathlib import Path
p=Path("installer/setup/test_all.sh")
s=p.read_text()
marker='echo "===== GIT VALIDATION ====="'
assert s.count(marker)==1
p.write_text(s.replace(marker,'echo "===== LOCAL INSTALLATION POSTCONDITIONS ====="\npython3 -B installer/setup/test_local_postconditions.py\n\n'+marker))
PY
python3 -B installer/setup/test_local_postconditions.py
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
Path("docs/LOCAL-EXECUTION-VERIFICATION.json").write_text(json.dumps({
    "step":136,"baseline_commit":"4a84c3f7753ac035474b418c3a7e6b8d003cd4f5",
    "new_tests":11,"local_execution_postconditions_wired":True,
    "disposable_file_checks_tested":True,"checkpoint_failure_path_tested":True,
    "live_privileged_postconditions_tested":False,"remote_execution_enabled":False,
    "installation_performed":False,"production_qualified":False
},indent=2)+"\n")
PY
cat >> installer/setup/PROGRESS.md <<'EOF'

## Step 136 - Original local execution postconditions

- Wire real read-only postconditions into the existing protected local installer.
- Dependency and Tailscale executable checks; preparation/commissioning record,
  trusted payload hashes, USB image metadata, HTTP and mount checks.
- Checkpoint advances only after the stage postcondition returns successfully.
- Eleven tests using disposable files and synthetic execution callbacks.
- Full regressions and actual package preflight rerun.
- No new remote privileges or bypass of existing local console safeguards.
- Live postcondition behavior and hardware remain unqualified.
- No operational Raspberry Pi changes.
EOF
git add installer/setup/local_install.py installer/setup/local_postconditions.py installer/setup/test_local_postconditions.py installer/setup/test_all.sh installer/setup/PROGRESS.md docs/LOCAL-EXECUTION-VERIFICATION.json
git diff --cached --check
git commit -m "Verify original local installation stages before advancing checkpoints"
if ! git push; then exit 75; fi
)
set +e
run_step >"$LOG" 2>&1
RESULT=$?
set -e
if [ "$RESULT" -eq 0 ]; then
    echo "STEP 136 COMPLETE"
    git log -1 --oneline
    echo "Working Pi: Untouched"
elif [ "$RESULT" -eq 75 ]; then
    echo "STEP 136 TESTS PASSED; PUSH PENDING"
    echo "Run git push when connectivity returns."
    git log -1 --oneline
else
    echo "STEP 136 FAILED"
    tail -n 40 "$LOG"
fi
echo "Full log: $LOG"
exit "$RESULT"
