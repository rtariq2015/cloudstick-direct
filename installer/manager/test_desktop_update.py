import hashlib
import importlib.util
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import desktop_update as update
import runtime_preferences


class DesktopRecoveryTests(unittest.TestCase):
    @unittest.skipUnless(os.environ.get('CLOUDSTICK_TEST_QT_PYTHON'),'Explicit qualified local Qt interpreter required')
    def test_fresh_process_prefs_and_claim_prevent_automatic_replay(self):
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary)
            prefs=dict(schema=1,channel='stable',automatic_checks=True,automatic_downloads=False)
            path=root/'updates.json';path.write_text(json.dumps(prefs));path.chmod(0o600)
            claim=root/'desktop-update-claim.json';claim.write_text('{}');claim.chmod(0o600)
            code='''import json,sys
from pathlib import Path
from types import SimpleNamespace
sys.path.insert(0,sys.argv[1])
from PySide6.QtCore import QCoreApplication,QTimer
from qt_updates import UpdateController
app=QCoreApplication([])
calls=[]
def forbidden():
 calls.append('unexpected-work');raise AssertionError('No work allowed')
m=SimpleNamespace(registry=SimpleNamespace(directory=Path(sys.argv[2])),busy=False)
c=UpdateController(m,client_factory=forbidden,version_reader=forbidden)
c.start_automatic();QTimer.singleShot(2300,app.quit);app.exec()
print(json.dumps({'preferences':c.preferences,'recovery':c.recovery,'calls':calls}));c.close()
'''
            result=subprocess.run([os.environ['CLOUDSTICK_TEST_QT_PYTHON'],'-I','-B','-c',code,
                                   str(Path(update.__file__).parent),str(root)],capture_output=True,text=True,timeout=15,check=True)
            observed=json.loads(result.stdout)
            self.assertEqual(observed,dict(preferences=prefs,recovery=True,calls=[]))

    def test_setup_launcher_keeps_interrupted_update_page_precedence(self):
        spec=importlib.util.spec_from_file_location('reviewed_manager_launcher',Path(update.__file__).parents[1]/'packaging/manager_launcher.py')
        launcher=importlib.util.module_from_spec(spec);spec.loader.exec_module(launcher)
        for blocked in (False,True):
            with self.subTest(blocked=blocked):
                from unittest.mock import Mock
                window=Mock();window.property.return_value=blocked
                dashboard=SimpleNamespace(ManagerBridge=type('Bridge',(),{}),load_window=Mock(return_value=window),
                                          Slot=lambda *args:lambda method:method)
                dashboard.main=lambda:dashboard.load_window()
                self.assertIs(launcher.run_dashboard(dashboard,installation=True),window)
                if blocked:window.setProperty.assert_not_called()
                else:window.setProperty.assert_called_once_with('selectedPage','Installation')

    def test_private_setup_preferences_included_in_recovery_under_shared_umask(self):
        from qt_preferences import PrivateSettings
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            previous = os.umask(0o002)
            try:
                for name in ['files.ini', 'backup-check.ini', 'setup-progress.ini']:
                    self.assertTrue(PrivateSettings(root / name).setValue('value', 'synthetic'))
                    self.assertEqual((root / name).stat().st_mode & 0o777, 0o600)
            finally:
                os.umask(previous)
            hashes, recovery = update.backup_preferences(root, 'b'*64)
            self.assertEqual(len(hashes), 3)
            update.verify_preferences(root / recovery, hashes)
            link = root / 'linked.ini'
            link.symlink_to(root / 'files.ini')
            self.assertFalse(PrivateSettings(link).setValue('value', 'different'))
            update.verify_preferences(root, hashes)

    def test_private_sqlite_preferences_backup_and_change_detection(self):
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary)
            db=root/'devices.sqlite3'
            fd=os.open(db,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600);os.close(fd)
            with sqlite3.connect(db) as connection:
                connection.execute('create table synthetic (value text)')
                connection.execute("insert into synthetic values ('fixture')")
            prefs=root/'appearance.json';prefs.write_text('{"appearance":"Dark"}');prefs.chmod(0o600)
            hashes, name=update.backup_preferences(root,'a'*64)
            backup=root/name
            second, second_name=update.backup_preferences(root,'a'*64)
            self.assertEqual(hashes,second)
            self.assertNotEqual(name,second_name)
            self.assertTrue(backup.is_dir())
            self.assertTrue((root/second_name).is_dir())
            with sqlite3.connect(backup/'devices.sqlite3') as connection:
                self.assertEqual(connection.execute('select value from synthetic').fetchone()[0],'fixture')
            self.assertEqual((backup/'devices.sqlite3').stat().st_mode & 0o777,0o600)
            update.verify_preferences(root,hashes)
            prefs.write_text('{"appearance":"Light"}')
            with self.assertRaises(RuntimeError):update.verify_preferences(root,hashes)

    def test_runtime_selection_survives_fresh_process_without_global_changes(self):
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary)
            (root/'.qt-runtime-new.json').write_text('synthetic interrupted old temporary')
            runtime_preferences.remember_runtime(root)
            self.assertEqual(runtime_preferences.saved_runtime(root),str(Path(sys.executable).absolute()))
            code='import sys;from pathlib import Path;sys.path.insert(0,sys.argv[1]);from runtime_preferences import saved_runtime;print(saved_runtime(Path(sys.argv[2])))'
            result=subprocess.run([sys.executable,'-I','-B','-c',code,str(Path(runtime_preferences.__file__).parent),str(root)],
                                  capture_output=True,text=True,timeout=15,check=True)
            self.assertEqual(result.stdout.strip(),str(Path(sys.executable).absolute()))
            self.assertEqual((root/'qt-runtime.json').stat().st_mode & 0o777,0o600)
            self.assertEqual((root/'.qt-runtime-new.json').read_text(),'synthetic interrupted old temporary')

    def test_runtime_preference_symlink_and_public_permissions_are_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary)
            runtime_preferences.remember_runtime(root)
            path=root/'qt-runtime.json';path.chmod(0o644)
            self.assertIsNone(runtime_preferences.saved_runtime(root))
            path.unlink();path.symlink_to('/not-a-runtime-preference')
            with self.assertRaises(OSError):runtime_preferences.saved_runtime(root)

    def test_debian_ordering_retains_prerelease_and_downgrade_protection(self):
        self.assertTrue(update.newer('0.7.0','0.7.0~rc1'))
        self.assertFalse(update.newer('0.7.0~rc1','0.7.0'))
        self.assertFalse(update.newer('0.7.0~rc1','0.7.0~rc1'))

    @unittest.skipUnless(os.environ.get('CLOUDSTICK_TEST_HELPER_DEB'),'Explicit local built artifact required')
    def test_actual_built_package_preflight_and_changed_bytes(self):
        package=Path(os.environ['CLOUDSTICK_TEST_HELPER_DEB'])
        version=package.name.removeprefix('cloudstick-installer_').removesuffix('_all.deb')
        # Source identity is public metadata from this explicitly built fixture.
        from sd_install import deb_members,unpack_inert
        import io,tarfile
        raw=package.read_bytes();members,_,data=deb_members(raw)
        with tarfile.open(fileobj=io.BytesIO(unpack_inert(members[data],data))) as stream:
            admission=json.load(stream.extractfile('./usr/lib/cloudstick-installer/setup/sd-admission.json'))
        release={**admission['identity'],'filename':package.name,'size':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
        self.assertEqual(update.verify_download(package,release).release_identity['version'],version)
        with tempfile.TemporaryDirectory() as temporary:
            changed=Path(temporary)/package.name;changed.write_bytes(raw[:-1]+bytes([raw[-1]^1]));changed.chmod(0o400)
            with self.assertRaises(RuntimeError):update.verify_download(changed,release)


if __name__=='__main__':unittest.main()
