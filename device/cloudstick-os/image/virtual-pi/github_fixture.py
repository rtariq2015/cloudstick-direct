"""Disposable, offline release fixture. Never distributed or trusted by an updater."""
import base64
import subprocess
from pathlib import Path

import github_release as gh
import update_plan

import release

IDENTITY = 'https://releases.example.invalid'
COMMIT = '3e' * 20


def encoded(data):
    return base64.b64encode(data).decode('ascii')


class Lab:
    """Use a throwaway test issuer in a temporary directory, never a real key."""

    def __init__(self, folder):
        self.root = Path(folder)
        self.ca = self.root / 'lab.pem'
        self.run('req', '-x509', '-newkey', 'ec', '-pkeyopt', 'ec_paramgen_curve:prime256v1',
                 '-nodes', '-subj', '/CN=Offline Test Authority', '-days', '2',
                 '-addext', 'basicConstraints=critical,CA:true', '-addext', 'keyUsage=critical,keyCertSign',
                 '-out', 'lab.pem', '-keyout', 'lab.key')
        self.run('req', '-new', '-newkey', 'ec', '-pkeyopt', 'ec_paramgen_curve:prime256v1',
                 '-nodes', '-subj', '/CN=Offline Release', '-keyout', 'leaf.key', '-out', 'leaf.csr')
        (self.root / 'extensions').write_text(
            f'subjectAltName=URI:{IDENTITY}\nkeyUsage=critical,digitalSignature\n'
            'extendedKeyUsage=codeSigning\nbasicConstraints=critical,CA:false\n')
        self.der = self.run('x509', '-req', '-in', 'leaf.csr', '-CA', 'lab.pem', '-CAkey', 'lab.key',
                            '-set_serial', '42', '-days', '1', '-extfile', 'extensions', '-outform', 'DER')

    def run(self, *args, raw=b''):
        return subprocess.run(['/usr/bin/openssl', *args], cwd=self.root, input=raw, check=True,
                              capture_output=True, timeout=30).stdout

    def sign(self, statement):
        payload = release.canonical(statement)
        kind = 'application/vnd.in-toto+json'
        message = f'DSSEv1 {len(kind)} {kind} {len(payload)} '.encode() + payload
        signature = self.run('dgst', '-sha256', '-sign', 'leaf.key', raw=message)
        return dict(mediaType='application/vnd.dev.sigstore.bundle.v0.3+json',
                    verificationMaterial=dict(certificate=dict(rawBytes=encoded(self.der))),
                    dsseEnvelope=dict(payloadType=kind, payload=encoded(payload), signatures=[dict(sig=encoded(signature))]))

    def offer(self, body):
        tag = 'cloudstick-r' + str(body['revision'])
        uri = f'pkg:github/{gh.REPOSITORY}@{tag}'
        assets = []
        raw = release.canonical(body)
        metadata = {gh.PLAN: dict(sha256=release.digest(raw), size=len(raw)), **update_plan.assets(body)}
        subjects = [dict(uri=uri, digest=dict(sha1=COMMIT))]
        for name, item in metadata.items():
            url = f'https://github.com/{gh.REPOSITORY}/releases/download/{tag}/{name}'
            subjects.append(dict(name=name, digest={'sha256': item['sha256']}))
            assets.append(dict(name=name, size=item['size'], digest='sha256:' + item['sha256'],
                               state='uploaded', browser_download_url=url))
        listing = dict(immutable=True, draft=False, prerelease=False, tag_name=tag, id=4242, assets=assets,
                       url=f'https://api.github.com/repos/{gh.REPOSITORY}/releases/4242')
        origin = dict(repository=gh.REPOSITORY, repositoryId=str(gh.REPOSITORY_ID), ownerId=str(gh.OWNER_ID),
                      packageId=str(gh.REPOSITORY_ID), tag=tag, databaseId='4242', purl=uri)
        statement = dict(_type='https://in-toto.io/Statement/v1', subject=subjects, predicate=origin,
                         predicateType='https://in-toto.io/attestation/release/v0.2')
        ref = dict(ref='refs/tags/' + tag, object=dict(type='commit', sha=COMMIT))
        self.proof = 'proof/sha256:' + release.digest(raw)
        self.tag = tag
        self.statement = statement
        return {'latest': release.canonical(listing), 'ref/' + tag: release.canonical(ref),
                self.proof: release.canonical(self.sign(statement)), tag + '/' + gh.PLAN: raw}
