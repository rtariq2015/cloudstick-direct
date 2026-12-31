"""Online GitHub release verification. The unprivileged downloader is not a signer."""
import base64
import json
import re
import subprocess
import tempfile
import time
from pathlib import Path

import update_plan

import release
from release import need

REPOSITORY = 'rtariq2015/cloudstick-direct'
REPOSITORY_ID = 1479989602
OWNER_ID = 129700305
PLAN = 'plan.json'
SIGNER = 'https://dotcom.releases.github.com'
# GitHub's Fulcio Intermediate l1, obtained via gh attestation trusted-root (TUF).
# Only a reviewed updater can change this anchor. Never use a CA from a bundle.
AUTHORITY = Path(__file__).with_name('github-release-ca.pem')
CA_SHA256 = '0f5656b76228822b2ce9c6dec5705d325152f1faf7fcfb58b3f2559d1a6b8094'
METADATA_LIMIT = 512 * 1024
PROOF_LIMIT = 256 * 1024


def check_authority():
    need(not AUTHORITY.is_symlink() and AUTHORITY.is_file() and AUTHORITY.stat().st_size < 4096)
    need(release.digest(AUTHORITY.read_bytes()) == CA_SHA256)


def unique(pairs):
    obj = dict(pairs)
    need(len(obj) == len(pairs))
    return obj


def parse(data, limit):
    need(0 < len(data) <= limit)
    return json.loads(data.decode('utf-8'), object_pairs_hook=unique)


def decode(value, limit):
    need(isinstance(value, str))
    result = base64.b64decode(value, validate=True)
    need(0 < len(result) <= limit)
    return result


def openssl(*args, data=b''):
    return subprocess.run(['/usr/bin/openssl', *args], input=data, capture_output=True,
                          env={'LC_ALL': 'C'}, timeout=10, check=True).stdout


def authenticate(bundle):
    """Require a currently valid release signer, even for archived attestations.

    Online verification only. Never use a supplied timestamp to revive an expired
    signer. The signed plan has its own shorter expiration and revision checks.
    """
    check_authority()
    need(bundle['mediaType'] == 'application/vnd.dev.sigstore.bundle.v0.3+json')
    material = bundle['verificationMaterial']
    der = decode(material['certificate']['rawBytes'], 8192)
    envelope = bundle['dsseEnvelope']
    need(envelope['payloadType'] == 'application/vnd.in-toto+json')
    kind = envelope['payloadType'].encode('ascii')
    payload = decode(envelope['payload'], 128 * 1024)
    need(type(envelope['signatures']) is list and len(envelope['signatures']) == 1)
    signature = decode(envelope['signatures'][0]['sig'], 256)
    # Standard DSSE pre-authentication encoding, over the exact signed bytes.
    message = b'DSSEv1 %d %s %d ' % (len(kind), kind, len(payload)) + payload
    with tempfile.TemporaryDirectory() as tmp:
        cert, key, sig = (Path(tmp) / name for name in ('leaf.pem', 'key.pem', 'signature'))
        cert.write_bytes(openssl('x509', '-inform', 'DER', data=der))
        openssl('verify', '-trusted', AUTHORITY, '-partial_chain', '-x509_strict', cert)
        for field, expected in (('subjectAltName', 'URI:' + SIGNER), ('extendedKeyUsage', 'Code Signing'),
                                ('basicConstraints', 'CA:FALSE')):
            lines = openssl('x509', '-in', cert, '-noout', '-ext', field).splitlines()
            need(len(lines) == 2 and lines[1].strip() == expected.encode('ascii'))
        key.write_bytes(openssl('x509', '-in', cert, '-noout', '-pubkey'))
        sig.write_bytes(signature)
        openssl('dgst', '-sha256', '-verify', key, '-signature', sig, data=message)
    return parse(payload, 128 * 1024)


def subjects(statement, tag, release_id, commit):
    need(statement['_type'] == 'https://in-toto.io/Statement/v1')
    need(statement['predicateType'] == 'https://in-toto.io/attestation/release/v0.2')
    uri = f'pkg:github/{REPOSITORY}@{tag}'
    predicate = statement['predicate']
    expected = {'repository': REPOSITORY, 'repositoryId': str(REPOSITORY_ID), 'ownerId': str(OWNER_ID),
                'packageId': str(REPOSITORY_ID), 'tag': tag, 'databaseId': str(release_id), 'purl': uri}
    need(all(predicate[k] == v for k, v in expected.items()))
    need(re.fullmatch('[0-9a-f]{40}', commit))
    found_ref = False
    files = {}
    for item in statement['subject']:
        if 'uri' in item:
            need(not found_ref and item == {'uri': uri, 'digest': {'sha1': commit}})
            found_ref = True
        else:
            name, digest = item['name'], item['digest']['sha256']
            need(type(name) is str and name and name not in files)
            update_plan.checksum(digest)
            files[name] = digest
    need(found_ref)
    return files


def check_asset(assets, tag, name, size, digest):
    asset = assets[name]
    need(asset['state'] == 'uploaded' and type(asset['size']) is int and asset['size'] == size)
    need(asset['browser_download_url'] == f'https://github.com/{REPOSITORY}/releases/download/{tag}/{name}')
    need(asset['digest'] == 'sha256:' + digest)


def verified_plan(fetch, now=None):
    """Return one authenticated plan and a downloader bound to its immutable tag."""
    latest = parse(fetch('latest'), METADATA_LIMIT)
    need(latest['immutable'] is True and latest['draft'] is False and latest['prerelease'] is False)
    tag = latest['tag_name']
    need(re.fullmatch(r'cloudstick-r[1-9][0-9]{0,15}', tag))
    update_plan.number(latest['id'])
    need(latest['url'] == f"https://api.github.com/repos/{REPOSITORY}/releases/{latest['id']}")
    assets = unique([(a['name'], a) for a in latest['assets']])
    digest = assets[PLAN]['digest']
    need(re.fullmatch('sha256:[0-9a-f]{64}', digest))
    ref = parse(fetch('ref/' + tag), 8192)
    need(ref['ref'] == 'refs/tags/' + tag and ref['object']['type'] == 'commit')
    proof = parse(fetch('proof/' + digest), PROOF_LIMIT)
    files = subjects(authenticate(proof), tag, latest['id'], ref['object']['sha'])
    need(files[PLAN] == digest[7:])
    raw = fetch(tag + '/' + PLAN)
    check_asset(assets, tag, PLAN, len(raw), files[PLAN])
    need(release.digest(raw) == files[PLAN])
    body = parse(raw, update_plan.MAX_HEADER)
    need(raw == release.canonical(body))
    update_plan.schema(body, time.time() if now is None else now, private=False)
    need(tag == 'cloudstick-r' + str(body['revision']))
    packages = update_plan.assets(body)
    for name, item in packages.items():
        need(files[name] == item['sha256'])
        check_asset(assets, tag, name, item['size'], files[name])

    def download(name):
        need(name in packages)
        data = fetch(tag + '/' + name)
        release.validate_asset(packages[name], data)
        return data

    return body, download
