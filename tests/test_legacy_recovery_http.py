"""Synthetic legacy recovery verification; no listeners, mounts or systemd."""
import io
from pathlib import Path
import runpy
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch
from urllib.error import HTTPError, URLError
import urllib.request

SOURCE = Path(__file__).resolve().parents[1] / 'installer/payload/opt/cloudstick-storage/CloudStick_Storage_Stage09.py'


class RecoveryHTTP(unittest.TestCase):
    def setUp(self):
        self.ns = runpy.run_path(str(SOURCE))
        self.identity = [1, 2, 3]
        self.m7 = SimpleNamespace(START=('fixture.service',),
            props=lambda u: {'ActiveState': 'active'},
            inactive_mask=lambda u: True, image_id=lambda: self.identity)

    def verify(self, protected=401, local=200):
        responses = []
        calls = []
        def open_response(url, timeout):
            calls.append((url, timeout))
            status = protected if ':8091/' in url else local
            if isinstance(status, Exception):
                raise status
            response = io.BytesIO(b'synthetic response')
            responses.append(response)
            if status >= 300:
                raise HTTPError(url, status, 'synthetic', {}, response)
            response.status = status
            return response
        opener = Mock(open=open_response)
        try:
            with patch.dict(self.ns['verify_restored'].__globals__, mount_ok=Mock()), \
                    patch('urllib.request.build_opener', return_value=opener) as build:
                self.ns['verify_restored'](self.m7, {'image': self.identity})
                handlers = build.call_args.args
                self.assertTrue(any(isinstance(h, urllib.request.ProxyHandler) and h.proxies == {} for h in handlers))
                redirect = next(h for h in handlers if isinstance(h, urllib.request.HTTPRedirectHandler))
                self.assertIsNone(redirect.redirect_request(None, None, 302, 'redirect', {}, 'http://127.0.0.1:8092/'))
        finally:
            self.assertTrue(all(r.closed for r in responses), 'HTTP responses must close on success and failure')
        return calls

    def test_exact_endpoint_pair(self):
        self.assertEqual(self.verify(), [('http://127.0.0.1:8091/', 10), ('http://127.0.0.1:8092/', 10)])

    def test_wrong_statuses_fail(self):
        for protected, local in [(200, 200), (401, 401)] + [
                pair for status in (301, 302, 303, 307, 308, 404, 500)
                for pair in ((status, 200), (401, status))]:
            with self.subTest(protected=protected, local=local):
                with self.assertRaises((RuntimeError, HTTPError)):
                    self.verify(protected, local)

    def test_transport_failures_fail(self):
        for error in (TimeoutError('synthetic timeout'), URLError('synthetic transport')):
            for pair in ((error, 200), (401, error)):
                with self.subTest(pair=pair):
                    with self.assertRaises((TimeoutError, URLError)):
                        self.verify(*pair)

    def test_failed_http_does_not_journal_restored(self):
        journal = {'image': self.identity, 'active': list(self.m7.START), 'state': 'OFFLINE'}
        self.m7.load = lambda *a: journal
        self.m7.UNITS = self.m7.START
        self.m7.restore_files = Mock()
        self.m7.reload = Mock()
        self.m7.journal = Mock()
        from contextlib import nullcontext
        m4 = SimpleNamespace(existing_locks=lambda: nullcontext(lambda: None))
        with patch.dict(self.ns['restore'].__globals__, shared_operation=lambda: nullcontext(), guard=Mock(),
                check_preparation_released=Mock(), detached_controller=Mock(),
                run=Mock(), mount_ok=Mock()), \
                patch('urllib.request.build_opener', return_value=Mock(open=Mock(side_effect=TimeoutError('synthetic')))):
            with self.assertRaises(TimeoutError):
                self.ns['restore'](m4, self.m7)
        self.assertEqual(journal['state'], 'OFFLINE')
        self.m7.journal.assert_not_called()


if __name__ == '__main__':
    unittest.main(verbosity=2)
