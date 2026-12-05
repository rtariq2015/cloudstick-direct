#!/usr/bin/env python3
"""Only tests new provisioning logic. Never mounts or provisions a real device."""
import json, os, tempfile, unittest, runpy, hashlib, stat
from pathlib import Path
from unittest.mock import patch
P=runpy.run_path(str(Path(__file__).resolve().with_name('provision.py')))
# Function global dictionaries returned by run_path can differ from P.
G=P['prepare_tree'].__globals__

class TestProvision(unittest.TestCase):
    def test_payload_pins(self):
        m=P['verify_payload'](); self.assertEqual(len(m),49)
    def test_fresh_collision(self):
        with tempfile.TemporaryDirectory() as td:
            r=Path(td); self.assertEqual(P['collisions'](r,{}),[])
            (r/'piusb.img').write_bytes(b'original'); self.assertIn('piusb.img',P['collisions'](r,{}))
            (r/'etc/systemd/system').mkdir(parents=True)
            (r/'etc/systemd/system/cloudstick.service').symlink_to('/dev/null')
            self.assertIn('etc/systemd/system/cloudstick.service',P['collisions'](r,{}))
            self.assertEqual((r/'piusb.img').read_bytes(),b'original')
    def test_refuse_existing_or_wrong_hardware(self):
        status=dict(supported_hardware=True,supported_os=True,pi_account_matches=True,maintenance_account_absent=True,existing_installation_paths=[],missing_commands=[],space_eligible=True,systemd_running=True,boot={'readable':True,'dwc2_lines':['dtoverlay=dwc2']})
        self.assertTrue(P['ready_for_prepare'](status))
        for key,bad in [('supported_hardware',False),('supported_os',False),('pi_account_matches',False),('existing_installation_paths',['piusb.img']),('space_eligible',False),('missing_commands',['mkfs.fat']),('boot',{'readable':True,'dwc2_lines':[]})]:
            self.assertFalse(P['ready_for_prepare'](dict(status,**{key:bad})),key)
    def test_origin_validation_and_source(self):
        self.assertEqual(P['origin_value']('https://new-stick.tailabcd.ts.net'),'https://new-stick.tailabcd.ts.net')
        for bad in ['http://example.com','https://example.com','https://a.b.ts.net/','https://a.b.ts.net\n','https://a.b.ts.net";evil']:
            with self.assertRaises(RuntimeError): P['origin_value'](bad)
        s=P['payload_bytes']('home/pi/cloudstick-direct-v2/server.py','https://new-stick.tailabcd.ts.net')
        self.assertIn(b'https://new-stick.tailabcd.ts.net',s)
        self.assertNotIn(b'https://cloudstick.invalid',s)
        compile(s,'server.py','exec')
    def test_credentials(self):
        w,m=P['credentials']('cloudstick','synthetic-password-1','synthetic-password-2')
        self.assertEqual(w['iterations'],600000)
        self.assertEqual(w['password_hash'],hashlib.pbkdf2_hmac('sha256',b'synthetic-password-1',bytes.fromhex(w['salt']),600000).hex())
        self.assertEqual(m['hash'],hashlib.pbkdf2_hmac('sha256',b'synthetic-password-2',bytes.fromhex(m['salt']),250000).hex())
        self.assertNotEqual(w['salt'],m['salt']);self.assertNotIn('synthetic-password',json.dumps([w,m]))
        with self.assertRaises(RuntimeError): P['credentials']('bad:username','synthetic-password-1','synthetic-password-2')
        with self.assertRaises(RuntimeError): P['credentials']('ok','synthetic-password-1','synthetic-password-1')
    def test_exclusive_file_and_symlink(self):
        with tempfile.TemporaryDirectory() as td:
            r=Path(td);P['mkdir'](r,'private',0o700)
            P['write_new'](r,'private/file',b'original',0o600)
            with self.assertRaises(FileExistsError):P['write_new'](r,'private/file',b'bad',0o600)
            self.assertEqual((r/'private/file').read_bytes(),b'original')
            self.assertEqual(stat.S_IMODE((r/'private/file').stat().st_mode),0o600)
            (r/'private/link').symlink_to(r/'private/file')
            with self.assertRaises(FileExistsError):P['write_new'](r,'private/link',b'bad',0o600)
            (r/'alias').symlink_to(r/'private',target_is_directory=True)
            with self.assertRaises(RuntimeError):P['write_new'](r,'alias/new',b'bad',0o600)
            self.assertFalse((r/'private/new').exists())
    def test_journal(self):
        with tempfile.TemporaryDirectory() as td:
            r=Path(td);P['mkdir'](r,P['MARKER'],0o700)
            P['journal'](r,'PREPARING',activation_enabled=False)
            P['journal'](r,'PREPARED',activation_enabled=False)
            self.assertEqual(json.loads((r/P['MARKER']/'state.json').read_text()),{'state':'PREPARED','activation_enabled':False})
    @unittest.skipUnless(os.geteuid()==0,'Root required only for disposable permission fixture')
    def test_prepare_tree_in_disposable_root(self):
        with tempfile.TemporaryDirectory() as td:
            r=Path(td);(r/'home/pi').mkdir(parents=True);os.chown(r/'home/pi',1000,1000)
            m=P['verify_payload'](); w,a=P['credentials']('cloudstick','synthetic-password-1','synthetic-password-2')
            P['prepare_tree'](r,m,P['DEFAULT_ORIGIN'],w,a,1001)
            self.assertFalse((r/'piusb.img').exists())
            self.assertEqual((r/P['LEGACY_MASK']).readlink(),Path('/dev/null'))
            self.assertEqual(json.loads((r/'opt/cloudstick-storage/backup_registry.json').read_text()),{})
            self.assertEqual(stat.S_IMODE((r/'var/lib/cloudstick-storage/operations').stat().st_mode),0o700)
            p=r/'etc/cloudstick-auth/credentials.json';self.assertEqual((p.stat().st_uid,p.stat().st_gid,stat.S_IMODE(p.stat().st_mode)),(0,1000,0o640))
            p=r/'opt/cloudstick-maintenance/auth.json';self.assertEqual((p.stat().st_uid,p.stat().st_gid,stat.S_IMODE(p.stat().st_mode)),(0,1001,0o640))
            self.assertFalse((r/'etc/systemd/system/multi-user.target.wants').exists())
            self.assertFalse((r/'var/lib/cloudstick-maintenance/approved.json').exists())
            for name,rec in m.items():self.assertEqual(hashlib.sha256((r/name).read_bytes()).hexdigest(),rec['sha256'])

if __name__=='__main__': unittest.main(verbosity=2)
