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
