"""Opt-in production Manager + xterm + OpenSSH qualification, loopback only.

Run in the approved Qt Python under authenticated Xvfb with a disposable HOME:
CLOUDSTICK_REAL_TERMINAL_QT=1 QT_QUICK_BACKEND=software
QTWEBENGINE_CHROMIUM_FLAGS=--disable-gpu python -B -m unittest discover
-s installer/manager -p test_qt_terminal_e2e.py -v

No product test API, user registry/agent, installation or external device access.
The shared harness also supports capture_manager_terminal.py. Missing capability
is an explicit skip, never renderer acceptance. Product failures remain failures.
"""
import base64
import contextlib
import importlib.util
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

# Test-only reuse of existing system packages; never alter the runtime install.
if importlib.util.find_spec('paramiko') is None:
    sys.path.append('/usr/lib/python3/dist-packages')

try:
    import qt_terminal
    import ssh_auth
    from device_registry import Registry, fingerprint
    from PySide6.QtCore import QCoreApplication, QEvent, QObject, QPoint, Qt, Slot
    from PySide6.QtGui import QFont, QGuiApplication, QKeyEvent
    from PySide6.QtQml import QQmlApplicationEngine, QQmlEngine, QQmlExpression
    from PySide6.QtQuickControls2 import QQuickStyle
    from PySide6.QtTest import QTest
    from qt_dashboard import ManagerBridge, load_window
    from shiboken6 import delete
    from ssh_connection import Device
    from terminal_app_fixture import ShellFixture
    from terminal_session import TerminalSession
    from terminal_test_fixture import (
        DisposableAgent,
        SSHFixture,
        generated_key,
        paramiko,
    )
    QT_AVAILABLE = True
except ImportError:
    QT_AVAILABLE = False

REAL = os.environ.get('CLOUDSTICK_REAL_TERMINAL_QT') == '1'
APP = None
SIZES = ((1280, 860), (900, 700), (720, 900), (720, 600))
BADGE = 'SYNTHETIC LOCAL SSH TEST'


def require_capability():
    """Check capability before starting Qt or any owned process; no fallback."""
    if not REAL:
        raise unittest.SkipTest('Set CLOUDSTICK_REAL_TERMINAL_QT=1 for actual Qt+SSH')
    if not QT_AVAILABLE or paramiko is None:
        raise unittest.SkipTest('Approved Qt runtime or existing system Paramiko unavailable')
    if os.geteuid() == 0:
        raise unittest.SkipTest('Actual Qt+SSH requires an ordinary user')
    if not os.environ.get('DISPLAY') or os.environ.get('QT_QPA_PLATFORM') == 'offscreen':
        raise unittest.SkipTest('Authenticated X11/Xvfb display required; offscreen is not acceptance')
    if not qt_terminal.renderer_environment_safe():
        raise RuntimeError('Unapproved WebEngine flags; sandbox/debug bypass refused')
    try:
        with socket.socket() as listener:
            listener.bind(('127.0.0.1', 0))
    except OSError as error:
        raise unittest.SkipTest('Loopback socket capability denied: ' + type(error).__name__) from None
    for executable in ('/usr/bin/ssh', '/usr/bin/ssh-agent', '/usr/bin/ssh-add',
                       '/usr/bin/setsid', '/usr/bin/bash', '/usr/bin/less'):
        if not os.access(executable, os.X_OK):
            raise unittest.SkipTest('Existing SSH/Bash/less fixture executable unavailable')


def application():
    global APP
    if APP is None:
        if not qt_terminal.prepare_renderer():
            raise RuntimeError('prepare_renderer must precede QGuiApplication')
        QQuickStyle.setStyle('Basic')
        APP = QGuiApplication([sys.argv[0]])
        APP.setFont(QFont('DejaVu Sans', 10))
        APP.setQuitOnLastWindowClosed(False)
    return APP


def until(predicate, seconds=10, detail='Bounded Qt condition did not complete'):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if predicate():
            return
        QTest.qWait(20)
    raise AssertionError(detail)


def visual_items(item):
    yield item
    if item.objectName() == 'terminalWebView':
        return
    for child in item.childItems():
        yield from visual_items(child)


if QT_AVAILABLE:
    class ResultSink(QObject):
        value = None

        @Slot(str)
        def result(self, value):
            self.value = json.loads(value)


    class ObservedRegistry(Registry):
        """Observe only this fixture's trust lifetime; keep production trust code."""
        def inspect_with_endpoint(self, name, probe, endpoint=None):
            def observe(device, known_hosts=None):
                self.trust_paths.append(Path(known_hosts))
                return probe(device, known_hosts=known_hosts)
            return super().inspect_with_endpoint(name, observe, endpoint=endpoint)


class ManagerFixture:
    """Own all synthetic resources; view destruction precedes profile destruction."""
    def __init__(self, kinds=('echo',), *, mismatch=False, theme='Light'):
        self.kinds, self.mismatch, self.theme = kinds, mismatch, theme
        self.stack = contextlib.ExitStack()
        self.engine = self.window = self.bridge = self.controller = None
        self.fixtures, self.agents, self.created, self.warnings = [], {}, [], []
        self.trust_paths = []

    def __enter__(self):
        try:
            self.app = application()
            self.directory = Path(self.stack.enter_context(
                tempfile.TemporaryDirectory(prefix='qt-terminal-e2e-')))
            self.directory.chmod(0o700)
            self.registry = ObservedRegistry(self.directory / 'registry')
            self.registry.trust_paths = self.trust_paths
            for index, kind in enumerate(self.kinds):
                fixture = (ShellFixture(prompt=f'[synthetic-{index}]$ ')
                           if kind == 'bash' else SSHFixture())
                self.stack.callback(fixture.close)
                self.fixtures.append(fixture)
                name = f'Synthetic-{index + 1}'
                key = fixture.public
                if self.mismatch:
                    other, _ = generated_key()
                    key = other.get_name() + ' ' + other.get_base64()
                self.registry.enroll(name, Device('127.0.0.1', 'pi', fixture.port),
                                     key, fingerprint(key))
                directory = self.directory / name
                directory.mkdir(mode=0o700)
                agent = DisposableAgent(directory, fixture.client_private)
                self.stack.callback(agent.close)
                self.agents[name] = agent
            self.sentinel = subprocess.Popen(
                ['/usr/bin/sleep', '90'], env={'PATH': '/usr/bin:/bin'},
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            self.stack.callback(self.stop_sentinel)
            self.bridge = ManagerBridge(self.registry, system_theme_resolver=lambda: 'Light')
            self.bridge.setAppearance(self.theme)

            def create(routes, name, **kwargs):
                kwargs['agent_resolver'] = self.agents[name].resolve
                session = TerminalSession.create(routes, name, **kwargs)
                self.created.append(session)
                return session

            self.controller = qt_terminal.TerminalController(
                self.bridge.routes, available=True, session_factory=create, parent=self.bridge)
            self.engine = QQmlApplicationEngine()
            self.engine.warnings.connect(lambda items: self.warnings.extend(
                item.toString() for item in items))
            self.sink = ResultSink()
            self.engine.rootContext().setContextProperty('e2eSink', self.sink)
            self.window = load_window(self.engine, self.bridge, terminal_controller=self.controller)
            if self.window is None:
                raise AssertionError('Production Manager QML did not load')
            self.window.setWidth(1280)
            self.window.setHeight(860)
            self.window.setProperty('selectedPage', 'Terminal')
            until(lambda: self.find('terminalConnect') is not None,
                  detail='Actual Terminal controls unavailable')
            self.window.requestActivate()
            QTest.qWait(100)
            if self.created:
                raise AssertionError('Startup must not create SSH sessions')
            return self
        except BaseException:
            self.__exit__(*sys.exc_info())
            raise

    def stop_sentinel(self):
        if self.sentinel.poll() is None:
            self.sentinel.terminate()
        try:
            self.sentinel.wait(2)
        except subprocess.TimeoutExpired:
            self.sentinel.kill()
            self.sentinel.wait(2)

    def find(self, name):
        return next((item for item in visual_items(self.window.contentItem())
                     if item.objectName() == name), None)

    def click(self, item):
        if item is None or not item.isVisible() or not item.isEnabled():
            raise AssertionError('Required actual control is unavailable')
        point = item.mapToScene(item.boundingRect().center())
        QTest.mouseClick(self.window, Qt.LeftButton, Qt.NoModifier,
                         QPoint(round(point.x()), round(point.y())))

    def action(self, text):
        self.click(next((item for item in visual_items(self.window.contentItem())
                         if item.property('text') == text and item.isVisible()
                         and item.isEnabled()), None))

    @property
    def workspace(self):
        return self.find('terminalWorkspace')

    def connect(self, index=0, authentication=None, expect_shell=True):
        self.find('terminalDevice').setProperty('currentIndex', index)
        self.workspace.setProperty('authentication', authentication or ssh_auth.KEY)
        before = len(self.controller.panes)
        self.click(self.find('terminalConnect'))
        until(lambda: len(self.controller.panes) > before,
              detail='Actual Connect did not create a session')
        pane = self.controller.panes[-1]
        until(lambda: pane.ready or pane.revoked,
              detail='Real xterm/WebChannel did not become ready')
        if pane.revoked:
            raise AssertionError('Renderer revoked the actual session')
        if expect_shell:
            until(self.fixtures[index].shell.is_set, detail='Actual SSH shell did not open')
            marker = f'[synthetic-{index}]$ ' if self.kinds[index] == 'bash' else 'READY'
            self.wait_text(marker)
        return pane

    @property
    def web(self):
        return next((item for item in visual_items(self.window.contentItem())
                     if item.objectName() == 'terminalWebView' and item.isVisible()), None)

    def js(self, script):
        """Read DOM/focus only; no injected output, transport or global xterm hook."""
        self.sink.value = None
        web = self.web
        if web is None:
            raise AssertionError('Actual visible WebEngineView unavailable')
        expression = QQmlExpression(QQmlEngine.contextForObject(web), web,
            'runJavaScript(' + json.dumps(script) +
            ', function(value) {e2eSink.result(JSON.stringify(value))})')
        expression.evaluate()
        if expression.hasError():
            raise AssertionError('Actual WebEngine DOM evaluation failed')
        until(lambda: self.sink.value is not None)
        return self.sink.value

    def text(self):
        return self.js('document.body.textContent')

    def wait_text(self, text):
        until(lambda: text in self.text(), detail='Expected synthetic output absent from real xterm')

    def focus(self):
        self.web.forceActiveFocus()
        self.js('document.querySelector("textarea").focus(); true')

    def type(self, text):
        self.focus()
        # QTest.keyClicks supports QWidget only; Manager uses a QQuickWindow.
        for character in text:
            for kind in (QEvent.KeyPress, QEvent.KeyRelease):
                event = QKeyEvent(kind, ord(character.upper()), Qt.NoModifier, character)
                QCoreApplication.sendEvent(self.window, event)
            QTest.qWait(2)

    def key(self, key, modifiers=None):
        self.focus()
        QTest.keyClick(self.window, key, modifiers or Qt.NoModifier)

    def disconnect(self):
        self.action('Disconnect')
        until(lambda: all(session.wait(0) for session in self.created),
              detail='Owned SSH/helper cleanup did not finish')
        count = len(self.created)
        QTest.qWait(150)
        if len(self.created) != count:
            raise AssertionError('Unexpected automatic reconnect')

    def __exit__(self, *exc):
        try:
            if self.bridge is not None:
                self.bridge.close()
            for session in self.created:
                session.close()
            until(lambda: all(session.wait(0) for session in self.created),
                  detail='Owned SSH cleanup exceeded bound')
            if self.window is not None:
                self.window.close()
            # Keep bridge/controller/profiles alive until QML views are destroyed.
            if self.engine is not None:
                delete(self.engine)
                self.engine = None
                QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
                QTest.qWait(50)
            if self.controller is not None and any(p.view_alive for p in self.controller.panes):
                raise AssertionError('Product renderer/profile destruction blocker (existing 2/2)')
            if any(path.exists() for path in self.trust_paths):
                raise AssertionError('Production temporary trust outlived session cleanup')
            if hasattr(self, 'sentinel') and self.sentinel.poll() is not None:
                raise AssertionError('Unrelated owned sentinel was killed by session cleanup')
            for fixture in self.fixtures:
                if any(request in fixture.requests for request in
                       ('exec', 'forward', 'agent', 'x11', 'subsystem', 'direct-tcpip')):
                    raise AssertionError('Unexpected exec/forward request')
            if self.warnings:
                raise AssertionError('Production QML emitted diagnostics; inspect locally')
        finally:
            try:
                if self.bridge is not None and self.engine is None:
                    delete(self.bridge)
                    self.bridge = None
            finally:
                self.stack.close()


def automated_prompt(directory, action):
    """Wrap the real masked dialog; owned-parent/cancel/validation stay real."""
    marker = directory / 'prompt-receipt.json'
    helper = directory / 'synthetic-askpass'
    value = 'fixture-only' if action == 'accept' else 'synthetic-wrong'
    body = (
        '#!/usr/bin/python3 -I\n'
        'import json, os, sys\nfrom pathlib import Path\n'
        f'sys.path.insert(0, {str(Path(__file__).resolve().parent)!r})\n'
        'import ssh_askpass as product\n'
        'original = product.PasswordDialog.__init__\n'
        'def automated(self, *args, **kwargs):\n'
        ' original(self, *args, **kwargs)\n'
        ' receipt = {"masked": bool(self.entry.cget("show")), "pid": os.getpid(),\n'
        '  "dark": bool(kwargs.get("dark", args[1] if len(args) > 1 else False)),\n'
        '  "purpose": os.environ.get("CLOUDSTICK_ASKPASS_PURPOSE")}\n'
        f' Path({str(marker)!r}).write_text(json.dumps(receipt))\n'
    )
    if action == 'cancel':
        body += ' self.root.after(150, self.cancel)\n'
    else:
        body += f' self.root.after(150, lambda: (self.entry.insert(0, {value!r}), self.submit()))\n'
    body += ('product.PasswordDialog.__init__ = automated\n'
             'raise SystemExit(product.main())\n')
    helper.write_text(body)
    helper.chmod(0o700)
    return helper, marker


@unittest.skipUnless(REAL, 'Actual Qt+SSH requires CLOUDSTICK_REAL_TERMINAL_QT=1')
class ActualManagerSSH(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        require_capability()
        application()

    def test_key_keyboard_unicode_paste_and_explicit_disconnect(self):
        with ManagerFixture() as rig:
            pane = rig.connect()
            rig.type('keyboard-148B')
            until(lambda: b'keyboard-148B' in rig.fixtures[0].received)
            rig.wait_text('keyboard-148B')
            # Observe actual frame consumption; an arbitrary sleep can paste
            # before the remote mode-change bytes have reached xterm's parser.
            mode_bytes = bytearray()
            mode_sequence = [None]

            def observed_frame(_token, sequence, encoded):
                mode_bytes.extend(base64.b64decode(encoded))
                if b'\x1b[?2004h' in mode_bytes:
                    mode_sequence[0] = sequence

            pane._proxy.frame.connect(observed_frame)
            try:
                rig.action('Esc')
                rig.type('[?2004h')
                until(lambda: mode_sequence[0] is not None)
                until(lambda: pane.session.output() is None or
                      pane.session.output().sequence > mode_sequence[0],
                      detail='Actual renderer did not consume the remote paste mode')
            finally:
                pane._proxy.frame.disconnect(observed_frame)
            rig.app.clipboard().setText('é漢🙂')
            rig.action('Paste')
            expected = b'\x1b[200~' + 'é漢🙂'.encode() + b'\x1b[201~'
            until(lambda: expected in rig.fixtures[0].received,
                  detail='Real xterm did not bracket Unicode paste over SSH')
            rig.wait_text('é漢🙂')
            self.assertEqual(pane.state['evidence'], 'unconfirmed')
            rig.disconnect()
            self.assertTrue(pane.revoked)
            self.assertEqual(rig.fixtures[0].requests.count('connection'), 1)
            self.assertTrue(rig.trust_paths)

    def test_real_bash_stty_resize_and_less(self):
        with ManagerFixture(('bash',)) as rig:
            rig.connect()
            fixture = rig.fixtures[0]
            previous = len(fixture.windows)
            rig.window.setWidth(1180)
            until(lambda: len(fixture.windows) > previous)
            for width, height in SIZES:
                previous = len(fixture.windows)
                rig.window.setWidth(width)
                rig.window.setHeight(height)
                until(lambda previous=previous: len(fixture.windows) > previous,
                      detail='Real xterm resize did not reach SSH PTY')
                columns, rows = fixture.windows[-1]
                rig.type("printf '\\nSIZE:'; stty size")
                rig.key(Qt.Key_Return)
                rig.wait_text(f'SIZE:{rows} {columns}')
            rig.type('less many-lines.txt')
            rig.key(Qt.Key_Return)
            rig.wait_text('SYNTHETIC-PAGER-0000')
            rig.type('/SYNTHETIC-PAGER-0200')
            rig.key(Qt.Key_Return)
            rig.wait_text('SYNTHETIC-PAGER-0200')
            rig.type('q')
            rig.wait_text('[synthetic-0]$ ')
            rig.type("printf '\\nSHELL-%s\\n' RETURNED")
            rig.key(Qt.Key_Return)
            rig.wait_text('SHELL-RETURNED')
            rig.disconnect()

    def test_two_real_sessions_preserve_label_data_and_theme(self):
        with ManagerFixture(('echo', 'echo')) as rig:
            first = rig.connect(0)
            rig.type('FIRST-SESSION-ONLY')
            rig.wait_text('FIRST-SESSION-ONLY')
            first_web = rig.web
            second = rig.connect(1)
            rig.type('SECOND-SESSION-ONLY')
            rig.wait_text('SECOND-SESSION-ONLY')
            second_web = rig.web
            for theme in ('Dark', 'Light'):
                rig.bridge.setAppearance(theme)
                rig.bridge.selectDevice('Synthetic-1' if theme == 'Dark' else 'Synthetic-2')
                for index, pane, web, own, other in (
                    (0, first, first_web, 'FIRST-SESSION-ONLY', 'SECOND-SESSION-ONLY'),
                    (1, second, second_web, 'SECOND-SESSION-ONLY', 'FIRST-SESSION-ONLY'),
                ):
                    rig.workspace.setProperty('activeSession', index)
                    rig.wait_text(own)
                    self.assertNotIn(other, rig.text())
                    self.assertIs(rig.web, web)
                    self.assertEqual(pane.state['name'], f'Synthetic-{index + 1}')
                    self.assertIs(rig.workspace.property('current'), pane)
                    self.assertFalse(pane.revoked)
            self.assertEqual(len(rig.created), 2)
            for fixture in rig.fixtures:
                self.assertEqual(fixture.requests.count('connection'), 1)

    def password_case(self, action='accept', theme='Light', mismatch=False):
        with ManagerFixture(mismatch=mismatch, theme=theme) as rig:
            helper, marker = automated_prompt(rig.directory, action)
            with patch.object(ssh_auth, 'HELPER', helper):
                pane = rig.connect(authentication=ssh_auth.PASSWORD,
                                   expect_shell=action == 'accept' and not mismatch)
                if action == 'accept' and not mismatch:
                    rig.type('PASSWORD-SHELL-ECHO')
                    rig.wait_text('PASSWORD-SHELL-ECHO')
                    rig.disconnect()
                else:
                    until(lambda: pane.session.wait(0),
                          detail='Password failure/cancellation cleanup exceeded bound')
                QTest.qWait(100)
                self.assertEqual(len(rig.created), 1)
            fixture = rig.fixtures[0]
            if mismatch:
                self.assertFalse(marker.exists(), 'Host mismatch must precede ASKPASS')
                self.assertEqual(fixture.auths, [])
                self.assertNotIn('shell', fixture.requests)
                self.assertEqual(pane.session.status().state, 'error')
            else:
                self.assertTrue(marker.exists(), 'Actual product ASKPASS was not invoked')
                receipt = json.loads(marker.read_text())
                self.assertTrue(receipt['masked'])
                self.assertEqual(receipt['dark'], theme == 'Dark')
                self.assertEqual(receipt['purpose'], 'interactive-terminal')
                self.assertFalse(Path(f'/proc/{receipt["pid"]}').exists(),
                                 'Owned ASKPASS process survived session cleanup')
                self.assertEqual(fixture.auths, [] if action == 'cancel' else ['password'])
                if action != 'accept':
                    self.assertNotIn('shell', fixture.requests)
            self.assertEqual(pane.state['evidence'], 'unconfirmed')

    def test_actual_masked_password_light_and_dark(self):
        for theme in ('Light', 'Dark'):
            with self.subTest(theme=theme):
                self.password_case(theme=theme)

    def test_wrong_password_and_cancel_never_open_shell(self):
        for action in ('wrong', 'cancel'):
            with self.subTest(action=action):
                self.password_case(action)

    def test_host_key_mismatch_rejected_before_actual_prompt(self):
        self.password_case(mismatch=True)

    def test_multiline_paste_confirmation_cancel_in_both_themes(self):
        for theme in ('Light', 'Dark'):
            with self.subTest(theme=theme), ManagerFixture(theme=theme) as rig:
                pane = rig.connect()
                rig.window.setWidth(720)
                rig.window.setHeight(600)
                before = bytes(rig.fixtures[0].received)
                rig.app.clipboard().setText('SYNTHETIC-CANCEL-ONLY\n')
                rig.action('Paste')
                until(lambda: pane.state['pastePending'])
                rig.action('Cancel')
                until(lambda: not pane.state['pastePending'])
                self.assertEqual(bytes(rig.fixtures[0].received), before)
                self.assertFalse(pane.revoked)
                rig.disconnect()


if __name__ == '__main__':
    unittest.main()
