import os, runpy, tempfile, unittest, sys
from pathlib import Path
import activation_layout as a
import activation_review as production
CORE=runpy.run_path(sys.argv.pop(1) if len(sys.argv)>1 else '/opt/cloudstick-storage/storage_core.py')
class Tests(unittest.TestCase):
    def fixture(self):
        t=tempfile.TemporaryDirectory(prefix='cloudstick-switch-lab-',dir='/var/tmp');self.addCleanup(t.cleanup)
        w=Path(t.name);(w/'live.img').write_bytes(b'original');(w/'candidate.img').write_bytes(b'newimage');return w
    def assert_completed(self,w):
        self.assertEqual((w/'live.img').read_bytes(),b'newimage');self.assertEqual((w/'rollback.img').read_bytes(),b'original');self.assertFalse((w/'candidate.img').exists())
    def test_complete(self):
        w=self.fixture();a.activate(w,CORE);self.assert_completed(w)
    def test_interruption_boundaries(self):
        for boundary in (1,2,3):
            with self.subTest(boundary=boundary):
                w=self.fixture();calls=[0]
                def fail():
                    calls[0]+=1
                    if calls[0]==boundary:raise RuntimeError('injected interruption')
                with self.assertRaisesRegex(RuntimeError,'injected'):a.activate(w,CORE,fail)
                self.assertTrue((w/'live.img').exists())
                r=a.recover(w,CORE)
                if boundary==1:
                    self.assertEqual(r,'CANCELLED');self.assertEqual((w/'live.img').read_bytes(),b'original');self.assertEqual((w/'candidate.img').read_bytes(),b'newimage')
                else:self.assertEqual(r,'COMPLETED');self.assert_completed(w)
                self.assertEqual(a.recover(w,CORE),r)
    def test_unknown_layout(self):
        w=self.fixture();a.plan(w,CORE);(w/'candidate.img').rename(w/'other');(w/'candidate.img').write_bytes(b'unknown!')
        with self.assertRaises(RuntimeError):a.recover(w,CORE)
        self.assertEqual((w/'live.img').read_bytes(),b'original')
    def test_existing_rollback(self):
        w=self.fixture();(w/'rollback.img').write_bytes(b'existing')
        with self.assertRaises(RuntimeError):a.activate(w,CORE)
        self.assertEqual((w/'rollback.img').read_bytes(),b'existing')
    def test_review_recovery_decisions(self):
        w=self.fixture();j=a.plan(w,CORE);live,cand,old=a.paths(w)
        self.assertEqual(production.finalize_layout(CORE,live,cand,old,j,lambda:None),"BEFORE")
        CORE["exchange"](live,cand)
        calls=[]
        self.assertEqual(production.finalize_layout(CORE,live,cand,old,j,lambda:calls.append(1)),"AFTER")
        self.assertTrue(calls);self.assert_completed(w)
        self.assertEqual(production.finalize_layout(CORE,live,cand,old,j,lambda:self.fail("unexpected offline check")),"AFTER")
    def test_workspace_rejected(self):
        with self.assertRaises(RuntimeError):a.paths(Path('/var/tmp'))
if __name__=='__main__':unittest.main(verbosity=2)
