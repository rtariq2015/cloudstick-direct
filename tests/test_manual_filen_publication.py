"""Owned receipt faults, actual storage/update/worker/request methods; no provider."""
import copy
import hashlib
import os
import stat
import unittest
from pathlib import Path
from unittest.mock import patch
from test_manual_filen_integration import maintenance


class Publication(unittest.TestCase):
    def setUp(self):
        import tempfile
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name);self.root.chmod(0o700)
        self.m=maintenance();self.m['MANUAL_CONFIG']=self.root/'config.json'
        self.token=self.m['manual_request']({'action':'session','capability':''})[1]['capability']
        self.prior=dict(id='f'*32,state='completed',verified=1,count=1,category='',updated=10,
                        owner='e'*64,binding='d'*64)
        self.job=dict(id='b'*32,state='verifying',verified=0,count=1,category='',updated=20,
                      owner=hashlib.sha256(self.token.encode()).hexdigest(),binding='c'*64)
        self.m['manual_store']([self.prior,self.job])
        self.m['manual_configuration']=lambda:{'destination':'fixture'}
        self.m['manual_parent_check']=lambda *args,**kwargs:None
        self.m['manual_listing']=lambda *args:{}
        self.m['manual_process']=lambda *args,**kwargs:'a'*64
        class Source:
            status=200;headers={'Content-Length':'1'}
            def __enter__(self):return self
            def __exit__(self,*args):pass
        class Opener:
            def open(self,*args,**kwargs):return Source()
        self.m['urllib']=type('URL',(),{'request':type('Request',(),{
            'build_opener':lambda *args:Opener(),'ProxyHandler':lambda *args:None,
            'Request':lambda *args,**kwargs:None})})

    def request(self,action,**fields):
        return self.m['manual_request']({'action':action,'capability':self.token,**fields})

    def worker(self):
        self.m['run_manual_backup'](self.job,{'files':[{'path':'fixture','size':1}],'source':'a'*64},
                                    {'destination':'fixture'})

    def fault(self,recovery_fails=False,recovery_replace_fails=False):
        real_sync=os.fsync;real_update=self.m['manual_update'];seen=[];trigger=[False]
        real_replace=os.replace
        def replace(*args,**kwargs):
            if trigger[0] and recovery_replace_fails:
                raise OSError('synthetic recovery replace failure')
            return real_replace(*args,**kwargs)
        def fsync(fd):
            if stat.S_ISDIR(os.fstat(fd).st_mode):
                records=self.m['manual_load']()
                if records[-1]['state']=='completed' or (trigger[0] and recovery_fails):
                    trigger[0]=True
                    raise OSError('synthetic directory fsync failure')
            return real_sync(fd)
        def update(job,state,category=''):
            if state=='failed':
                # First legal interleaving after terminal RLock unwinds, before
                # recovery writes; these are actual authenticated request paths.
                for action,fields in [('status',{'job':job['id']}),('cancel',{'job':job['id']}),
                                      ('start',{'preview':'a'*32,'key':'b'*32}),
                                      ('session',{})]:
                    seen.append(self.request(action,**fields))
            return real_update(job,state,category)
        self.m['manual_update']=update
        with patch.object(os,'fsync',side_effect=fsync),patch.object(os,'replace',side_effect=replace):
            try:self.worker()
            except OSError:
                self.assertTrue(recovery_fails or recovery_replace_fails)
        self.assertTrue(trigger[0])
        return seen

    def test_postreplace_failure_blocks_first_interleaving_and_stays_sticky(self):
        seen=self.fault()
        self.assertTrue(seen)
        self.assertTrue(all(code==503 for code,_,_ in seen),seen)
        self.assertEqual(self.request('status',job=self.job['id'])[0],503)
        self.assertEqual(self.m['manual_load']()[0],self.prior)

    def test_recovery_write_failure_still_blocks_completed_receipt(self):
        seen=self.fault(recovery_fails=True)
        self.assertTrue(all(code==503 for code,_,_ in seen),seen)
        self.assertEqual(self.request('status',job=self.job['id'])[0],503)
        self.assertEqual(self.m['manual_load']()[0],self.prior)

    def test_success_path_publishes_completed(self):
        self.worker()
        code,result,_=self.request('status',job=self.job['id'])
        self.assertEqual((code,result['state']),(200,'completed'))
        self.assertEqual(self.m['manual_load']()[0],self.prior)

    def test_failed_recovery_replace_leaves_completed_bytes_unpublished(self):
        seen=self.fault(recovery_replace_fails=True)
        self.assertTrue(all(code==503 for code,_,_ in seen),seen)
        self.assertEqual(self.m['manual_load']()[-1]['state'],'completed')
        self.assertEqual(self.request('status',job=self.job['id'])[0],503)
        self.assertEqual(self.job['state'],'verifying')
        self.assertEqual(self.m['manual_load']()[0],self.prior)

    def test_prepublication_failures_preserve_job_and_block_admission(self):
        for fault in ('file-fsync','replace','open'):
            with self.subTest(fault=fault):
                m=maintenance();m['MANUAL_CONFIG']=self.root/'config.json'
                if fault=='open':
                    # Fault the storage directory open, after a successful load;
                    # a failed read alone has not attempted receipt publication.
                    records=m['manual_load']()
                    m['manual_load']=lambda:copy.deepcopy(records)
                before=copy.deepcopy(self.job)
                target='fsync' if fault=='file-fsync' else fault
                with patch.object(os,target,side_effect=OSError('synthetic '+fault)):
                    with self.assertRaises(OSError):m['manual_update'](self.job,'completed')
                self.assertEqual(self.job,before)
                self.assertTrue(m.get('manual_publication_error',False))
                self.assertEqual(m['manual_request']({'action':'session','capability':''})[0],503)


if __name__=='__main__':unittest.main()
