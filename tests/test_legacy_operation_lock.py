"""Synthetic legacy admission; no device commands or protected path access."""
import hashlib
import json
import os
from pathlib import Path
import runpy
import tempfile
from contextlib import contextmanager
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]/'installer/payload/opt/cloudstick-storage'
SOURCE = Path(os.environ.get('LEGACY_TEST_SOURCE', ROOT/'CloudStick_Storage_Stage09.py'))

class Admission(unittest.TestCase):
    def setUp(self):
        self.ns=runpy.run_path(str(SOURCE)); self.g=self.ns['restore'].__globals__
        self.c=runpy.run_path(str(ROOT/'coordinator.py'))

    def test_entrypoint_admission(self):
        for action in ('prepare','recover'):
            for state in ('IDLE','COMPLETED','OFFLINE','PREPARING','UNKNOWN','BUSY','MOUNT','UNSAFE_JOURNAL','UNSAFE_LOCK'):
                with self.subTest(action=action,state=state), tempfile.TemporaryDirectory() as tmp:
                    folder=Path(tmp); folder.chmod(0o700)
                    if state not in ('IDLE','BUSY','MOUNT'):
                        journal=folder/'transaction.json'; journal.write_text(json.dumps({'state':state})); journal.chmod(0o644 if state=='UNSAFE_JOURNAL' else 0o600)
                    if state=='UNSAFE_LOCK':
                        lock=folder/'operation.lock';lock.write_text('');lock.chmod(0o644)
                    coordinator=SimpleNamespace(TRANSACTIONS=folder,operation_lock=self.c['operation_lock'],require_idle=self.c['require_idle'])
                    events=[]
                    @contextmanager
                    def old_lock():
                        # A second acquisition must fail while admitted work executes.
                        with self.assertRaises(RuntimeError):
                            with coordinator.operation_lock(folder): pass
                        events.append('old'); yield lambda:None
                    m4=SimpleNamespace(existing_locks=old_lock)
                    def admitted(*a):
                        with m4.existing_locks(): events.append('mutation')
                    def query(*args):
                        self.assertEqual(args,('findmnt','-rn','-o','TARGET'))
                        return str(folder/'operations'/'fixture'/'source-mount') if state=='MOUNT' else '/mnt/cloudstick_ro'
                    argv=['legacy',action]+(['--gib','8'] if action=='prepare' else [])
                    with patch.dict(self.g,load_deps=lambda:(m4,object()),physical_console=lambda:None,
                            load_coordinator=lambda:coordinator,run=query,
                            _prepare_admitted=admitted,_restore_admitted=admitted),patch('sys.argv',argv):
                        if state=='BUSY':
                            with coordinator.operation_lock(folder):
                                with self.assertRaises(RuntimeError): self.ns['main']()
                        elif state in ('IDLE','COMPLETED'): self.ns['main']()
                        else:
                            with self.assertRaises(RuntimeError): self.ns['main']()
                    self.assertEqual(events,['old','mutation'] if state in ('IDLE','COMPLETED') else [])
                    if state=='UNSAFE_LOCK':(folder/'operation.lock').chmod(0o600)
                    with coordinator.operation_lock(folder): pass

    def test_original_entrypoint_busy_and_foreign_refuse_before_usb_lock(self):
        for state in ('BUSY','OFFLINE','PREPARING','UNKNOWN'):
            with self.subTest(state=state),tempfile.TemporaryDirectory() as tmp:
                folder=Path(tmp);folder.chmod(0o700)
                if state!='BUSY':
                    p=folder/'transaction.json';p.write_text(json.dumps({'state':state}));p.chmod(0o600)
                c=SimpleNamespace(TRANSACTIONS=folder,operation_lock=self.c['operation_lock'],require_idle=self.c['require_idle'])
                old=Mock(side_effect=AssertionError('USB lock reached before shared admission'))
                m4=SimpleNamespace(existing_locks=old)
                with patch.dict(self.g,load_deps=lambda:(m4,object()),physical_console=lambda:None,
                        load_coordinator=lambda:c,guard=lambda *a:None,run=Mock(side_effect=AssertionError('command forbidden'))),patch('sys.argv',['legacy','recover']):
                    if state=='BUSY':
                        with c.operation_lock(folder):
                            with self.assertRaises(RuntimeError):self.ns['main']()
                    else:
                        with self.assertRaises(RuntimeError):self.ns['main']()
                old.assert_not_called()

    def test_restore_holds_shared_through_services_verification_and_exception(self):
        for failure in (False,True):
            with self.subTest(failure=failure),tempfile.TemporaryDirectory() as tmp:
                folder=Path(tmp);folder.chmod(0o700); events=[]
                def held(label):
                    with self.assertRaises(RuntimeError):
                        with self.c['operation_lock'](folder): pass
                    events.append(label)
                @contextmanager
                def old(): held('old');yield lambda:held('checkpoint');events.append('old-released')
                m4=SimpleNamespace(existing_locks=old)
                journal={'image':[1], 'active':['unit']}
                m7=SimpleNamespace(UNITS=['unit'], START=['unit'], load=lambda *a:journal,image_id=lambda:[1],
                    restore_files=lambda *a:held('restore'),reload=lambda:held('reload'),journal=lambda *a:held('journal'))
                def query(*args):
                    if args==('findmnt','-rn','-o','TARGET'): return ''
                    self.assertEqual(args[:2],('systemctl','start'));held('start');return ''
                def verify(*a):
                    held('verify')
                    if failure: raise RuntimeError('synthetic verification failure')
                c=SimpleNamespace(TRANSACTIONS=folder,operation_lock=self.c['operation_lock'],require_idle=self.c['require_idle'])
                with patch.dict(self.g,WORK=folder,load_coordinator=lambda:c,run=query,guard=lambda *a:None,
                        check_preparation_released=lambda *a:held('mount-check'),detached_controller=lambda:held('detach'),verify_restored=verify):
                    if failure:
                        with self.assertRaises(RuntimeError):self.ns['restore'](m4,m7)
                        self.assertNotIn('journal',events)
                    else:self.ns['restore'](m4,m7)
                self.assertLess(events.index('old-released'),events.index('start'))
                with self.c['operation_lock'](folder):pass

    def test_prepare_calls_internal_restore_without_recursive_acquire(self):
        # AST proof complements runtime shared wrapper tests; full preparation's
        # existing device gates are deliberately not executed by this fixture.
        import ast
        tree=ast.parse(SOURCE.read_text())
        body=next(x for x in tree.body if isinstance(x,ast.FunctionDef) and x.name=='_prepare_admitted')
        calls=[x.func.id for x in ast.walk(body) if isinstance(x,ast.Call) and isinstance(x.func,ast.Name)]
        self.assertIn('_restore_admitted',calls);self.assertNotIn('restore',calls)

    def test_full_prepare_to_restore_holds_one_shared_lock(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);root.chmod(0o700);state=root/'state';state.mkdir(mode=0o700)
            live=root/'fixture';live.write_bytes(b'x');work=root/'work'
            previous=root/'storage-v081-rehearsal';previous.mkdir();(previous/'offline-confirmed').touch()
            events=[]; depth=[0]
            @contextmanager
            def operation(folder):
                self.assertEqual(depth[0],0);depth[0]+=1;events.append('shared')
                try:
                    with self.c['operation_lock'](folder):yield
                finally:depth[0]-=1
            def held(label):
                self.assertEqual(depth[0],1)
                with self.assertRaises(RuntimeError):
                    with self.c['operation_lock'](state):pass
                events.append(label)
            @contextmanager
            def old():held('old');yield lambda:held('check')
            journal={'image':[1],'active':['fixture.service'],'state':'OFFLINE'}
            m4=SimpleNamespace(TOOLS=(),existing_locks=old,options04=lambda *a:[{'gib':8,'eligible_by_space_only':True}],offline_gate=lambda:held('offline'))
            def load(path,*a):return journal if path==work else {'state':'RESTORED'}
            def props(unit):return {'LoadState':'loaded','FragmentPath':str(root/unit),'ActiveState':'active'}
            m7=SimpleNamespace(private=lambda *a:None,load=load,UNITS=['fixture.service'],START=['fixture.service'],
                props=props,syncdir=lambda *a:None,image_id=lambda:[1],snapshot=lambda *a:journal,
                install_masks=lambda *a:held('mask'),reload=lambda:held('reload'),inactive_mask=lambda *a:True,
                journal=lambda *a:held('journal'),atomic_bytes=lambda p,b,m:p.write_bytes(b),restore_files=lambda *a:held('restore'))
            def query(*args):
                if args==('findmnt','-rn','-o','TARGET'):return ''
                self.assertEqual(args[:2],('systemctl','start'));held('start');return ''
            def offline(*a):held('preparation');return dict(target_bytes=8,files_verified=1,directories_verified=0)
            c=SimpleNamespace(TRANSACTIONS=state,operation_lock=operation,require_idle=self.c['require_idle'])
            with patch.dict(self.g,ROOT=root,WORK=work,LIVE=live,BASE=root,load_coordinator=lambda:c,
                    guard=lambda *a:None,mount_ok=lambda:held('mount'),detached_controller=lambda:held('detach'),
                    run=query,stop_before_mask=lambda *a,**k:held('stop'),prepare_offline=offline,
                    check_preparation_released=lambda *a:held('released'),verify_restored=lambda *a:held('verified')):
                self.ns['prepare'](m4,m7,8)
            self.assertEqual(events.count('shared'),1);self.assertEqual(events.count('old'),2)
            self.assertLess(events.index('preparation'),events.index('restore'))
            self.assertLess(events.index('start'),events.index('verified'));self.assertEqual(depth[0],0)

    def test_dependency_admission(self):
        # Virtual protected filesystem. All unlisted paths and commands raise.
        code=Path('/opt/cloudstick-storage'); release=code/'backup-release-v1'
        names=['coordinator.py','storage_core.py','CloudStick_Storage_Stage04.py','CloudStick_Storage_Stage07.py','CloudStick_Storage_Stage09.py','file_backup.py']
        blobs={((release if n=='file_backup.py' else code)/n): b'def verify_components(): pass\n' for n in names}
        pins={n:hashlib.sha256(blobs[(release if n=='file_backup.py' else code)/n]).hexdigest() for n in names}
        pinfile=release/'backup_executor_pins.json';blobs[pinfile]=json.dumps(pins).encode()
        for bad in (None,code,release,pinfile,code/'coordinator.py','mismatch','symlink','owner','hardlink','components'):
            with self.subTest(bad=bad):
                def lstat(p):
                    self.assertIn(p,[code,release,*blobs])
                    directory=p in (code,release)
                    mode=(0o40755 if directory else 0o100644)
                    if p==bad: mode|=0o020
                    if bad=='symlink' and p==pinfile:mode=0o120777
                    return SimpleNamespace(st_mode=mode,st_uid=1 if bad=='owner' else 0,st_nlink=2 if bad=='hardlink' else 1)
                def read(p):
                    self.assertIn(p,blobs)
                    if bad=='mismatch' and p==code/'coordinator.py':return b'raise AssertionError("must not execute")'
                    if bad=='components' and p==code/'coordinator.py':return b'changed'
                    return blobs[p]
                with patch.object(Path,'lstat',lstat),patch.object(Path,'resolve',lambda p:p),patch.object(Path,'read_bytes',read),patch.object(Path,'read_text',lambda p:read(p).decode()),patch('subprocess.run',side_effect=AssertionError('command forbidden')):
                    if bad is None:self.ns['load_coordinator']()
                    else:
                        with self.assertRaises(RuntimeError):self.ns['load_coordinator']()

if __name__=='__main__':unittest.main(verbosity=2)
