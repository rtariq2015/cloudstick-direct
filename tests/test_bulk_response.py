"""Synthetic ZIP response boundaries; no listeners or device access."""
import io
import os
import runpy
import tempfile
import unittest
import zipfile
from contextlib import ExitStack
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import test_baseline as baseline


class BulkResponse(unittest.TestCase):
    def run_bulk(self, failure=None):
        web = runpy.run_path(str(baseline.WEB))
        with tempfile.TemporaryDirectory() as td, ExitStack() as stack:
            shared = Path(td) / web['SHARED_FOLDER']; shared.mkdir()
            data = bytes(range(256)) * 800
            (shared / 'file').write_bytes(data)
            web['Handler'].bulk_download.__globals__['MOUNT'] = td
            h = baseline.Baseline.handler(self, web, '/api/bulk-download')
            h.close_connection = False
            h.server = SimpleNamespace(server_port=8092)
            for key, value in {'Host': '127.0.0.1:8092', 'Origin': 'http://127.0.0.1:8092',
                               'Content-Type': 'application/x-www-form-urlencoded'}.items():
                h.headers[key] = value
            body = b'path=%2Ffile'
            h.headers['Content-Length'] = str(len(body)); h.rfile = io.BytesIO(body)
            codes, errors, headers, staged_files = [], [], {}, []
            h.send_response = codes.append
            h.send_error = lambda code, *args: errors.append(code)
            h.send_header = lambda key, value: headers.update({key: value})
            real_stat, temporary = os.stat, tempfile.TemporaryFile
            stack.enter_context(patch('os.stat', side_effect=lambda p, *a, **kw:
                SimpleNamespace(st_dev=-1) if p == '/mnt' else real_stat(p, *a, **kw)))
            stack.enter_context(patch('shutil.disk_usage', return_value=SimpleNamespace(free=10**9)))
            def stage(**kwargs):
                result = temporary(dir=td); staged_files.append(result); return result
            stack.enter_context(patch('tempfile.TemporaryFile', side_effect=stage))
            def fail(*args):
                raise OSError('synthetic response failure')
            if failure == 'partial_headers':
                def partial():
                    h.wfile.write(b'HTTP/1.0 200 OK\r\nContent-Type: applica'); fail()
                h.end_headers = partial
            elif failure == 'response_start':
                h.send_response = fail
            elif failure == 'header':
                h.send_header = fail
            elif failure == 'stream':
                write = h.wfile.write
                def stream(chunk):
                    if h.wfile.tell(): fail()
                    return write(chunk)
                h.wfile.write = stream
            elif failure == 'preheader':
                stack.enter_context(patch('zipfile.ZipFile', side_effect=OSError('synthetic staging failure')))
            h.bulk_download()
            self.assertTrue(staged_files)
            self.assertTrue(all(f.closed for f in staged_files))
            return codes, errors, headers, h.wfile.getvalue(), h.close_connection, data

    def test_partial_headers_abort_without_second_response(self):
        codes, errors, _, body, closed, _ = self.run_bulk('partial_headers')
        self.assertEqual(codes, [200]); self.assertEqual(errors, [])
        self.assertEqual(body, b'HTTP/1.0 200 OK\r\nContent-Type: applica')
        self.assertTrue(closed)

    def test_response_start_and_header_errors_close(self):
        for failure in ('response_start', 'header'):
            with self.subTest(failure=failure):
                _, errors, _, body, closed, _ = self.run_bulk(failure)
                self.assertEqual(errors, []); self.assertEqual(body, b''); self.assertTrue(closed)

    def test_midstream_error_closes_without_error_body(self):
        codes, errors, headers, body, closed, _ = self.run_bulk('stream')
        self.assertEqual(codes, [200]); self.assertEqual(errors, [])
        self.assertEqual(len(body), 65536)
        self.assertLess(len(body), int(headers['Content-Length'])); self.assertTrue(closed)

    def test_preheader_failure_retains_error_response(self):
        codes, errors, _, body, _, _ = self.run_bulk('preheader')
        self.assertEqual((codes, errors, body), ([], [503], b''))

    def test_successful_zip_length_crc_and_contents(self):
        codes, errors, headers, body, closed, data = self.run_bulk()
        self.assertEqual((codes, errors, closed), ([200], [], False))
        self.assertEqual(len(body), int(headers['Content-Length']))
        with zipfile.ZipFile(io.BytesIO(body)) as archive:
            self.assertIsNone(archive.testzip())
            self.assertEqual(archive.namelist(), ['file'])
            self.assertEqual(archive.read('file'), data)


if __name__ == '__main__': unittest.main(verbosity=2)
