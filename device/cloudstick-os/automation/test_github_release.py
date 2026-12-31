"""No live API calls, host signing keys or real installation paths."""
import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import device_update as device
import github_fetch
import github_release as gh
from test_update_plan import path

import release

with patch.object(sys, 'path', [str(Path(__file__).resolve().parents[1] / 'image/virtual-pi'), *sys.path]):
    import github_fixture


class Releases(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lab = github_fixture.Lab(cls.enterClassContext(tempfile.TemporaryDirectory()))

    def setUp(self):
        self.body, self.data = path()
        self.responses = self.lab.offer(self.body)
        self.requests = []
        self.real_ca = gh.AUTHORITY
        self.enterContext(patch.object(gh, 'SIGNER', github_fixture.IDENTITY))
        self.enterContext(patch.object(gh, 'AUTHORITY', self.lab.ca))
        self.enterContext(patch.object(gh, 'CA_SHA256', release.digest(self.lab.ca.read_bytes())))

    def fetch(self, key):
        self.requests.append(key)
        if key in self.responses:
            return self.responses[key]
        self.assertTrue(key.startswith(self.lab.tag + '/'))
        return self.data[key.split('/')[-1]]

    def reject(self):
        with self.assertRaises((ValueError, KeyError, subprocess.CalledProcessError)):
            gh.verified_plan(self.fetch)
        self.assertFalse(any(key.endswith('.deb') for key in self.requests))

    def test_authenticated_two_step_plan_and_assets(self):
        body, read = gh.verified_plan(self.fetch)
        self.assertEqual(body, self.body)
        self.assertEqual({name: read(name) for name in self.data}, self.data)
        with self.assertRaises(ValueError):
            read('../../bad')
        name = next(iter(self.data))
        self.data[name] += b'changed'
        with self.assertRaises(ValueError):
            read(name)

    def test_lab_authority_and_wrong_identity_rejected(self):
        with (patch.object(gh, 'AUTHORITY', self.real_ca),
              patch.object(gh, 'CA_SHA256', release.digest(self.real_ca.read_bytes()))):
            self.reject()
        with patch.object(gh, 'SIGNER', 'https://wrong.invalid'):
            self.reject()
        with patch.object(gh, 'CA_SHA256', 'a' * 64):
            self.reject()

    def test_signature_and_payload_are_checked(self):
        for part in ('payload', 'sig', 'extra'):
            bundle = json.loads(self.responses[self.lab.proof])
            envelope = bundle['dsseEnvelope']
            if part == 'payload':
                envelope['payload'] = github_fixture.encoded(release.canonical(self.lab.statement) + b' ')
            elif part == 'sig':
                envelope['signatures'][0]['sig'] = 'YQ=='
            else:
                envelope['signatures'].append(envelope['signatures'][0])
            with patch.dict(self.responses, {self.lab.proof: release.canonical(bundle)}):
                self.reject()

    def test_signed_wrong_project_tag_or_release_id(self):
        for k in self.lab.statement['predicate']:
            statement = copy.deepcopy(self.lab.statement)
            statement['predicate'][k] += '1'
            with self.subTest(k=k), patch.dict(self.responses, {self.lab.proof: release.canonical(self.lab.sign(statement))}):
                self.reject()

    def test_unsigned_and_inconsistent_metadata(self):
        for field, bad in (('immutable', False), ('immutable', 1), ('prerelease', True), ('draft', True),
                           ('tag_name', '../bad'), ('url', 'http://example.invalid')):
            altered = dict(json.loads(self.responses['latest']), **{field: bad})
            with patch.dict(self.responses, latest=release.canonical(altered)):
                self.reject()
        for key in self.responses:
            with patch.dict(self.responses, {key: b'{}'}):
                self.reject()
        with patch.dict(self.responses, {self.lab.tag + '/plan.json': release.canonical(self.body) + b' '}):
            self.reject()

    def test_wrong_ref_duplicate_or_missing_signed_asset(self):
        for fault in ('ref', 'duplicate', 'missing', 'hash'):
            statement = copy.deepcopy(self.lab.statement)
            items = statement['subject']
            if fault == 'ref':
                items[0]['digest']['sha1'] = 'f' * 40
            if fault == 'duplicate':
                items.append(items[-1])
            if fault == 'missing':
                items.pop()
            if fault == 'hash':
                items[-1]['digest']['sha256'] = 'a' * 64
            with patch.dict(self.responses, {self.lab.proof: release.canonical(self.lab.sign(statement))}):
                self.reject()

    def test_expired_and_private_plans_refused_even_when_signed(self):
        with self.assertRaises(ValueError):
            gh.verified_plan(self.fetch, self.body['expires'])
        self.responses = self.lab.offer(path(private=True)[0])
        self.reject()

    def test_cycle_uses_no_local_keys_or_legacy_fallback(self):
        with (patch.object(device, 'read_state', return_value={'phase': 'ready', 'revision': 0}),
              patch.object(device, 'report') as report, patch.object(device, 'apply_offer') as apply,
              patch.object(device, 'fetch', self.fetch), patch.object(device.os.path, 'lexists', return_value=False),
              patch.object(release, 'verify', side_effect=AssertionError('fallback'))):
            device.cycle()
            self.assertEqual(apply.call_args.args[1], self.body)
            self.responses['latest'] = release.canonical(self.body)
            device.cycle()
            report.assert_called_once_with('rejected')
            self.assertEqual(apply.call_count, 1)

    def test_transport_rejects_untrusted_routes_and_large_proofs(self):
        for request in ('../', 'https://example.invalid/', 'latest/', 'cloudstick-r1/evil.deb'):
            with self.assertRaises(ValueError):
                github_fetch.fetch(request)
        with self.assertRaises(ValueError):
            github_fetch.uncompress(b'\xff' * 30)
        with self.assertRaises(ValueError):
            gh.parse(b'{"tag":1,"tag":2}', 32)
        with self.assertRaises(ValueError):
            gh.parse(b'hello', 4)
        for url in ('http://github.com/x', 'https://api.github.com@evil.com/x', 'https://evil.com/x'):
            with self.assertRaises(ValueError):
                github_fetch.get(url, 42, release.HOSTS)

    def test_transport_unpacks_only_one_github_record(self):
        data = dict(initiator='github', repository_id=gh.REPOSITORY_ID, bundle={'ok': True})
        for records in ([], [data] * 2, [dict(data, repository_id=1)], [dict(data, initiator='user')]):
            with patch.object(github_fetch, 'api', return_value=release.canonical(dict(attestations=records))):
                with self.assertRaises(ValueError):
                    github_fetch.fetch(self.lab.proof)
        with patch.object(github_fetch, 'api', return_value=release.canonical(dict(attestations=[data]))):
            self.assertEqual(github_fetch.fetch(self.lab.proof), release.canonical({'ok': True}))

    def test_transport_and_verifier_agree_on_every_request_without_credentials(self):
        tag, record = self.lab.tag, json.loads(self.responses[self.lab.proof])
        api_path = '/repos/' + gh.REPOSITORY
        tag_path = f'/{gh.REPOSITORY}/releases/download/{tag}/'
        record_path = '/attestations/' + self.lab.proof[6:] + '?predicate_type=release&initiator=github&per_page=2'
        attestation = {'initiator': 'github', 'repository_id': gh.REPOSITORY_ID, 'bundle': record}
        responses = {
            (github_fetch.API_HOST, api_path + '/releases/latest'): self.responses['latest'],
            (github_fetch.API_HOST, api_path + '/git/ref/tags/' + tag): self.responses['ref/' + tag],
            (github_fetch.API_HOST, api_path + record_path): release.canonical({'attestations': [attestation]}),
            ('github.com', tag_path + gh.PLAN): self.responses[tag + '/' + gh.PLAN],
        }
        responses.update({('github.com', tag_path + name): data for name, data in self.data.items()})

        def transport(host, timeout):
            from unittest.mock import Mock
            client = Mock()

            def request(method, path, headers):
                self.assertEqual(method, 'GET')
                self.assertEqual(set(headers), {'User-Agent'})
                response = client.getresponse.return_value
                response.status = 200
                response.read.return_value = responses.pop((host, path))

            client.request.side_effect = request
            return client

        with patch.object(github_fetch.http.client, 'HTTPSConnection', side_effect=transport):
            body, read = gh.verified_plan(github_fetch.fetch)
            self.assertEqual(body, self.body)
            self.assertEqual({name: read(name) for name in self.data}, self.data)
            self.assertFalse(responses)

    def test_reject_redirect_to_other_site_or_protocol_and_oversized_metadata(self):
        with patch.object(github_fetch.http.client, 'HTTPSConnection') as connect:
            reply = connect.return_value.getresponse.return_value
            reply.status = 302
            for url in ('http://github.com/file', 'https://example.invalid/file'):
                reply.getheader.return_value = url
                with self.assertRaises(ValueError):
                    github_fetch.fetch(self.lab.tag + '/plan.json')
            reply.status = 200
            reply.read.return_value = b'x' * (gh.METADATA_LIMIT + 1)
            with self.assertRaises(ValueError):
                github_fetch.fetch('latest')
            self.assertEqual(connect.call_count, 3)
            self.assertEqual(connect.return_value.close.call_count, 3)

    def test_compressed_record_origin_and_size(self):
        origin = github_fetch.BLOB_HOST
        path = f'/attestations/{gh.REPOSITORY_ID}/2026/12/30/42.json.sn'
        record = {'initiator': 'github', 'repository_id': gh.REPOSITORY_ID, 'bundle': None}
        for host in ('untrusted.invalid', origin):
            record['bundle_url'] = f'https://{host}{path}'
            response = release.canonical({'attestations': [record]})
            with (patch.object(github_fetch, 'api', return_value=response),
                  patch.object(github_fetch.http.client, 'HTTPSConnection') as connect):
                if host != origin:
                    with self.assertRaises(ValueError):
                        github_fetch.fetch(self.lab.proof)
                    connect.assert_not_called()
                    continue
                reply = connect.return_value.getresponse.return_value
                reply.status = 200
                reply.read.return_value = b'\x02\x04{}'  # Snappy literal
                self.assertEqual(github_fetch.fetch(self.lab.proof), b'{}')
                reply.read.return_value = b'\x80\x80\x20'  # Declares 512 KiB
                with self.assertRaises(ValueError):
                    github_fetch.fetch(self.lab.proof)
