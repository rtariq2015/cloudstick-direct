"""Explicit fixed-repository public downloads. No credentials, retries or execution.

Transport and monotonic clock are injectable Python dependencies for offline tests.
Redirects are handled here, never by the transport; ambient proxy/netrc is unused.
"""

import hashlib
import http.client
import io
import json
import queue
import re
import socket
import ssl
import tempfile
import threading
import time
from pathlib import Path
from urllib.parse import unquote, urljoin, urlsplit

from package_integrity import MAX_PACKAGE_SIZE
from package_staging import PackageStaging
from release_auth import canonical, unique_fields, validate_manifest
from release_checksum import verify_checksum_release

REPOSITORY = "rtariq2015/cloudstick-direct"
API = "https://api.github.com/repos/" + REPOSITORY
ASSET_HOSTS = frozenset({"api.github.com", "github.com", "release-assets.githubusercontent.com",
                         "objects.githubusercontent.com"})


class GitHubRejected(RuntimeError):
    def __init__(self, code="GITHUB_RELEASE_REJECTED"):
        self.code = code
        super().__init__(code)


def positive(value):
    if type(value) is not int or value <= 0:
        raise GitHubRejected()
    return value


def validate_url(url, assets=False):
    if type(url) is not str or len(url) > 16384 or any(ord(c) <= 32 or ord(c) > 126 for c in url):
        raise GitHubRejected("UNSAFE_DOWNLOAD_ORIGIN")
    parsed = urlsplit(url)
    hosts = ASSET_HOSTS if assets else {"api.github.com"}
    if (parsed.scheme != "https" or parsed.hostname not in hosts or parsed.port is not None
            or parsed.username is not None or parsed.password is not None or parsed.fragment
            or "\\" in url):
        raise GitHubRejected("UNSAFE_DOWNLOAD_ORIGIN")
    decoded = unquote(parsed.path)
    if "\\" in decoded or any(part in (".", "..") for part in decoded.split("/")):
        raise GitHubRejected("UNSAFE_DOWNLOAD_ORIGIN")
    if parsed.hostname == "api.github.com":
        suffix = r"/releases(?:/assets/[1-9][0-9]*|/[1-9][0-9]*)?"
        if not re.fullmatch(re.escape("/repos/" + REPOSITORY) + suffix, parsed.path):
            raise GitHubRejected("UNSAFE_DOWNLOAD_ORIGIN")
    if parsed.hostname == "github.com" and not parsed.path.startswith("/" + REPOSITORY + "/releases/download/"):
        raise GitHubRejected("UNSAFE_DOWNLOAD_ORIGIN")
    return parsed


def bounded_connect(address, timeout, source_address=None):
    """Bound DNS waiting too; a late resolver cannot open a socket or transfer bytes."""
    results = queue.Queue(maxsize=1)

    def resolve():
        try:
            results.put(socket.getaddrinfo(*address, type=socket.SOCK_STREAM))
        except OSError as error:
            results.put(error)

    deadline = time.monotonic() + timeout
    threading.Thread(target=resolve, daemon=True).start()
    try:
        addresses = results.get(timeout=timeout)
    except queue.Empty:
        raise TimeoutError() from None
    if isinstance(addresses, OSError):
        raise addresses
    for family, kind, protocol, _, destination in addresses:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError()
        sock = socket.socket(family, kind, protocol)
        try:
            sock.settimeout(remaining)
            if source_address:
                sock.bind(source_address)
            sock.connect(destination)
            return sock
        except OSError:
            sock.close()
    raise OSError("Connection unavailable")


class HTTPSResponse:
    """One bounded worker per response bounds TLS/header/read waiting as a whole.

    On timeout the caller closes the connection and cancels future reads. A late
    DNS result cannot connect; a late TLS/header result is discarded and closed.
    No retries, ambient proxies, credentials, automatic redirects or subprocesses.
    """
    def __init__(self, url, timeout, accept):
        parsed = validate_url(url, assets=True)
        self.connection = http.client.HTTPSConnection(parsed.hostname, timeout=timeout,
                                                     context=ssl.create_default_context())
        self.jobs = queue.Queue()
        self.results = queue.Queue()
        self.cancelled = threading.Event()
        self.response = None

        def connect(address, connect_timeout, source_address=None):
            if self.cancelled.is_set():
                raise TimeoutError()
            sock = bounded_connect(address, connect_timeout, source_address)
            if self.cancelled.is_set():
                sock.close()
                raise TimeoutError()
            return sock

        self.connection._create_connection = connect

        def run():
            try:
                self.connection.request(
                    "GET", parsed.path + ("?" + parsed.query if parsed.query else ""),
                    headers={"Accept": accept, "User-Agent": "CloudStick-Installer",
                             "Accept-Encoding": "identity"})
                if self.cancelled.is_set():
                    return
                self.response = self.connection.getresponse()
                self.results.put((True, (self.response.status, self.response.headers)))
                while not self.cancelled.is_set():
                    job = self.jobs.get()
                    if job is None or self.cancelled.is_set():
                        return
                    size, read_timeout = job
                    if self.response.isclosed():
                        self.results.put((True, b""))
                    else:
                        self.response.fp.raw._sock.settimeout(read_timeout)
                        self.results.put((True, self.response.read1(size)))
            except (OSError, ValueError, TypeError, RuntimeError, http.client.HTTPException) as error:
                self.results.put((False, error))
            finally:
                if self.response is not None:
                    self.response.close()
                self.connection.close()

        threading.Thread(target=run, daemon=True).start()
        try:
            self.status, self.headers = self.receive(timeout)
        except BaseException:
            self.close()
            raise

    def receive(self, timeout):
        try:
            success, value = self.results.get(timeout=timeout)
        except queue.Empty:
            self.close()
            raise GitHubRejected("DOWNLOAD_TIMEOUT") from None
        if not success:
            raise value
        return value

    def read(self, size, timeout):
        self.jobs.put((size, timeout))
        return self.receive(timeout)

    def close(self):
        self.cancelled.set()
        self.jobs.put(None)
        # shutdown interrupts a blocked read without waiting on its buffered lock.
        sock = self.connection.sock
        if sock is None and self.response is not None and self.response.fp is not None:
            sock = self.response.fp.raw._sock
        if sock is not None:
            try:
                sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
        self.connection.close()


class GitHubReleases:
    def __init__(self, transport=None, clock=time.monotonic):
        self.transport = transport or HTTPSResponse
        self.clock = clock
        self.deadline = clock() + 300

    def remaining(self):
        remaining = self.deadline - self.clock()
        if remaining <= 0:
            raise GitHubRejected("DOWNLOAD_TIMEOUT")
        return min(20, remaining)

    def fetch(self, url, limit, *, assets=False, output=None, exact=None):
        accept = "application/octet-stream" if assets else "application/vnd.github+json"
        for redirects in range(6):
            validate_url(url, assets)
            response = self.transport(url, self.remaining(), accept)
            try:
                self.remaining()
                if response.status in (301, 302, 303, 307, 308):
                    if redirects == 5 or not response.headers.get("Location"):
                        raise GitHubRejected("REDIRECT_LIMIT")
                    url = urljoin(url, response.headers["Location"])
                    validate_url(url, assets)
                    continue
                if response.status != 200:
                    raise GitHubRejected("RELEASE_UNAVAILABLE")
                if response.headers.get("Content-Encoding", "identity") != "identity":
                    raise GitHubRejected()
                length = response.headers.get("Content-Length")
                if length is not None:
                    if not re.fullmatch(r"[0-9]+", length) or int(length) > limit:
                        raise GitHubRejected("DOWNLOAD_SIZE_REJECTED")
                    if exact is not None and int(length) != exact:
                        raise GitHubRejected("DOWNLOAD_SIZE_REJECTED")
                sink = output if output is not None else io.BytesIO()
                total = 0
                while True:
                    block = response.read(min(65536, limit - total + 1), self.remaining())
                    self.remaining()
                    if not block:
                        break
                    total += len(block)
                    if total > limit:
                        raise GitHubRejected("DOWNLOAD_SIZE_REJECTED")
                    sink.write(block)
                if (length is not None and total != int(length)) or (exact is not None and total != exact):
                    raise GitHubRejected("DOWNLOAD_SIZE_REJECTED")
                return sink.getvalue() if output is None else total
            finally:
                response.close()
        raise GitHubRejected("REDIRECT_LIMIT")

    def metadata(self, suffix):
        return json.loads(self.fetch(API + suffix, 1024 * 1024), object_pairs_hook=unique_fields)

    @staticmethod
    def identity(data):
        if (type(data) is not dict or data.get("draft") is not False
                or type(data.get("prerelease")) is not bool
                or type(data.get("tag_name")) is not str
                or not re.fullmatch(r"[A-Za-z0-9._+~:/-]{1,128}", data["tag_name"])
                or type(data.get("name")) not in (str, type(None))
                or len(data.get("name") or "") > 256
                or any(ord(c) < 32 for c in (data.get("name") or ""))
                or type(data.get("published_at")) is not str or not data["published_at"]):
            raise GitHubRejected()
        return {"id": positive(data.get("id")), "tag": data["tag_name"],
                "name": data["name"] or "", "prerelease": data["prerelease"]}

    def list_releases(self):
        # Bounded pagination; never silently offer an incomplete truncated selection.
        releases = []
        seen = set()
        for page in range(1, 11):
            batch = self.metadata(f"/releases?per_page=100&page={page}")
            if type(batch) is not list or len(batch) > 100:
                raise GitHubRejected()
            for data in batch:
                if type(data) is dict and data.get("draft") is True:
                    continue
                identity = self.identity(data)
                if identity["id"] in seen:
                    raise GitHubRejected()
                seen.add(identity["id"])
                releases.append(identity)
            if len(batch) < 100:
                return {"status": "RELEASES_AVAILABLE" if releases else "NO_PUBLISHED_RELEASE",
                        "releases": releases}
        raise GitHubRejected("RELEASE_LIST_LIMIT")

    def resolve(self, release_id):
        release_id = positive(release_id)
        data = self.metadata(f"/releases/{release_id}")
        identity = self.identity(data)
        if identity["id"] != release_id:
            raise GitHubRejected()
        assets = data.get("assets")
        if type(assets) is not list or not 1 <= len(assets) < 100:
            raise GitHubRejected()
        names, ids = {}, set()
        for asset in assets:
            if (type(asset) is not dict or type(asset.get("name")) is not str
                    or asset["name"] in names or positive(asset.get("id")) in ids
                    or asset.get("state") != "uploaded"
                    or type(asset.get("size")) is not int or asset["size"] <= 0):
                raise GitHubRejected()
            names[asset["name"]] = asset
            ids.add(asset["id"])
        manifest = names.get("release.manifest.json")
        if manifest is None or manifest["size"] > 8192:
            raise GitHubRejected()
        raw = self.fetch(API + f'/releases/assets/{manifest["id"]}', 8192,
                         assets=True, exact=manifest["size"])
        release = validate_manifest(raw)
        package = names.get(release["filename"])
        if package is None or package["size"] != release["size"]:
            raise GitHubRejected()
        if identity["tag"] not in (release["version"], "v" + release["version"]):
            raise GitHubRejected()
        return {"schema": 1, "repository": REPOSITORY, "release_id": release_id,
                "tag": identity["tag"], "manifest_asset_id": manifest["id"],
                "package_asset_id": package["id"], "manifest_sha256": hashlib.sha256(raw).hexdigest(),
                "release": release}

    def fetch_stage(self, descriptor, staging_dir):
        fields = {"schema", "repository", "release_id", "tag", "manifest_asset_id",
                  "package_asset_id", "manifest_sha256", "release"}
        if (type(descriptor) is not dict or set(descriptor) != fields
                or type(descriptor["schema"]) is not int or descriptor["schema"] != 1
                or descriptor["repository"] != REPOSITORY):
            raise GitHubRejected("INVALID_DESCRIPTOR")
        positive(descriptor["manifest_asset_id"])
        positive(descriptor["package_asset_id"])
        validate_manifest(canonical(descriptor["release"]))
        current = self.resolve(descriptor["release_id"])
        if canonical(current) != canonical(descriptor):
            raise GitHubRejected("RELEASE_CHANGED")
        release = current["release"]
        with tempfile.TemporaryDirectory(prefix="cloudstick-release-") as directory:
            package = Path(directory) / release["filename"]
            with package.open("xb") as output:
                package.chmod(0o600)
                self.fetch(API + f'/releases/assets/{current["package_asset_id"]}',
                           min(MAX_PACKAGE_SIZE, release["size"]), assets=True,
                           output=output, exact=release["size"])
            # Verify before creating any persistent staging directory.
            raw = canonical(release)
            verify_checksum_release(package, raw)
            result = verify_checksum_release(package, raw, PackageStaging(staging_dir), "github-release")
            result.update(repository=REPOSITORY, release_id=current["release_id"], tag=current["tag"],
                          manifest_asset_id=current["manifest_asset_id"],
                          package_asset_id=current["package_asset_id"])
            return result
