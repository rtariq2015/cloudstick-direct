#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$HOME/orca/workspaces/cloudstick-direct/unified-installer"
test "$(id -u)" != 0
test "$(git branch --show-current)" = rtariq2015/cloudstick-direct-manager
test "$(git rev-parse HEAD)" = 7efe6bc1d834b7b113e8525fa308a156b9594c92
test -z "$(git status --porcelain)"
LOGDIR="$HOME/CloudStick-Development-Logs"
mkdir -p "$LOGDIR"
LOG="$LOGDIR/step-127-$(date +%Y%m%d-%H%M%S).log"
echo "STEP 127: Authenticated package to original installer planning integration"
run_step() (
set -euo pipefail
WORK="$(mktemp -d)"
trap 'rm -rf -- "$WORK"' EXIT
# Build the exact committed baseline, without replacing the previous package.
HOME="$WORK" bash installer/packaging/build_deb.sh
PACKAGE="$WORK/CloudStick-Builds/cloudstick-installer_0.5.0~dev1_all.deb"
python3 -B installer/packaging/verify_deb.py "$PACKAGE"

cat > installer/agent/installer_preflight.py <<'PY'
"""Authenticated, unprivileged bridge to the original provisioning planner.

Never installs, starts services, grants privilege, or runs prepare/commission.
A trusted signing key is required; this is not a sandbox for hostile code.
"""
import json
import os
import stat
import subprocess
import tempfile
from pathlib import Path

from installation_plan import PlanStore
from release_auth import verify_manifest, ReleaseRejected
from package_staging import PackageStaging
from package_integrity import verify_package


def command(args):
    return subprocess.run(
        args, stdin=subprocess.DEVNULL, capture_output=True,
        text=True, check=True, timeout=120,
        env={"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "LANG": "C.UTF-8"},
    ).stdout


def preflight(store, operation_id, received, raw, signature,
              trusted_public_key, expected_version, expected_commit):
    if os.geteuid() == 0:
        raise ReleaseRejected("Unprivileged planning only")

    record = store.get(operation_id)
    if (record["kind"], record["component"], record["state"]) != (
        "INSTALL", "CORE", "QUEUED"
    ):
        raise ReleaseRejected("Queued core installation required")

    plan = PlanStore(store).load(operation_id)
    manifest = verify_manifest(raw, signature, trusted_public_key)

    if (manifest["version"] != expected_version
            or manifest["source_commit"] != expected_commit
            or manifest["sha256"] != plan.release_sha256):
        raise ReleaseRejected("Release or plan identity mismatch")

    # The receiver uses a content-addressed filename, not the release name.
    received = Path(received)
    if received.name != manifest["sha256"] + ".deb":
        raise ReleaseRejected("Unexpected incoming package identity")

    with tempfile.TemporaryDirectory(prefix="cloudstick-preflight-") as td:
        folder = Path(td)
        staged = PackageStaging(folder / "staged")
        result = staged.stage(received, manifest["sha256"], manifest["size"])
        artifact = Path(result["path"])
        verify_package(artifact, manifest["sha256"], manifest["size"])

        for field, expected in (
            ("Package", manifest["product"]),
            ("Version", manifest["version"]),
            ("Architecture", manifest["architecture"]),
        ):
            value = command(["/usr/bin/dpkg-deb", "-f", str(artifact), field])
            if value.strip() != expected:
                raise ReleaseRejected("Debian package metadata mismatch")

        control = folder / "control"
        command(["/usr/bin/dpkg-deb", "-e", str(artifact), str(control)])
        if set(p.name for p in control.iterdir()) - {"control", "md5sums"}:
            raise ReleaseRejected("Unexpected package control entry")

        extracted = folder / "extracted"
        command(["/usr/bin/dpkg-deb", "-x", str(artifact), str(extracted)])
        verify_package(artifact, manifest["sha256"], manifest["size"])

        for p in extracted.rglob("*"):
            info = p.lstat()
            if (not (stat.S_ISDIR(info.st_mode) or stat.S_ISREG(info.st_mode))
                    or info.st_mode & 0o022):
                raise ReleaseRejected("Unsafe extracted package entry")

        app = extracted / "usr/lib/cloudstick-installer"

        command(["/usr/bin/python3", "-I", "-B", str(app / "install.py"), "verify"])

        # Execute only the existing fixed, read-only planner.
        output = command([
            "/usr/bin/python3", "-I", "-B",
            str(app / "provision.py"), "plan",
            "--shared-folder", plan.shared_folder,
        ])

        suffix = "\nRead-only plan; no files or services changed.\n"
        if not output.endswith(suffix):
            raise ReleaseRejected("Missing read-only planning confirmation")
        try:
            host = json.loads(output[:-len(suffix)])
        except ValueError:
            raise ReleaseRejected("Invalid provisioner response") from None

        if (not isinstance(host, dict)
                or host.get("planned_shared_folder") != plan.shared_folder
                or type(host.get("fresh_prepare_eligible")) is not bool
                or host.get("installer_enables_public_exposure") is not False):
            raise ReleaseRejected("Provisioner plan mismatch")

        return {
            "status": "AUTHENTICATED_PREFLIGHT_COMPLETE",
            "plan_digest": plan.digest(),
            "release_sha256": manifest["sha256"],
            "components": list(plan.components()),
            "shared_folder": plan.shared_folder,
            "host": host,
            "optional_components_applied": False,
            "operating_mode_applied": False,
            "installation_authorized": False,
            "installation_performed": False,
        }
PY

cat > installer/agent/test_installer_preflight.py <<'PY'
"""Real Debian package integration exercise; no remote or privileged actions."""
import hashlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from installation_plan import InstallationPlan, PlanStore
from operation_store import OperationStore
from installer_preflight import preflight
from release_auth import canonical, NAMESPACE, ReleaseRejected
from diagnostics import ComponentFailure

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "manager"))
from package_receiver import receive

PACKAGE = Path(sys.argv.pop(1)).resolve()
COMMIT = "7efe6bc1d834b7b113e8525fa308a156b9594c92"


class Integration(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        content = PACKAGE.read_bytes()
        sha = hashlib.sha256(content).hexdigest()
        self.data = {
            "schema": 1, "product": "cloudstick-installer",
            "version": "0.5.0~dev1", "architecture": "all",
            "filename": PACKAGE.name, "source_commit": COMMIT,
            "sha256": sha, "size": len(content),
        }
        receive(self.root / "incoming", io.BytesIO(content), sha, len(content))
        self.received = self.root / "incoming" / (sha + ".deb")
        self.store = OperationStore(self.root / "operations")
        self.op = self.store.create("INSTALL", "CORE")
        self.plan = InstallationPlan(sha, shared_folder="QA-Test")
        PlanStore(self.store).bind(self.op, self.plan)
        key = self.root / "key"
        subprocess.run(["/usr/bin/ssh-keygen", "-q", "-t", "ed25519",
                        "-N", "", "-f", str(key)], check=True, timeout=15)
        self.key = " ".join(key.with_suffix(".pub").read_text().split()[:2])
        self.raw = canonical(self.data)
        self.sig = subprocess.run(
            ["/usr/bin/ssh-keygen", "-Y", "sign", "-f", str(key),
             "-n", NAMESPACE], input=self.raw, capture_output=True,
            check=True, timeout=15,
        ).stdout

    def call(self, **changes):
        args = dict(store=self.store, operation_id=self.op,
                    received=self.received, raw=self.raw, signature=self.sig,
                    trusted_public_key=self.key, expected_version="0.5.0~dev1",
                    expected_commit=COMMIT)
        args.update(changes)
        return preflight(**args)

    def test_real_original_planner(self):
        result = self.call()
        self.assertEqual(result["status"], "AUTHENTICATED_PREFLIGHT_COMPLETE")
        self.assertEqual(result["host"]["planned_shared_folder"], "QA-Test")
        self.assertFalse(result["installation_authorized"])
        self.assertFalse(result["installation_performed"])
        self.assertFalse(result["host"]["fresh_prepare_eligible"])
        self.assertEqual(self.store.get(self.op)["state"], "QUEUED")

    def test_wrong_commit_blocked(self):
        with self.assertRaises(ReleaseRejected):
            self.call(expected_commit="a" * 40)

    def test_modified_signature_blocked(self):
        with self.assertRaises(ReleaseRejected):
            self.call(signature=b"invalid")

    def test_modified_received_package_blocked(self):
        self.received.chmod(0o600)
        with self.received.open("r+b") as handle:
            handle.write(b"X")
        with self.assertRaises(ComponentFailure):
            self.call()

    def test_wrong_plan_checksum_blocked(self):
        another = OperationStore(self.root / "another")
        op = another.create("INSTALL", "CORE")
        PlanStore(another).bind(op, InstallationPlan("a" * 64))
        with self.assertRaises(ReleaseRejected):
            self.call(store=another, operation_id=op)

    def test_root_blocked(self):
        with patch("installer_preflight.os.geteuid", return_value=0):
            with self.assertRaises(ReleaseRejected):
                self.call()


if __name__ == "__main__":
    unittest.main(verbosity=2)
PY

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
    "package_source_commit": "7efe6bc1d834b7b113e8525fa308a156b9594c92",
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

- Build and inspect the committed Step 126 Debian package in temporary storage.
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
    grep -E '^PASS: Authenticated package connected|^SUCCESS: Consolidated' "$LOG" || true
    git log -1 --oneline
    echo "Working Pi: Untouched"
else
    echo "STEP 127 FAILED"
    tail -n 40 "$LOG"
fi
echo "Full log: $LOG"
exit "$RESULT"
