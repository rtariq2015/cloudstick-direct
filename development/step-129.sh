#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$HOME/orca/workspaces/cloudstick-direct/unified-installer"
test "$(id -u)" != 0
test "$(git branch --show-current)" = rtariq2015/cloudstick-direct-manager
test "$(git rev-parse HEAD)" = c333b83c3fcd2bebea4e866087dfbc26928eeb60
test -z "$(git status --porcelain)"
LOGDIR="$HOME/CloudStick-Development-Logs"
mkdir -p "$LOGDIR"
LOG="$LOGDIR/step-129-$(date +%Y%m%d-%H%M%S).log"
echo "STEP 129: Durable approved installation handoff"
run_step() (
set -euo pipefail

cat > installer/agent/install_handoff.py <<'PY'
"""One-shot development handoff, using real authenticated installer preflight.

No privileged action or installation is authorized. A claimed handoff requires
review after interruption; it must never be treated as an installation success.
"""
import time

from install_approval import (
    ApprovalRejected, ApprovalLedger, parse, verify_signature,
)
from installation_plan import InstallationPlan, PlanStore
from installer_preflight import preflight
from release_auth import validate_public_key


class InstallHandoff:
    def __init__(self, store):
        self.store = store
        PlanStore(store)
        ApprovalLedger(store)
        with store.transaction() as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS install_handoffs (
                    operation_id TEXT PRIMARY KEY REFERENCES operations(id),
                    nonce TEXT NOT NULL UNIQUE,
                    plan_digest TEXT NOT NULL,
                    release_sha256 TEXT NOT NULL,
                    claimed INTEGER NOT NULL
                )
            """)

    def check(self, db, operation_id, approval, device_fingerprint):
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
                or approval["plan_digest"] != plan.digest()
                or approval["release_sha256"] != plan.release_sha256):
            raise ApprovalRejected("Plan or release changed")
        if (approval["operation_id"] != operation_id or
                approval["device_fingerprint"] != device_fingerprint):
            raise ApprovalRejected("Device or operation mismatch")
        receipt = db.execute(
            "SELECT * FROM install_approval_receipts WHERE operation_id=?",
            (operation_id,),
        ).fetchone()
        if receipt is None or any(
            receipt[k] != approval[k] for k in (
                "nonce", "device_fingerprint", "plan_digest",
                "release_sha256", "expires",
            )
        ):
            raise ApprovalRejected("Matching approval receipt required")
        now = int(time.time())
        if not approval["issued"] <= receipt["accepted"] <= now < approval["expires"]:
            raise ApprovalRejected("Approval time invalid")
        if db.execute(
            "SELECT 1 FROM install_handoffs WHERE operation_id=? OR nonce=?",
            (operation_id, approval["nonce"]),
        ).fetchone():
            raise ApprovalRejected("Handoff already claimed; review required")
        return plan

    def claim(self, operation_id, approval_raw, approval_signature,
              owner_key, publisher_key, device_fingerprint, received,
              release_raw, release_signature, expected_version, expected_commit):
        if validate_public_key(owner_key) == validate_public_key(publisher_key):
            raise ApprovalRejected("Separate signing roles required")
        approval = parse(approval_raw)
        verify_signature(approval_raw, approval_signature, owner_key)
        with self.store.transaction() as db:
            plan = self.check(db, operation_id, approval, device_fingerprint)

        # Use the actual package and original provisioning planner, not a
        # caller-supplied claim that preflight succeeded.
        result = preflight(
            self.store, operation_id, received, release_raw, release_signature,
            publisher_key, expected_version, expected_commit,
        )
        if (result["status"] != "AUTHENTICATED_PREFLIGHT_COMPLETE"
                or result["plan_digest"] != plan.digest()
                or result["release_sha256"] != plan.release_sha256
                or result["installation_authorized"] is not False
                or result["installation_performed"] is not False):
            raise ApprovalRejected("Preflight mismatch")

        # Claim atomically only on a fresh-ready host. On a laptop, this
        # deliberately stops without recording a claim.
        if result["host"]["fresh_prepare_eligible"] is not True:
            return {
                "status": "HOST_NOT_READY",
                "handoff_claimed": False,
                "installation_authorized": False,
                "installation_performed": False,
            }

        with self.store.transaction() as db:
            plan = self.check(db, operation_id, approval, device_fingerprint)
            if plan.digest() != result["plan_digest"]:
                raise ApprovalRejected("Plan changed during preflight")
            db.execute(
                "INSERT INTO install_handoffs VALUES (?, ?, ?, ?, ?)",
                (operation_id, approval["nonce"], plan.digest(),
                 plan.release_sha256, int(time.time())),
            )

        return {
            "status": "HANDOFF_CLAIMED_REVIEW_REQUIRED",
            "handoff_claimed": True,
            "installation_authorized": False,
            "installation_performed": False,
        }
PY

# Extend the existing actual-signature fixtures rather than duplicate them.
python3 -B - <<'PY'
from pathlib import Path
p = Path("installer/agent/test_install_approval.py")
s = p.read_text()
marker = '\n\nif __name__ == "__main__":'
assert s.count(marker) == 1
extra = '''

    def handoff_args(self):
        raw = canonical(self.data)
        return dict(
            operation_id=self.op, approval_raw=raw,
            approval_signature=self.sign(raw), owner_key=self.owner,
            publisher_key=self.publisher,
            device_fingerprint=self.data["device_fingerprint"],
            received="unused.deb", release_raw=b"fixture",
            release_signature=b"fixture", expected_version="0.5.0~dev1",
            expected_commit="a" * 40,
        )

    def preflight_fixture(self, ready=True):
        return dict(status="AUTHENTICATED_PREFLIGHT_COMPLETE",
                    plan_digest=self.plan.digest(),
                    release_sha256=self.plan.release_sha256,
                    installation_authorized=False, installation_performed=False,
                    host={"fresh_prepare_eligible": ready})

    def test_handoff_requires_receipt(self):
        from install_handoff import InstallHandoff
        from unittest.mock import patch
        with patch("install_handoff.preflight") as probe:
            with self.assertRaises(ApprovalRejected):
                InstallHandoff(self.store).claim(**self.handoff_args())
            probe.assert_not_called()

    def test_handoff_revalidates_signature(self):
        from install_handoff import InstallHandoff
        self.accept()
        args = self.handoff_args()
        args["approval_signature"] = b"invalid"
        with self.assertRaises(ApprovalRejected):
            InstallHandoff(self.store).claim(**args)

    def test_handoff_blocks_unready_host(self):
        from install_handoff import InstallHandoff
        from unittest.mock import patch
        self.accept()
        handoff = InstallHandoff(self.store)
        with patch("install_handoff.preflight", return_value=self.preflight_fixture(False)):
            result = handoff.claim(**self.handoff_args())
        self.assertEqual(result["status"], "HOST_NOT_READY")
        self.assertFalse(result["handoff_claimed"])
        with self.store.transaction() as db:
            self.assertEqual(db.execute("SELECT count(*) FROM install_handoffs").fetchone()[0], 0)

    def test_handoff_replay_after_restart(self):
        from install_handoff import InstallHandoff
        from unittest.mock import patch
        self.accept()
        args = self.handoff_args()
        with patch("install_handoff.preflight", return_value=self.preflight_fixture()):
            result = InstallHandoff(self.store).claim(**args)
            self.assertTrue(result["handoff_claimed"])
            self.assertFalse(result["installation_authorized"])
            self.assertEqual(self.store.get(self.op)["state"], "QUEUED")
            with self.assertRaises(ApprovalRejected):
                InstallHandoff(OperationStore(self.store.directory)).claim(**args)

    def test_handoff_mismatched_preflight(self):
        from install_handoff import InstallHandoff
        from unittest.mock import patch
        self.accept()
        report = self.preflight_fixture()
        report["plan_digest"] = "b" * 64
        with patch("install_handoff.preflight", return_value=report):
            with self.assertRaises(ApprovalRejected):
                InstallHandoff(self.store).claim(**self.handoff_args())

    def test_handoff_expiry_during_preflight(self):
        from install_handoff import InstallHandoff
        from unittest.mock import patch
        self.accept()
        args = self.handoff_args()
        now = int(time.time())
        with patch("install_handoff.time.time", side_effect=[now, self.data["expires"]]):
            with patch("install_handoff.preflight", return_value=self.preflight_fixture()):
                with self.assertRaises(ApprovalRejected):
                    InstallHandoff(self.store).claim(**args)

    def test_handoff_concurrent_claim(self):
        from install_handoff import InstallHandoff
        from unittest.mock import patch
        self.accept()
        handoff = InstallHandoff(self.store)
        args = self.handoff_args()
        def attempt(_):
            try:
                return handoff.claim(**args)["handoff_claimed"]
            except ApprovalRejected:
                return False
        with patch("install_handoff.preflight", return_value=self.preflight_fixture()):
            with ThreadPoolExecutor(max_workers=2) as pool:
                self.assertEqual(sorted(pool.map(attempt, range(2))), [False, True])
'''
p.write_text(s.replace(marker, extra + marker))
PY

# Exercise real package + real publisher signature + real owner signature
# through the complete handoff, with the actual laptop correctly rejected.
python3 -B - <<'PY'
from pathlib import Path
p = Path("installer/agent/test_installer_preflight.py")
s = p.read_text()
marker = '\n\nif __name__ == "__main__":'
assert s.count(marker) == 1
extra = '''

    def test_real_approved_handoff_blocks_laptop(self):
        import secrets
        import time
        from install_approval import ApprovalLedger, NAMESPACE as OWNER_NAMESPACE
        from install_handoff import InstallHandoff

        key = self.root / "owner-key"
        subprocess.run(["/usr/bin/ssh-keygen", "-q", "-t", "ed25519",
                        "-N", "", "-f", str(key)], check=True, timeout=15)
        owner = " ".join(key.with_suffix(".pub").read_text().split()[:2])
        now = int(time.time())
        fingerprint = "SHA256:" + "B" * 43
        approval = canonical(dict(
            schema=1, action="INSTALL", operation_id=self.op,
            device_fingerprint=fingerprint, plan_digest=self.plan.digest(),
            release_sha256=self.plan.release_sha256, nonce=secrets.token_hex(16),
            issued=now - 1, expires=now + 300,
        ))
        signature = subprocess.run(
            ["/usr/bin/ssh-keygen", "-Y", "sign", "-f", str(key),
             "-n", OWNER_NAMESPACE], input=approval, capture_output=True,
            check=True, timeout=15,
        ).stdout
        ApprovalLedger(self.store).accept(
            self.op, approval, signature, owner, self.key, fingerprint)
        result = InstallHandoff(self.store).claim(
            self.op, approval, signature, owner, self.key, fingerprint,
            self.received, self.raw, self.sig, "0.5.0~dev1", COMMIT)
        self.assertEqual(result["status"], "HOST_NOT_READY")
        self.assertFalse(result["handoff_claimed"])
        self.assertFalse(result["installation_authorized"])
        self.assertEqual(self.store.get(self.op)["state"], "QUEUED")
'''
p.write_text(s.replace(marker, extra + marker))
PY

python3 -B installer/agent/test_install_approval.py
WORK="$(mktemp -d)"
trap 'rm -rf -- "$WORK"' EXIT
HOME="$WORK" bash installer/packaging/build_deb.sh
PACKAGE="$WORK/CloudStick-Builds/cloudstick-installer_0.5.0~dev1_all.deb"
python3 -B installer/packaging/verify_deb.py "$PACKAGE"
python3 -B installer/agent/test_installer_preflight.py "$PACKAGE"
CLOUDSTICK_REQUIRE_FULL=1 bash installer/setup/test_all.sh

python3 -B - <<'PY'
import json
from pathlib import Path
Path("docs/INSTALL-HANDOFF.json").write_text(json.dumps({
    "step": 129,
    "baseline_commit": "c333b83c3fcd2bebea4e866087dfbc26928eeb60",
    "new_tests": 8,
    "real_package_and_dual_signature_laptop_rejection": True,
    "atomic_one_shot_handoff_tested_with_synthetic_ready_host": True,
    "privileged_execution_enabled": False,
    "installation_performed": False,
    "production_qualified": False
}, indent=2) + "\n")
PY
cat >> installer/setup/PROGRESS.md <<'EOF'

## Step 129 - Durable signed installation handoff

- Revalidate signed approval and saved receipt before actual package preflight.
- Recheck plan, expiry, operation and target identity before atomic claim.
- Reject unready laptop with actual Debian package and two real signatures.
- Seven additional approval/handoff tests and one real integration test.
- Successful claim path tested only with synthetic readiness.
- Claim is durable but does not change the operation state or grant privilege.
- Existing physical-console safeguards unchanged.
- No automatic execution after claim or interruption.
- Production trust, device identity source, root-owned custody, runtime
  reconciliation, real installation handlers and background worker still pending.
- No operational Raspberry Pi changes.
EOF
git add installer/agent/install_handoff.py installer/agent/test_install_approval.py installer/agent/test_installer_preflight.py docs/INSTALL-HANDOFF.json installer/setup/PROGRESS.md
git diff --cached --check
git commit -m "Bind signed owner approval to authenticated installer preflight and durable handoff"
git push
)
set +e
run_step >"$LOG" 2>&1
RESULT=$?
set -e
if [ "$RESULT" -eq 0 ]; then
    echo "STEP 129 COMPLETE"
    git log -1 --oneline
    echo "Working Pi: Untouched"
else
    echo "STEP 129 FAILED"
    tail -n 40 "$LOG"
fi
echo "Full log: $LOG"
exit "$RESULT"
