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

    def claim_trusted(self, operation_id, approval_raw, approval_signature,
                      received, release_raw, release_signature):
        from device_trust import load_device_policy
        from trusted_request import verify_documents
        policy = load_device_policy()
        plan = PlanStore(self.store).load(operation_id)
        verify_documents(
            policy, plan.serialize(), approval_raw, approval_signature,
            release_raw, release_signature, operation_id,
        )
        ApprovalLedger(self.store).accept(
            operation_id, approval_raw, approval_signature,
            policy["owner_key"], policy["publisher_key"],
            policy["device_fingerprint"],
        )
        return self.claim(
            operation_id, approval_raw, approval_signature,
            policy["owner_key"], policy["publisher_key"],
            policy["device_fingerprint"], received,
            release_raw, release_signature,
            policy["expected_version"], policy["expected_commit"],
        )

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
