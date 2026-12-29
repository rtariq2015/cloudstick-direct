"""Real built Debian bytes on disposable trees; native execution is mocked."""
import copy
import json
import os
import subprocess
import tempfile
import io
import tarfile
import lzma
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import sd_install as sd
import sd_firstboot as first
from sd_target import Tree, canonical
import test_sd_install as legacy


@unittest.skipUnless(os.environ.get('CLOUDSTICK_TEST_HELPER_DEB'), 'Explicit locally built helper artifact required')
class ProductBundleTests(unittest.TestCase):
    def setUp(self):
        self.fixture=legacy.NativeStagingTests();self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.package=Path(os.environ['CLOUDSTICK_TEST_HELPER_DEB']).absolute()
        self.extracted=Path(self.temp.name)/'package'
        subprocess.run(['/usr/bin/dpkg-deb','-x',str(self.package),str(self.extracted)],check=True,timeout=30)
        self.product=sd.Product(Tree(str(self.extracted/'usr/lib/cloudstick-installer'),lambda:None))
        self.addCleanup(self.product.close)
        self.release={**self.product.release_identity,'size':self.package.stat().st_size,
                      'sha256':sd.sha(self.package.read_bytes()),'filename':self.package.name}
        self.request=copy.deepcopy(self.fixture.request)
        self.request['helper']={'artifact':str(self.package),'release':self.release}

    def prepared(self):
        f=self.fixture
        plan=sd.make_plan(self.request,self.product,f.root,f.boot)['plan']
        result=sd.apply_transaction(plan,self.product,f.root,f.boot)
        self.assertEqual(result['status'],'SD_OFFLINE_PREPARED')
        return plan,result

    def test_exact_current_package_gnu_archive_and_original_payload_admission(self):
        raw=sd.helper_artifact(str(self.package),self.release,self.product)
        admitted=sd.helper_product(self.product.admission_bytes,self.release)
        sd.inspect_archive(raw,admitted,self.release,standard=True)
        self.assertEqual(len([n for n in admitted.files if n.startswith('payload/')]),47)
        bad=json.loads(admitted.admission_bytes)
        key=next(n for n in bad['files'] if n.startswith('payload/'))
        bad['files'][key]['sha256']='f'*64
        with self.assertRaises(RuntimeError):sd.helper_product(canonical(bad),self.release)

    def test_even_rehashed_archive_cannot_admit_maintainer_hook_or_extra_dependency(self):
        original=self.package.read_bytes()
        members,control,_=sd.deb_members(original)
        with tarfile.open(fileobj=io.BytesIO(sd.unpack_inert(members[control],control))) as archive:
            raw=archive.extractfile('./control').read()
        for hook in (True,False):
            buffer=io.BytesIO()
            with tarfile.open(fileobj=buffer,mode='w',format=tarfile.GNU_FORMAT) as archive:
                values={'control':raw if hook else raw.replace(b'Depends: python3, openssh-client',b'Depends: python3, openssh-client, unexpected-package')}
                if hook:values['postinst']=b'#!/bin/sh\nexit 0\n'
                for name,data in values.items():
                    item=tarfile.TarInfo(name);item.uid=item.gid=0;item.mode=0o644;item.size=len(data)
                    archive.addfile(item,io.BytesIO(data))
            replaced=dict(members);replaced[control]=lzma.compress(buffer.getvalue())
            package=b'!<arch>\n'
            for name,data in replaced.items():
                header=f'{name+"/":<16}{0:<12}{0:<6}{0:<6}{"100644":<8}{len(data):<10}`\n'.encode()
                self.assertEqual(len(header),60)
                package+=header+data+(b'\n' if len(data)%2 else b'')
            release=dict(self.release,size=len(package),sha256=sd.sha(package))
            with self.subTest(hook=hook),self.assertRaises(RuntimeError):
                sd.inspect_archive(package,self.product,release,standard=True)

    def test_prepare_preserves_os_accounts_and_inert_candidate3_while_staging_pair(self):
        f=self.fixture
        before={name:(Path(f.root.path)/'etc'/name).read_bytes() for name in legacy.originals()}
        plan,result=self.prepared()
        self.assertEqual(plan['schema'],3)
        self.assertEqual(plan['release'],legacy.RELEASE)
        self.assertEqual(sd.sha(f.root.read(sd.STATE+'/manager-runtime.deb',sd.ARCHIVE_CAP)[0]),self.release['sha256'])
        self.assertEqual(f.root.read(sd.STATE+'/manager-admission.json')[0],self.product.admission_bytes)
        self.assertFalse((Path(f.root.path)/'usr/lib/cloudstick-installer').exists())
        self.assertFalse((Path(f.root.path)/'piusb.img').exists())
        for name,value in before.items():self.assertEqual((Path(f.root.path)/'etc'/name).read_bytes(),value)
        for path, record in plan['writes']['bootstrap'].items():
            self.assertEqual(sd.sha(f.root.read(path)[0]),record['sha256'])
        # User-owned disposable trees cannot assert the native root:root gate.
        # Validate the saved transaction against the exact extracted product.
        first.verify_saved(f.root,f.boot,self.product,plan,result['receipt'])

    def test_native_package_handoff_is_fixed_claimed_and_readback_verified(self):
        plan,_=self.prepared();f=self.fixture
        expected=SimpleNamespace(admission_bytes=self.product.admission_bytes,files=self.product.files,
                                 external_files=self.product.external_files,close=lambda:None)
        response=SimpleNamespace(stdout=('install ok installed\t'+self.release['version']).encode())
        with (patch.object(first,'helper_artifact') as verify,
              patch.object(first,'native_package_guard'),patch.object(first,'package_records'),patch.object(first,'Product',return_value=expected),
              patch.object(first,'Tree'),patch.object(first.subprocess,'run',return_value=response) as run):
            self.assertEqual(first.install_account_runtime(f.root,plan),self.release['version'])
        self.assertEqual(run.call_args_list[0].args[0],['/usr/bin/dpkg','--install','/'+sd.STATE+'/manager-runtime.deb'])
        self.assertTrue((Path(f.root.path)/sd.STATE/'ACCOUNT_RUNTIME_CLAIMED.json').exists())
        self.assertTrue((Path(f.root.path)/sd.STATE/'ACCOUNT_RUNTIME_VERIFIED.json').exists())
        verify.assert_called_once()

    def test_interrupted_native_upgrade_retains_claim_and_never_replays_dpkg(self):
        plan,_=self.prepared();f=self.fixture
        with (patch.object(first,'helper_artifact'),patch.object(first,'native_package_guard'),patch.object(first,'package_records'),
              patch.object(first.subprocess,'run',side_effect=RuntimeError('synthetic interruption')) as run):
            with self.assertRaises(RuntimeError):first.install_account_runtime(f.root,plan)
            with self.assertRaises(FileExistsError):first.install_account_runtime(f.root,plan)
        run.assert_called_once()
        self.assertFalse((Path(f.root.path)/sd.STATE/'ACCOUNT_RUNTIME_VERIFIED.json').exists())

    def test_completion_receipt_is_nonsecret_exclusive_and_only_for_matching_runtime(self):
        plan,_=self.prepared();f=self.fixture
        with self.assertRaises(RuntimeError):first.write_completion_receipt(f.root,plan,'different-version')
        first.write_completion_receipt(f.root,plan,self.release['version'])
        data,info=f.root.read('var/lib/cloudstick-public-status/installation.json')
        self.assertEqual(info.st_mode & 0o777,0o644)
        value=json.loads(data)
        self.assertEqual(set(value),{'schema','state','core_sha256','account_runtime_version','functional_tests'})
        self.assertEqual(value['functional_tests'],'pending')
        with self.assertRaises(FileExistsError):first.write_completion_receipt(f.root,plan,self.release['version'])


if __name__=='__main__':unittest.main()
