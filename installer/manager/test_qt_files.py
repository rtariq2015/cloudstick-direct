"""Actual production QML tests with bounded synthetic contract adapters only."""
import tempfile
import threading
import time
import unittest
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from PySide6.QtCore import QCoreApplication, QEvent, QObject, QPointF, Qt, QUrl
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine, QQmlEngine, QQmlExpression
from PySide6.QtQuickControls2 import QQuickStyle
from PySide6.QtTest import QTest
from shiboken6 import delete

from device_registry import Registry
from qt_dashboard import ManagerBridge, load_window
from qt_files import FilesController
from ssh_auth import KEY, PASSWORD

APP = None


def until(predicate, seconds=3):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if predicate():
            return
        QTest.qWait(10)
    raise AssertionError('Bounded Qt condition timed out')


def visual_items(item):
    yield item
    if item.objectName() == 'terminalWebView':
        return
    for child in item.childItems():
        yield from visual_items(child)


def entries(path):
    return dict(path=path, entries=[dict(name=name, path=path.rstrip('/') + '/' + name,
                type=kind, size=size, mtime=stamp, permissions=perms, selectable=True)
        for name, kind, size, stamp, perms in (
            ('<b>literal</b>', 'file', 12, 0, '-rw-r--r--'),
            ('folder', 'directory', None, None, None),
            ('zeta.txt', 'file', 12345, 1700000000, '-rw-------'))])


class Session:
    def __init__(self, name, auth):
        self.generation = name + '-generation'
        self.context = SimpleNamespace(name=name, authentication=auth)
        self.pending = []
        self.requests = []
        self.finished = False
        self.cancelled = []
        self.closed = False
        self.started = False
        self.writes = False
        self.plans = {}
        self.confirmations = {}
        self.rejected = set()
        self.auto_confirm = True
        self.effects = []
        self.job_states = {}

    def emit(self, event, **kwargs):
        if event == 'job':
            kwargs.setdefault('request_id', kwargs['job_id'])
            kwargs.setdefault('batch_id', kwargs['request_id'])
            kwargs.setdefault('role', 'batch' if kwargs['job_id'] == kwargs['batch_id'] else 'entry')
            self.job_states[kwargs['job_id']] = kwargs['state']
        self.pending.append(dict(event=event, generation=self.generation, **kwargs))

    def start(self):
        self.started = True
        self.emit('state', state='ready', writable=False, home='/home/synthetic', workspace='')
        return True

    def request(self, action, **kwargs):
        request_id = str(len(self.requests) + 1)
        self.requests.append((action, kwargs))
        if action in self.rejected:
            return None
        if action == 'list':
            self.emit('listing', request_id=request_id, **entries(kwargs['path'] or '/home/synthetic'))
        elif action == 'plan':
            if len(self.plans) >= 16:
                self.emit('error', request_id=request_id, code='PLAN_LIMIT', message='Synthetic plan limit reached')
                return request_id
            operation = kwargs['operation']
            self.plans['plan-' + request_id] = deepcopy(kwargs)
            self.emit('plan', request_id=request_id, plan_id='plan-' + request_id,
                      operation=operation, summary=operation + ' exact synthetic selection: ' + '\n'.join(kwargs['sources']),
                      destination='/home/synthetic/CloudStick-Transfers' if operation == 'authorize' else kwargs['destination'],
                      item_count=len(kwargs['sources']), total_bytes=None,
                      conflicts=['/home/synthetic/CloudStick-Transfers/existing'] if kwargs['conflict'] == 'replace' else [],
                      requires_overwrite=kwargs['conflict'] == 'replace')
        elif action == 'discard':
            self.plans.pop(kwargs['plan_id'], None)
        elif action == 'confirm':
            if kwargs.get('plan_id') not in self.plans:
                return None
            self.confirmations[request_id] = deepcopy(kwargs)
        return request_id

    def finish_confirm(self, request_id):
        confirmation = self.confirmations.pop(request_id)
        plan = self.plans.pop(confirmation['plan_id'], None)
        if plan is None or confirmation.get('approved') is not True:
            raise AssertionError('Adapter requires an exact approved single-use plan')
        cancelled = request_id in self.cancelled
        if not cancelled:
            self.effects.append(deepcopy(plan))
            if plan['operation'] == 'authorize':
                self.writes = True
                self.emit('state', state='ready', writable=True, home='/home/synthetic', workspace='/home/synthetic/CloudStick-Transfers')
        self.job(request_id, request_id, 'cancelled' if cancelled else 'complete',
                 operation=plan['operation'], verification='not-applicable')

    def job(self, batch_id, job_id, state, **kwargs):
        data = dict(request_id=batch_id, job_id=job_id, batch_id=batch_id,
                    role='batch' if job_id == batch_id else 'entry', operation='download',
                    name='synthetic', state=state, bytes=0, total=None, speed_bps=None,
                    detail='Synthetic contract event', verification='pending')
        data.update(kwargs)
        self.emit('job', **data)

    def events(self):
        if self.auto_confirm:
            for request_id in tuple(self.confirmations):
                self.finish_confirm(request_id)
        pending, self.pending = self.pending, []
        return tuple(pending)

    def wait(self, timeout=0):
        if timeout != 0:
            raise AssertionError('Qt must never wait for cleanup')
        return self.finished

    def close(self):
        self.closed = True

    def revoke_writes(self):
        self.writes = False

    def cancel(self, job_id):
        if job_id not in self.confirmations and self.job_states.get(job_id) not in ('queued', 'transferring', 'verifying', 'committing'):
            return False
        self.cancelled.append(job_id)
        return True

    def password_busy(self):
        return self.context.authentication == PASSWORD and not self.finished


class FilesQML(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        global APP
        QQuickStyle.setStyle('Basic')
        APP = QGuiApplication.instance() or QGuiApplication([])
        APP.setQuitOnLastWindowClosed(False)

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='files-qt-')
        self.addCleanup(self.tmp.cleanup)
        self.directory = Path(self.tmp.name)
        self.directory.chmod(0o700)
        for target in ('subprocess.run', 'subprocess.Popen', 'socket.socket', 'socket.getaddrinfo'):
            guard = patch(target, side_effect=AssertionError('Real process/network forbidden'))
            guard.start()
            self.addCleanup(guard.stop)
        self.sessions = []
        self.threads = []
        self.registry = Registry(self.directory / 'registry')
        self.bridge = ManagerBridge(self.registry)
        from test_device_registry import synthetic_key
        from device_registry import fingerprint
        from ssh_connection import Device
        key = synthetic_key(1)
        self.registry.enroll('Synthetic-A', Device('synthetic.invalid'), key, fingerprint(key))
        self.bridge.names = ['Synthetic-A', 'Synthetic B']
        self.bridge.selection = ['Synthetic-A']
        def factory(routes, name, **kwargs):
            self.threads.append(threading.get_ident())
            session = Session(name, kwargs['authentication'])
            self.sessions.append(session)
            return session
        def local(path):
            self.threads.append(threading.get_ident())
            return entries(path)
        self.controller = FilesController(self.bridge.routes, session_factory=factory, local_reader=local)
        self.engine = QQmlApplicationEngine()
        self.warnings = []
        self.engine.warnings.connect(lambda errors: self.warnings.extend(e.toString() for e in errors))
        self.window = load_window(self.engine, self.bridge, files_controller=self.controller)
        self.assertIsNotNone(self.window, self.warnings)
        self.window.setProperty('selectedPage', 'Files')
        self.find('filesWorkspace').setProperty('advancedTools', True)
        QTest.qWait(30)
        self.window.requestActivate()
        self.assertTrue(QTest.qWaitForWindowActive(self.window), 'Native window activation required for keyboard tests')

    def tearDown(self):
        for session in self.sessions:
            session.finished = True
        self.bridge.close()
        self.window.close()
        delete(self.engine)
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        self.assertEqual(self.warnings, [])

    def find(self, name):
        # QObject ownership finds popup controls without traversing transient
        # overlay items. List/repeater delegates use the stable Files content.
        item = next(iter(self.window.findChildren(QObject, name)), None)
        if item is None:
            content = self.window.findChild(QObject, 'filesScroll')
            item = next((i for i in visual_items(content) if i.objectName() == name), None)
        self.assertIsNotNone(item, name)
        return item

    def click(self, name, modifiers=Qt.NoModifier):
        # Focus follows the keyboard path and reveals controls in the page scroll.
        self.find(name).forceActiveFocus()
        QTest.qWait(60)
        for side in ('local', 'remote'):
            prefix = side + 'Entry'
            if name.startswith(prefix):
                listing = self.find(side + 'Entries')
                expression = QQmlExpression(QQmlEngine.contextForObject(listing), listing,
                    'positionViewAtIndex(' + name[len(prefix):] + ', ListView.Contain)')
                expression.evaluate()
                self.assertFalse(expression.hasError())
                QTest.qWait(20)
        item = self.find(name)
        if name.startswith('filesCancel'):
            scroll = self.find('filesScroll')
            point = item.mapToItem(scroll, QPointF(0, 0))
            scroll.setProperty('contentY', max(0, min(scroll.property('contentY') + point.y(),
                                scroll.property('contentHeight') - scroll.height())))
            QTest.qWait(20)
        item.forceActiveFocus()
        QTest.mouseClick(self.window, Qt.LeftButton, modifiers, item.mapToScene(item.boundingRect().center()).toPoint())
        QTest.qWait(30)

    def connect(self, name='Synthetic-A', auth=KEY):
        self.controller.connectDevice(name, 'local', auth, '/home/synthetic')
        until(lambda: self.controller.connection == 'ready' and bool(self.controller.panes['remote']['entries']))
        return self.sessions[-1]

    def download_plan(self):
        self.controller.select('remote', '/home/synthetic/zeta.txt', False, False)
        self.controller.propose('download', '', 'ask')
        until(lambda: bool(self.controller.plan))
        return deepcopy(self.controller.plan)

    def test_usb_selected_device_download_and_reopen(self):
        self.find('filesWorkspace').setProperty('advancedTools', False)
        QTest.qWait(60)
        self.click('openUsb')
        until(lambda: bool(self.controller.panes['remote']['entries']))
        self.assertEqual(self.controller.device, 'Synthetic-A')
        self.assertEqual(self.sessions[0].requests, [('list', {'path':'/mnt/cloudstick_ro'})])
        self.controller.parentDirectory('remote')
        self.assertEqual(len(self.sessions[0].requests), 1)
        self.assertFalse(self.find('remoteAddress').isVisible())
        self.controller.chooseDownloads(QUrl.fromLocalFile(str(self.directory)))
        reopened = FilesController(self.bridge.routes)
        self.assertEqual(reopened.download_folder, str(self.directory))
        reopened.close()
        self.controller.setFilter('remote', 'zeta')
        self.controller.select('remote', self.controller.state['remote']['entries'][0]['path'], False, False)
        self.click('saveUsb')
        until(lambda: bool(self.controller.plan))
        self.assertEqual(self.controller.plan['destination'], str(self.directory))
        self.controller.confirm(False)
        batch = next(iter(self.controller.jobs))
        self.sessions[0].job(batch, batch + '-file', 'complete', verification='sha256-local-reread')
        self.controller.poll()
        self.assertEqual(self.controller.last_download, str(self.directory))

    def test_safe_permission_message_reaches_actual_qml(self):
        from sftp_session import safe_error

        session = self.connect()
        session.emit('error', request_id='permission', **safe_error(PermissionError('RAW-private-credential')))
        self.controller.poll()
        until(lambda: 'Permission denied' in self.find('filesStatus').property('text'))
        message = self.find('filesStatus').property('text')
        self.assertEqual(message, 'Permission denied by current SSH account or local filesystem; privileges unchanged')
        self.assertEqual(self.controller.state['message'], message)
        self.assertNotIn('RAW-private-credential', message)

    def test_state_error_guidance_survives_closing_disconnected_and_owner_cleanup(self):
        session = self.connect()
        session.job('done', 'done', 'complete', verification='not-applicable')
        session.job('pending', 'pending', 'committing')
        session.emit('state', state='error', code='RAW-private-credential')
        self.controller.poll()
        message = self.controller.state['message']
        self.assertIn('SSH/SFTP connection or sign-in failed or is unavailable', message)
        self.assertIn('selected route, key/password sign-in method and verified enrolled identity', message)
        self.assertNotIn('RAW-private-credential', message)
        for state in ('closing', 'disconnected'):
            session.emit('state', state=state)
            self.controller.poll()
            self.assertEqual(self.controller.state['message'], message)
        session.finished = True
        self.controller.poll()
        self.assertIsNone(self.controller.owner)
        self.assertEqual(self.controller.connection, 'disconnected')
        until(lambda: self.find('filesStatus').property('text') == message)
        self.assertEqual(self.controller.jobs['done']['state'], 'complete')
        self.assertEqual(self.controller.jobs['pending']['state'], 'unknown')

    def test_create_error_and_owner_start_error_have_safe_connection_guidance(self):
        def fail(*args, **kwargs):
            raise OSError('RAW-private-credential')
        self.controller.factory = fail
        self.controller.connectDevice('Synthetic-A', 'local', KEY, '/home/synthetic')
        until(lambda: self.controller.connection == 'error')
        message = self.controller.state['message']
        self.assertIn('SSH/SFTP connection or sign-in failed or is unavailable', message)
        self.assertNotIn('RAW-private-credential', message)
        until(lambda: self.find('filesStatus').property('text') == message)
        owner = Session('Synthetic-A', KEY)
        self.sessions.append(owner)
        with patch.object(owner, 'start', return_value=False):
            self.controller.results.put(('created', self.controller.epoch, (owner, 'local')))
            self.controller.poll()
        self.assertEqual(self.controller.state['message'], message)
        owner.finished = True
        self.controller.poll()
        self.assertEqual(self.controller.state['message'], message)

    def test_rejected_confirmation_keeps_exact_visible_plan_then_accepted_queue(self):
        session = self.connect()
        session.auto_confirm = False
        plan = self.download_plan()
        session.rejected.add('confirm')
        self.click('filesConfirm')
        self.assertEqual(self.controller.plan, plan)
        self.assertTrue(self.window.findChild(QObject, 'filesConfirmation').property('visible'))
        self.assertEqual(self.controller.jobs, {})
        self.assertIn(plan['plan_id'], session.plans)
        session.rejected.remove('confirm')
        self.click('filesConfirm')
        request_id = str(len(session.requests))
        job = self.controller.jobs[request_id]
        self.assertEqual((job['job_id'], job['batch_id'], job['request_id'], job['role']),
                         (request_id, request_id, request_id, 'batch'))
        self.assertEqual((job['state'], job['bytes'], job['speed_bps'], job['verification']),
                         ('queued', 0, None, 'pending'))
        self.assertEqual(job['plan'], plan)
        self.assertFalse(self.controller.plan)
        self.assertFalse(self.window.findChild(QObject, 'filesConfirmation').property('visible'))
        self.controller.plan_payload['sources'].clear()
        self.assertEqual(job['plan'], plan)
        self.assertTrue(self.find('filesCancel' + request_id).isEnabled())
        self.assertEqual(session.effects, [])

    def test_queued_cancel_has_no_effect_and_does_not_interrupt_other_batch(self):
        session = self.connect()
        session.auto_confirm = False
        self.download_plan()
        self.click('filesConfirm')
        active = str(len(session.requests))
        session.job(active, active, 'transferring', bytes=7, total=12, speed_bps=3)
        self.controller.poll()
        active_before = deepcopy(self.controller.jobs[active])
        queued_plan = self.download_plan()
        self.click('filesConfirm')
        queued = str(len(session.requests))
        self.click('filesCancel' + queued)
        self.assertEqual(session.cancelled, [queued])
        # A cancellation request is not a terminal acknowledgement.
        self.assertEqual(self.controller.jobs[queued]['state'], 'queued')
        session.finish_confirm(queued)
        self.controller.poll()
        self.assertEqual(self.controller.jobs[queued]['state'], 'cancelled')
        self.assertEqual(self.controller.jobs[queued]['bytes'], 0)
        self.assertNotIn(queued_plan['plan_id'], session.plans)
        self.assertEqual(session.effects, [])
        self.assertEqual(self.controller.jobs[active], active_before)
        self.assertFalse(self.find('filesCancel' + queued).isEnabled())

    def test_batch_entry_ids_progress_and_terminal_failure_keep_completed_entries(self):
        session = self.connect()
        session.auto_confirm = False
        plan = self.download_plan()
        self.click('filesConfirm')
        batch = str(len(session.requests))
        session.job(batch, batch, 'transferring', bytes=7, total=24, speed_bps=3)
        session.job(batch, 'first-entry', 'complete', bytes=12, total=12, verification='sha256-local-reread')
        session.job(batch, 'second-entry', 'transferring', bytes=7, total=12)
        self.controller.poll()
        self.assertEqual(len(self.controller.jobs), 3)
        self.assertEqual(self.controller.jobs[batch]['plan'], plan)
        self.assertEqual((self.controller.jobs[batch]['state'], self.controller.jobs[batch]['bytes']), ('transferring', 7))
        self.assertEqual(self.controller.jobs['first-entry']['role'], 'entry')
        self.assertEqual(self.controller.jobs['second-entry']['batch_id'], batch)
        session.job(batch, 'second-entry', 'failed', bytes=7, total=12, verification='unverified')
        session.job(batch, batch, 'failed', bytes=19, total=24, verification='unverified')
        self.controller.poll()
        self.assertEqual(self.controller.jobs[batch]['state'], 'failed')
        self.assertEqual(self.controller.jobs['second-entry']['state'], 'failed')
        self.assertEqual(self.controller.jobs['first-entry']['state'], 'complete')
        self.assertEqual(len(self.controller.jobs), 3)

    def test_accepted_queued_disconnect_without_acknowledgement_is_unknown_and_isolated(self):
        session = self.connect()
        session.auto_confirm = False
        self.download_plan()
        self.click('filesConfirm')
        batch = str(len(session.requests))
        self.controller.disconnectSession()
        session.finished = True
        self.controller.poll()
        job = self.controller.jobs[batch]
        self.assertEqual((job['state'], job['bytes'], job['verification']), ('unknown', 0, 'unverified'))
        self.connect('Synthetic B')
        current = self.sessions[-1]
        stale = dict(event='job', generation=session.generation, job_id=batch, batch_id=batch,
                     role='batch', state='complete', bytes=12)
        current.pending.append(stale)
        self.controller.poll()
        self.assertEqual(self.controller.jobs, {})

    def test_exact_discard_dismiss_and_conflict_replan_beyond_plan_limit_without_effects(self):
        session = self.connect()
        self.download_plan()
        # Exercise more than the real backend's outstanding-plan bound.
        for index in range(20):
            old = deepcopy(self.controller.plan)
            self.controller.clearSelection('remote')
            self.controller.chooseConflict('keep-both' if index % 2 else 'skip')
            until(lambda: bool(self.controller.plan))
            self.assertEqual(session.requests[-2], ('discard', {'plan_id': old['plan_id']}))
            self.assertNotIn(old['plan_id'], session.plans)
            self.assertEqual(self.controller.plan['sources'], old['sources'])
            self.assertEqual(len(session.plans), 1)
        for _ in range(20):
            old = deepcopy(self.controller.plan)
            self.click('filesReject')
            self.assertEqual(session.requests[-1], ('discard', {'plan_id': old['plan_id']}))
            self.assertEqual(session.plans, {})
            self.download_plan()
        self.controller.dismissPlan()
        self.assertEqual(session.plans, {})
        self.assertEqual(session.effects, [])
        self.assertFalse(any(action == 'confirm' for action, _ in session.requests))

    def test_discard_enqueue_refused_retains_exact_plan_without_replanning(self):
        session = self.connect()
        plan = self.download_plan()
        session.rejected.add('discard')
        self.click('filesReject')
        self.assertEqual(self.controller.plan, plan)
        self.assertTrue(self.window.findChild(QObject, 'filesConfirmation').property('visible'))
        self.controller.chooseConflict('keep-both')
        self.assertEqual(self.controller.plan, plan)
        self.assertEqual(len(session.plans), 1)
        self.assertEqual(session.requests[-1], ('discard', {'plan_id': plan['plan_id']}))
        self.assertEqual(session.effects, [])

    def test_escape_discard_refused_keeps_plan_visible_then_discards_exactly(self):
        session = self.connect()
        plan = self.download_plan()
        QTest.qWait(60)
        session.rejected.add('discard')
        QTest.keyClick(self.window, Qt.Key_Escape)
        QTest.qWait(60)
        self.assertEqual(self.controller.plan, plan)
        self.assertTrue(self.window.findChild(QObject, 'filesConfirmation').property('visible'))
        session.rejected.remove('discard')
        QTest.keyClick(self.window, Qt.Key_Escape)
        QTest.qWait(60)
        self.assertEqual(session.requests[-1], ('discard', {'plan_id': plan['plan_id']}))
        self.assertEqual(self.controller.plan, {})
        self.assertEqual(session.plans, {})
        self.assertEqual(session.effects, [])

    def test_other_batch_error_does_not_drop_pending_exact_plan(self):
        session = self.connect()
        session.auto_confirm = False
        self.download_plan()
        self.click('filesConfirm')
        batch = str(len(session.requests))
        self.controller.timer.stop()
        session.emit('error', request_id=batch, code='OPERATION_REFUSED', message='Earlier batch refused')
        self.controller.propose('download', '', 'ask')
        request = self.controller.plan_request
        self.controller.poll()
        self.assertEqual(self.controller.plan['request_id'], request)
        self.assertEqual(self.controller.plan['plan_id'], 'plan-' + request)
        self.controller.dismissPlan()
        self.assertNotIn('plan-' + request, session.plans)
        self.assertEqual(session.effects, [])

    def test_dismiss_inflight_plan_consumes_its_exact_late_reply(self):
        session = self.connect()
        self.controller.timer.stop()
        self.controller.propose('download', '', 'ask')
        request = self.controller.plan_request
        self.controller.dismissPlan()
        self.controller.poll()
        self.assertEqual(self.controller.plan, {})
        self.assertEqual(session.requests[-1], ('discard', {'plan_id': 'plan-' + request}))
        self.assertEqual(session.plans, {})
        self.assertEqual(session.effects, [])

    def test_delete_one_selection_gate_preserves_bulk_transfers(self):
        session = self.connect()
        self.controller.writable = True
        self.controller.workspace = '/home/synthetic/CloudStick-Transfers'
        self.controller.navigate('remote', self.controller.workspace)
        until(lambda: not self.controller.panes['remote']['loading'])
        self.assertIn('one', self.find('filesDelete').property('text'))
        self.assertFalse(self.find('filesDelete').isEnabled())
        self.controller.select('remote', self.controller.workspace + '/zeta.txt', False, False)
        self.assertTrue(self.find('filesDelete').isEnabled())
        self.controller.select('remote', self.controller.workspace + '/folder', True, False)
        self.assertFalse(self.find('filesDelete').isEnabled())
        self.assertTrue(self.find('filesDownload').isEnabled())
        before = len(session.requests)
        self.controller.propose('delete', '', 'ask')
        self.assertEqual(len(session.requests), before)
        self.controller.propose('rename', 'new', 'ask')
        self.assertEqual(len(session.requests), before)
        self.controller.propose('download', '', 'ask')
        until(lambda: bool(self.controller.plan))
        self.assertEqual(len(self.controller.plan['sources']), 2)

    def test_no_automatic_connection_offline_local_metadata_and_navigation(self):
        self.assertEqual(self.sessions, [])
        self.controller.navigate('local', '/synthetic')
        until(lambda: bool(self.controller.state['local']['entries']))
        self.assertTrue(all(t != threading.get_ident() for t in self.threads))
        pane = self.controller.state['local']
        self.assertEqual(pane['entries'][0]['name'], '<b>literal</b>')
        self.assertEqual(pane['entries'][0]['sizeText'], '12 B')
        self.assertEqual(pane['entries'][1]['permissionsText'], 'Unknown')
        self.controller.navigate('local', '/synthetic/folder')
        until(lambda: self.controller.panes['local']['path'].endswith('/folder'))
        self.controller.history('local', -1)
        until(lambda: not self.controller.local_busy)
        self.assertEqual(self.controller.panes['local']['path'], '/synthetic')
        self.controller.history('local', 1)
        until(lambda: not self.controller.local_busy)
        self.controller.parentDirectory('local')
        until(lambda: not self.controller.local_busy)
        self.assertEqual(self.controller.panes['local']['path'], '/synthetic')
        self.assertFalse(self.find('filesUpload').isEnabled())

    def test_actual_qml_checkbox_filter_sort_and_stable_selection(self):
        self.controller.navigate('local', '/synthetic')
        until(lambda: bool(self.controller.state['local']['entries']))
        self.click('localCheck0')
        self.assertEqual(self.controller.panes['local']['selection'], ['/synthetic/<b>literal</b>'])
        self.click('localEntry2', Qt.ShiftModifier)
        self.assertEqual(len(self.controller.panes['local']['selection']), 3)
        self.controller.sort('local', 'size')
        self.assertEqual(len(self.controller.panes['local']['selection']), 3)
        field = self.find('localFilter')
        field.forceActiveFocus()
        for char in 'zeta':
            QTest.keyClick(self.window, char)
        self.assertEqual([e['name'] for e in self.controller.state['local']['entries']], ['zeta.txt'])
        self.click('localEntry0', Qt.ControlModifier)
        self.assertEqual(len(self.controller.panes['local']['selection']), 2)
        self.controller.clearSelection('local')
        self.assertEqual(self.controller.panes['local']['selection'], [])

    def test_read_only_explicit_grant_and_overwrite_dialog(self):
        session = self.connect()
        self.assertFalse(self.find('filesMkdir').isEnabled())
        self.controller.propose('delete', '', 'ask')
        self.assertFalse(any(action == 'plan' for action, _ in session.requests))
        self.click('filesAuthorize')
        until(lambda: bool(self.controller.plan))
        self.assertEqual(self.controller.plan['destination'], '/home/synthetic/CloudStick-Transfers')
        self.assertFalse(any(action == 'confirm' for action, _ in session.requests))
        self.click('filesConfirm')
        until(lambda: self.controller.writable)
        self.assertFalse(self.find('filesMkdir').isEnabled())
        self.controller.navigate('remote', self.controller.workspace)
        until(lambda: not self.controller.panes['remote']['loading'])
        self.controller.select('remote', self.controller.workspace + '/zeta.txt', False, False)
        self.controller.propose('rename', 'replacement', 'replace')
        until(lambda: bool(self.controller.plan))
        self.assertFalse(self.find('filesConfirm').isEnabled())
        self.controller.confirm(False)
        self.assertTrue(self.controller.plan)
        # Additional replacement approval is required, never defaulted.
        self.find('filesOverwriteConsent').setProperty('checked', True)
        self.click('filesConfirm')
        self.assertTrue(session.requests[-1][1]['overwrite'])

    def test_jobs_truthful_progress_cancel_unknown_and_stale_generation(self):
        session = self.connect()
        session.emit('job', job_id='one', operation='download', name='synthetic', state='transferring',
                     bytes=12, total=100, speed_bps=8, detail='Measured', verification='pending')
        self.controller.poll()
        self.assertEqual(self.controller.state['jobs'][0]['bytes'], 12)
        self.controller.cancel('one')
        self.assertEqual(session.cancelled, ['one'])
        session.emit('job', job_id='one', operation='download', name='synthetic', state='unknown',
                     bytes=12, total=100, speed_bps=None, detail='Acknowledgement uncertain', verification='unverified')
        self.controller.poll()
        self.assertEqual(self.controller.state['jobs'][0]['state'], 'unknown')
        self.controller.disconnectSession()
        session.emit('listing', request_id='1', **entries('/late'))
        self.controller.poll()
        self.assertEqual(self.controller.panes['remote']['entries'], [])
        self.controller.connectDevice('Synthetic B', 'tailscale', KEY, '/home/synthetic')
        self.assertEqual(len(self.sessions), 1)
        session.finished = True
        self.controller.poll()
        self.connect('Synthetic B')
        self.controller.owner.pending.append(dict(event='listing', generation=session.generation, request_id='1', **entries('/stale')))
        self.controller.poll()
        self.assertNotEqual(self.controller.panes['remote']['path'], '/stale')

    def test_password_guard_cleanup_and_connection_controls_locked(self):
        self.bridge.busy = True
        self.controller.connectDevice('Synthetic-A', 'local', PASSWORD, '/home/synthetic')
        self.assertEqual(self.sessions, [])
        self.bridge.busy = False
        with patch.object(self.bridge.terminal_controller, 'password_busy', return_value=True):
            self.controller.connectDevice('Synthetic-A', 'local', PASSWORD, '/home/synthetic')
            self.assertEqual(self.sessions, [])
        session = self.connect(auth=PASSWORD)
        self.assertTrue(self.bridge.terminal_controller.password_guard())
        self.bridge.name = lambda: 'Synthetic-A'
        self.bridge.authentication = PASSWORD
        with patch('qt_dashboard.identity_context', return_value=('synthetic',)):
            self.bridge.check('monitoring')
        self.assertIsNone(self.bridge.password_session)
        for name in ('filesDevice', 'filesRoute', 'filesAuthentication'):
            self.assertFalse(self.find(name).isEnabled())
        self.controller.disconnectSession()
        self.assertTrue(self.controller.password_busy())
        self.assertTrue(self.controller.state['locked'])
        session.finished = True
        self.controller.poll()
        self.assertFalse(self.controller.password_busy())

    def test_placeholder_colors_follow_shared_theme_token_without_losing_active_data(self):
        session = self.connect()
        self.controller.navigate('local', '/synthetic')
        until(lambda: not self.controller.local_busy)
        self.controller.writable = True
        self.controller.workspace = '/home/synthetic/CloudStick-Transfers'
        self.controller.navigate('remote', self.controller.workspace)
        until(lambda: not self.controller.panes['remote']['loading'])
        for side in ('local', 'remote'):
            field = self.find(side + 'Filter')
            self.assertEqual(field.property('placeholderText'), 'Search filenames')
            field.forceActiveFocus()
            for char in 'zeta':
                QTest.keyClick(self.window, char)
            self.controller.select(side, self.controller.panes[side]['path'] + '/zeta.txt', False, False)
        session.job('active', 'active', 'transferring', bytes=7, total=24)
        self.controller.poll()
        self.click('filesMkdir')
        dialog = self.window.findChild(QObject, 'filesNameDialog')
        self.assertTrue(dialog.property('visible'))
        name = dialog.property('contentItem')
        self.assertEqual(name.property('placeholderText'), 'Single filename or folder name')
        name.setProperty('text', 'pending-folder')
        before = deepcopy(self.controller.state)
        requests = deepcopy(session.requests)
        fields = [self.find(side + suffix) for side in ('local', 'remote')
                  for suffix in ('Address', 'Filter')] + [name]
        colors = []
        for theme in ('Light', 'Dark', 'Light'):
            self.bridge.setAppearance(theme)
            QTest.qWait(30)
            token = self.window.property('muted')
            colors.append(token.name())
            for field in fields:
                self.assertEqual(field.property('placeholderTextColor'), token)
            for side in ('local', 'remote'):
                self.assertEqual(self.find(side + 'Filter').property('text'), 'zeta')
                self.assertEqual(self.find(side + 'Address').property('text'), before[side]['path'])
            self.assertTrue(dialog.property('visible'))
            self.assertEqual(name.property('text'), 'pending-folder')
            self.assertEqual(self.controller.state, before)
            self.assertEqual(session.requests, requests)
            self.assertEqual(session.effects, [])
        self.assertNotEqual(colors[0], colors[1])
        self.assertEqual(colors[0], colors[2])
        self.assertIs(self.sessions[0], session)
        self.assertEqual(len(self.sessions), 1)

    def test_theme_compact_layout_dialog_footer_and_original_pages(self):
        session = self.connect()
        self.controller.select('remote', '/home/synthetic/zeta.txt', False, False)
        for theme in ('Dark', 'Light'):
            before = len(session.requests)
            self.bridge.setAppearance(theme)
            QTest.qWait(30)
            self.assertEqual(len(session.requests), before)
            self.assertEqual(self.controller.panes['remote']['selection'], ['/home/synthetic/zeta.txt'])
            for width, height in ((1280, 900), (720, 1000), (720, 600)):
                self.window.setWidth(width)
                self.window.setHeight(height)
                self.controller.propose('authorize', '', 'ask')
                until(lambda: bool(self.controller.plan))
                QTest.qWait(20)
                button = self.find('filesConfirm')
                point = button.mapToScene(button.boundingRect().center())
                self.assertTrue(0 <= point.x() < width and 0 <= point.y() < height)
                self.controller.dismissPlan()
                self.assertEqual(self.controller.device, 'Synthetic-A')
                self.assertEqual(len(self.sessions), 1)
        for page in ('Overview', 'Devices', 'Terminal', 'Settings', 'Files'):
            self.window.setProperty('selectedPage', page)
            QTest.qWait(20)
        self.assertTrue(session.started)

    def test_close_is_nonblocking_and_retains_cleanup_owner(self):
        session = self.connect()
        start = time.monotonic()
        self.controller.close()
        self.assertLess(time.monotonic() - start, .1)
        until(lambda: session.closed)
        self.assertFalse(self.controller.timer.isActive())
        session.finished = True

    def test_disconnect_during_create_retains_password_exclusion_until_cleanup(self):
        entered, release = threading.Event(), threading.Event()
        original = self.controller.factory
        def delayed(*args, **kwargs):
            entered.set()
            release.wait(2)
            return original(*args, **kwargs)
        self.controller.factory = delayed
        self.controller.connectDevice('Synthetic-A', 'local', PASSWORD, '/home/synthetic')
        until(entered.is_set)
        self.controller.disconnectSession()
        self.assertTrue(self.controller.password_busy())
        release.set()
        until(lambda: self.controller.owner is not None)
        self.assertTrue(self.controller.password_busy())
        self.assertFalse(self.sessions[0].started)
        self.assertTrue(self.sessions[0].closed)
        self.sessions[0].finished = True
        self.controller.poll()
        self.assertFalse(self.controller.password_busy())

    def test_shutdown_during_creation_cleans_owner_without_timer(self):
        entered, release = threading.Event(), threading.Event()
        original = self.controller.factory
        def delayed(*args, **kwargs):
            entered.set()
            release.wait(2)
            return original(*args, **kwargs)
        self.controller.factory = delayed
        self.controller.connectDevice('Synthetic-A', 'local', KEY, '/home/synthetic')
        until(entered.is_set)
        self.controller.close()
        release.set()
        until(lambda: bool(self.sessions) and self.sessions[0].closed)
        self.sessions[0].finished = True
        self.assertFalse(self.sessions[0].started)

    def test_cleanup_without_terminal_job_event_is_unknown(self):
        session = self.connect()
        session.emit('job', job_id='unacknowledged', operation='upload', name='synthetic',
                     state='committing', bytes=12, total=12, speed_bps=3,
                     detail='Waiting for acknowledgement', verification='pending')
        self.controller.poll()
        self.controller.disconnectSession()
        session.finished = True
        self.controller.poll()
        job = self.controller.jobs['unacknowledged']
        self.assertEqual(job['state'], 'unknown')
        self.assertEqual(job['verification'], 'unverified')
        self.assertEqual(job['bytes'], 12)

    def test_actual_address_go_back_forward_and_parent_controls(self):
        address = self.find('localAddress')
        address.setProperty('text', '/synthetic')
        self.click('localGo')
        until(lambda: not self.controller.local_busy)
        self.click('localEntry1')
        self.assertEqual(self.controller.panes['local']['selection'], ['/synthetic/folder'])
        self.controller.navigate('local', '/synthetic/folder')
        until(lambda: not self.controller.local_busy)
        self.controller.history('local', -1)
        until(lambda: not self.controller.local_busy)
        self.assertEqual(self.controller.panes['local']['path'], '/synthetic')

    def test_conflict_alternatives_replan_frozen_roots_without_approval(self):
        session = self.connect()
        self.controller.writable = True
        self.controller.workspace = '/home/synthetic/CloudStick-Transfers'
        self.controller.navigate('remote', self.controller.workspace)
        until(lambda: not self.controller.panes['remote']['loading'])
        self.controller.select('remote', self.controller.workspace + '/zeta.txt', False, False)
        self.controller.propose('rename', 'replacement', 'replace')
        until(lambda: bool(self.controller.plan))
        self.controller.clearSelection('remote')
        self.controller.chooseConflict('keep-both')
        until(lambda: bool(self.controller.plan))
        self.assertEqual(self.controller.plan['sources'], [self.controller.workspace + '/zeta.txt'])
        self.assertEqual(session.requests[-1][1]['conflict'], 'keep-both')
        self.assertFalse(any(action == 'confirm' for action, _ in session.requests))

    def test_long_overwrite_confirmation_scrolls_without_clipped_footer(self):
        self.connect()
        self.controller.propose('authorize', '', 'ask')
        until(lambda: bool(self.controller.plan))
        self.window.setWidth(720)
        self.window.setHeight(600)
        self.controller.plan.update(summary='Exact synthetic roots\n' * 40,
            conflicts=['/home/synthetic/CloudStick-Transfers/' + ('long-name-' * 12) + str(n) for n in range(30)],
            requires_overwrite=True, conflict='replace')
        self.controller.changed.emit()
        QTest.qWait(30)
        button = self.find('filesConfirm')
        center = button.mapToScene(button.boundingRect().center())
        self.assertTrue(0 < center.y() < 600)
        self.assertFalse(button.isEnabled())
        checkbox = self.find('filesOverwriteConsent')
        checkbox.forceActiveFocus()
        QTest.qWait(30)
        center = checkbox.mapToScene(checkbox.boundingRect().center())
        self.assertTrue(0 < center.y() < 600)
        self.assertEqual(self.warnings, [])
        self.controller.dismissPlan()

    def test_new_connection_clears_prior_device_state_even_without_manual_disconnect(self):
        first = self.connect()
        self.controller.select('remote', '/home/synthetic/zeta.txt', False, False)
        self.controller.propose('authorize', '', 'ask')
        until(lambda: bool(self.controller.plan))
        first.finished = True
        self.controller.poll()
        self.assertIsNone(self.controller.owner)
        self.assertEqual(self.controller.plan, {})
        self.controller.connectDevice('Synthetic B', 'tailscale', KEY, '/home/synthetic')
        self.assertEqual(self.controller.panes['remote']['entries'], [])
        self.assertEqual(self.controller.panes['remote']['selection'], [])
        self.assertEqual(self.controller.panes['remote']['history'], [])
        self.assertEqual(self.controller.plan, {})
        self.assertEqual(self.controller.home, '')
        until(lambda: self.controller.owner is not None)
        self.assertEqual(self.controller.device, 'Synthetic B')


    def test_start_folder_invalid_input_never_calls_factory(self):
        with patch.object(self.controller, 'factory') as factory:
            for path in ('', 'relative', '~', '$HOME', '/a/../b', '/a/./b', '//a', '/a/', '/a\\b', '/a\n', '/a\x00', '/a\x7f', '/a\ud800'):
                with self.subTest(path=repr(path)):
                    self.controller.connectDevice('Synthetic-A', 'local', KEY, path)
                    self.assertFalse(self.controller.creating)
                    self.assertEqual(self.controller.epoch, 0)
                    self.assertIn('No connection started', self.controller.message)
            factory.assert_not_called()
        self.assertEqual(self.sessions, [])

    def test_start_folder_frozen_during_creation_and_ready_only_once(self):
        entered, release = threading.Event(), threading.Event()
        original = self.controller.factory
        def delayed(*args, **kwargs):
            entered.set()
            release.wait(2)
            return original(*args, **kwargs)
        self.controller.factory = delayed
        field = self.find('filesStartFolder')
        field.setProperty('text', '/chosen/nonhome')
        self.click('filesConnect')
        until(entered.is_set)
        field.setProperty('text', '/later/edit')
        self.controller.connectDevice('Synthetic B', 'tailscale', PASSWORD, '/other')
        release.set()
        until(lambda: bool(self.sessions) and bool(self.sessions[0].requests))
        session = self.sessions[0]
        self.assertEqual(self.controller.initial_attempt, (1, 'Synthetic-A', 'local', KEY, '/chosen/nonhome'))
        self.assertEqual(session.requests, [('list', {'path': '/chosen/nonhome'})])
        session.emit('state', state='connecting')
        session.emit('state', state='ready', home='/home/synthetic')
        self.controller.poll()
        self.assertEqual(session.requests, [('list', {'path': '/chosen/nonhome'})])

    def test_start_folder_stale_creation_closes_without_listing_and_device_clears(self):
        entered, release = threading.Event(), threading.Event()
        original = self.controller.factory
        def delayed(*args, **kwargs):
            entered.set()
            release.wait(2)
            return original(*args, **kwargs)
        self.controller.factory = delayed
        self.find('filesStartFolder').setProperty('text', '/chosen')
        self.click('filesConnect')
        until(entered.is_set)
        captured = self.controller.initial_attempt
        self.controller.disconnectSession()
        release.set()
        until(lambda: bool(self.sessions) and self.sessions[0].closed)
        self.assertFalse(self.sessions[0].started)
        self.assertEqual(self.sessions[0].requests, [])
        self.assertEqual(self.controller.initial_attempt, captured)
        self.sessions[0].finished = True
        self.controller.poll()
        self.find('filesStartFolder').setProperty('text', '/old-device')
        self.find('filesDevice').setProperty('currentIndex', 1)
        QTest.qWait(30)
        self.assertEqual(self.find('filesStartFolder').property('text'), '')
        self.assertFalse(self.find('filesConnect').isEnabled())

    def test_start_folder_actual_qml_themes_small_controls_and_validation(self):
        self.window.setWidth(720)
        self.window.setHeight(600)
        for theme in ('Light', 'Dark'):
            self.bridge.setAppearance(theme)
            QTest.qWait(30)
            field = self.find('filesStartFolder')
            self.assertEqual(field.property('placeholderTextColor'), self.find('filesWorkspace').property('shell').property('muted'))
            for path, valid in (('', False), ('relative', False), ('/a/../b', False), ('/chosen/nonhome', True)):
                field.setProperty('text', path)
                QTest.qWait(20)
                self.assertEqual(self.find('filesConnect').isEnabled(), valid)
            for item in (field, self.find('filesConnect')):
                center = item.mapToScene(item.boundingRect().center())
                self.assertTrue(0 < center.x() < 720)
                self.assertTrue(0 < center.y() < 600)
                self.assertGreaterEqual(item.height(), 42)
            self.assertEqual(self.warnings, [])


    def test_initial_listing_error_stays_empty_without_fallback_or_retry(self):
        from sftp_session import safe_error

        for error in (FileNotFoundError(2, 'synthetic missing'), PermissionError(13, 'synthetic denied')):
            with self.subTest(error=type(error).__name__):
                session = Session('Synthetic-A', KEY)
                self.sessions.append(session)
                def request(action, session=session, error=error, **payload):
                    session.requests.append((action, payload))
                    session.emit('error', request_id='initial', **safe_error(error))
                    return 'initial'
                session.request = request
                self.controller.factory = lambda *args, session=session, **kwargs: session
                self.controller.connectDevice('Synthetic-A', 'local', KEY, '/chosen/nonhome')
                until(lambda session=session: 'initial' not in self.controller.pending and bool(session.requests)
                      and not self.controller.panes['remote']['loading'])
                self.assertEqual(session.requests, [('list', {'path': '/chosen/nonhome'})])
                self.assertEqual(self.controller.panes['remote']['entries'], [])
                self.assertEqual(self.controller.panes['remote']['history'], [])
                self.assertEqual(self.controller.message, safe_error(error)['message'])
                QTest.qWait(100)
                self.assertEqual(len(session.requests), 1)
                self.assertEqual(self.find('filesStatus').property('text'), safe_error(error)['message'])
                session.finished = True
                self.controller.poll()
