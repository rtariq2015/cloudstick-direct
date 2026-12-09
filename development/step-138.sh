#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$HOME/orca/workspaces/cloudstick-direct/unified-installer"
test "$(id -u)" != 0
test "$(git branch --show-current)" = rtariq2015/cloudstick-direct-manager
test "$(git rev-parse HEAD)" = f60fbe1ea2dec0a94db2ff41340cc9d085318df1
test -z "$(git status --porcelain)"
LOGDIR="$HOME/CloudStick-Development-Logs"
mkdir -p "$LOGDIR"
LOG="$LOGDIR/step-138-$(date +%Y%m%d-%H%M%S).log"
echo "STEP 138: Independently authenticated installation request"
run_step() (
set -euo pipefail
cat > installer/agent/trusted_request.py <<'PY'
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
PY
# Add a fixed-policy entry point to the existing unprivileged handoff.
# Legacy test-only entry point remains available; neither grants root access.
python3 -B - <<'PY'
from pathlib import Path
p=Path("installer/agent/install_handoff.py")
s=p.read_text()
marker="    def claim(self, operation_id, approval_raw, approval_signature,"
assert s.count(marker)==1
s=s.replace(marker,'''    def claim_trusted(self, operation_id, approval_raw, approval_signature,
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

'''+marker)
compile(s,str(p),"exec")
p.write_text(s)
PY
cat > installer/agent/test_trusted_request.py <<'PY'
"""Real disposable OpenSSH signatures and independent trust checks."""
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from device_trust import fingerprint
from installation_plan import InstallationPlan, PlanStore
from install_approval import ApprovalRejected
from install_handoff import InstallHandoff
from operation_store import OperationStore
from release_auth import canonical
from trusted_request import verify_documents, verify_local_request


class SignedRequestTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        cls.root = Path(cls.temp.name)
        cls.keys = {}
        for name in ("owner", "publisher", "host", "other"):
            p = cls.root / name
            subprocess.run(["/usr/bin/ssh-keygen","-q","-t","ed25519",
                            "-N","","-f",str(p)],check=True,timeout=20)
            cls.keys[name] = " ".join(p.with_suffix(".pub").read_text().split()[:2])

    def setUp(self):
        self.plan = InstallationPlan("a"*64)
        self.op = "b"*32
        self.policy = dict(schema=1, owner_key=self.keys["owner"],
                           publisher_key=self.keys["publisher"],
                           device_fingerprint=fingerprint(self.keys["host"]),
                           expected_version="0.5.0~dev1", expected_commit="c"*40)
        self.release = dict(schema=1, product="cloudstick-installer",
                            architecture="all",version="0.5.0~dev1",
                            filename="cloudstick-installer_0.5.0~dev1_all.deb",
                            source_commit="c"*40,sha256="a"*64,size=100)
        now=int(time.time())
        self.approval=dict(schema=1,action="INSTALL",operation_id=self.op,
                           device_fingerprint=self.policy["device_fingerprint"],
                           plan_digest=self.plan.digest(),release_sha256="a"*64,
                           nonce="d"*32,issued=now-5,expires=now+300)

    def sign(self, data, role, namespace):
        raw=canonical(data)
        sig=subprocess.run(["/usr/bin/ssh-keygen","-Y","sign","-f",
                            str(self.root/role),"-n",namespace],
                           input=raw,capture_output=True,check=True,
                           timeout=20).stdout
        return raw,sig

    def arguments(self, owner="owner", publisher="publisher"):
        a,s=self.sign(self.approval,owner,"cloudstick-install-approval")
        r,t=self.sign(self.release,publisher,"cloudstick-release")
        return self.plan.serialize(),a,s,r,t,self.op

    def verify(self, **kwargs):
        return verify_documents(self.policy,*self.arguments(**kwargs))

    def test_valid_signed_request(self):
        result=self.verify()
        self.assertEqual(result["status"],"SIGNED_REQUEST_VERIFIED")
        self.assertFalse(result["installation_authorized"])

    def test_wrong_owner(self):
        with self.assertRaises(RuntimeError):
            self.verify(owner="other")

    def test_wrong_publisher(self):
        with self.assertRaises(RuntimeError):
            self.verify(publisher="other")

    def test_wrong_device(self):
        self.approval["device_fingerprint"]=fingerprint(self.keys["other"])
        with self.assertRaises(ApprovalRejected):
            self.verify()

    def test_wrong_plan(self):
        self.approval["plan_digest"]="e"*64
        with self.assertRaises(ApprovalRejected):
            self.verify()

    def test_wrong_release(self):
        self.release["source_commit"]="e"*40
        with self.assertRaises(ApprovalRejected):
            self.verify()

    def test_expired(self):
        self.approval["issued"]=int(time.time())-200
        self.approval["expires"]=int(time.time())-100
        with self.assertRaises(ApprovalRejected):
            self.verify()

    def test_wrong_operation(self):
        self.approval["operation_id"]="e"*32
        with self.assertRaises(ApprovalRejected):
            self.verify()

    def test_local_policy_required(self):
        with patch("trusted_request.load_device_policy",return_value=self.policy) as load:
            self.assertEqual(verify_local_request(*self.arguments())["status"],
                             "SIGNED_REQUEST_VERIFIED")
            load.assert_called_once()

    def test_trusted_handoff_uses_pinned_policy(self):
        with tempfile.TemporaryDirectory() as td:
            store=OperationStore(Path(td)/"ops")
            self.op=store.create("INSTALL","CORE")
            self.approval["operation_id"]=self.op
            PlanStore(store).bind(self.op,self.plan)
            handoff=InstallHandoff(store)
            _,a,s,r,t,_=self.arguments()
            with patch("device_trust.load_device_policy",return_value=self.policy), \
                 patch.object(handoff,"claim",return_value={"installation_authorized":False}) as claim:
                handoff.claim_trusted(self.op,a,s,Path(td)/"incoming",r,t)
                self.assertEqual(claim.call_args.args[3:6],(
                    self.policy["owner_key"],self.policy["publisher_key"],
                    self.policy["device_fingerprint"]))
                with self.assertRaises(ApprovalRejected):
                    handoff.claim_trusted(self.op,a,s,Path(td)/"incoming",r,t)
                claim.assert_called_once()


if __name__ == "__main__":
    unittest.main(verbosity=2)
PY
python3 -B - <<'PY'
from pathlib import Path
p=Path("installer/setup/test_all.sh")
s=p.read_text()
marker='echo "===== GIT VALIDATION ====="'
assert s.count(marker)==1
p.write_text(s.replace(marker,'echo "===== INDEPENDENTLY SIGNED INSTALLATION REQUEST ====="\npython3 -B installer/agent/test_trusted_request.py\n\n'+marker))
PY
python3 -B installer/agent/test_trusted_request.py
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
Path("docs/TRUSTED-INSTALL-REQUEST.json").write_text(json.dumps({
    "step":138,"baseline_commit":"f60fbe1ea2dec0a94db2ff41340cc9d085318df1",
    "new_tests":10,"actual_disposable_ssh_signatures_verified":True,
    "independent_policy_handoff_entrypoint":True,
    "root_owned_nonce_consumption_implemented":False,
    "privileged_execution_enabled":False,"installation_performed":False,
    "production_qualified":False
},indent=2)+"\n")
PY
cat >> installer/setup/PROGRESS.md <<'EOF'

## Step 138 - Independently signed installation request

- Verify owner approval and release signature against independently pinned keys.
- Bind exact saved plan, release, device identity, operation and expiration.
- Existing unprivileged handoff now offers a fixed-policy entry point.
- Ten tests use real disposable OpenSSH signatures and synthetic handoff.
- Duplicate receipt fails closed; failed handoff requires review, not replay.
- Root-owned nonce consumption, permanent trust provisioning and privileged
  execution remain pending. User-owned SQLite is not root authorization.
- No physical Pi changes or remote connection.
EOF
git add installer/agent/trusted_request.py installer/agent/test_trusted_request.py installer/agent/install_handoff.py installer/setup/test_all.sh installer/setup/PROGRESS.md docs/TRUSTED-INSTALL-REQUEST.json
git diff --cached --check
git commit -m "Bind signed installation requests to independent device trust"
if ! git push; then exit 75; fi
)
set +e
run_step >"$LOG" 2>&1
RESULT=$?
set -e
if [ "$RESULT" -eq 0 ]; then
    echo "STEP 138 COMPLETE"
    git log -1 --oneline
    echo "Working Pi: Untouched"
elif [ "$RESULT" -eq 75 ]; then
    echo "STEP 138 TESTS PASSED; PUSH PENDING"
    echo "Run git push when connectivity returns."
    git log -1 --oneline
else
    echo "STEP 138 FAILED"
    tail -n 40 "$LOG"
fi
echo "Full log: $LOG"
exit "$RESULT"
