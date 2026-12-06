"""No real systemd, loop mounts, or live USB access. Run with source directory argument."""
import contextlib
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import runpy
import shutil
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
SOURCES = Path(sys.argv.pop(1)) if len(sys.argv)>1 else Path('/opt/cloudstick-storage')
core = runpy.run_path(str(SOURCES/'storage_core.py'))
coordinator = runpy.run_path(str(SOURCES/'coordinator.py'))
recovery = runpy.run_path(str(SOURCES/'CloudStick_Storage_Stage07.py'))
m9 = runpy.run_path(str(SOURCES/'CloudStick_Storage_Stage09.py'))
# Use exactly the candidate backup source with only its dependency location substituted.
ns = {'__name__':'fixture_backup'}
text = (HERE/'file_backup.py').read_text().replace('/opt/cloudstick-storage/storage_core.py', str(SOURCES/'storage_core.py'))
exec(compile(text, str(HERE/'file_backup.py'), 'exec'), ns)
spec = importlib.util.spec_from_file_location('executor', HERE/'backup_executor.py')
e = importlib.util.module_from_spec(spec); spec.loader.exec_module(e)

class Test(unittest.TestCase):
    def test_existing_core(self): core['self_test']()
    def test_mask_recovery(self): recovery['self_test']()
    def test_old_orchestration(self): m9['preparation_self_test']()
    def test_streaming_archive_and_cancel(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t); src=root/'source'; src.mkdir(); out=root/'out'; out.mkdir()
            img=root/'source.img'; img.write_bytes(b'fixture-image')
            (src/'nested').mkdir(); (src/'empty').mkdir(); (src/'nested'/'a.bin').write_bytes(os.urandom(1048576)); (src/'zero').touch()
            fixture_identity=dict(label='TEST',serial='12345678',sector_bytes=512,sectors_per_cluster=1)
            def meta(r, entries): return {n:(0x20,int((r/n).stat().st_mtime)) for n in entries}
            with patch.dict(ns['CORE'], {'fat_identity':lambda p:fixture_identity,'metadata':meta}):
                with patch.dict(ns, {'RESERVE':0,'HEADROOM':0}):
                    calls=[0]
                    def cancel():
                        calls[0]+=1
                        if calls[0]==5: raise RuntimeError('cancel')
                    with self.assertRaisesRegex(RuntimeError,'cancel'):
                        ns['_create_archive'](src,out,img,checkpoint=cancel)
                    self.assertFalse((out/'backup.verified.zip').exists())
                    (out/'backup.partial.zip').unlink()
                    r=ns['_create_archive'](src,out,img,checkpoint=lambda:None)
                    p=out/'backup.verified.zip'; self.assertEqual(core['digest'](p),r['archive_sha256'])
                    self.assertEqual(r['files'],2); self.assertEqual(r['directories'],2)
                    self.assertEqual(img.read_bytes(),b'fixture-image')
    def fixture(self, root, failure=None):
        state=root/'state'; state.mkdir(mode=0o700); ops=state/'operations';ops.mkdir(mode=0o700)
        backups=root/'backups';backups.mkdir(mode=0o700); live=root/'live.img';live.write_bytes(b'original')
        base=root/'units';base.mkdir(); units=recovery['UNITS'];start=recovery['START']
        for u in units:(base/u).write_text(u)
        statuses={u:'active' if u in start else 'inactive' for u in units}
        events=[]; ident=[1,2,8]; held=[False]
        @contextlib.contextmanager
        def locks():
            self.assertFalse(held[0]); held[0]=True
            try: yield lambda: self.assertTrue(held[0])
            finally: held[0]=False
        def run(*args):
            events.append(args)
            if args[:2]==('systemctl','start'):
                self.assertFalse(held[0]);statuses[args[-1]]='active'
            if args[0]=='losetup':return ''
            return ''
        def props(u):return dict(LoadState='loaded',FragmentPath=str(base/u),ActiveState=statuses[u])
        def stop(r, units, checkpoint):
            # Ensure real durable records are present before first service mutation.
            self.assertEqual(coordinator['transaction_status'](state)['state'],'PREPARING')
            checkpoint()
            for u in units:statuses[u]='inactive'
            events.append(('stop',))
            if failure=='stop':raise RuntimeError('injected stop')
        def health():return {'verified':True}
        def create(src,out,image,checkpoint):
            self.assertTrue(held[0]);self.assertEqual(coordinator['transaction_status'](state)['state'],'OFFLINE')
            checkpoint()
            if failure=='backup':raise RuntimeError('injected backup')
            (out/'backup.verified.zip').write_bytes(b'backup')
            return dict(result='BACKUP_VERIFIED',archive_sha256=hashlib.sha256(b'backup').hexdigest())
        @contextlib.contextmanager
        def mounted(*a):yield a[1]
        owner=os.geteuid()
        r=types.SimpleNamespace(**{k:recovery[k] for k in ('syncdir','journal','atomic_bytes')},BASE=base,UNITS=units,START=start,props=props,image_id=lambda:ident,reload=lambda:None)
        # Adapt owner only for nonroot fixtures; actual recovery functions are used.
        for name in ('snapshot','load','prevalidate','install_masks','restore_files'):
            def wrap(*args,_fn=recovery[name]):
                a=list(args); idx=3 if len(a)>3 and name!='load' else 2
                # load(w, units, owner), all other APIs have owner at index 3.
                idx=2 if _fn.__name__=='load' else 3
                a[idx]=owner
                return _fn(*a)
            setattr(r,name,wrap)
        m={'guard':lambda r:None,'mount_ok':lambda:None,'detached_controller':lambda:None,'stop_before_mask':stop,'run':run}
        s=types.SimpleNamespace(existing_locks=locks,offline_gate=lambda:None,masked_inactive=lambda u:True,MASK_REQUIRED=units)
        cc=dict(coordinator,verify_services_restored=health)
        co=dict(core,run=lambda *a:None,image_identity=lambda p:(1,2,8,3,4),mounted=mounted)
        return state,ops,backups,live,base,cc,m,s,r,co,{'_create_archive':create},events
    def execute_fixture(self, failure=None, change_unit=False):
        with tempfile.TemporaryDirectory() as t:
            state,ops,backups,live,base,c,m,s,r,co,b,events=self.fixture(Path(t),failure)
            with patch.multiple(e,STATE=state,OPS=ops,BACKUPS=backups,LIVE=live,private=lambda p:None,check_mount=lambda *a:None):
                with patch('pathlib.Path.exists',autospec=True,side_effect=lambda p: False if str(p).startswith('/sys/') else os.path.exists(p)):
                    if failure:
                        with self.assertRaisesRegex(RuntimeError,'injected'):
                            e.perform_backup(c,m,s,r,co,b)
                        rec=e.read_transaction(c); self.assertFalse(rec['backup_verified'])
                        self.assertTrue(c['transaction_status'](state)['recovery_required'])
                    else:
                        rec=e.perform_backup(c,m,s,r,co,b)
                        self.assertTrue(rec['backup_verified'])
                        self.assertTrue((backups/rec['operation_id']/'receipt.json').is_file())
                    if change_unit:
                        p=base/r.UNITS[0];p.unlink();p.write_text('unrecognized')
                        with self.assertRaises(RuntimeError):e.restore_services(c,m,s,r,rec)
                        self.assertEqual(p.read_text(),'unrecognized');return
                    e.restore_services(c,m,s,r,rec)
                    self.assertEqual(c['transaction_status'](state)['state'],'COMPLETED')
                    self.assertEqual(live.read_bytes(),b'original')
                    for u in r.UNITS:self.assertEqual((base/u).read_text(),u)
                    self.assertTrue(any(x[:2]==('systemctl','start') for x in events))
    def test_complete_operation(self): self.execute_fixture()
    def test_recover_interrupted_stop(self): self.execute_fixture('stop')
    def test_recover_interrupted_backup(self): self.execute_fixture('backup')
    def test_unknown_service_refused(self): self.execute_fixture('backup',True)

if __name__=='__main__':unittest.main(verbosity=2)
