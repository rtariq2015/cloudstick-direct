#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$HOME/orca/workspaces/cloudstick-direct/unified-installer"
test "$(id -u)" != 0
test "$(git branch --show-current)" = rtariq2015/cloudstick-direct-manager
test "$(git rev-parse HEAD)" = 9807c5d9bf8f98ad618d2c80877974bb90c84096
test -z "$(git status --porcelain)"
LOGDIR="$HOME/CloudStick-Development-Logs"
mkdir -p "$LOGDIR"
LOG="$LOGDIR/step-128-$(date +%Y%m%d-%H%M%S).log"
echo "STEP 128: Signed installation approval boundary"
run_step() (
set -euo pipefail
cat > installer/agent/install_approval.py <<'PY'
"""Development-only signed owner approval receipt.

A verified receipt is not root authorization. The local database and
caller-supplied trust policy are not a production privilege boundary.
No system command or installation handler is invoked.
"""
import json
import re
import subprocess
import tempfile
import time
from pathlib import Path

from installation_plan import InstallationPlan
from release_auth import canonical, unique_fields, validate_public_key

NAMESPACE = "cloudstick-install-approval"
PRINCIPAL = "cloudstick-owner"
MAX_AGE = 900


class ApprovalRejected(RuntimeError):
    pass


def verify_signature(raw, signature, owner_key):
    key = validate_public_key(owner_key)
    if (type(signature) is not bytes or not 1 <= len(signature) <= 16384
            or not signature.startswith(b"-----BEGIN SSH SIGNATURE-----")):
        raise ApprovalRejected("Invalid approval signature")
    with tempfile.TemporaryDirectory(prefix="cloudstick-approval-") as td:
        signers = Path(td) / "signers"
        sig = Path(td) / "approval.sig"
        signers.write_text(PRINCIPAL + ' namespaces="' + NAMESPACE + '" ' + key + "\n")
        sig.write_bytes(signature)
        signers.chmod(0o600)
        sig.chmod(0o600)
        try:
            result = subprocess.run(
                ["/usr/bin/ssh-keygen", "-Y", "verify", "-f", str(signers),
                 "-I", PRINCIPAL, "-n", NAMESPACE, "-s", str(sig)],
                input=raw, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                timeout=15, check=False,
                env={"PATH": "/usr/bin:/bin", "LANG": "C"},
            )
        except (OSError, subprocess.TimeoutExpired):
            raise ApprovalRejected("Approval verification unavailable") from None
        if result.returncode:
            raise ApprovalRejected("Owner signature rejected")


def parse(raw):
    if type(raw) is not bytes or not 1 <= len(raw) <= 8192:
        raise ApprovalRejected("Invalid approval size")
    try:
        data = json.loads(raw, object_pairs_hook=unique_fields)
        if not isinstance(data, dict) or set(data) != {
            "schema", "action", "operation_id", "device_fingerprint",
            "plan_digest", "release_sha256", "nonce", "issued", "expires",
        }:
            raise ValueError()
        if type(data["schema"]) is not int or data["schema"] != 1:
            raise ValueError()
        if data["action"] != "INSTALL":
            raise ValueError()
        for field, pattern in (
            ("operation_id", r"[a-f0-9]{32}"),
            ("nonce", r"[a-f0-9]{32}"),
            ("device_fingerprint", r"SHA256:[A-Za-z0-9+/]{43}"),
            ("plan_digest", r"[a-f0-9]{64}"),
            ("release_sha256", r"[a-f0-9]{64}"),
        ):
            if not isinstance(data[field], str) or not re.fullmatch(pattern, data[field]):
                raise ValueError()
        if any(type(data[k]) is not int for k in ("issued", "expires")):
            raise ValueError()
        if not 0 < data["expires"] - data["issued"] <= MAX_AGE:
            raise ValueError()
        if canonical(data) != raw:
            raise ValueError()
        return data
    except (ValueError, TypeError, UnicodeError, RecursionError):
        raise ApprovalRejected("Invalid approval document") from None


class ApprovalLedger:
    def __init__(self, store):
        self.store = store
        with store.transaction() as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS install_approval_receipts (
                    operation_id TEXT PRIMARY KEY REFERENCES operations(id),
                    nonce TEXT NOT NULL UNIQUE,
                    device_fingerprint TEXT NOT NULL,
                    plan_digest TEXT NOT NULL,
                    release_sha256 TEXT NOT NULL,
                    expires INTEGER NOT NULL,
                    accepted INTEGER NOT NULL
                )
            """)

    def accept(self, operation_id, raw, signature, owner_key, publisher_key,
               expected_device_fingerprint):
        # Separate software publishing and owner consent roles.
        if validate_public_key(owner_key) == validate_public_key(publisher_key):
            raise ApprovalRejected("Separate owner and publisher keys required")
        data = parse(raw)
        verify_signature(raw, signature, owner_key)
        if (data["operation_id"] != operation_id or
                data["device_fingerprint"] != expected_device_fingerprint):
            raise ApprovalRejected("Approval target mismatch")

        with self.store.transaction() as db:
            record = self.store.read(db, operation_id)
            if (record["kind"], record["component"], record["state"]) != (
                "INSTALL", "CORE", "QUEUED"
            ):
                raise ApprovalRejected("Queued core installation required")
            row = db.execute(
                "SELECT plan, digest FROM installation_plans WHERE operation_id=?",
                (operation_id,),
            ).fetchone()
            if row is None:
                raise ApprovalRejected("Saved plan required")
            plan = InstallationPlan.deserialize(row["plan"])
            if (plan.serialize() != row["plan"] or plan.digest() != row["digest"]
                    or data["plan_digest"] != plan.digest()
                    or data["release_sha256"] != plan.release_sha256):
                raise ApprovalRejected("Approval configuration mismatch")
            now = int(time.time())
            if not data["issued"] <= now < data["expires"]:
                raise ApprovalRejected("Approval expired or not yet valid")
            # Atomic uniqueness checks, even across concurrent processes.
            if db.execute(
                "SELECT 1 FROM install_approval_receipts WHERE operation_id=? OR nonce=?",
                (operation_id, data["nonce"]),
            ).fetchone():
                raise ApprovalRejected("Approval already recorded")
            db.execute(
                "INSERT INTO install_approval_receipts VALUES (?, ?, ?, ?, ?, ?, ?)",
                (operation_id, data["nonce"], data["device_fingerprint"],
                 data["plan_digest"], data["release_sha256"], data["expires"], now),
            )
        return {
            "status": "SIGNED_APPROVAL_RECORDED",
            "operation_id": operation_id,
            "plan_digest": plan.digest(),
            "release_sha256": plan.release_sha256,
            "installation_authorized": False,
            "installation_performed": False,
        }
PY
cat > installer/agent/test_install_approval.py <<'PY'
"""Actual OpenSSH owner signatures and disposable SQLite receipt tests."""
import secrets
import subprocess
import tempfile
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from install_approval import ApprovalLedger, ApprovalRejected, NAMESPACE
from installation_plan import InstallationPlan, PlanStore
from operation_store import OperationStore
from release_auth import canonical, ReleaseRejected


class ApprovalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        cls.root = Path(cls.temp.name)
        for name in ("owner", "publisher"):
            subprocess.run(["/usr/bin/ssh-keygen", "-q", "-t", "ed25519",
                            "-N", "", "-f", str(cls.root / name)],
                           check=True, timeout=15)
        cls.owner = " ".join((cls.root / "owner.pub").read_text().split()[:2])
        cls.publisher = " ".join((cls.root / "publisher.pub").read_text().split()[:2])

    def setUp(self):
        self.case = tempfile.TemporaryDirectory()
        self.addCleanup(self.case.cleanup)
        self.store = OperationStore(Path(self.case.name) / "ops")
        self.op = self.store.create("INSTALL", "CORE")
        self.plan = InstallationPlan("a" * 64, shared_folder="QA-Test",
                                     enable_filen=True, filen_destination="/QA-Backup")
        PlanStore(self.store).bind(self.op, self.plan)
        self.ledger = ApprovalLedger(self.store)
        now = int(time.time())
        self.data = dict(schema=1, action="INSTALL", operation_id=self.op,
                         device_fingerprint="SHA256:" + "B" * 43,
                         plan_digest=self.plan.digest(), release_sha256="a" * 64,
                         nonce=secrets.token_hex(16), issued=now - 1, expires=now + 300)

    def sign(self, raw, key="owner", namespace=NAMESPACE):
        return subprocess.run(
            ["/usr/bin/ssh-keygen", "-Y", "sign", "-f", str(self.root / key),
             "-n", namespace], input=raw, capture_output=True,
            check=True, timeout=15,
        ).stdout

    def accept(self, **changes):
        raw = canonical(self.data)
        args = dict(operation_id=self.op, raw=raw, signature=self.sign(raw),
                    owner_key=self.owner, publisher_key=self.publisher,
                    expected_device_fingerprint="SHA256:" + "B" * 43)
        args.update(changes)
        return self.ledger.accept(**args)

    def test_valid_receipt_does_not_execute(self):
        result = self.accept()
        self.assertEqual(result["status"], "SIGNED_APPROVAL_RECORDED")
        self.assertFalse(result["installation_authorized"])
        self.assertFalse(result["installation_performed"])
        self.assertEqual(self.store.get(self.op)["state"], "QUEUED")

    def test_replay_after_reopen(self):
        self.accept()
        self.ledger = ApprovalLedger(OperationStore(self.store.directory))
        with self.assertRaises(ApprovalRejected):
            self.accept()

    def test_wrong_device(self):
        with self.assertRaises(ApprovalRejected):
            self.accept(expected_device_fingerprint="SHA256:" + "C" * 43)

    def test_wrong_plan(self):
        self.data["plan_digest"] = "b" * 64
        with self.assertRaises(ApprovalRejected):
            self.accept()

    def test_wrong_release(self):
        self.data["release_sha256"] = "b" * 64
        with self.assertRaises(ApprovalRejected):
            self.accept()

    def test_wrong_operation(self):
        self.data["operation_id"] = "b" * 32
        with self.assertRaises(ApprovalRejected):
            self.accept()

    def test_expired(self):
        self.data["issued"] -= 400
        self.data["expires"] -= 400
        with self.assertRaises(ApprovalRejected):
            self.accept()

    def test_future_approval(self):
        self.data["issued"] += 100
        with self.assertRaises(ApprovalRejected):
            self.accept()

    def test_excessive_lifetime(self):
        self.data["expires"] += 1000
        with self.assertRaises(ApprovalRejected):
            self.accept()

    def test_publisher_cannot_sign_owner_approval(self):
        with self.assertRaises(ApprovalRejected):
            self.accept(signature=self.sign(canonical(self.data), key="publisher"))

    def test_same_key_roles_rejected(self):
        with self.assertRaises(ApprovalRejected):
            self.accept(publisher_key=self.owner)

    def test_wrong_signature_namespace(self):
        with self.assertRaises(ApprovalRejected):
            self.accept(signature=self.sign(canonical(self.data), namespace="cloudstick-release"))

    def test_modified_signature(self):
        with self.assertRaises(ApprovalRejected):
            self.accept(signature=b"invalid")

    def test_wrong_operation_state(self):
        self.store.transition(self.op, "FAILED")
        with self.assertRaises(ApprovalRejected):
            self.accept()

    def test_concurrent_replay(self):
        raw = canonical(self.data)
        signature = self.sign(raw)
        def attempt(_):
            try:
                self.ledger.accept(self.op, raw, signature, self.owner,
                                   self.publisher, self.data["device_fingerprint"])
                return True
            except ApprovalRejected:
                return False
        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sorted(pool.map(attempt, range(2))), [False, True])


if __name__ == "__main__":
    unittest.main(verbosity=2)
PY
python3 -B installer/agent/test_install_approval.py
python3 -B - <<'PY'
from pathlib import Path
p = Path("installer/setup/test_all.sh")
s = p.read_text()
marker = 'echo "===== GIT VALIDATION ====="'
assert s.count(marker) == 1
p.write_text(s.replace(marker, 'echo "===== SIGNED INSTALLATION APPROVAL ====="\npython3 -B installer/agent/test_install_approval.py\n\n' + marker))
PY
CLOUDSTICK_REQUIRE_FULL=1 bash installer/setup/test_all.sh
# Re-run actual package preflight from Step 127 in addition to regular suite.
WORK="$(mktemp -d)"
trap 'rm -rf -- "$WORK"' EXIT
HOME="$WORK" bash installer/packaging/build_deb.sh
PACKAGE="$WORK/CloudStick-Builds/cloudstick-installer_0.5.0~dev1_all.deb"
python3 -B installer/packaging/verify_deb.py "$PACKAGE"
python3 -B installer/agent/test_installer_preflight.py "$PACKAGE"
python3 -B - <<'PY'
import json
from pathlib import Path
Path("docs/INSTALL-APPROVAL.json").write_text(json.dumps({
    "step": 128, "baseline_commit": "9807c5d9bf8f98ad618d2c80877974bb90c84096",
    "focused_approval_tests": 15, "actual_ed25519_tests": True,
    "replay_and_concurrency_tests": True, "package_and_preflight_regression": True,
    "disposable_keys_only": True, "production_trust_configured": False,
    "privileged_execution_enabled": False, "installation_performed": False
}, indent=2) + "\n")
PY
cat >> installer/setup/PROGRESS.md <<'EOF'

## Step 128 - Signed owner approval receipts (development)

- Separate owner and publisher signing roles, with independent signature namespace.
- Bind approval to operation, target fingerprint, exact plan and package digest.
- Fifteen focused tests with real disposable Ed25519 signatures.
- Expiry and durable atomic replay prevention, including concurrent submissions.
- Full regression and actual packaged preflight re-run.
- Receipt recording does not change operation state or grant installation privilege.
- Production owner trust, trusted clock, root-owned custody, authenticated target
  binding, fresh preflight reconciliation and consumption at the privileged
  execution boundary remain required. Existing console guards unchanged.
- No installation or operational Pi changes.
EOF
git add installer/agent/install_approval.py installer/agent/test_install_approval.py installer/setup/test_all.sh installer/setup/PROGRESS.md docs/INSTALL-APPROVAL.json
git diff --cached --check
git commit -m "Add signed installation approval receipts with durable replay protection"
git push
)
set +e
run_step >"$LOG" 2>&1
RESULT=$?
set -e
if [ "$RESULT" -eq 0 ]; then
    echo "STEP 128 COMPLETE"
    git log -1 --oneline
    echo "Working Pi: Untouched"
else
    echo "STEP 128 FAILED"
    tail -n 40 "$LOG"
fi
echo "Full log: $LOG"
exit "$RESULT"
