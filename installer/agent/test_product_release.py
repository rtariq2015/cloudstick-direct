import copy
import json
import unittest
from unittest.mock import patch

from product_release import CORE, DESKTOP_RUNTIME, ProductReleases, validate_product
from github_release import GitHubRejected


def fixture():
    manager = dict(CORE, version='0.7.0~rc1', filename='cloudstick-installer_0.7.0~rc1_all.deb',
                   source_commit='a' * 40, sha256='b' * 64, size=500000)
    return {'schema':1, 'product':'CloudStick Direct', 'version':'0.7.0-preview.1', 'channel':'preview', 'desktop_runtime':dict(DESKTOP_RUNTIME),
            'manager':manager, 'pi_core':{'release_id':123, 'manifest':dict(CORE)},
            'account_runtime':{'component':'manager', 'install_after':'pi_core_commissioned',
                               'version':manager['version'], 'sha256':manager['sha256']}}


class ProductReleaseTests(unittest.TestCase):
    def test_coherent_identity_keeps_original_binary_identity(self):
        data = fixture()
        self.assertEqual(validate_product(json.dumps(data).encode()), data)
        self.assertEqual(data['pi_core']['manifest'], CORE)

    def test_mismatched_channel_version_core_and_runtime_are_rejected(self):
        cases = []
        for key, value in [('channel','stable'), ('version','0.8.0-preview.1'), ('schema',True)]:
            data=fixture();data[key]=value;cases.append(data)
        data=fixture();data['pi_core']['manifest']['sha256']='c'*64;cases.append(data)
        data=fixture();data['account_runtime']['sha256']='c'*64;cases.append(data)
        for data in cases:
            with self.subTest(data=data), self.assertRaises((ValueError, GitHubRejected)):
                validate_product(json.dumps(data).encode())

    def test_duplicate_json_fields_rejected(self):
        with self.assertRaises((ValueError, RuntimeError)):
            validate_product(b'{"schema":1,"schema":1}')

    def test_legacy_candidates_are_not_normal_product_choices(self):
        client=ProductReleases()
        values=[dict(id=1,tag='v0.6.0+candidate3',prerelease=True),
                dict(id=2,tag='v0.7.0-preview.1',prerelease=True),dict(id=3,tag='v0.7.0',prerelease=False)]
        with patch.object(client,'list_releases',return_value={'releases':values}):
            self.assertEqual(client.list_products('preview'),[values[1]])
            self.assertEqual(client.list_products('stable'),[values[2]])

    def test_changed_descriptor_blocks_before_package_download(self):
        client=ProductReleases()
        descriptor={'release_id':123,'product':fixture()}
        changed=copy.deepcopy(descriptor);changed['product']['manager']['sha256']='c'*64
        with patch.object(client,'resolve_product',return_value=changed), patch.object(client,'fetch') as fetch:
            with self.assertRaises(GitHubRejected):
                client.stage_manager(descriptor,'/unused')
        fetch.assert_not_called()


if __name__=='__main__':
    unittest.main()
