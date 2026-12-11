"""Real disposable TLS streams; fixture routing is never a production option."""

import hashlib
import http.client
import json
import socket
import ssl
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'installer/agent'))
from github_release import API, GitHubReleases
from release_auth import canonical


class RealHTTPSReleaseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory(prefix='synthetic-release-tls-')
        cls.folder = Path(cls.temporary.name)
        certificate, key = cls.folder / 'fixture.pem', cls.folder / 'fixture.key'
        subprocess.run(
            ['openssl', 'req', '-x509', '-newkey', 'rsa:2048', '-nodes', '-days', '1',
             '-subj', '/CN=api.github.com', '-addext', 'subjectAltName=DNS:api.github.com',
             '-keyout', str(key), '-out', str(certificate)],
            check=True, capture_output=True, timeout=20)
        cls.context = ssl.create_default_context(cafile=str(certificate))
        cls.original_context = ssl.create_default_context
        cls.original_connection = http.client.HTTPSConnection

    @classmethod
    def tearDownClass(cls):
        cls.temporary.cleanup()

    def setUp(self):
        self.data = b'synthetic non-executable fixture\x00' * 10000
        self.release = dict(schema=1, product='cloudstick-installer', version='1.0',
                            architecture='all', filename='cloudstick-installer_1.0_all.deb',
                            source_commit='a' * 40, size=len(self.data),
                            sha256=hashlib.sha256(self.data).hexdigest())
        self.raw = canonical(self.release)
        self.corrupt = False
        self.requests = []
        fixture = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_):
                pass

            def do_GET(self):
                fixture.requests.append(self.path)
                if self.path.endswith('/assets/5'):
                    self.send_response(302)
                    self.send_header('Location', API + '/releases/assets/6')
                    self.end_headers()
                    return
                if self.path.endswith('/assets/6'):
                    body = b'X' * len(fixture.data) if fixture.corrupt else fixture.data
                elif self.path.endswith('/assets/4'):
                    body = fixture.raw
                else:
                    body = json.dumps(dict(id=3, tag_name='v1.0', name='Synthetic',
                        draft=False, prerelease=False, published_at='2026-12-11T00:00:00Z',
                        assets=[dict(id=4, name='release.manifest.json', state='uploaded',
                                     size=len(fixture.raw)),
                                dict(id=5, name=fixture.release['filename'], state='uploaded',
                                     size=len(fixture.data))])).encode()
                self.send_response(200)
                self.send_header('Content-Length', str(len(body)))
                self.end_headers()
                for offset in range(0, len(body), 4096):
                    self.wfile.write(body[offset:offset + 4096])

        self.server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.load_cert_chain(self.folder / 'fixture.pem', self.folder / 'fixture.key')
        self.server.socket = context.wrap_socket(self.server.socket, server_side=True)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.addCleanup(self.stop_server)
        self.output = tempfile.TemporaryDirectory(prefix='synthetic-tls-stage-')
        self.addCleanup(self.output.cleanup)

    def stop_server(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)
        self.assertFalse(self.thread.is_alive())

    def connect(self, address, timeout, source_address=None):
        self.assertEqual(address, ('api.github.com', 443))
        return socket.create_connection(self.server.server_address, timeout, source_address)

    def test_actual_tls_redirect_stream_and_checksum_staging(self):
        with patch('github_release.ssl.create_default_context', return_value=self.context), \
                patch('github_release.bounded_connect', side_effect=self.connect):
            client = GitHubReleases()
            descriptor = client.resolve(3)
            receipt = client.fetch_stage(descriptor, Path(self.output.name) / 'cache')
        self.assertEqual(Path(receipt['artifact']['path']).read_bytes(), self.data)
        self.assertTrue(receipt['checksum_verified'])
        self.assertFalse(receipt['publisher_authenticated'])
        self.assertFalse(receipt['package_executed'])
        self.assertIn('/repos/rtariq2015/cloudstick-direct/releases/assets/6', self.requests)

    def test_actual_tls_tampered_stream_never_stages(self):
        with patch('github_release.ssl.create_default_context', return_value=self.context), \
                patch('github_release.bounded_connect', side_effect=self.connect):
            client = GitHubReleases()
            descriptor = client.resolve(3)
            self.corrupt = True
            with self.assertRaises(RuntimeError):
                client.fetch_stage(descriptor, Path(self.output.name) / 'cache')
        self.assertFalse((Path(self.output.name) / 'cache').exists())

    def test_untrusted_tls_certificate_is_rejected_before_http(self):
        with patch('github_release.bounded_connect', side_effect=self.connect):
            with self.assertRaises(ssl.SSLCertVerificationError):
                GitHubReleases().resolve(3)
        self.assertEqual(self.requests, [])


if __name__ == '__main__':
    unittest.main(verbosity=2)
