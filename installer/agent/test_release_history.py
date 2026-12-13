"""Real disposable Debian packages and signatures; never install packages."""
import hashlib
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock
from release_history import ReleaseHistory
from operation_store import OperationBlocked
from release_auth import canonical


class HistoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        root=Path(cls.temp.name)
        cls.key=root/"publisher"
        subprocess.run(["/usr/bin/ssh-keygen","-q","-t","ed25519","-N","","-f",str(cls.key)],check=True)
        cls.public=" ".join(cls.key.with_suffix(".pub").read_text().split()[:2])
        cls.artifacts=[]
        for version in ("0.5.0","0.5.1"):
            tree=root/version
            (tree/"DEBIAN").mkdir(parents=True)
            # Debian requires a 0755 control directory even under a private umask.
            # The enclosing TemporaryDirectory remains private (0700).
            tree.chmod(0o755)
            (tree/"DEBIAN").chmod(0o755)
            (tree/"DEBIAN/control").write_text(
                "Package: cloudstick-installer\nVersion: "+version+
                "\nArchitecture: all\nMaintainer: Test <test@example.invalid>\nDescription: Disposable test fixture\n")
            (tree/"DEBIAN/control").chmod(0o644)
            filename="cloudstick-installer_"+version+"_all.deb"
            path=root/filename
            subprocess.run(["/usr/bin/dpkg-deb","--build",str(tree),str(path)],
                           check=True,stdout=subprocess.DEVNULL)
            raw=canonical(dict(schema=1,product="cloudstick-installer",
                architecture="all",version=version,filename=filename,
                source_commit="a"*40,sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                size=path.stat().st_size))
            sig=subprocess.run(["/usr/bin/ssh-keygen","-Y","sign","-f",str(cls.key),
                "-n","cloudstick-release"],input=raw,capture_output=True,check=True).stdout
            cls.artifacts.append((path,raw,sig))

    def setUp(self):
        self.local=tempfile.TemporaryDirectory()
        self.addCleanup(self.local.cleanup)
        self.directory=Path(self.local.name)/"history"
        self.h=ReleaseHistory(self.directory,self.public)
        self.old,self.new=[self.h.retain(*a) for a in self.artifacts]
        self.check=Mock(return_value=True)

    def select(self,sha,current=None,approved=True):
        return self.h.select(sha,expected_current=current,approved=approved,
                             verify_callback=self.check)

    def test_signed_artifacts_retained(self):
        self.assertNotEqual(self.old,self.new)
        self.assertIsNone(self.h.status()["current_sha"])

    def test_select_and_restore(self):
        self.select(self.old)
        self.select(self.new,self.old)
        result=self.h.rollback(expected_current=self.new,approved=True,verify_callback=self.check)
        self.assertEqual(result["current_sha"],self.old)
        self.assertEqual(result["previous_sha"],self.new)
        self.assertFalse(result["live_rollback_performed"])

    def test_history_survives_reopen(self):
        self.select(self.old)
        self.select(self.new,self.old)
        self.h=ReleaseHistory(self.directory,self.public)
        self.assertEqual(self.h.status()["previous_sha"],self.old)

    def test_failed_candidate_preserves_selection(self):
        self.select(self.old)
        self.check.return_value=False
        with self.assertRaises(OperationBlocked):
            self.select(self.new,self.old)
        self.assertEqual(self.h.status()["current_sha"],self.old)

    def test_stale_selection_rejected(self):
        self.select(self.old)
        with self.assertRaises(OperationBlocked):
            self.select(self.new)

    def test_approval_required(self):
        with self.assertRaises(OperationBlocked):
            self.select(self.old,approved=False)
        self.check.assert_not_called()

    def test_no_previous_release(self):
        self.select(self.old)
        with self.assertRaises(OperationBlocked):
            self.h.rollback(expected_current=self.old,approved=True,verify_callback=self.check)

    def test_corrupt_previous_blocks_update(self):
        self.select(self.old)
        path=self.h.staging.directory/(self.old+".deb")
        path.chmod(0o600)
        path.write_bytes(b"corrupt")
        with self.assertRaises(RuntimeError):
            self.select(self.new,self.old)
        self.assertEqual(self.h.status()["current_sha"],self.old)

    def test_invalid_signature_rejected(self):
        path,raw,sig=self.artifacts[0]
        with self.assertRaises(RuntimeError):
            self.h.retain(path,raw,b"invalid")

    def test_unknown_release_rejected(self):
        with self.assertRaises(OperationBlocked):
            self.select("f"*64)


if __name__=="__main__":
    unittest.main(verbosity=2)
