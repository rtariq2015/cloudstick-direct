"""Two review findings: real HTTP parsing and actual cancel/worker boundaries."""
import io
import http.client
import time
from email.message import Message
from unittest.mock import patch
from test_manual_filen_integration import Integration


class Corrections(Integration):
    def emitted(self, data=b'fixture', change_final=False, extra=False, truncate=False):
        self.file.write_bytes(data)
        path='qualification/Reports/one.bin'
        scope=self.web['Handler'].backup_source.__globals__
        expected=scope['download_metadata'](self.file.stat())
        scope['BACKUP_SOURCES']['d'*64]={'expires':time.monotonic()+60,'observations':{path:expected}}
        cls=scope['Handler'];h=cls.__new__(cls)
        h.headers=Message();h.headers['Host']='127.0.0.1:8092';h.headers['X-CloudStick-Source']='d'*64
        h.path='/api/backup-source/'+path;h.request_version='HTTP/1.0';h.requestline='GET fixture';h.command='GET'
        h.connection=type('Conn',(),{'settimeout':lambda *a:None})();h.wfile=io.BytesIO()
        real=scope['download_metadata'];calls=[]
        def metadata(info):
            calls.append(1)
            # Original nonempty final check is fourth; empty final check second.
            target=4 if data else 2
            if change_final and len(calls)==target:
                return expected[:-1]+(expected[-1]+1,)
            return real(info)
        original_read=scope['os'].read
        def read(fd,n):
            self.assertLessEqual(n,65536)
            value=original_read(fd,n)
            if extra and n==1 and not value:return b'!'
            if truncate and n>1:return b''
            return value
        with patch.dict(scope,download_metadata=metadata),patch.object(scope['os'],'read',side_effect=read):
            h.backup_source()
        raw=h.wfile.getvalue()
        class Wire:
            def makefile(self,*args,**kwargs):return io.BytesIO(raw)
        response=http.client.HTTPResponse(Wire());response.begin()
        return response

    def test_p1_detected_final_change_cannot_satisfy_http(self):
        response=self.emitted(change_final=True)
        if response.status==200:
            with self.assertRaises(http.client.IncompleteRead):response.read()
        else:self.assertEqual(response.status,403)

    def test_p1_worker_never_completes_detected_final_change(self):
        response=self.emitted(change_final=True)
        class Source:
            status=response.status;headers=response.headers
            def __enter__(self):return self
            def __exit__(self,*args):response.close()
            def read(self,n):return response.read(n)
        class Opener:
            def open(self,*args,**kwargs):return Source()
        self.m['urllib'].request.build_opener=lambda *args:Opener()
        # Even if native upload/readback would match, source acceptance must fail.
        self.data=b'fixture'
        self.file.write_bytes(self.data)
        result=self.finish(self.start()[1])
        self.assertNotEqual(result['state'],'completed')

    def test_p1_normal_empty_extra_and_truncated(self):
        for data in (b'',b'fixture',b'x'*140000):
            response=self.emitted(data)
            self.assertEqual((response.status,response.read()),(200,data))
        for kwargs in ({'extra':True},{'truncate':True},{'data':b'','change_final':True},
                       {'data':b'','extra':True}):
            response=self.emitted(**kwargs)
            if response.status==200:
                with self.assertRaises(http.client.IncompleteRead):response.read()
            else:self.assertEqual(response.status,403)

    def test_p2_cancel_at_final_verifying_is_terminal(self):
        update=self.m['manual_update'];answers=[]
        def boundary(job,state,category=''):
            update(job,state,category)
            if state=='verifying' and job['verified']==job['count']:
                answers.append(self.call('cancel',job=job['id']))
        self.m['manual_update']=boundary
        result=self.finish(self.start()[1])
        self.assertEqual(answers[0][0],200)
        self.assertIs(answers[0][1]['cancel_accepted'],True)
        self.assertEqual(result['state'],'cancelled')

    def test_p2_success_and_late_cancel_not_accepted(self):
        job=self.start()[1];result=self.finish(job)
        self.assertEqual(result['state'],'completed')
        code,late,_=self.call('cancel',job=job['id'])
        self.assertEqual(code,200)
        self.assertIs(late.get('cancel_accepted'),False)
        self.assertEqual(late['state'],'completed')
