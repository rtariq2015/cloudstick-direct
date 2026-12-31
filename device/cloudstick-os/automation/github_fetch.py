"""Credential-free, bounded HTTPS transport. Run only as the update download user."""
import ctypes
import http.client
import os
import re
import sys
from pathlib import Path
from urllib.parse import urljoin, urlsplit

if __name__ == '__main__':
    if not sys.flags.isolated or os.getuid() == 0 or os.geteuid() == 0 or len(sys.argv) != 2:
        raise SystemExit(2)
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import github_release as gh

import release
from release import need

BLOB_HOST = 'tmaproduction.blob.core.windows.net'
API_HOST = 'api.github.com'


def get(url, limit, hosts):
    for _ in range(5):
        address = urlsplit(url)
        need(address.scheme == 'https' and address.netloc in hosts and not address.fragment)
        conn = http.client.HTTPSConnection(address.netloc, timeout=15)
        try:
            path = address.path + ('?' + address.query if address.query else '')
            conn.request('GET', path, headers={'User-Agent': 'CloudStick-Updater/2'})
            response = conn.getresponse()
            if len(hosts) > 1 and response.status in (301, 302, 303, 307, 308):
                url = urljoin(url, response.getheader('Location', ''))
                continue
            need(response.status == 200)
            data = response.read(limit + 1)
            need(0 < len(data) <= limit)
            return data
        finally:
            conn.close()
    raise ValueError('Redirect limit')


def api(path, limit):
    return get(f'https://{API_HOST}/repos/{gh.REPOSITORY}/' + path, limit, (API_HOST,))


def uncompress(data):
    # The reviewed Pi OS image ships libsnappy. Output never grows with a
    # length supplied by the network. No native decompression in the installer.
    lib = ctypes.CDLL('libsnappy.so.1')
    unpack = lib.snappy_uncompress
    unpack.argtypes = (ctypes.c_char_p, ctypes.c_size_t, ctypes.c_void_p, ctypes.POINTER(ctypes.c_size_t))
    unpack.restype = ctypes.c_int
    buf = ctypes.create_string_buffer(gh.PROOF_LIMIT)
    size = ctypes.c_size_t(len(buf))
    need(unpack(data, len(data), buf, ctypes.byref(size)) == 0)
    need(0 < size.value <= gh.PROOF_LIMIT)
    return buf.raw[:size.value]


def proof(digest):
    path = f'attestations/{digest}?predicate_type=release&initiator=github&per_page=2'
    records = gh.parse(api(path, gh.METADATA_LIMIT), gh.METADATA_LIMIT)['attestations']
    need(type(records) is list and len(records) == 1)
    record = records[0]
    need(record['initiator'] == 'github' and record['repository_id'] == gh.REPOSITORY_ID)
    if record.get('bundle') is not None:
        data = release.canonical(record['bundle'])
        need(len(data) <= gh.PROOF_LIMIT)
        return data
    url = record['bundle_url']
    path = urlsplit(url).path
    need(re.fullmatch(rf'/attestations/{gh.REPOSITORY_ID}/[0-9]{{4}}/[0-9]{{2}}/[0-9]{{2}}/[0-9]+\.json\.sn', path))
    return uncompress(get(url, gh.PROOF_LIMIT, (BLOB_HOST,)))


def fetch(request):
    if request == 'latest':
        return api('releases/latest', gh.METADATA_LIMIT)
    if re.fullmatch(r'ref/cloudstick-r[1-9][0-9]{0,15}', request):
        return api('git/ref/tags/' + request[4:], 8192)
    if re.fullmatch('proof/sha256:[0-9a-f]{64}', request):
        return proof(request[6:])
    need(re.fullmatch(r'cloudstick-r[1-9][0-9]{0,15}/(?:plan\.json|[0-9a-f]{64}\.deb)', request))
    limit = gh.update_plan.MAX_HEADER if request.endswith('/' + gh.PLAN) else release.LIMIT
    return get(f'https://github.com/{gh.REPOSITORY}/releases/download/' + request, limit, release.HOSTS)


if __name__ == '__main__':
    try:
        sys.stdout.buffer.write(fetch(sys.argv[1]))
    except (OSError, http.client.HTTPException):
        raise SystemExit(1) from None
    except (ValueError, TypeError, KeyError, RecursionError):
        raise SystemExit(2) from None
