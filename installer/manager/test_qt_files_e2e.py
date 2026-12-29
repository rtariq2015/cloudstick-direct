"""Opt-in actual production Qt -> OpenSSH -> SFTP using A's sole shared fixture.

CLOUDSTICK_REAL_FILES_QT=1 QT_QUICK_BACKEND=software <approved-python> -B
-m unittest discover -s installer/manager -p test_qt_files_e2e.py -v
Use a private disposable HOME/TMPDIR, cleared agent/registry overrides and an
existing authenticated X11 display. No install, fallback or sandbox bypass.
"""
import contextlib
import hashlib
import os
import socket
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from paramiko import Message
from ssh_auth import KEY, PASSWORD

from PySide6.QtCore import QCoreApplication, QEvent, Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuickControls2 import QQuickStyle
from PySide6.QtTest import QTest
from shiboken6 import delete

from qt_dashboard import ManagerBridge, load_window
from qt_files import FilesController

REAL = os.environ.get('CLOUDSTICK_REAL_FILES_QT') == '1'
APP = None
BADGE = 'SYNTHETIC LOCAL SFTP TEST'
SIZES = ((1280, 900), (900, 700), (720, 1000), (720, 600))


def require_capability():
    if not REAL:
        raise unittest.SkipTest('Set CLOUDSTICK_REAL_FILES_QT=1 for actual Qt/OpenSSH/SFTP')
    if not os.environ.get('DISPLAY') or os.environ.get('QT_QPA_PLATFORM') == 'offscreen':
        raise unittest.SkipTest('Authenticated existing X11/Xvfb required; offscreen is not actual-environment acceptance')
    if any(os.environ.get(name) for name in ('SSH_AUTH_SOCK', 'SSH_AGENT_PID', 'PYTHONPATH',
                                            'CLOUDSTICK_MANAGER_REGISTRY')):
        raise RuntimeError('Clear inherited agent/registry/Python overrides; fixture context only')
    for name in ('HOME', 'TMPDIR'):
        path = Path(os.environ.get(name, '/nonexistent'))
        if not path.is_dir() or path.stat().st_mode & 0o077 or path == Path('/home/home'):
            raise RuntimeError('Use explicitly disposable private HOME and TMPDIR')
    for name in ('QTWEBENGINE_CHROMIUM_FLAGS', 'QTWEBENGINE_DISABLE_SANDBOX', 'QTWEBENGINE_REMOTE_DEBUGGING'):
        if os.environ.get(name):
            raise RuntimeError('No browser flags, debug listener or sandbox bypass permitted')
    try:
        with socket.socket() as listener:
            listener.bind(('127.0.0.1', 0))
    except OSError as error:
        raise unittest.SkipTest('Loopback socket capability unavailable: ' + type(error).__name__) from None
    try:
        from sftp_fixture import SFTPFixture  # noqa: F401 -- shared fixture readiness only
    except ImportError:
        raise unittest.SkipTest('A shared SFTPFixture not ready in approved runtime') from None


def application():
    global APP
    if APP is None:
        QQuickStyle.setStyle('Basic')
        APP = QGuiApplication.instance() or QGuiApplication([])
        APP.setQuitOnLastWindowClosed(False)
    return APP


def until(predicate, seconds=10):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        QCoreApplication.processEvents()
        if predicate():
            return
        time.sleep(.005)
    raise AssertionError('Bounded actual Qt/SFTP condition timed out')


def visual_items(item):
    yield item
    if item.objectName() == 'terminalWebView':
        return
    for child in item.childItems():
        yield from visual_items(child)


class FilesFixture:
    """Production window; all real I/O is confined to one disposable fixture."""
    def __init__(self, *, faults=(), hooks=None):
        self.faults, self.hooks = faults, hooks
        self.stack = contextlib.ExitStack()
        self.bridge = self.engine = self.window = self.controller = None
        self.warnings = []

    def __enter__(self):
        require_capability()
        from sftp_fixture import SFTPFixture
        try:
            self.app = application()
            self.fixture = self.stack.enter_context(SFTPFixture(faults=self.faults, hooks=self.hooks))
            self.local = Path(self.fixture.local_root)
            self.remote = Path(self.fixture.server_root) / self.fixture.remote_home.lstrip('/')
            self.payload = b'SYNTHETIC LOCAL SFTP TEST\n' * 1024
            (self.local / 'upload.txt').write_bytes(self.payload)
            (self.local / 'folder' / 'empty').mkdir(parents=True)
            (self.local / 'folder' / 'nested.txt').write_bytes(b'SYNTHETIC nested\n')
            (self.remote / 'download.txt').write_bytes(b'SYNTHETIC remote download\n')
            (self.remote / 'read-only-folder').mkdir()
            self.bridge = ManagerBridge(self.fixture.routes.registry)
            def factory(routes, name, **kwargs):
                if routes is not self.fixture.routes or name != self.fixture.name or kwargs['mode'] != 'local':
                    raise AssertionError('Fixture route/name isolation violated')
                return self.fixture.session(authentication=kwargs['authentication'], theme=kwargs['theme'])
            self.controller = FilesController(self.fixture.routes, session_factory=factory,
                                              agent_resolver=self.fixture.agent_resolver)
            self.engine = QQmlApplicationEngine()
            self.engine.warnings.connect(lambda errors: self.warnings.extend(e.toString() for e in errors))
            self.window = load_window(self.engine, self.bridge, files_controller=self.controller)
            if self.window is None:
                raise AssertionError('Production window did not load')
            self.window.setProperty('selectedPage', 'Files')
            self.find('filesWorkspace').setProperty('advancedTools', True)
            self.window.setWidth(1280)
            self.window.setHeight(900)
            self.controller.navigate('local', str(self.local))
            until(lambda: not self.controller.local_busy)
            if self.fixture.sessions:
                raise AssertionError('Startup connected automatically')
            return self
        except BaseException:
            self.__exit__(None, None, None)
            raise

    def find(self, name):
        item = next((i for i in visual_items(self.window.contentItem()) if i.objectName() == name), None)
        if item is None:
            raise AssertionError('Actual QML item missing: ' + name)
        return item

    def click(self, name):
        QTest.qWait(60)  # Settle the real dialog/footer layout before hit testing.
        item = self.find(name)
        if not item.isEnabled():
            raise AssertionError('Actual QML action disabled: ' + name)
        item.forceActiveFocus()
        # Touch/mouse action, including production modal buttons.
        QTest.mouseClick(self.window, Qt.LeftButton, Qt.NoModifier,
                         item.mapToScene(item.boundingRect().center()).toPoint())
        QTest.qWait(30)

    def connect(self, initial_path=None):
        self.find('filesStartFolder').setProperty('text', initial_path if initial_path is not None else self.fixture.remote_home)
        self.click('filesConnect')
        until(lambda: self.controller.connection == 'ready' and bool(self.controller.panes['remote']['entries']))
        if self.controller.home != self.fixture.remote_home:
            raise AssertionError('Fixture home mismatch')
        if ('subsystem', 'sftp') not in self.fixture.requests:
            raise AssertionError('No actual OpenSSH SFTP subsystem observed')
        return self.fixture.sessions[-1]

    def plan(self, operation, name='', conflict='ask'):
        self.controller.propose(operation, name, conflict)
        until(lambda: bool(self.controller.plan))
        return dict(self.controller.plan)

    def enqueue_confirm(self, overwrite=False):
        plan_id = self.controller.plan['plan_id']
        self.find('filesOverwriteConsent').setProperty('checked', overwrite)
        self.click('filesConfirm')
        batches = [job for job in self.controller.jobs.values()
                   if job.get('role') == 'batch' and job.get('plan', {}).get('plan_id') == plan_id]
        if len(batches) != 1:
            raise AssertionError('Confirmation did not enqueue exactly its displayed aggregate batch')
        batch = batches[0]
        if batch['job_id'] != batch['batch_id'] or batch['job_id'] != batch['request_id']:
            raise AssertionError('Accepted confirmation/request/batch identity mismatch')
        return batch['job_id']

    def confirm(self, overwrite=False):
        job_id = self.enqueue_confirm(overwrite)
        until(lambda: self.controller.jobs[job_id]['state'] in ('complete', 'failed', 'cancelled', 'unknown', 'skipped'))
        return self.controller.jobs[job_id]

    def verify_transfer(self, batch, source, destination, operation):
        """Check the entire fixed synthetic manifest after aggregate completion."""
        expected = {'upload.txt': self.payload, 'folder/nested.txt': b'SYNTHETIC nested\n'}
        directories = {'folder', 'folder/empty'}
        total = sum(map(len, expected.values()))
        if (batch['role'] != 'batch' or batch['state'] != 'complete' or
                batch['operation'] != operation or batch['bytes'] != total or batch['total'] != total):
            raise AssertionError('Whole-batch outcome/byte count mismatch')
        protocol_source = source if operation == 'upload' else Path(self.controller.workspace)
        protocol_destination = self.controller.workspace if operation == 'upload' else str(destination)
        if batch['plan']['sources'] != [str(protocol_source / 'upload.txt'), str(protocol_source / 'folder')]:
            raise AssertionError('Exact source roots changed')
        if batch['plan']['destination'] != protocol_destination:
            raise AssertionError('Exact destination changed')
        jobs = [j for j in self.controller.jobs.values()
                if j.get('batch_id') == batch['job_id'] and j.get('role') == 'entry']
        if len(jobs) != len(expected) + len(directories) or {j['name'] for j in jobs} != set(expected) | directories:
            raise AssertionError('Final batch is missing expected file/folder entry outcomes')
        for job in jobs:
            if job['state'] != 'complete' or job['job_id'] == batch['job_id']:
                raise AssertionError('Entry did not complete separately from aggregate')
            name = job['name']
            if name in directories:
                if not (source / name).is_dir() or not (destination / name).is_dir() or job['bytes'] != 0:
                    raise AssertionError('Expected folder outcome missing')
            else:
                content = expected[name]
                verification = 'sha256-readback' if operation == 'upload' else 'sha256-local-reread'
                if ((source / name).read_bytes() != content or (destination / name).read_bytes() != content or
                        job['bytes'] != len(content) or job['total'] != len(content) or job['verification'] != verification or
                        job.get('sha256') != hashlib.sha256(content).hexdigest()):
                    raise AssertionError('Per-file bytes/verification mismatch')

    def authorize(self):
        self.click('filesAuthorize')
        until(lambda: bool(self.controller.plan))
        expected = self.fixture.remote_home + '/CloudStick-Transfers'
        if self.controller.plan['destination'] != expected:
            raise AssertionError('Grant was not exact fixed workspace')
        self.confirm()
        until(lambda: self.controller.writable)
        self.controller.navigate('remote', expected)
        until(lambda: self.controller.panes['remote']['path'] == expected)
        return self.remote / 'CloudStick-Transfers'

    def select(self, side, *names):
        self.controller.clearSelection(side)
        base = self.controller.panes[side]['path']
        for name in names:
            self.controller.select(side, base.rstrip('/') + '/' + name, True, False)
        if len(self.controller.panes[side]['selection']) != len(names):
            raise AssertionError('Fixture selection missing')

    def refresh(self, side):
        self.controller.navigate(side, self.controller.panes[side]['path'])
        until(lambda: not self.controller.panes[side]['loading'])

    def transfer_pair(self):
        if self.controller.connection != 'ready':
            self.connect()
        workspace = (self.remote / 'CloudStick-Transfers' if self.controller.writable else self.authorize())
        self.select('local', 'upload.txt', 'folder')
        self.plan('upload')
        job = self.confirm()
        remote_workspace = Path(self.controller.workspace)
        # The protocol destination is virtual; fixture bytes live under server_root.
        if job['plan']['destination'] != str(remote_workspace):
            raise AssertionError('Upload destination is not the exact virtual workspace')
        self.verify_transfer(job, self.local, workspace, 'upload')
        self.refresh('remote')
        self.select('remote', 'upload.txt', 'folder')
        output = self.local / 'received'
        output.mkdir()
        self.controller.navigate('local', str(output))
        until(lambda: not self.controller.local_busy)
        self.plan('download')
        job = self.confirm()
        self.verify_transfer(job, workspace, output, 'download')
        return workspace, output

    def __exit__(self, *args):
        try:
            if self.bridge is not None:
                self.bridge.close()
            if hasattr(self, 'fixture'):
                until(lambda: all(owner.wait(0) for owner in self.fixture.sessions))
            if self.window is not None:
                self.window.close()
            if self.engine is not None:
                delete(self.engine)
                self.engine = None
                QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
            if self.warnings:
                raise AssertionError('Production QML emitted warnings: ' + '\n'.join(self.warnings))
            if hasattr(self, 'fixture') and any(item[0] == 'forbidden' for item in self.fixture.requests):
                raise AssertionError('Forbidden shell/exec/PTY request observed')
        finally:
            self.stack.close()


@unittest.skipUnless(REAL, 'Actual Qt/OpenSSH/SFTP requires CLOUDSTICK_REAL_FILES_QT=1')
class ActualFilesSFTP(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        require_capability()

    def test_bulk_recursive_upload_download_and_hash_verification(self):
        with FilesFixture() as rig:
            workspace, output = rig.transfer_pair()
            self.assertTrue((workspace / 'folder' / 'empty').is_dir())
            self.assertTrue((output / 'folder' / 'empty').is_dir())
            self.assertTrue(any(j['verification'] == 'sha256-readback' for j in rig.controller.state['jobs']))

    def test_read_only_download_then_explicit_mutations_and_conflict_alternatives(self):
        with FilesFixture() as rig:
            rig.connect()
            self.assertFalse(rig.find('filesUpload').isEnabled())
            self.assertFalse(rig.find('filesDelete').isEnabled())
            rig.select('remote', 'download.txt')
            rig.plan('download')
            self.assertFalse((rig.local / 'download.txt').exists())
            self.assertEqual(rig.confirm()['state'], 'complete')
            self.assertEqual((rig.local / 'download.txt').read_bytes(), b'SYNTHETIC remote download\n')
            workspace = rig.authorize()
            rig.plan('mkdir', 'empty')
            self.assertFalse((workspace / 'empty').exists())
            self.assertEqual(rig.confirm()['state'], 'complete')
            rig.refresh('remote')
            rig.select('remote', 'empty')
            rig.plan('rename', 'renamed')
            self.assertTrue((workspace / 'empty').exists())
            self.assertEqual(rig.confirm()['state'], 'complete')
            rig.refresh('remote')
            rig.select('remote', 'renamed')
            rig.plan('delete')
            self.assertTrue((workspace / 'renamed').exists())
            self.assertEqual(rig.confirm()['state'], 'complete')
            self.assertFalse((workspace / 'renamed').exists())
            rig.select('local', 'upload.txt')
            rig.plan('upload')
            self.assertEqual(rig.confirm()['state'], 'complete')
            rig.plan('upload', conflict='replace')
            self.assertTrue(rig.controller.plan['requires_overwrite'])
            self.assertFalse(rig.find('filesConfirm').isEnabled())
            self.assertEqual(rig.confirm(overwrite=True)['state'], 'complete')
            rig.plan('upload', conflict='ask')
            self.assertFalse(rig.find('filesConfirm').isEnabled())
            rig.controller.chooseConflict('keep-both')
            until(lambda: bool(rig.controller.plan))
            self.assertEqual(rig.confirm()['state'], 'complete')
            self.assertTrue((workspace / 'upload.txt (1)').exists())

    def test_permission_failure_is_not_completion(self):
        with FilesFixture(faults=('deny',)) as rig:
            rig.connect()
            rig.select('remote', 'download.txt')
            rig.plan('download')
            self.assertEqual(rig.confirm()['state'], 'failed')
            self.assertFalse((rig.local / 'download.txt').exists())

    def test_lost_remote_commit_acknowledgement_is_unknown(self):
        with FilesFixture(faults=('lost-commit',)) as rig:
            rig.connect()
            workspace = rig.authorize()
            rig.select('local', 'upload.txt')
            rig.plan('upload')
            job = rig.confirm()
            self.assertEqual(job['state'], 'unknown')
            self.assertTrue((workspace / 'upload.txt').exists())
            self.assertNotEqual(job['verification'], 'sha256-readback')

    def test_stalled_real_transfer_cancel_and_closing_cleanup(self):
        with FilesFixture(faults=('stall-read',)) as rig:
            owner = rig.connect()
            rig.select('remote', 'download.txt')
            rig.plan('download')
            job_id = rig.enqueue_confirm()
            rig.controller.cancel(job_id)
            until(lambda: rig.controller.jobs[job_id]['state'] in ('cancelled', 'unknown', 'failed'))
            rig.controller.disconnectSession()
            until(lambda: owner.wait(0))
            self.assertFalse((rig.local / 'download.txt').exists())


    def test_initial_nonhome_only_key_and_password_preserve_default_readonly(self):
        import ssh_auth

        for authentication, expected_auth in ((KEY, 'publickey'), (PASSWORD, 'password')):
            with self.subTest(authentication=authentication), FilesFixture() as rig:
                chosen = '/chosen-synthetic'
                directory = rig.fixture.server_root / chosen.lstrip('/')
                directory.mkdir(mode=0o700)
                (directory / 'chosen.txt').write_bytes(b'SYNTHETIC chosen only\n')
                sentinel = rig.remote / 'unrelated-home-sentinel.txt'
                sentinel.write_bytes(b'SYNTHETIC unrelated home must not be listed\n')
                if authentication == PASSWORD:
                    helper = rig.fixture.root / 'initial-folder-askpass'
                    helper.write_text('#!/usr/bin/python3 -I\nprint(' + repr(rig.fixture.password) + ')\n')
                    helper.chmod(0o700)
                    rig.stack.enter_context(patch.object(ssh_auth, 'HELPER', helper))
                    self.assertTrue(rig.find('filesAuthentication').setProperty('currentIndex', 1))
                    # ComboBox programmatic selection does not emit activated.
                    rig.find('filesWorkspace').setProperty('authentication', PASSWORD)
                owner = rig.connect(chosen)
                self.assertEqual(rig.controller.panes['remote']['path'], chosen)
                self.assertEqual([e['name'] for e in rig.controller.panes['remote']['entries']], ['chosen.txt'])
                self.assertEqual(rig.controller.home, rig.fixture.remote_home)
                self.assertFalse(rig.controller.writable)
                self.assertFalse(owner.status()['writable'])
                self.assertFalse(rig.find('filesUpload').isEnabled())
                self.assertFalse(rig.find('filesDelete').isEnabled())
                self.assertEqual(set(rig.fixture.auths), {expected_auth})
                self.assertEqual(owner.context.authentication, authentication)
                self.assertFalse(rig.fixture.effects)
                self.assert_initial_directory_requests(rig, chosen, read=True)
                self.assertTrue(sentinel.is_file())

    def assert_initial_directory_requests(self, rig, chosen, *, read, opened_expected=True):
        listing = [(kind, payload) for kind, payload in rig.fixture.requests if kind in ('opendir', 'readdir')]
        if not opened_expected:
            self.assertEqual(listing, [])
            checked = [Message(payload).get_text() for kind, payload in rig.fixture.requests if kind == 'lstat']
            self.assertIn(chosen, checked)
            return
        self.assertTrue(listing)
        self.assertEqual(listing[0][0], 'opendir')
        opened = [Message(payload).get_text() for kind, payload in listing if kind == 'opendir']
        self.assertEqual(opened, [chosen])
        handles = [Message(payload).get_binary() for kind, payload in listing if kind == 'readdir']
        if read:
            self.assertGreaterEqual(len(handles), 1)
            self.assertEqual(listing[1][0], 'readdir')
            self.assertEqual(len(set(handles)), 1)
        else:
            self.assertEqual(handles, [])
        # REALPATH('.') is policy metadata; only OPENDIR/READDIR list content.
        self.assertNotIn(rig.fixture.remote_home, opened)
        self.assertNotIn('/', opened)
        self.assertFalse(any(e['name'] == 'unrelated-home-sentinel.txt'
                             for e in rig.controller.panes['remote']['entries']))

    def test_initial_missing_and_denied_directory_empty_no_fallback_or_retry(self):
        for denied in (False, True):
            with self.subTest(denied=denied), FilesFixture() as rig:
                chosen = '/denied-synthetic' if denied else '/missing-synthetic'
                directory = rig.fixture.server_root / chosen.lstrip('/')
                (rig.remote / 'unrelated-home-sentinel.txt').write_bytes(b'SYNTHETIC unrelated home\n')
                original = Path.iterdir
                def listing(path, denied=denied, directory=directory, original=original):
                    if denied and path == directory:
                        raise PermissionError(13, 'Synthetic fixture denial')
                    return original(path)
                if denied:
                    directory.mkdir(mode=0o700)
                with patch.object(Path, 'iterdir', listing):
                    rig.find('filesStartFolder').setProperty('text', chosen)
                    rig.click('filesConnect')
                    until(lambda denied=denied: rig.controller.connection == 'ready' and not rig.controller.panes['remote']['loading']
                          and ('Permission denied' in rig.controller.message if denied else 'unavailable' in rig.controller.message))
                self.assertEqual(rig.controller.panes['remote']['entries'], [])
                self.assertEqual(rig.controller.panes['remote']['history'], [])
                self.assertFalse(rig.controller.writable)
                self.assertFalse(rig.fixture.effects)
                self.assert_initial_directory_requests(rig, chosen, read=False, opened_expected=denied)
                before = list(rig.fixture.requests)
                QTest.qWait(200)
                self.assertEqual(rig.fixture.requests, before)
                self.assertEqual(rig.find('filesStatus').property('text'), rig.controller.message)

    def test_initial_invalid_path_no_session_or_ssh_subsystem(self):
        with FilesFixture() as rig:
            with patch.object(rig.controller, 'factory') as factory:
                for path in ('', 'relative', '/a/../b', '/a\n', '//a'):
                    rig.controller.connectDevice(rig.fixture.name, 'local', KEY, path)
                    self.assertFalse(rig.controller.creating)
                    self.assertEqual(rig.controller.panes['remote']['entries'], [])
                factory.assert_not_called()
            self.assertEqual(rig.fixture.sessions, [])
            self.assertEqual(rig.fixture.requests, [])


    def test_initial_path_frozen_across_async_creation_real_first_listing(self):
        with FilesFixture() as rig:
            chosen = '/chosen-synthetic'
            directory = rig.fixture.server_root / chosen.lstrip('/')
            directory.mkdir(mode=0o700)
            (directory / 'chosen.txt').write_bytes(b'SYNTHETIC chosen\n')
            (rig.remote / 'unrelated-home-sentinel.txt').write_bytes(b'SYNTHETIC unrelated\n')
            entered, release = threading.Event(), threading.Event()
            original = rig.controller.factory
            def delayed(*args, **kwargs):
                entered.set()
                release.wait(2)
                return original(*args, **kwargs)
            rig.controller.factory = delayed
            rig.find('filesStartFolder').setProperty('text', chosen)
            rig.click('filesConnect')
            until(entered.is_set)
            captured = rig.controller.initial_attempt
            rig.find('filesStartFolder').setProperty('text', '/later-edit')
            rig.controller.connectDevice('Other synthetic', 'tailscale', PASSWORD, '/other')
            self.assertEqual(rig.controller.initial_attempt, captured)
            release.set()
            until(lambda: rig.controller.panes['remote']['path'] == chosen)
            self.assert_initial_directory_requests(rig, chosen, read=True)
            self.assertEqual(rig.controller.device, rig.fixture.name)
            self.assertEqual(rig.controller.auth, KEY)
            self.assertFalse(rig.controller.writable)

    def test_initial_stale_creation_no_ssh_and_new_device_clears_editable_path(self):
        with FilesFixture() as rig:
            entered, release = threading.Event(), threading.Event()
            original = rig.controller.factory
            def delayed(*args, **kwargs):
                entered.set()
                release.wait(2)
                return original(*args, **kwargs)
            rig.controller.factory = delayed
            rig.find('filesStartFolder').setProperty('text', '/chosen-synthetic')
            rig.click('filesConnect')
            until(entered.is_set)
            captured = rig.controller.initial_attempt
            rig.controller.disconnectSession()
            release.set()
            until(lambda: not rig.controller.creating and rig.controller.owner is None)
            self.assertEqual(rig.fixture.requests, [])
            self.assertTrue(all(owner.wait(0) for owner in rig.fixture.sessions))
            self.assertEqual(rig.controller.panes['remote']['entries'], [])
            rig.bridge.names = [rig.fixture.name, 'Other synthetic']
            rig.bridge.changed.emit()
            rig.find('filesStartFolder').setProperty('text', '/old-device')
            rig.find('filesDevice').setProperty('currentIndex', 1)
            QTest.qWait(30)
            self.assertEqual(rig.find('filesStartFolder').property('text'), '')
            self.assertFalse(rig.find('filesConnect').isEnabled())
            self.assertEqual(rig.controller.initial_attempt, captured)
