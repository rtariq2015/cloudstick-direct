"""Synthetic source trees and provider processes; no native Filen/account access."""
import ast
import hashlib
import io
import json
import os
from pathlib import Path
import runpy
import sys
import tempfile
import threading
import time
import unittest
import urllib.request
from http.server import HTTPServer
from unittest.mock import patch
from test_http_input_deadlines import load, Socket
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / 'installer/payload/home/pi/cloudstick-direct-v2/server.py'
MAINT = ROOT / 'installer/payload/opt/cloudstick-maintenance/server.py'


def maintenance():
    tree = ast.parse(MAINT.read_text())
    nodes = []
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == 'listener' for t in node.targets):
            break
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == 'AUTH' for t in node.targets):
            continue
        nodes.append(node)
    scope = {'__name__': 'synthetic_maintenance'}
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(MAINT), 'exec'), scope)
    return scope


STUB = r'''
import sys, pathlib, time, json, os
args=sys.argv
cwd=pathlib.Path.cwd()
assert os.environ['HOME']==str(cwd)
assert os.environ['XDG_CONFIG_HOME']==str(cwd/'config')
assert 'DBUS_SESSION_BUS_ADDRESS' not in os.environ
assert '--auth-config-path' in args and '--no-input' in args
if (cwd/'hang').exists():time.sleep(30)
if (cwd/'fail').exists():sys.exit(7)
if 'ls' in args:
 target=cwd/'remote'/args[-1]
 if not target.is_dir():sys.exit(8)
 rows=[dict(name=p.name,type='directory' if p.is_dir() else 'file',uuid='00000000-0000-0000-0000-000000000001',size=p.stat().st_size) for p in target.iterdir()]
 sys.stdout.write(json.dumps(rows));sys.exit(0)
op=next(x for x in args if x in ('upload','download'))
i=args.index(op)
path=args[i+2] if op=='upload' else args[i+1]
target=cwd/'remote'/path
if op=='upload':
 target.parent.mkdir(parents=True,exist_ok=True)
 with target.open('wb') as out:
  while True:
   data=sys.stdin.buffer.read(4096)
   if not data:break
   out.write(data)
 with (cwd/'calls').open('a') as out:out.write('upload\n')
else:
 with target.open('rb') as source:
  while True:
   data=source.read(4096)
   if not data:break
   sys.stdout.buffer.write(data)
 if (cwd/'corrupt').exists():sys.stdout.buffer.write(b'!')
'''


class Integration(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        os.chmod(self.root, 0o700)
        self.m = maintenance()
        self.web = runpy.run_path(str(WEB))
        self.m['MANUAL_CONFIG'] = self.root / 'manual-filen.json'
        self.m['MANUAL_CWD'] = self.root
        self.stub = self.root / 'native-stub'
        self.stub.write_text('#!' + sys.executable + '\n' + STUB)
        self.stub.chmod(0o700)
        self.m['MANUAL_BINARY'] = self.stub
        self.config = {'destination': 'fixture-backup', 'enabled': True, 'schema_version': 1,
                       'binary_sha256': hashlib.sha256(self.stub.read_bytes()).hexdigest(), 'max_job_bytes': 128*1024*1024}
        self.m['manual_configuration'] = lambda: dict(self.config)
        (self.root / 'remote' / 'fixture-backup').mkdir(parents=True)
        self.session = self.call('session', capability='')[1]['capability']
        self.tree = self.root / 'source'
        (self.tree / 'qualification' / 'Reports').mkdir(parents=True)
        self.data = b'synthetic only\x00' * 10000
        self.file = self.tree / 'qualification' / 'Reports' / 'one.bin'
        self.file.write_bytes(self.data)
        self.web['backup_open'].__globals__['MOUNT'] = str(self.tree)
        handler = type('FixtureSource', (self.web['Handler'],), {
            'do_GET': self.web['Handler'].backup_source})
        self.server = HTTPServer(('127.0.0.1', 0), handler)
        self.thread = threading.Thread(target=self.server.serve_forever)
        self.thread.start()
        self.addCleanup(self.stop_server)
        original = self.m['urllib'].request.build_opener
        port = self.server.server_port
        class FixtureOpener:
            def __init__(inner, *args):
                inner.opener = original(*args)
            def open(inner, request, **kwargs):
                assert request.full_url.startswith('http://127.0.0.1:8092/api/backup-source/')
                url = request.full_url.replace(':8092/', ':' + str(port) + '/')
                req = urllib.request.Request(url, headers=dict(request.header_items()))
                req.add_header('Host', '127.0.0.1:8092')
                return inner.opener.open(req, **kwargs)
        # Patch only the worker's opener lookup, not global urllib or other tests.
        self.m['urllib'] = type('FixtureURL', (), {'request': type('Request', (), {
            'build_opener': FixtureOpener, 'ProxyHandler': urllib.request.ProxyHandler,
            'Request': urllib.request.Request})})

    def stop_server(self):
        self.m['manual_cancel'].set()
        thread = self.m['manual_thread']
        if thread:
            thread.join(5)
            self.assertFalse(thread.is_alive())
        self.server.shutdown()
        self.thread.join(2)
        self.server.server_close()

    def parents(self, config, path, deadline):
        self.m['manual_checkpoint'](deadline)
        # Fixture metadata adapter, not a claim about native Filen list schema.
        parent = self.root / 'remote'
        for part in path.split('/'):
            if parent.exists():
                if not parent.is_dir():
                    raise ValueError('destination-metadata-unqualified')
                matches = [p for p in parent.iterdir() if p.name.casefold() == part.casefold()]
                if len(matches) > 1 or (matches and matches[0].name != part):
                    raise ValueError('destination-metadata-unqualified')
            parent /= part

    def call(self, action, **fields):
        return self.m['manual_request']({'action': action, 'capability': self.session if hasattr(self, 'session') else '', **fields})

    def preview(self):
        path = 'qualification/Reports/one.bin'
        key = 'c' * 64
        self.web['BACKUP_SOURCES'][key] = dict(expires=time.monotonic()+60,
            observations={path: self.web['download_metadata'](self.file.stat())})
        code, result, _ = self.call('preview', files=[{'path': path, 'size': len(self.data)}], source=key, finished=True)
        self.assertEqual(code, 200, result)
        return result['preview']

    def start(self, preview=None, key='b'*32):
        return self.call('start', preview=preview or self.preview(), key=key)

    def finish(self, job):
        self.m['manual_thread'].join(5)
        self.assertFalse(self.m['manual_thread'].is_alive())
        return self.call('status', job=job['id'])[1]

    def test_complete_child_pipe_roundtrip_and_dedup(self):
        preview = self.preview()
        code, job, _ = self.start(preview)
        self.assertEqual(code, 202)
        result = self.finish(job)
        self.assertEqual((result['state'], result['verified']), ('completed', 1))
        for _ in range(3):
            self.assertEqual(self.start(preview)[1]['id'], job['id'])
        self.assertEqual((self.root/'calls').read_text().splitlines(), ['upload'])
        self.assertEqual((self.root/'remote/fixture-backup/qualification/Reports/one.bin').read_bytes(), self.data)
        receipt = (self.root/self.m['MANUAL_RECORD']).read_text()
        self.assertNotIn(self.session, receipt)
        self.assertNotIn('one.bin', receipt)

    def test_source_change_before_start(self):
        preview = self.preview()
        self.file.write_bytes(b'changed')
        result = self.finish(self.start(preview)[1])
        self.assertEqual(result['state'], 'failed')
        self.assertFalse((self.root/'calls').exists())

    def test_readback_surplus(self):
        (self.root/'corrupt').touch()
        result = self.finish(self.start()[1])
        self.assertEqual((result['state'],result['category']), ('failed','length-mismatch'))

    def test_readback_same_length_wrong_hash(self):
        process = self.m['manual_process']
        def wrong(config, operation, *args, **kwargs):
            result = process(config, operation, *args, **kwargs)
            return '0'*64 if operation == 'download' else result
        self.m['manual_process'] = wrong
        result = self.finish(self.start()[1])
        self.assertEqual(result['category'], 'hash-mismatch')

    def test_truncated_source(self):
        class Truncated:
            def read(self, size):
                return b''
        with self.assertRaisesRegex(ValueError, 'length-mismatch'):
            self.m['manual_process'](self.config,'upload','fixture',time.monotonic()+2,Truncated(),10)

    def test_mutation_during_http_stream(self):
        scope = self.web['Handler'].backup_source.__globals__
        original = scope['os']
        proxy = SimpleNamespace(**vars(original))
        calls = []
        def changing(fd, size):
            chunk = original.read(fd,size)
            calls.append(len(chunk))
            if len(calls)==2:
                self.file.write_bytes(b'changed during stream')
            return chunk
        proxy.read=changing
        scope['os']=proxy
        try:
            result=self.finish(self.start()[1])
            self.assertEqual((result['state'],result['verified']),('failed',0))
        finally:
            scope['os']=original

    def test_durable_acceptance_before_native_effects(self):
        process = self.m['manual_process']
        def checked(*args, **kwargs):
            records = self.m['manual_load']()
            self.assertEqual(len(records),1)
            self.assertIn(records[0]['state'],('queued','uploading','verifying'))
            self.assertTrue(records[0]['selection'])
            return process(*args, **kwargs)
        self.m['manual_process'] = checked
        self.assertEqual(self.finish(self.start()[1])['state'],'completed')

    def test_source_growth_and_detected_destination_conflict(self):
        preview = self.preview()
        with self.file.open('ab') as dest:
            dest.write(b'growth')
        self.assertEqual(self.finish(self.start(preview)[1])['state'],'failed')
        self.file.write_bytes(self.data)
        (self.root/'remote/fixture-backup/Qualification').mkdir(parents=True)
        self.assertEqual(self.finish(self.start(key='e'*32)[1])['category'],
                         'destination-metadata-unqualified')

    def test_public_requests_continue_while_native_is_blocked(self):
        (self.root/'hang').touch()
        job = self.start()[1]
        started = time.monotonic()
        code, response = public_request(json.dumps({'action':'session','capability':''}).encode())
        self.assertEqual(code,200)
        from test_download_changes import DownloadChanges
        codes, errors, headers, body, closed = DownloadChanges.run_download(self,data=b'public fixture')
        self.assertEqual((codes,errors,body),([200],[],b'public fixture'))
        self.assertLess(time.monotonic()-started,1)
        self.call('cancel',job=job['id'])
        self.finish(job)

    def test_native_failure(self):
        (self.root/'fail').touch()
        result = self.finish(self.start()[1])
        self.assertEqual(result['state'], 'failed')
        self.assertEqual(result['verified'], 0)

    def test_cancel_reaps_child(self):
        (self.root/'hang').touch()
        job = self.start()[1]
        self.call('cancel',job=job['id'])
        result = self.finish(job)
        self.assertEqual(result['state'], 'cancelled')

    def test_timeout_reaps_child(self):
        (self.root/'hang').touch()
        with self.assertRaisesRegex(ValueError, 'timeout'):
            self.m['manual_process'](self.config,'download','fixture',time.monotonic()+0.05,expected=0)

    def test_restart_unknown_never_replays(self):
        job = dict(id='a'*32,binding='d'*64,owner=hashlib.sha256(self.session.encode()).hexdigest(),
                   state='uploading',count=1,verified=0,category='',updated=0)
        self.m['manual_store']([job])
        self.assertEqual(self.call('status',job=job['id'])[1]['state'], 'unknown')
        self.assertFalse((self.root/'calls').exists())

    def test_bindings_and_scope(self):
        job = self.start()[1]
        self.finish(job)
        other = self.call('session',capability='')[1]['capability']
        self.assertEqual(self.call('status',job=job['id'],capability=other)[0],404)
        self.assertEqual(self.call('restart',service='website')[0],503)
        self.m['manual_sessions'].clear()
        self.assertEqual(self.call('status',job=job['id'])[0],401)

    def test_disabled_does_not_submit(self):
        self.m['manual_configuration'] = lambda: (_ for _ in ()).throw(ValueError('disabled'))
        self.assertEqual(self.call('session')[1]['readiness'],'disabled')
        self.assertEqual(self.start('a'*32)[0],503)
        self.assertFalse((self.root/self.m['MANUAL_RECORD']).exists())

    def test_private_config_does_not_read_auth(self):
        actual = maintenance()
        actual['MANUAL_CONFIG'] = self.root/'config.json'
        actual['MANUAL_CONFIG'].write_text(json.dumps({k:v for k,v in self.config.items() if k != 'max_job_bytes'}))
        actual['MANUAL_CONFIG'].chmod(0o600)
        with self.assertRaisesRegex(ValueError,'runtime-unqualified'):
            actual['manual_configuration']()
        actual['MANUAL_CONFIG'].chmod(0o644)
        with self.assertRaisesRegex(ValueError,'private-config'):
            actual['manual_configuration']()

    def test_selection_rejects_adversaries(self):
        for paths in (['/absolute'],['../escape'],['a/.hidden'],['a\nb'],['A','a'],['x']*33,
                      ['x'*257],['a/b/c/d/e/f/g/h/i'],['a\\b']):
            for guard in (self.m['manual_paths'], self.web['backup_paths']):
                with self.subTest(paths=paths,guard=guard.__name__), self.assertRaises(ValueError):
                    guard(paths)

    def test_source_refuses_symlink_and_directory(self):
        self.file.unlink()
        self.file.symlink_to(self.root/'secret')
        import contextlib
        for path in ('qualification/Reports/one.bin','qualification/Reports'):
            with contextlib.ExitStack() as stack, self.assertRaises((OSError,ValueError)):
                self.web['backup_open'](path,stack)


def public_request(body, headers=None, auth=True, path='/api/backup'):
    scope = load()
    scope['auth'] = lambda h: auth
    calls = []
    scope['backup_rpc'] = lambda value: (calls.append(value) or (200, {'fixture': True}))
    cls = scope['ProtectedPublicHandler']
    h = cls.__new__(cls)
    h.server = SimpleNamespace(server_port=8091, request_budget=scope['RequestBudget']())
    headers = headers if headers is not None else [
        ('Host','cloudstick.invalid'),('Origin','https://cloudstick.invalid'),
        ('Content-Type','application/json'),('X-CloudStick-Backup','1')]
    raw = ('POST '+path+' HTTP/1.0\r\n'+''.join(k+': '+v+'\r\n' for k,v in headers)
           +'Content-Length: '+str(len(body))+'\r\n\r\n').encode()+body
    h.request = Socket([(0,raw)], [0.0])
    h.client_address = ('fixture',1)
    h.setup()
    try:
        h.handle_one_request()
        output = bytes(h.request.output)
        return int(output.split(b' ')[1]), calls
    finally:
        h.finish()


class PublicBoundary(unittest.TestCase):
    def test_strict_auth_headers_and_json(self):
        body = b'{"action":"session","capability":""}'
        self.assertEqual(public_request(body)[0],200)
        # Auth rejection owns its response; fixture auth returns false silently.
        scope=load()
        calls=[]
        cls=scope['ProtectedPublicHandler']
        h=cls.__new__(cls)
        h._check=lambda:None
        h.path='/api/backup'
        h.backup_post=lambda:calls.append('submitted')
        scope['auth']=lambda h:False
        h.do_POST()
        self.assertFalse(calls)
        for headers in ([('Host','evil')], [('Host','cloudstick.invalid'),('Origin','https://evil')],
                        [('Host','cloudstick.invalid'),('Origin','https://cloudstick.invalid'),
                         ('Origin','https://cloudstick.invalid')]):
            code,calls=public_request(body,headers)
            self.assertEqual(code,403)
            self.assertFalse(calls)
        for raw in (b'{"action":"session","action":"start","capability":""}',
                    b'{"action":"session","capability":"","destination":"x"}',
                    b'{"action":"restart","capability":""}',
                    b'{"action":"preview","capability":"","paths":["../x"],"finished":true}'):
            code,calls=public_request(raw)
            self.assertNotEqual(code,200)
            self.assertFalse(calls)
        self.assertEqual(public_request(body,path='/api/maintenance')[0],403)


if __name__ == '__main__':
    unittest.main()
