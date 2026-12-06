"""Real urllib redirect dispatch over an in-memory transport; no listeners."""
import ast
import io
from pathlib import Path
import runpy
import unittest
from email.message import Message
from unittest.mock import patch
import urllib.error
import urllib.request
import urllib.response

ROOT = Path(__file__).resolve().parents[1]


def helpers():
    # Compile the actual nested helper unchanged, without executing device guards.
    path = ROOT / 'installer/payload/opt/cloudstick-storage/coordinator.py'
    tree = ast.parse(path.read_text())
    outer = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'verify_services_restored')
    nodes = outer.body[:2] + [n for n in outer.body if isinstance(n, ast.FunctionDef)]
    ns = {}
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(path), 'exec'), ns)
    return (ns['http_status'], runpy.run_path(str(ROOT / 'installer/provision.py'))['http_status'])


class VerificationHTTP(unittest.TestCase):
    def probe(self, helper, status, port=8091, error=None):
        calls, responses = [], []
        class Transport(urllib.request.HTTPHandler):
            def http_open(self, request):
                calls.append(request.full_url)
                if error:
                    raise error
                headers = Message()
                code = status if len(calls) == 1 else (401 if port == 8091 else 200)
                if code in (301, 302, 303, 307, 308):
                    headers['Location'] = 'http://127.0.0.1:9999/final'
                response = urllib.response.addinfourl(io.BytesIO(b'fixture'), headers, request.full_url, code)
                response.msg = 'synthetic'
                responses.append(response)
                return response
        real_build = urllib.request.build_opener
        def build(*handlers):
            self.assertTrue(any(isinstance(h, urllib.request.ProxyHandler) and h.proxies == {} for h in handlers))
            return real_build(*handlers, Transport())
        with patch('urllib.request.build_opener', side_effect=build):
            result = helper(port)
        return result, calls, responses

    def test_redirects_rejected_without_following(self):
        for helper in helpers():
            for code in (301, 302, 303, 307, 308):
                for port in (8091, 8092):
                    with self.subTest(helper=helper.__code__.co_filename, code=code, port=port):
                        result, calls, responses = self.probe(helper, code, port)
                        self.assertEqual(result, code)
                        self.assertEqual(calls, [f'http://127.0.0.1:{port}/'])
                        self.assertTrue(all(r.closed for r in responses))

    def test_direct_status_and_cleanup(self):
        for helper in helpers():
            for code in (200, 401, 403, 404, 500):
                with self.subTest(helper=helper.__code__.co_filename, code=code):
                    result, calls, responses = self.probe(helper, code)
                    self.assertEqual(result, code)
                    self.assertEqual(len(calls), 1)
                    self.assertTrue(all(r.closed for r in responses))

    def test_network_failures(self):
        for helper in helpers():
            for error in (TimeoutError('fixture'), urllib.error.URLError('fixture')):
                with self.subTest(helper=helper.__code__.co_filename, error=error):
                    self.assertEqual(self.probe(helper, 200, error=error)[0], 0)

    def test_retained_http_error_is_closed(self):
        for helper in helpers():
            for code in (301, 401, 500):
                with self.subTest(helper=helper.__code__.co_filename, code=code):
                    body = io.BytesIO(b'fixture')
                    error = urllib.error.HTTPError('http://127.0.0.1/', code, 'fixture', {}, body)
                    self.assertEqual(self.probe(helper, code, error=error)[0], code)
                    self.assertTrue(body.closed)


if __name__ == '__main__':
    unittest.main(verbosity=2)
