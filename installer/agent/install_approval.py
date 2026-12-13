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
