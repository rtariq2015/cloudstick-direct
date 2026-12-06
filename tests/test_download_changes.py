"""Synthetic selected-file observations; no device, auth or listener access."""
import io
import os
import runpy
import stat
import tempfile
import unittest
import zipfile
from contextlib import ExitStack
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import test_baseline as baseline
WEB = baseline.WEB


class DownloadChanges(unittest.TestCase):
    def run_download(self, data=b'fixture', mutate=None, source_factory=None, failure=None, pdf=False):
        web = runpy.run_path(str(WEB))
        with tempfile.TemporaryDirectory() as td, ExitStack() as stack:
            shared = Path(td) / web['SHARED_FOLDER']; shared.mkdir()
            path = shared / ('fixture.pdf' if pdf else 'fixture.bin'); path.write_bytes(data)
            web['Handler'].do_GET.__globals__['MOUNT'] = td
            h = baseline.Baseline.handler(self, web, '/' + path.name)
            h.close_connection = False
            codes, headers, errors, sleeps = [], {}, [], []
            h.send_response = codes.append
            h.send_header = lambda k, v: headers.update({k: v})
            h.send_error = lambda c, *m: errors.append((c, m))
            real_stat, real_fdopen, real_close = os.stat, os.fdopen, os.close
            closed = []
            source_handles = []
            source_closes = []
            def mounted(p, *a, **kw):
                if p == '/mnt': return SimpleNamespace(st_dev=-1)
                return real_stat(p, *a, **kw)
            def sample(delay):
                sleeps.append(delay)
                if mutate: mutate(path)
            def close(fd):
                closed.append(fd); real_close(fd)
            stack.enter_context(patch('os.stat', side_effect=mounted))
            stack.enter_context(patch('time.sleep', side_effect=sample))
            stack.enter_context(patch('os.close', side_effect=close))
            def opened(fd, *args):
                original = real_fdopen(fd, *args)
                source_handles.append(original)
                fake = source_factory(data, path) if source_factory else original
                original_close = fake.close
                def finish():
                    source_closes.append(fd)
                    if fake is not original: original.close()
                    original_close()
                fake.close = finish
                return fake
            stack.enter_context(patch('os.fdopen', side_effect=opened))
            if failure == 'headers':
                def end():
                    h.wfile.write(b'partial headers'); raise OSError('synthetic')
                h.end_headers = end
            if failure == 'write':
                h.wfile.write = lambda b: (_ for _ in ()).throw(OSError('synthetic'))
            h.do_GET()
            self.assertEqual(len(closed), len(set(closed)))
            self.assertEqual(len(source_closes), 1)
            self.assertTrue(all(source.closed for source in source_handles))
            self.assertLessEqual(len(sleeps), 1)
            self.assertTrue(all(0 < delay <= 0.25 for delay in sleeps))
            return codes, errors, headers, h.wfile.getvalue(), h.close_connection

    def test_normal_zero_large_binary_pdf(self):
        for data in (b'', b'normal', bytes(range(256))*800):
            for pdf in (False, True):
                with self.subTest(size=len(data), pdf=pdf):
                    codes, errors, headers, body, closed = self.run_download(data, pdf=pdf)
                    self.assertEqual((codes, errors, body), ([200], [], data))
                    self.assertEqual(headers['Content-Length'], str(len(data)))
                    self.assertIn('inline' if pdf else 'attachment', headers['Content-Disposition'])

    def test_admission_changes(self):
        for mutate in (lambda p: p.write_bytes(b'growth'), lambda p: os.utime(p, ns=(1, 1))):
            with self.subTest(mutate=mutate):
                codes, errors, _, body, _ = self.run_download(mutate=mutate)
                self.assertEqual((codes, body), ([], b'')); self.assertEqual(errors[0][0], 503)

    def test_atime_only_does_not_reject(self):
        # utime itself changes ctime on real files; model only the read's atime effect.
        real = os.fstat
        def only_atime(fd):
            st = real(fd)
            values = {k: getattr(st, k) for k in dir(st) if k.startswith('st_')}
            values['st_atime_ns'] += 100
            return SimpleNamespace(**values)
        with patch('os.fstat', side_effect=only_atime):
            self.assertEqual(self.run_download()[0], [200])

    def test_preheader_read_error(self):
        class Bad(io.BytesIO):
            def read(self, n=-1): raise OSError('synthetic')
        result = self.run_download(source_factory=lambda d,p: Bad(d))
        self.assertEqual(result[0], []); self.assertEqual([e[0] for e in result[1]], [503])

    def test_early_eof_growth_and_final_chunk_withheld(self):
        for replacement in (b'', b'fixtureEXTRA'):
            with self.subTest(replacement=replacement):
                result = self.run_download(source_factory=lambda d,p: io.BytesIO(replacement))
                self.assertEqual(result[0], []); self.assertEqual([e[0] for e in result[1]], [503])
        data = b'x'*70000
        class Changed(io.BytesIO):
            def read(self, n=-1):
                chunk = super().read(n)
                if self.tell() > 65536: self.path.write_bytes(b'y'*70000)
                return chunk
        def factory(d,p):
            f = Changed(d); f.path = p; return f
        result = self.run_download(data, source_factory=factory)
        self.assertEqual(result[0], [200]); self.assertEqual(result[1], [])
        self.assertEqual(result[3], data[:65536]); self.assertTrue(result[4])

    def test_midstream_eof_and_growth_abort(self):
        data = b'x'*70000
        for replacement in (data[:65536], data+b'extra'):
            with self.subTest(length=len(replacement)):
                result = self.run_download(data, source_factory=lambda d,p: io.BytesIO(replacement))
                self.assertEqual(result[0], [200]); self.assertEqual(result[1], [])
                self.assertEqual(result[3], data[:65536]); self.assertTrue(result[4])

    def test_old_future_times_and_identity_type_changes(self):
        real = os.fstat
        for field in ('st_mtime_ns', 'st_ino', 'st_mode'):
            calls = 0
            def changed(fd):
                nonlocal calls
                st = real(fd)
                if not stat.S_ISREG(st.st_mode): return st
                calls += 1
                values = {k: getattr(st,k) for k in dir(st) if k.startswith('st_')}
                values['st_mtime_ns'] = -100000000000
                if calls >= 2: values[field] += 1
                return SimpleNamespace(**values)
            with self.subTest(field=field), patch('os.fstat', side_effect=changed):
                self.assertEqual([e[0] for e in self.run_download()[1]], [503])
        for stamp in (-100000000000, 9000000000000000000):
            def skew(fd):
                st=real(fd); values={k:getattr(st,k) for k in dir(st) if k.startswith('st_')}
                values['st_mtime_ns']=stamp
                return SimpleNamespace(**values)
            with self.subTest(stamp=stamp), patch('os.fstat', side_effect=skew):
                self.assertEqual(self.run_download()[0], [200])

    def test_partial_headers_and_stream_error_do_not_append(self):
        for failure in ('headers', 'write'):
            result = self.run_download(failure=failure)
            self.assertEqual(result[0], [200]); self.assertEqual(result[1], [])
            self.assertTrue(result[4])

    def test_late_preheader_metadata_error(self):
        real = os.fstat
        calls = 0
        def fail(fd):
            nonlocal calls
            st = real(fd)
            if stat.S_ISREG(st.st_mode):
                calls += 1
                if calls == 3: raise OSError('synthetic late metadata failure')
            return st
        with patch('os.fstat', side_effect=fail):
            result = self.run_download()
        self.assertEqual(result[0], []); self.assertEqual([e[0] for e in result[1]], [503])

    def test_bulk_normal_and_changed(self):
        for changed in (False, True):
            with self.subTest(changed=changed), tempfile.TemporaryDirectory() as td, ExitStack() as stack:
                web = runpy.run_path(str(WEB))
                shared = Path(td)/web['SHARED_FOLDER']; shared.mkdir()
                path = shared/'file'; path.write_bytes(b'fixture')
                web['Handler'].bulk_download.__globals__['MOUNT'] = td
                h = baseline.Baseline.handler(self, web, '/api/bulk-download')
                h.server = SimpleNamespace(server_port=8092)
                h.headers['Host']='127.0.0.1:8092'; h.headers['Origin']='http://127.0.0.1:8092'
                h.headers['Content-Type']='application/x-www-form-urlencoded'
                body=b'path=%2Ffile'; h.headers['Content-Length']=str(len(body)); h.rfile=io.BytesIO(body)
                real_stat, real_fdopen = os.stat, os.fdopen
                stack.enter_context(patch('os.stat', side_effect=lambda p,*a,**kw: SimpleNamespace(st_dev=-1) if p=='/mnt' else real_stat(p,*a,**kw)))
                stack.enter_context(patch('shutil.disk_usage', return_value=SimpleNamespace(free=10**9)))
                temporary = tempfile.TemporaryFile
                stack.enter_context(patch('tempfile.TemporaryFile', side_effect=lambda **kw: temporary(dir=td)))
                stack.enter_context(patch('time.sleep', side_effect=AssertionError('no bulk sampling sleep')))
                if changed:
                    class Growth(io.BytesIO): pass
                    def opened(fd,*a):
                        os.close(fd); return Growth(b'fixtureEXTRA')
                    stack.enter_context(patch('os.fdopen', side_effect=opened))
                h.bulk_download()
                self.assertEqual(h.code, 503 if changed else 200)
                if not changed:
                    with zipfile.ZipFile(io.BytesIO(h.wfile.getvalue())) as z:
                        self.assertEqual(z.read('file'), b'fixture')

if __name__ == '__main__': unittest.main(verbosity=2)
