"""Bounded, signed CloudStick release metadata for Debian arm64 upgrades."""
import hashlib
import http.client
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.parse import urljoin, urlsplit

# Older readers cannot activate a kit upgrade, even if the offer is renamed.
CHANNEL = 'cloudstick-device-arm64-v2'
UPDATER = '0.7.1~rc42.16~dev19'
PRIVATE_CHANNEL = 'cloudstick-private-arm64-v2'
PRIVATE_UPDATER = UPDATER
BASE = 'https://github.com/rtariq2015/cloudstick-direct/releases/latest/download/'
HOSTS = ('github.com', 'release-assets.githubusercontent.com', 'objects.githubusercontent.com')
NAMES = ('old-helper.deb', 'old-desktop.deb', 'new-helper.deb', 'new-desktop.deb')
ENVELOPE = 'cloudstick-arm64-v2.json'
LIMIT = 8 * 1024 * 1024
KEY = Path('/etc/cloudstick-release.pub')


def need(ok):
    if not ok:
        raise ValueError('Invalid release')


def digest(data):
    return hashlib.sha256(data).hexdigest()


def canonical(obj):
    return (json.dumps(obj, separators=(',', ':'), sort_keys=True, allow_nan=False) + '\n').encode('ascii')


def schema(data, now, *, private=False):
    need(type(data) is dict and set(data) == {'channel', 'requires_updater', 'revision', 'issued', 'expires', 'files'})
    need(data['requires_updater'] == (PRIVATE_UPDATER if private else UPDATER))
    need(data['channel'] == (PRIVATE_CHANNEL if private else CHANNEL) and set(data['files']) == set(NAMES))
    for k in ('revision', 'issued', 'expires'):
        need(type(data[k]) is int and 0 < data[k] < 2**53)
    need(data['issued'] <= now < data['expires'] <= data['issued'] + 90 * 86400)
    for name in NAMES:
        item = data['files'][name]
        need(set(item) == {'size', 'sha256', 'version'})
        need(type(item['size']) is int and 0 < item['size'] <= LIMIT)
        need(re.fullmatch('[0-9a-f]{64}', item['sha256']))
        need(re.fullmatch(r'[0-9][a-zA-Z0-9.+~]{0,62}', item['version']))
    return data


def verify_signature(body, key, namespace, signature):
    need(re.fullmatch(r'ssh-ed25519 [A-Za-z0-9+/]{68}', key))
    need(type(signature) is str)
    with tempfile.TemporaryDirectory() as folder:
        allowed, sig = Path(folder) / 'publisher', Path(folder) / 'signature'
        allowed.write_text('cloudstick ' + key + '\n')
        sig.write_bytes(signature.encode('ascii'))
        subprocess.run(['/usr/bin/ssh-keygen', '-Y', 'verify', '-f', allowed, '-I', 'cloudstick',
                        '-n', namespace, '-s', sig], input=canonical(body), capture_output=True, check=True,
                       timeout=10)


def verify(raw, key, now=None, *, private=False, approval=None):
    need(0 < len(raw) <= 16384)
    envelope = json.loads(raw)
    need(type(envelope) is dict and canonical(envelope) == raw)
    stamp = time.time() if now is None else now
    if 'approval' in envelope:
        import update_plan
        return update_plan.verify(envelope, key, stamp, private, approval)
    # Retain exact v2 pins for previously prepared packages only.
    need(set(envelope) == {'body', 'signature'} and type(envelope['body']) is dict)
    verify_signature(envelope['body'], key, PRIVATE_CHANNEL if private else CHANNEL, envelope['signature'])
    return schema(envelope['body'], stamp, private=private)


def validate_asset(item, raw):
    need(len(raw) == item['size'] and digest(raw) == item['sha256'])


def download(name):
    need(name in (*NAMES, ENVELOPE) or re.fullmatch(r'[a-f0-9]{64}\.deb', name))
    limit = 16384 if name == ENVELOPE else LIMIT
    url = BASE + name
    for _ in range(5):
        parsed = urlsplit(url)
        need(parsed.scheme == 'https' and parsed.netloc in HOSTS and not parsed.fragment)
        conn = http.client.HTTPSConnection(parsed.netloc, timeout=15)
        try:
            conn.request('GET', parsed.path + ('?' + parsed.query if parsed.query else ''),
                         headers={'User-Agent': 'CloudStick-Updater/1'})
            response = conn.getresponse()
            if response.status in (301, 302, 303, 307, 308):
                url = urljoin(url, response.getheader('Location', ''))
                continue
            need(response.status == 200)
            data = response.read(limit + 1)
            need(0 < len(data) <= limit)
            return data
        finally:
            conn.close()
    raise ValueError('Redirect limit')


if __name__ == '__main__':
    if not sys.flags.isolated or os.getuid() == 0 or len(sys.argv) != 2:
        raise SystemExit(2)
    try:
        sys.stdout.buffer.write(download(sys.argv[1]))
    except (OSError, ValueError, http.client.HTTPException):
        raise SystemExit(1) from None
