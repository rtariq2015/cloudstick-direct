"""Offline streamed public-release protocol fixtures, never real release evidence."""

import copy
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from github_release import API, GitHubRejected, GitHubReleases, validate_url
from release_auth import canonical
from test_release_checksum import fixture


class Response:
    def __init__(self, data=b"", status=200, headers=None):
        self.body = io.BytesIO(data)
        self.status = status
        self.headers = headers or {}
        self.closed = False

    def read(self, size, timeout):
        return self.body.read(min(size, 7))

    def close(self):
        self.closed = True


class GitHubTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.package, self.raw, self.release = fixture(self.temp.name)
        self.data = {"id": 3, "tag_name": "v1.0", "name": "Fixture", "draft": False,
                     "prerelease": False, "published_at": "2026-12-11T00:00:00Z",
                     "target_commitish": "main", "assets": [
                         {"id": 4, "name": "release.manifest.json", "size": len(self.raw), "state": "uploaded"},
                         {"id": 5, "name": self.package.name, "size": self.release["size"], "state": "uploaded"}]}
        self.calls = []
        self.responses = []

    def transport(self, url, timeout, accept):
        self.calls.append(url)
        self.assertGreater(timeout, 0)
        self.assertLessEqual(timeout, 20)
        if "/assets/4" in url:
            data = self.raw
        elif "/assets/5" in url:
            data = self.package.read_bytes()
        elif "?" in url:
            data = json.dumps([self.data]).encode()
        else:
            data = json.dumps(self.data).encode()
        response = Response(data)
        self.responses.append(response)
        return response

    def client(self):
        return GitHubReleases(self.transport)

    def test_resolve_and_download_reverify_frozen_descriptor(self):
        descriptor = self.client().resolve(3)
        self.assertEqual(descriptor["release"], self.release)
        stage = Path(self.temp.name) / "stage"
        result = self.client().fetch_stage(descriptor, stage)
        self.assertEqual(result["provenance"], "github-release")
        self.assertEqual(result["release_id"], 3)
        self.assertFalse(result["publisher_authenticated"])
        self.assertEqual(Path(result["artifact"]["path"]).read_bytes(), self.package.read_bytes())
        self.assertTrue(all(response.closed for response in self.responses))

    def test_no_release_honest_empty_state(self):
        client = GitHubReleases(lambda *_: Response(b"[]"))
        self.assertEqual(client.list_releases(), {"status": "NO_PUBLISHED_RELEASE", "releases": []})

    def test_explicit_prerelease_selection_and_list(self):
        self.data["prerelease"] = True
        self.assertTrue(self.client().list_releases()["releases"][0]["prerelease"])
        self.assertEqual(self.client().resolve(3)["release_id"], 3)

    def test_changed_manifest_rejected_before_transfer_or_staging(self):
        descriptor = self.client().resolve(3)
        self.raw = canonical({**self.release, "source_commit": "b" * 40})
        with self.assertRaisesRegex(GitHubRejected, "RELEASE_CHANGED"):
            self.client().fetch_stage(descriptor, Path(self.temp.name) / "stage")
        self.assertFalse(any("/assets/5" in call for call in self.calls))
        self.assertFalse((Path(self.temp.name) / "stage").exists())

    def test_extra_descriptor_fields_rejected(self):
        descriptor = self.client().resolve(3)
        with self.assertRaises(GitHubRejected):
            self.client().fetch_stage({**descriptor, "url": "https://example.invalid"}, "unused")

    def test_duplicate_assets_rejected(self):
        self.data["assets"].append(copy.deepcopy(self.data["assets"][0]))
        with self.assertRaises(GitHubRejected):
            self.client().resolve(3)

    def test_missing_manifest_rejected(self):
        self.data["assets"].pop(0)
        with self.assertRaises(GitHubRejected):
            self.client().resolve(3)

    def test_asset_size_mismatch_rejected(self):
        self.data["assets"][1]["size"] += 1
        with self.assertRaises(GitHubRejected):
            self.client().resolve(3)

    def test_inconsistent_tag_rejected(self):
        self.data["tag_name"] = "v2.0"
        with self.assertRaises(GitHubRejected):
            self.client().resolve(3)

    def test_draft_rejected(self):
        self.data["draft"] = True
        with self.assertRaises(GitHubRejected):
            self.client().resolve(3)

    def test_origin_credentials_port_downgrade_controls(self):
        urls = [API + "/releases/../contents", API + "/releases/%2e%2e/contents",
                "https://github.com/rtariq2015/cloudstick-direct/releases/download/../../other/file",
                "http://api.github.com/", "https://api.github.com:443/", "https://user@api.github.com/",
                "https://github.com/another/repo/releases/download/a/b", "https://evil.invalid/a",
                "https://api.github.com/repos/other/project/releases", "https://github.com.evil.invalid/",
                "https://api.github.com/\n", "https://objects.githubusercontent.com/a#x"]
        for url in urls:
            with self.subTest(url=url), self.assertRaises((ValueError, GitHubRejected)):
                validate_url(url, True)

    def test_redirect_validated_before_follow(self):
        calls = []
        def transport(url, *_):
            calls.append(url)
            return Response(status=302, headers={"Location": "http://evil.invalid/private"})
        with self.assertRaises(GitHubRejected):
            GitHubReleases(transport).fetch(API + "/releases/assets/4", 8192, assets=True)
        self.assertEqual(len(calls), 1)

    def test_permitted_asset_redirect(self):
        calls = []
        def transport(url, *_):
            calls.append(url)
            if len(calls) == 1:
                return Response(status=302, headers={"Location": "https://release-assets.githubusercontent.com/a?token=fixture"})
            return Response(b"ok")
        self.assertEqual(GitHubReleases(transport).fetch(API + "/releases/assets/4", 2, assets=True), b"ok")
        self.assertEqual(len(calls), 2)

    def test_redirect_loop_limit_no_retry(self):
        calls = []
        def transport(url, *_):
            calls.append(url)
            return Response(status=302, headers={"Location": url})
        with self.assertRaisesRegex(GitHubRejected, "REDIRECT_LIMIT"):
            GitHubReleases(transport).fetch(API + "/releases", 8)
        self.assertEqual(len(calls), 6)

    def test_stream_limit_without_content_length(self):
        response = Response(b"x" * 21)
        with self.assertRaisesRegex(GitHubRejected, "DOWNLOAD_SIZE_REJECTED"):
            GitHubReleases(lambda *_, chosen=response: chosen).fetch(API + "/releases", 20)
        self.assertTrue(response.closed)

    def test_truncated_or_oversized_length(self):
        for response in (Response(b"x", headers={"Content-Length": "2"}),
                         Response(b"x", headers={"Content-Length": "999999999"}),
                         Response(b"x", headers={"Content-Length": "bad"})):
            with self.assertRaises(GitHubRejected):
                GitHubReleases(lambda *_, chosen=response: chosen).fetch(API + "/releases", 20)
            self.assertTrue(response.closed)

    def test_total_deadline_on_slow_stream(self):
        now = [0]
        response = Response(b"lots of bytes")
        original = response.read
        def read(*args):
            now[0] += 100
            return original(*args)
        response.read = read
        client = GitHubReleases(lambda *_: response, clock=lambda: now[0])
        with self.assertRaisesRegex(GitHubRejected, "DOWNLOAD_TIMEOUT"):
            client.fetch(API + "/releases", 100)
        self.assertTrue(response.closed)

    def test_http_failure_no_retries(self):
        with patch.object(self, "transport", return_value=Response(b"private server message", status=404)) as transport:
            with self.assertRaisesRegex(GitHubRejected, "RELEASE_UNAVAILABLE"):
                self.client().resolve(3)
            self.assertEqual(transport.call_count, 1)

    def test_boolean_ids_rejected(self):
        with self.assertRaises(GitHubRejected):
            self.client().resolve(True)

    def test_invalid_json_duplicate_fields(self):
        client = GitHubReleases(lambda *_: Response(b'{"id":3,"id":4}'))
        with self.assertRaises(RuntimeError):
            client.resolve(3)

    def test_tampered_download_never_creates_staging(self):
        descriptor = self.client().resolve(3)
        self.package.write_bytes(b"x" * self.release["size"])
        stage = Path(self.temp.name) / "stage"
        with self.assertRaises(RuntimeError):
            self.client().fetch_stage(descriptor, stage)
        self.assertFalse(stage.exists())


class AdapterTests(unittest.TestCase):
    """Exercise real adapter queues/deadlines using fake connections, no sockets."""

    def connection(self, body=b"ok"):
        from types import SimpleNamespace
        from unittest.mock import Mock
        connection = Mock()
        connection.sock = None
        response = Mock(status=200, headers={"Content-Length": str(len(body))})
        response.fp = SimpleNamespace(raw=SimpleNamespace(_sock=Mock()))
        response.isclosed.side_effect = [False, True]
        response.read1.return_value = body
        connection.getresponse.return_value = response
        return connection, response

    def test_real_adapter_worker_eof_and_close_without_socket(self):
        from github_release import HTTPSResponse
        connection, response = self.connection()
        with patch("github_release.http.client.HTTPSConnection", return_value=connection):
            adapter = HTTPSResponse(API + "/releases/assets/4", 1, "application/octet-stream")
            try:
                self.assertEqual(adapter.read(2, 1), b"ok")
                self.assertEqual(adapter.read(2, 1), b"")
                self.assertEqual(response.read1.call_count, 1)
                self.assertEqual(connection.request.call_args.args[:2],
                                 ("GET", "/repos/rtariq2015/cloudstick-direct/releases/assets/4"))
                headers = connection.request.call_args.kwargs["headers"]
                self.assertNotIn("Authorization", headers)
            finally:
                adapter.close()

    def test_header_wait_deadline_discards_late_response(self):
        import threading

        from github_release import HTTPSResponse
        connection, response = self.connection()
        release = threading.Event()
        completed = threading.Event()
        def blocked():
            release.wait(1)
            completed.set()
            return response
        connection.getresponse.side_effect = blocked
        try:
            with patch("github_release.http.client.HTTPSConnection", return_value=connection), \
                    self.assertRaisesRegex(GitHubRejected, "DOWNLOAD_TIMEOUT"):
                HTTPSResponse(API + "/releases/assets/4", 0.01, "application/octet-stream")
        finally:
            release.set()
            self.assertTrue(completed.wait(1))
        self.assertTrue(connection.close.called)

    def test_read_wait_deadline_no_followup_read(self):
        import threading

        from github_release import HTTPSResponse
        connection, response = self.connection()
        release = threading.Event()
        completed = threading.Event()
        def blocked(_):
            release.wait(1)
            completed.set()
            return b"late"
        response.read1.side_effect = blocked
        with patch("github_release.http.client.HTTPSConnection", return_value=connection):
            adapter = HTTPSResponse(API + "/releases/assets/4", 1, "application/octet-stream")
            try:
                with self.assertRaisesRegex(GitHubRejected, "DOWNLOAD_TIMEOUT"):
                    adapter.read(4, 0.01)
            finally:
                adapter.close()
                release.set()
                self.assertTrue(completed.wait(1))
        self.assertEqual(response.read1.call_count, 1)

    def test_dns_wait_bound_never_creates_socket_after_late_resolution(self):
        import threading

        from github_release import bounded_connect
        release = threading.Event()
        completed = threading.Event()
        def resolve(*_, **__):
            release.wait(1)
            completed.set()
            return []
        with patch("github_release.socket.getaddrinfo", side_effect=resolve), \
                patch("github_release.socket.socket", side_effect=AssertionError("no sockets")):
            try:
                with self.assertRaises(TimeoutError):
                    bounded_connect(("fixture.invalid", 443), 0.01)
            finally:
                release.set()
                self.assertTrue(completed.wait(1))



if __name__ == "__main__":
    unittest.main()
