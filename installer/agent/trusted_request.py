"""Independently verify an installation request before any privileged handoff.

No user-owned receipt is accepted as authority. This module validates signed
documents against the locally pinned policy, but does not consume a nonce,
grant privileges, execute an installer, or claim installation success.
"""
import time

from device_trust import load_device_policy
from install_approval import ApprovalRejected, parse, verify_signature
from installation_plan import InstallationPlan
from release_auth import verify_manifest


def verify_documents(policy, plan_text, approval_raw, approval_signature,
                     release_raw, release_signature, operation_id):
    plan = InstallationPlan.deserialize(plan_text)
    if plan.serialize() != plan_text:
        raise ApprovalRejected("Noncanonical installation plan")

    manifest = verify_manifest(
        release_raw, release_signature, policy["publisher_key"]
    )
    approval = parse(approval_raw)
    verify_signature(approval_raw, approval_signature, policy["owner_key"])

    if (
        policy["owner_key"] == policy["publisher_key"]
        or manifest["version"] != policy["expected_version"]
        or manifest["source_commit"] != policy["expected_commit"]
        or manifest["sha256"] != plan.release_sha256
        or approval["device_fingerprint"] != policy["device_fingerprint"]
        or approval["operation_id"] != operation_id
        or approval["plan_digest"] != plan.digest()
        or approval["release_sha256"] != manifest["sha256"]
    ):
        raise ApprovalRejected("Signed request does not match device policy")

    if not approval["issued"] <= int(time.time()) < approval["expires"]:
        raise ApprovalRejected("Owner approval is not currently valid")

    return {
        "status": "SIGNED_REQUEST_VERIFIED",
        "operation_id": operation_id,
        "device_fingerprint": approval["device_fingerprint"],
        "plan_digest": plan.digest(),
        "release_sha256": manifest["sha256"],
        "release_size": manifest["size"],
        "nonce": approval["nonce"],
        "expires": approval["expires"],
        "installation_authorized": False,
        "installation_performed": False,
    }


def verify_local_request(plan_text, approval_raw, approval_signature,
                         release_raw, release_signature, operation_id):
    return verify_documents(
        load_device_policy(), plan_text, approval_raw, approval_signature,
        release_raw, release_signature, operation_id,
    )
