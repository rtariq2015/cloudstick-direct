"""Isolated Qt/WebChannel contracts and opt-in real sandboxed renderer checks.

No SSH or socket fixture; transport is always a bounded double. For full renderer
coverage set CLOUDSTICK_REAL_TERMINAL_QT=1 before running in the approved runtime.
Use the coordinator's disposable 0700 HOME under /home/home. Missing display/socket
capability is unverified, never a pass. No sandbox bypass or server is used.
"""
import base64
import hashlib
import json
import os
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from PySide6.QtCore import QObject, QPoint, Qt, QUrl, Signal, Slot
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine, QQmlComponent, QQmlEngine, QQmlExpression
from PySide6.QtQuickControls2 import QQuickStyle
from PySide6.QtTest import QTest

import qt_terminal as terminal
import terminal_session
from ssh_auth import KEY, PASSWORD
from terminal_session import Output, Status
from test_device_registry import synthetic_key

REAL = os.environ.get('CLOUDSTICK_REAL_TERMINAL_QT') == '1'
APP = None


class ProfileDouble(QObject):
    downloadRequested = Signal(QObject)

    def setOffTheRecord(self, value):
        self.private = value

    def installUrlSchemeHandler(self, scheme, handler):
        self.scheme, self.handler = scheme, handler

    def setUrlRequestInterceptor(self, interceptor):
        self.interceptor = interceptor


class SessionDouble:
    def __init__(self, name, mode, authentication):
        self.context = SimpleNamespace(name=name, mode=mode, authentication=authentication,
                                       endpoint=SimpleNamespace(host='synthetic.invalid', username='pi', port=22),
                                       public_key=synthetic_key(1), identity=())
        self.sent, self.sizes, self.frames, self.acks = [], [], [], []
        self.closed, self.cleaned, self.accept = False, False, True
        self.starts = 0

    def start(self):
        self.starts += 1
        return True

    def status(self):
        return Status('disconnected' if self.cleaned else 'unconfirmed', None, None,
                      sum(len(f.data) for f in self.frames), 0, False)

    def events(self):
        return ()

    def send(self, data):
        if self.accept:
            self.sent.append(data)
        return self.accept

    def resize(self, cols, rows):
        self.sizes.append((cols, rows))
        return True

    def output(self):
        return self.frames[0] if self.frames else None

    def acknowledge(self, sequence):
        if self.frames and self.frames[0].sequence == sequence:
            self.frames.pop(0)
            self.acks.append(sequence)
            return True
        return False

    def close(self):
        self.closed = True

    def wait(self, timeout=0):
        return self.cleaned


def factory(routes, name, *, mode, authentication, **kwargs):
    session = SessionDouble(name, mode, authentication)
    session.context.purpose = kwargs.get('purpose', 'shell')
    return session


def setUpModule():
    global APP
    QQuickStyle.setStyle('Basic')
    if REAL and not terminal.prepare_renderer():
        raise RuntimeError('Sandbox-enabled renderer initialization unavailable')
    APP = QGuiApplication.instance() or QGuiApplication([])
    APP.setQuitOnLastWindowClosed(False)


class TerminalContracts(unittest.TestCase):
    def test_filen_launch_has_no_command_paste_and_no_reconnect(self):
        calls = []
        def guided_factory(routes, name, **kwargs):
            calls.append(kwargs)
            session = factory(routes, name, **kwargs)
            session.context.purpose = kwargs.get('purpose', 'shell')
            return session
        self.controller.factory = guided_factory
        self.controller.connectFilen('Fresh', 'local', KEY)
        pane = self.controller.panes[-1]
        self.assertEqual(calls[0]['purpose'], 'filen-signin')
        self.assertEqual(pane.session.sent, [])
        self.assertEqual(pane.session.starts, 1)
        pane.revoked = True
        pane.session.cleaned = True
        self.controller.reconnect(len(self.controller.panes) - 1)
        self.assertEqual(len(calls), 1)
        self.assertIn('not replayed', self.controller.message)

    def setUp(self):
        self.patch = patch.object(terminal, 'QQuickWebEngineProfile', ProfileDouble)
        self.patch.start()
        self.addCleanup(self.patch.stop)
        self.controller = terminal.TerminalController(None, available=True, session_factory=factory)
        self.addCleanup(self.controller.close)
        self.controller.connectDevice('Synthetic', 'local', KEY)
        self.pane = self.controller.panes[0]
        self.proxy = self.pane._proxy
        self.proxy.ready(self.pane.token)

    def test_tailscale_browser_action_is_fixed_to_complete_official_auth_prompt(self):
        controller = terminal.TerminalController(None, available=True, session_factory=factory)
        self.addCleanup(controller.close)
        controller.connectTailscale('Synthetic', 'local', KEY)
        pane = controller.panes[0]
        pane.ready = True
        official = b'https://login.tailscale.com/a/SyntheticToken123'
        output = [official + b'\r\n',
                  b'To authenticate, visit:\r\n  ' + official + b'?next=fixture\r\n',
                  b'prefix To authenticate, visit:\n' + official + b'\n',
                  b'To authenticate, visit:\n' + b'X' * 512 + official + b'\n',
                  b'To authenticate, visit:\r\n\r\n\t  https://login.tail',
                  b'scale.com/a/SyntheticToken123\r\n']
        with patch.object(terminal, 'QDesktopServices') as browser:
            browser.openUrl.return_value = True
            for sequence, data in enumerate(output, 1):
                pane.session.frames.append(Output(sequence, data))
                pane.poll()
                pane.nativeProxy.acknowledge(pane.token, sequence)
                if sequence < len(output):
                    self.assertFalse(pane.state['browserSignIn'])
            browser.openUrl.assert_not_called()
            self.assertTrue(pane.state['browserSignIn'])
            self.assertNotIn(official.decode(), str(pane.state))
            self.assertEqual(pane.session.sent, [])
            pane.openBrowserSignIn()
            browser.openUrl.assert_called_once()
            self.assertEqual(browser.openUrl.call_args.args[0].toString(), official.decode())
            self.assertFalse(pane.state['browserSignIn'])
            pane.openBrowserSignIn()
            browser.openUrl.assert_called_once()
            pane.observe_browser_prompt(b'To authenticate, visit:\n' + official + b'\n')
            pane.session.cleaned = True
            pane.poll()
            self.assertIsNone(pane.browser_login)
            pane.openBrowserSignIn()
            browser.openUrl.assert_called_once()

    def test_guided_verification_requires_cleanup_and_original_target(self):
        controller = terminal.TerminalController(SimpleNamespace(registry=None), available=True, session_factory=factory)
        self.addCleanup(controller.close)
        controller.connectTailscale('Synthetic', 'local', KEY)
        pane = controller.panes[0]
        pane.session.context.identity = ('original',)
        verify = Mock()
        controller.verifyRequested.connect(verify)
        with patch.object(terminal, 'identity_context', return_value=('replacement',)) as context:
            controller.verifyGuidedSetup(0)
            context.assert_not_called()
            pane.session.cleaned = True
            controller.verifyGuidedSetup(0)
            verify.assert_not_called()
            self.assertIn('saved device changed', controller.message)
            context.return_value = ('original',)
            controller.verifyGuidedSetup(0)
        verify.assert_called_once_with('Synthetic', 'local', KEY)

    def test_graphical_tailscale_rejects_repeated_administrator_prompt_and_raw_input(self):
        from account_events import event

        controller = terminal.TerminalController(None, available=True, session_factory=factory)
        self.addCleanup(controller.close)
        controller.connectTailscaleGraphically('Synthetic', 'local', KEY)
        pane = controller.panes[0]
        original_prompt = event('administrator', 'a' * 32)
        for sequence, frame in enumerate((original_prompt[:9], original_prompt[9:]), 1):
            pane.session.frames.append(Output(sequence, frame))
            pane.poll()
        self.assertEqual(pane.state['accountPhase'], 'administrator')
        pane.nativeProxy.input(pane.token, base64.b64encode(b'fixture-shell-input').decode())
        self.assertEqual(pane.session.sent, [])
        pane.submitPiAdministrator('fixture')
        pane.session.frames.append(Output(3, event('administrator', 'b' * 32)))
        pane.poll()
        self.assertEqual(pane.state['accountPhase'], 'review')
        self.assertTrue(pane.revoked)
        self.assertEqual(pane.session.sent, [b'a' * 32 + b' fixture\n'])
        self.assertNotIn('fixture', pane.state['detail'])

    def test_input_unicode_binary_bounds_resize_and_stale_revocation(self):
        data = 'é漢🙂\x03'.encode()
        self.proxy.input(self.pane.token, base64.b64encode(data).decode())
        self.assertEqual(self.pane.session.sent, [data])
        for token, data in [('wrong', 'YQ=='), (self.pane.token, '!invalid!'), (self.pane.token, 'a' * 50000)]:
            self.proxy.input(token, data)
        self.assertEqual(len(self.pane.session.sent), 1)
        self.proxy.resize(self.pane.token, 101, 31)
        self.proxy.resize(self.pane.token, -1, 9)
        self.assertEqual(self.pane.session.sizes, [(101, 31)])
        self.pane.disconnectSession()
        self.proxy.input(self.pane.token, 'YQ==')
        self.proxy.resize(self.pane.token, 80, 24)
        self.assertEqual(len(self.pane.session.sent), 1)
        self.assertTrue(self.pane.session.closed)

    def test_flow_control_one_frame_ack_only_and_isolation(self):
        self.controller.connectDevice('Second', 'tailscale', KEY)
        second = self.controller.panes[1]
        second._proxy.ready(second.token)
        self.pane.session.frames = [Output(1, b'\xf0\x9f'), Output(2, b'\x99\x82')]
        emitted = []
        self.proxy.frame.connect(lambda *args: emitted.append(args))
        for _ in range(10):
            self.controller.poll()
        self.assertEqual(len(emitted), 1)
        second._proxy.acknowledge(self.pane.token, 1)
        self.proxy.acknowledge('wrong', 1)
        self.assertEqual(self.pane.session.acks, [])
        self.proxy.acknowledge(self.pane.token, 2)
        self.assertEqual(self.pane.session.acks, [])
        self.proxy.acknowledge(self.pane.token, 1)
        self.controller.poll()
        self.assertEqual(len(emitted), 2)
        self.assertEqual(base64.b64decode(emitted[1][2]), b'\x99\x82')
        self.assertEqual(second.session.acks, [])

    def test_clipboard_is_explicit_nonce_and_paste_confirmation(self):
        clipboard = APP.clipboard()
        clipboard.setText('sentinel')
        self.proxy.copySelection(self.pane.token, 'unsolicited', 'attack')
        self.assertEqual(clipboard.text(), 'sentinel')
        commands = []
        self.proxy.command.connect(lambda *args: commands.append(args))
        self.pane.copy()
        self.proxy.copySelection(self.pane.token, self.pane.copy_nonce, 'selected')
        self.assertEqual(clipboard.text(), 'selected')
        self.pane.paste()
        self.assertEqual(commands[-1][1:], ('paste', 'selected'))
        for text in ('one\ntwo', 'a\x1bb', 'a\x7fb', 'a\x85b'):
            clipboard.setText(text)
            count = len(commands)
            self.pane.paste()
            self.assertEqual(len(commands), count)
            self.assertTrue(self.pane.state['pastePending'])
            self.pane.confirmPaste(False)
            self.assertEqual(len(commands), count)
        clipboard.setText('a\nb')
        self.pane.paste()
        self.pane.confirmPaste(True)
        self.assertEqual(commands[-1][1:], ('paste', 'a\nb'))
        self.pane.paste()
        self.pane.disconnectSession()
        self.pane.confirmPaste(True)
        self.assertFalse(self.pane.state['pastePending'])

    def test_narrow_bridge_and_secure_profile_allowlist(self):
        self.assertEqual(set(self.pane._channel.registeredObjects()), {'terminal'})
        meta = self.proxy.metaObject()
        own = {bytes(meta.method(i).name()).decode() for i in range(meta.methodOffset(), meta.methodCount())}
        self.assertEqual(own, {'ready', 'input', 'resize', 'acknowledge', 'copySelection', 'frame', 'command'})
        self.assertTrue(self.pane._profile.private)
        for url in ('https://example.invalid/', 'http://127.0.0.1/', 'file:///etc/passwd',
                    terminal.ORIGIN + '/../../etc/passwd', terminal.ORIGIN + '/index.html?x=1',
                    'cloudstick-terminal://other/index.html', 'qrc:///qtwebchannel/qwebchannel.js'):
            self.assertFalse(terminal.allowed_url(QUrl(url)), url)
        for path in terminal.FILES:
            self.assertTrue(terminal.allowed_url(QUrl(terminal.ORIGIN + path)))

    def test_qml_component_compiles_without_starting_renderer(self):
        engine = QQmlEngine()
        component = QQmlComponent(engine, QUrl.fromLocalFile(str(Path(__file__).with_name('qml') / 'Terminal.qml')))
        self.assertEqual([e.toString() for e in component.errors()], [])
        self.assertTrue(component.isReady())

    def test_existing_agent_adapter_uses_readiness_helper_without_real_agent_access(self):
        module = SimpleNamespace(check_context=Mock(return_value={'status': 'ready'}),
                                 resolve_context=Mock(return_value=('/synthetic/agent', 'inherited')),
                                 ContextError=ValueError)
        loader = Mock()
        spec = SimpleNamespace(loader=loader)
        with patch.object(terminal_session.importlib.util, 'spec_from_file_location', return_value=spec), \
                patch.object(terminal_session.importlib.util, 'module_from_spec', return_value=module):
            self.assertEqual(terminal_session.existing_agent_context(), ('/synthetic/agent', 'inherited'))
            loader.exec_module.assert_called_once_with(module)
            module.check_context.assert_called_once_with()
            module.resolve_context.assert_called_once_with()
            module.check_context.return_value = {'status': 'unavailable'}
            with self.assertRaises(RuntimeError):
                terminal_session.existing_agent_context()
            self.assertEqual(module.resolve_context.call_count, 1)

    def test_missing_launcher_agent_context_blocks_before_transport(self):
        controller = terminal.TerminalController(None, available=True)
        self.addCleanup(controller.close)
        controller.connectDevice('Synthetic', 'local', KEY)
        self.assertEqual(controller.panes, [])
        self.assertIn('launcher', controller.message)

    def test_sandbox_and_remote_debug_flags_fail_closed(self):
        for setting, value in [('QTWEBENGINE_DISABLE_SANDBOX', '1'),
                               ('QTWEBENGINE_REMOTE_DEBUGGING', '9222'),
                               ('QTWEBENGINE_CHROMIUM_FLAGS', '--no-sandbox'),
                               ('QTWEBENGINE_CHROMIUM_FLAGS', '--disable-setuid-sandbox'),
                               ('QTWEBENGINE_CHROMIUM_FLAGS', '--disable-web-security')]:
            with patch.dict(os.environ, {setting: value}):
                self.assertFalse(terminal.renderer_environment_safe())
        with patch.dict(os.environ, {'QTWEBENGINE_CHROMIUM_FLAGS': '--disable-gpu'}):
            self.assertTrue(terminal.renderer_environment_safe())

    def test_profile_owner_waits_for_view_destruction(self):
        view = QObject()
        self.pane.attachRenderer(view)
        self.pane.session.cleaned = True
        with patch.object(self.pane, 'deleteLater') as dispose:
            self.controller.closeTab(0)
            dispose.assert_not_called()
            view.destroyed.emit()
            dispose.assert_called_once_with()
        self.assertTrue(self.pane.revoked)

    def test_model_inserts_without_resetting_other_views(self):
        reset, inserted = [], []
        self.controller.model.modelReset.connect(lambda: reset.append(True))
        self.controller.model.rowsInserted.connect(lambda *args: inserted.append(True))
        self.controller.connectDevice('Second', 'local', KEY)
        self.assertEqual(reset, [])
        self.assertEqual(inserted, [True])
        self.assertIs(self.controller.model.data(self.controller.model.index(0, 0),
                                               terminal.Qt.ItemDataRole.UserRole), self.pane)

    def test_asset_handler_only_serves_allowlisted_bytes_and_qt_resource(self):
        class Job(QObject):
            def __init__(self, path):
                super().__init__()
                self.path, self.denied, self.data = path, None, None

            def requestUrl(self):
                return QUrl(terminal.ORIGIN + self.path)

            def requestMethod(self):
                return b'GET'

            def reply(self, mime, buffer):
                self.data = bytes(buffer.readAll())

            def fail(self, error):
                self.denied = error
        for path in terminal.FILES:
            job = Job(path)
            self.pane._handler.requestStarted(job)
            self.assertIsNone(job.denied, path)
            self.assertTrue(job.data, path)
            if path == '/index.html':
                self.assertIn(b"connect-src 'none'", job.data)
        job = Job('/not-allowlisted')
        self.pane._handler.requestStarted(job)
        self.assertIsNotNone(job.denied)
        self.assertIsNone(job.data)

    def test_interceptor_blocks_external_resources(self):
        class Request:
            blocked = None

            def requestUrl(self):
                return QUrl('https://example.invalid/steal')

            def block(self, blocked):
                self.blocked = blocked
        request = Request()
        self.pane._interceptor.interceptRequest(request)
        self.assertTrue(request.blocked)

    def test_cleanup_explicit_reconnect_limits_and_password_serialization(self):
        self.controller.reconnect(0)
        self.assertEqual(len(self.controller.panes), 1)
        self.pane.disconnectSession()
        self.controller.reconnect(0)
        self.assertIs(self.controller.panes[0], self.pane)
        self.pane.session.cleaned = True
        self.controller.reconnect(0)
        self.assertIsNot(self.controller.panes[0], self.pane)
        self.assertEqual(self.controller.panes[0].session.starts, 1)
        self.controller.connectDevice('Password', 'local', PASSWORD)
        count = len(self.controller.panes)
        self.controller.connectDevice('Other', 'tailscale', PASSWORD)
        self.assertEqual(len(self.controller.panes), count)
        self.controller.connectDevice('Three', 'local', KEY)
        self.controller.connectDevice('Four', 'local', KEY)
        self.controller.connectDevice('Five', 'local', KEY)
        self.assertEqual(len(self.controller.panes), 4)
        self.controller.close()
        self.assertTrue(all(p.session.closed for p in self.controller.panes))
        self.assertFalse(self.controller.timer.isActive())

    def test_theme_retains_session_no_auto_start_and_reload_revokes(self):
        old = self.pane.session
        commands = []
        self.proxy.command.connect(lambda *args: commands.append(args))
        self.controller.set_theme('Dark')
        self.assertEqual(commands[-1][1:], ('theme', 'Dark'))
        self.controller.set_theme('Light')
        self.assertIs(self.pane.session, old)
        self.assertEqual(old.starts, 1)
        self.proxy.ready(self.pane.token)
        self.assertTrue(self.pane.revoked)

    def test_input_overflow_and_renderer_crash_fail_closed(self):
        self.pane.session.accept = False
        self.proxy.input(self.pane.token, 'YQ==')
        self.assertTrue(self.pane.revoked)
        self.assertIn('refused', self.pane.notice)
        self.pane.rendererFailed()
        self.assertTrue(self.pane.session.closed)

    def test_manifest_exact_files_hashes_and_local_wrapper_policy(self):
        manifest = json.loads((terminal.ASSETS / 'ASSET-MANIFEST.json').read_text())
        for entry in manifest['files']:
            data = (terminal.ASSETS / entry['path']).read_bytes()
            self.assertEqual(hashlib.sha256(data).hexdigest(), entry['sha256'])
        js = (terminal.ASSETS / 'terminal.js').read_text()
        for required in ('registerOscHandler(52', 'term.write(bytes,', 'term.paste(value)', 'new TextEncoder()', 'scrollback: 5000'):
            self.assertIn(required, js)
        self.assertNotIn('innerHTML', js)
        self.assertNotIn('eval(', js)
        self.assertNotIn('fetch(', js)


class Sink(QObject):
    def __init__(self):
        super().__init__()
        self.value = None

    @Slot(str)
    def result(self, value):
        self.value = json.loads(value)


@unittest.skipUnless(REAL, 'Actual WebEngine requires explicit isolated coordinator renderer run')
class ActualRenderer(unittest.TestCase):
    def setUp(self):
        self.window = None
        self.engine = None
        self.controller = terminal.TerminalController(None, available=True, session_factory=factory)
        self.addCleanup(self.cleanup)
        self.engine = QQmlApplicationEngine()
        self.sink = Sink()
        self.engine.rootContext().setContextProperty('testSink', self.sink)
        self.engine.rootContext().setContextProperty('testController', self.controller)
        self.warnings = []
        self.engine.warnings.connect(lambda values: self.warnings.extend(v.toString() for v in values))
        qml = '''import QtQuick; import QtQuick.Controls
import "QML_PATH"
ApplicationWindow { visible: true; width: 900; height: 700
Terminal { anchors.fill: parent; controller: testController; names: ["Synthetic", "Second"]
shell: ({bg:"#f3f6fb",ink:"#17283f",muted:"#5c6e85",surface:"white",line:"gray",tint:"#eaf2ff",accent:"blue",dark:false}) }
}'''.replace('QML_PATH', Path(__file__).with_name('qml').resolve().as_uri())
        self.engine.loadData(qml.encode(), QUrl.fromLocalFile(str(Path(__file__).resolve())))
        self.assertTrue(self.engine.rootObjects(), self.warnings)
        self.window = self.engine.rootObjects()[0]
        self.controller.connectDevice('Synthetic', 'local', KEY)
        self.pane = self.controller.panes[0]
        self.until(lambda: self.pane.ready or self.pane.revoked)
        self.assertFalse(self.pane.revoked, self.pane.notice)
        self.web = self.find_visual(self.window.contentItem(), 'terminalWebView')
        self.assertIsNotNone(self.web)

    def find_visual(self, obj, name):
        if obj.objectName() == name:
            return obj
        for child in obj.childItems() if hasattr(obj, 'childItems') else obj.children():
            found = self.find_visual(child, name)
            if found is not None:
                return found
        return None

    def cleanup(self):
        self.controller.close()
        if self.window is not None:
            self.window.close()
        if self.engine is not None:
            self.engine.deleteLater()
        QTest.qWait(50)

    def until(self, predicate, seconds=10):
        end = time.monotonic() + seconds
        while not predicate() and time.monotonic() < end:
            QTest.qWait(20)
        self.assertTrue(predicate(), self.warnings)

    def js(self, script):
        self.sink.value = None
        expression = QQmlExpression(QQmlEngine.contextForObject(self.web), self.web,
                                   'runJavaScript(' + json.dumps(script) + ', function(value) {testSink.result(JSON.stringify(value))})')
        expression.evaluate()
        self.assertFalse(expression.hasError(), expression.error().toString())
        self.until(lambda: self.sink.value is not None)
        return self.sink.value

    def write(self, data, sequence):
        self.pane.session.frames.append(Output(sequence, data))
        self.until(lambda: sequence in self.pane.session.acks)

    def test_manager_handoff_retains_selection_without_connecting(self):
        import tempfile
        from device_registry import Registry
        from qt_dashboard import ManagerBridge, load_window
        with tempfile.TemporaryDirectory(prefix='cloudstick-setup-handoff-') as directory:
            bridge = ManagerBridge(Registry(Path(directory) / 'registry'), system_theme_resolver=lambda: 'Light')
            bridge.names, bridge.selection = ['Synthetic', 'Second'], ['Second']
            bridge.authentication = PASSWORD
            controller = terminal.TerminalController(None, available=True, session_factory=factory)
            engine = QQmlApplicationEngine()
            window = None
            try:
                with patch('subprocess.run', side_effect=AssertionError('Navigation must not run a command')):
                    window = load_window(engine, bridge, terminal_controller=controller)
                    self.assertIsNotNone(window)
                    expression = QQmlExpression(QQmlEngine.contextForObject(window), window, 'openAccountSetup()')
                    expression.evaluate()
                    self.assertFalse(expression.hasError(), expression.error().toString())
                    self.until(lambda: window.property('selectedPage') == 'Account setup')
                self.assertTrue(self.find_visual(window.contentItem(), 'setupCloudBackup').isVisible())
                self.assertEqual(bridge.name(), 'Second')
                self.assertEqual(bridge.authentication, PASSWORD)
                self.assertIsNone(bridge.accounts.session)
                self.assertEqual(len(controller.panes), 0)
            finally:
                bridge.close()
                controller.close()
                if window is not None:
                    window.close()
                engine.deleteLater()
                QTest.qWait(50)

    def test_setup_handoff_requires_known_target_and_explicit_frozen_consent(self):
        workspace = self.find_visual(self.window.contentItem(), 'terminalWorkspace')
        self.pane.session.cleaned = True  # Fixture confirms child cleanup before removal.
        self.controller.closeTab(0)
        before = len(self.controller.panes)
        self.assertEqual(before, 0)
        def open_setup(name):
            expression = QQmlExpression(QQmlEngine.contextForObject(workspace), workspace,
                                       'openSetup(' + json.dumps(name) + ', ' + json.dumps(PASSWORD) + ')')
            expression.evaluate()
            self.assertFalse(expression.hasError(), expression.error().toString())
        open_setup('Unknown')
        button = self.find_visual(self.window.contentItem(), 'terminalFilenSignIn')
        self.assertFalse(button.isEnabled())
        self.assertEqual(workspace.property('authentication'), PASSWORD)
        self.assertEqual(len(self.controller.panes), before)
        capture = os.environ.get('CLOUDSTICK_SETUP_CAPTURE_DIR')
        for width, height in ((1280, 860), (720, 600)):
            self.window.resize(width, height)
            QTest.qWait(80)
            self.assertTrue(self.find_visual(self.window.contentItem(), 'accountSetupGuide').isVisible())
            for object_name in ('terminalDevice', 'terminalFilenSignIn', 'terminalFilenBackup'):
                item = self.find_visual(self.window.contentItem(), object_name)
                point = item.mapToItem(self.window.contentItem(), 0, 0)
                self.assertGreaterEqual(point.y(), 0)
                self.assertLessEqual(point.y() + item.height(), height)
            if capture:
                directory = Path(capture)
                directory.mkdir(parents=True, exist_ok=True)
                self.assertTrue(self.window.grabWindow().save(str(directory / ('accounts-' + str(width) + '.png'))))
        open_setup('Second')
        self.assertTrue(button.isEnabled())
        button.clicked.emit()
        dialog = self.window.findChild(QObject, 'filenSignInConsent')
        self.until(lambda: dialog.property('visible'))
        self.assertEqual(dialog.property('device'), 'Second')
        open_setup('Synthetic')
        self.assertEqual(dialog.property('device'), 'Second')
        dialog.accept()
        self.assertEqual(len(self.controller.panes), before + 1)
        self.assertEqual(self.controller.panes[-1].session.context.name, 'Second')
        self.assertEqual(self.controller.panes[-1].session.sent, [])
        self.assertEqual(self.warnings, [])

    def test_graphical_tailscale_dispatches_password_consent_and_browser_without_terminal(self):
        from account_events import event

        workspace = self.find_visual(self.window.contentItem(), 'terminalWorkspace')
        expression = QQmlExpression(QQmlEngine.contextForObject(workspace), workspace,
                                   'openSetup("Synthetic", "SSH key")')
        expression.evaluate()
        self.find_visual(self.window.contentItem(), 'terminalTailscaleSignIn').clicked.emit()
        self.window.findChild(QObject, 'filenSignInConsent').accept()
        pane = self.controller.panes[-1]
        self.assertEqual(pane.session.context.purpose, 'tailscale-graphical')
        renderer = Mock()
        pane.nativeProxy.frame.connect(renderer)
        pane.session.frames.append(Output(1, event('administrator', 'a' * 32)))
        self.until(lambda: pane.state['accountPhase'] == 'administrator')
        field = self.find_visual(self.window.contentItem(), 'piAdministratorPassword')
        field.setProperty('text', 'disposable-fixture-password')
        self.find_visual(self.window.contentItem(), 'submitPiAdministrator').clicked.emit()
        self.assertEqual(field.property('text'), '')
        self.assertEqual(pane.session.sent, [b'a' * 32 + b' disposable-fixture-password\n'])
        confirm = self.find_visual(self.window.contentItem(), 'confirmGraphicalTailscale')
        self.assertFalse(confirm.isVisible())
        pane.session.frames.append(Output(2, event('confirm-connect', 'b' * 32)))
        self.until(lambda: confirm.isVisible())
        confirm.clicked.emit()
        confirm.clicked.emit()
        self.assertEqual(pane.session.sent[-1], b'b' * 32 + b' approve\n')
        self.assertEqual(len(pane.session.sent), 2)
        pane.session.frames.append(Output(3, event('browser', 'https://login.tailscale.com/a/SyntheticToken123')))
        browser_button = self.find_visual(self.window.contentItem(), 'openTailscaleBrowser')
        with patch.object(terminal, 'QDesktopServices') as browser:
            browser.openUrl.return_value = True
            self.until(lambda: browser_button.isVisible())
            browser.openUrl.assert_not_called()
            browser_button.clicked.emit()
            browser.openUrl.assert_called_once()
            self.assertFalse(browser_button.isVisible())
        renderer.assert_not_called()
        self.assertEqual(self.warnings, [])

    def test_public_graphical_confirmation_displays_exact_origin_and_remains_separate(self):
        from account_events import event

        workspace = self.find_visual(self.window.contentItem(), 'terminalWorkspace')
        expression = QQmlExpression(QQmlEngine.contextForObject(workspace), workspace,
                                   'openSetup("Synthetic", "SSH key")')
        expression.evaluate()
        self.find_visual(self.window.contentItem(), 'terminalPublicWebsite').clicked.emit()
        self.window.findChild(QObject, 'filenSignInConsent').accept()
        pane = self.controller.panes[-1]
        self.assertEqual(pane.session.context.purpose, 'public-graphical')
        origin = 'https://synthetic.example.ts.net'
        pane.session.frames.append(Output(1, event('confirm-public', 'c' * 32 + ' ' + origin)))
        button = self.find_visual(self.window.contentItem(), 'confirmGraphicalPublication')
        self.until(lambda: button.isVisible())
        self.assertEqual(pane.state['approvalSubject'], origin)
        self.assertEqual(pane.session.sent, [])
        pane.approveGraphicalConnection()
        self.assertEqual(pane.session.sent, [])
        button.clicked.emit()
        self.assertEqual(pane.session.sent, [b'c' * 32 + b' approve\n'])
        self.assertFalse(button.isVisible())
        self.assertEqual(self.warnings, [])

    def test_filen_dialog_requires_consent_and_keeps_selected_target(self):
        button = self.find_visual(self.window.contentItem(), 'terminalFilenSignIn')
        self.assertIsNotNone(button)
        before = len(self.controller.panes)
        button.clicked.emit()
        dialog = self.window.findChild(QObject, 'filenSignInConsent')
        self.until(lambda: dialog.property('visible'))
        self.assertEqual(len(self.controller.panes), before)
        target = dialog.property('device')
        self.assertTrue(target)
        dialog.reject()
        self.assertEqual(len(self.controller.panes), before)
        button.clicked.emit()
        self.until(lambda: dialog.property('visible'))
        dialog.accept()
        self.assertEqual(len(self.controller.panes), before + 1)
        self.assertEqual(self.controller.panes[-1].session.context.name, target)
        self.assertEqual(self.controller.panes[-1].session.sent, [])
        self.assertEqual(self.warnings, [])

    def test_filen_backup_dialog_can_cancel_without_upload_action(self):
        button = self.find_visual(self.window.contentItem(), 'terminalFilenBackup')
        self.assertIsNotNone(button)
        before = len(self.controller.panes)
        button.clicked.emit()
        dialog = self.window.findChild(QObject, 'filenSignInConsent')
        self.until(lambda: dialog.property('visible'))
        self.assertTrue(dialog.property('backup'))
        self.assertIn('Enable Filen backup', dialog.property('title'))
        self.assertEqual(len(self.controller.panes), before)
        capture = os.environ.get('CLOUDSTICK_SYNTHETIC_FILEN_CAPTURE')
        if capture:
            QTest.qWait(100)
            self.assertTrue(self.window.grabWindow().save(capture))
        dialog.reject()
        self.assertEqual(len(self.controller.panes), before)
        self.assertEqual(self.warnings, [])

    def test_account_actions_are_visible_only_in_account_setup(self):
        workspace = self.find_visual(self.window.contentItem(), 'terminalWorkspace')
        auth = self.find_visual(self.window.contentItem(), 'terminalAuthentication')
        controls = [self.find_visual(self.window.contentItem(), name) for name in (
            'terminalTailscaleSignIn', 'terminalFilenSignIn', 'terminalPublicWebsite',
        )]
        self.assertTrue(auth.isVisible())
        self.assertTrue(all(not item.isVisible() for item in controls))
        setup = QQmlExpression(QQmlEngine.contextForObject(workspace), workspace,
                               'openSetup("Synthetic", "SSH key", "local")')
        setup.evaluate()
        self.assertFalse(setup.hasError(), setup.error().toString())
        QTest.qWait(70)
        self.assertTrue(all(item.isVisible() for item in controls))
        self.assertFalse(auth.isVisible())
        self.find_visual(self.window.contentItem(), 'accountConnectionDetails').clicked.emit()
        self.assertTrue(auth.isVisible())
        self.assertEqual(len(self.controller.panes), 1)

    def test_new_account_actions_freeze_target_and_do_nothing_until_consent(self):
        for name, kind, purpose in [('terminalTailscaleSignIn', 'tailscale', 'tailscale-signin'),
                                    ('terminalFilenFolder', 'folder', 'filen-folder'),
                                    ('terminalPublicWebsite', 'public', 'public-website')]:
            with self.subTest(kind=kind):
                button = self.find_visual(self.window.contentItem(), name)
                before = len(self.controller.panes)
                button.clicked.emit()
                dialog = self.window.findChild(QObject, 'filenSignInConsent')
                self.until(lambda: dialog.property('visible'))
                self.assertEqual(dialog.property('kind'), kind)
                self.assertEqual(len(self.controller.panes), before)
                target = dialog.property('device')
                dialog.reject()
                self.assertEqual(len(self.controller.panes), before)
                button.clicked.emit()
                self.until(lambda: dialog.property('visible'))
                dialog.accept()
                self.assertEqual(len(self.controller.panes), before + 1)
                self.assertEqual(self.controller.panes[-1].session.context.name, target)
                self.assertEqual(self.controller.panes[-1].session.context.purpose, purpose)
                self.assertEqual(self.controller.panes[-1].session.sent, [])
                self.controller.panes[-1].session.cleaned = True
                self.controller.poll()
        self.assertEqual(self.warnings, [])

    def test_real_output_unicode_alt_screen_escapes_osc52_and_private_channel(self):
        APP.clipboard().setText('sentinel')
        self.write('hello é漢🙂\r\n'.encode(), 1)
        self.write(b'<img src="https://example.invalid/steal" onerror="window.pwned=1">\r\n', 2)
        self.write(b'\x1b]52;c;YXR0YWNr\x07\x1b]8;;https://example.invalid\x07link\x1b]8;;\x07', 3)
        self.assertFalse(self.js('Boolean(window.pwned || document.querySelector("img"))'))
        self.assertEqual(APP.clipboard().text(), 'sentinel')
        self.assertIn('hello', self.js('document.body.textContent'))
        self.write(b'\x1b[?1049hALTERNATE', 4)
        self.assertIn('ALTERNATE', self.js('document.body.textContent'))
        self.write(b'\x1b[?1049l', 5)
        self.assertIn('hello', self.js('document.body.textContent'))
        self.assertEqual(set(self.pane._channel.registeredObjects()), {'terminal'})
        self.assertTrue(self.pane._profile.isOffTheRecord())

    def test_real_input_unicode_bracketed_paste_interrupt_and_selection_copy(self):
        self.write(b'hello selection\r\n\x1b[?2004h', 1)
        self.window.requestActivate()
        self.assertTrue(QTest.qWaitForWindowActive(self.window, 2000))
        self.web.forceActiveFocus()
        self.until(lambda: self.web.hasActiveFocus(), seconds=2)
        self.js('document.querySelector("textarea").focus(); true')
        self.assertTrue(self.js('document.hasFocus() && document.activeElement === document.querySelector("textarea")'))
        QTest.keyClick(self.window, Qt.Key_C, Qt.ControlModifier)
        self.until(lambda: b'\x03' in self.pane.session.sent)
        self.write(b'\x1b[?1h', 2)
        self.pane.touchKey('Up')
        self.until(lambda: b'\x1bOA' in self.pane.session.sent)
        APP.clipboard().setText('é漢🙂')
        self.pane.paste()
        expected = b'\x1b[200~' + 'é漢🙂'.encode() + b'\x1b[201~'
        self.until(lambda: expected in self.pane.session.sent)
        rect = self.js('''(() => {
            const r = document.querySelector('.xterm-rows > div').getBoundingClientRect();
            const cell = document.querySelector('.xterm-rows span').getBoundingClientRect();
            return {x:r.x, y:r.y, h:r.height, cell:cell.width / 15};
        })()''')
        origin = self.web.mapToScene(self.web.boundingRect().topLeft())
        start = QPoint(int(origin.x() + rect['x'] + 1), int(origin.y() + rect['y'] + rect['h'] / 2))
        end = QPoint(start.x() + int(rect['cell'] * 5), start.y())
        QTest.mousePress(self.window, Qt.LeftButton, Qt.NoModifier, start)
        QTest.mouseMove(self.window, end, 30)
        QTest.mouseRelease(self.window, Qt.LeftButton, Qt.NoModifier, end)
        APP.clipboard().setText('sentinel')
        self.pane.copy()
        self.until(lambda: APP.clipboard().text() != 'sentinel')
        self.assertIn('hello', APP.clipboard().text())

    def test_real_external_resource_and_local_file_denial(self):
        self.js('''(() => {
            for (const src of ['http://127.0.0.1:9/blocked', 'file:///etc/passwd']) {
                const img = document.createElement('img'); img.src = src;
                document.body.appendChild(img);
            }
            return true;
        })()''')
        QTest.qWait(150)
        self.assertTrue(self.js('Array.from(document.images).every(i => i.complete && i.naturalWidth === 0)'))
        self.assertEqual(self.web.property('url').toString(), self.pane.url)

    def test_real_layout_resize_theme_two_session_stability_and_blocked_navigation(self):
        for width, height in ((1280, 860), (900, 700), (720, 900), (720, 600)):
            self.window.setWidth(width)
            self.window.setHeight(height)
            QTest.qWait(120)
            self.assertGreater(self.web.height(), 90)
            self.assertFalse(self.window.grabWindow().isNull())
        self.assertTrue(self.pane.session.sizes)
        old, token = self.web, self.pane.token
        self.controller.set_theme('Dark')
        self.controller.connectDevice('Second', 'tailscale', KEY)
        QTest.qWait(120)
        self.assertIs(self.find_visual(self.window.contentItem(), 'terminalWebView'), old)
        self.assertEqual(self.pane.token, token)
        self.assertFalse(self.pane.revoked)
        self.js('location.href="https://example.invalid/blocked"; true')
        QTest.qWait(100)
        self.assertEqual(self.web.property('url').toString(), self.pane.url)
        self.assertEqual(self.warnings, [])


if __name__ == '__main__':
    unittest.main()
