import unittest, tempfile, zipfile, json, hashlib, sys, os
from pathlib import Path
from unittest.mock import patch
from contextlib import contextmanager
import candidate_core as c
import restore_candidate as r

def digest(p): return hashlib.sha256(p.read_bytes()).hexdigest()
class Test(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)
        self.work=self.root/'restore';self.work.mkdir();self.archive=self.root/'backup.zip'
        self.payload=b'synthetic-only';self.stamp=1700000000
        self.manifest=dict(format=2,capacity_bytes=r.CAPACITY,volume_identity=dict(label='CLOUDSTICK',serial='FB8F20DB',sector_bytes=512,sectors_per_cluster=8),entries={'test.txt':['file',len(self.payload),hashlib.sha256(self.payload).hexdigest(),self.stamp]},metadata={'test.txt':[32,self.stamp]})
        self.attrs={};self.mounts=[];self.formats=[]
        @contextmanager
        def mounted(image,target,ro):
            self.mounts.append(ro);yield target
        def format_matching(p,size,identity): self.formats.append(size);p.write_bytes(b'fake-image')
        def inventory(p):return {'test.txt':('file',(p/'test.txt').stat().st_size,digest(p/'test.txt'),int((p/'test.txt').stat().st_mtime))}
        def same(a,b): self.assertEqual(a,b)
        c.CORE=dict(digest=digest,format_matching=format_matching,mounted=mounted,write_attrs=lambda p,a:self.attrs.update({p.name:a}),verify=same,inventory=inventory,check_metadata=same,metadata=lambda p,e:{k:(self.attrs[k],int((p/k).stat().st_mtime)) for k in e},assert_released=lambda p:None,flush_image=lambda p:None,run=lambda *a:None,fat_identity=lambda p:self.manifest['volume_identity'],sync_dir=lambda p:None)
        self.write_archive()
    def tearDown(self): self.tmp.cleanup()
    def write_archive(self):
        with zipfile.ZipFile(self.archive,'w') as z:z.writestr('manifest.json',json.dumps(self.manifest));z.writestr('files/test.txt',self.payload)
    def restore(self,sha=None,free=32*1024**3):
        with patch.object(c.shutil,'disk_usage',return_value=type('Disk',(),{'free':free})()):return c.reconstruct(self.archive,self.work,sha or digest(self.archive),r.CAPACITY)
    def test_16gib_candidate_flow(self):
        result=self.restore();self.assertEqual(self.formats,[r.CAPACITY]);self.assertEqual(self.mounts,[False,True]);self.assertEqual(result['result'],'RESTORE_VERIFIED');self.assertFalse(result['production_enabled']);self.assertTrue((self.work/'restored.verified.img').exists())
    def test_bad_checksum(self):
        with self.assertRaisesRegex(RuntimeError,'checksum'): self.restore('0'*64)
        self.assertFalse(self.formats)
    def test_wrong_capacity(self):
        self.manifest['capacity_bytes']=512*1024**2;self.write_archive()
        with self.assertRaisesRegex(RuntimeError,'Capacity'): self.restore()
        self.assertFalse(self.formats)
    def test_space(self):
        with self.assertRaisesRegex(RuntimeError,'space'): self.restore(free=20*1024**3)
        self.assertFalse(self.formats)
    def test_path_traversal(self):
        self.manifest['entries']['../x']=self.manifest['entries'].pop('test.txt');self.manifest['metadata']['../x']=self.manifest['metadata'].pop('test.txt');self.write_archive()
        with self.assertRaisesRegex(RuntimeError,'Unsafe archive entry'):self.restore()
        self.assertFalse(self.formats)
    def test_receipt(self):
        op='a'*32;d=dict(operation_id=op,result='BACKUP_VERIFIED',type='file-level',archive='backup.verified.zip',source_capacity_bytes=r.CAPACITY,archive_bytes=123,archive_sha256='a'*64)
        self.assertEqual(r.validate_receipt(d,op,123),'a'*64)
        with self.assertRaises(RuntimeError):r.validate_receipt(d,'b'*32,123)
        with self.assertRaises(RuntimeError):r.validate_receipt(d,op,124)
if __name__=='__main__':unittest.main(verbosity=2)
