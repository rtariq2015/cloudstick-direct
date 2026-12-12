"""Explicit terminal workspace, independent of monitoring; no remote commands.

Only TerminalProxy is registered with each private WebChannel. Native controls own
identity, clipboard and lifecycle. The renderer receives bytes, never trusted UI.
"""
import base64
import binascii
import importlib.util
import sqlite3
import os
import re
import secrets
import shlex
import sys
from pathlib import Path

from PySide6.QtCore import (
    QAbstractListModel, QByteArray, QBuffer, QIODevice, QModelIndex, QObject,
    Property, Qt, QTimer, QUrl, Signal, Slot,
)
from PySide6.QtGui import QDesktopServices, QGuiApplication
from PySide6.QtWebChannel import QWebChannel
from PySide6.QtWebEngineCore import (
    QWebEngineUrlRequestInterceptor, QWebEngineUrlRequestJob,
    QWebEngineUrlScheme, QWebEngineUrlSchemeHandler,
)
from PySide6.QtWebEngineQuick import QQuickWebEngineProfile, QtWebEngineQuick

from device_integration import LOCAL_ERRORS, identity_context
from device_registry import fingerprint
from ssh_auth import CHOICES, PASSWORD
from terminal_session import CHUNK, GRAPHICAL_PURPOSES, TerminalSession

setup_modules = str(Path(__file__).resolve().parents[1] / 'setup')
if setup_modules not in sys.path:
    sys.path.insert(0, setup_modules)
from account_events import LINE_LIMIT, PREFIX, parse as parse_account_event

ASSETS = Path(__file__).with_name('terminal_assets')
ORIGIN = 'cloudstick-terminal://terminal'
TAILSCALE_LOGIN_LINE = re.compile(rb'https://login\.tailscale\.com/a/[A-Za-z0-9]{8,128}')
TAILSCALE_LOGIN_PROMPT = b'To authenticate, visit:'
FILES = {
    '/index.html': ('text/html', 'index.html'),
    '/terminal.js': ('application/javascript', 'terminal.js'),
    '/terminal.css': ('text/css', 'terminal.css'),
    '/vendor/xterm/xterm.js': ('application/javascript', 'vendor/xterm/xterm.js'),
    '/vendor/xterm/xterm.css': ('text/css', 'vendor/xterm/xterm.css'),
    '/vendor/addon-fit/addon-fit.js': ('application/javascript', 'vendor/addon-fit/addon-fit.js'),
    '/qwebchannel.js': ('application/javascript', None),
}
_PREPARED = False


def prepare_renderer():
    """Must be called before QGuiApplication; never weaken Chromium sandboxing."""
    global _PREPARED
    if _PREPARED:
        return True
    if QGuiApplication.instance() is not None:
        return False
    if not renderer_environment_safe():
        return False
    scheme = QWebEngineUrlScheme(b'cloudstick-terminal')
    scheme.setSyntax(QWebEngineUrlScheme.Syntax.Host)
    scheme.setFlags(QWebEngineUrlScheme.Flag.SecureScheme)
    QWebEngineUrlScheme.registerScheme(scheme)
    QtWebEngineQuick.initialize()
    _PREPARED = True
    return True


def renderer_environment_safe():
    try:
        flags = shlex.split(os.environ.get('QTWEBENGINE_CHROMIUM_FLAGS', ''))
    except ValueError:
        return False
    return (not os.environ.get('QTWEBENGINE_DISABLE_SANDBOX')
            and not os.environ.get('QTWEBENGINE_REMOTE_DEBUGGING')
            and all(flag == '--disable-gpu' for flag in flags))


def existing_agent_context():
    """Lazy native-only reuse of the existing readiness helper on explicit connect.

    No call at startup; no private path or identity count goes to QML/WebChannel.
    The transport invokes this again before spawn to revalidate frozen context.
    """
    path = Path(__file__).resolve().parents[2] / 'tools' / 'ssh_context.py'
    spec = importlib.util.spec_from_file_location('cloudstick_terminal_ssh_context', path)
    if spec is None or spec.loader is None:
        raise RuntimeError('Existing SSH context helper unavailable')
    module = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(module)
    except OSError:
        raise RuntimeError('Existing SSH context helper unavailable') from None
    try:
        if module.check_context().get('status') != 'ready':
            raise RuntimeError('Existing SSH context unavailable')
        return module.resolve_context()
    except (OSError, module.ContextError):
        raise RuntimeError('Existing SSH context unavailable') from None


def allowed_url(url):
    return (url.scheme() == 'cloudstick-terminal' and url.host() == 'terminal'
            and url.port() == -1 and not url.userInfo() and not url.hasQuery()
            and not url.hasFragment() and url.path() in FILES)


class AssetHandler(QWebEngineUrlSchemeHandler):
    def requestStarted(self, job):
        url = job.requestUrl()
        if job.requestMethod() != b'GET' or not allowed_url(url):
            job.fail(QWebEngineUrlRequestJob.Error.RequestDenied)
            return
        mime, relative = FILES[url.path()]
        # qwebchannel.js is Qt's compiled resource, not an arbitrary file path.
        if relative is None:
            from PySide6.QtCore import QFile
            resource = QFile(':/qtwebchannel/qwebchannel.js')
            if not resource.open(QIODevice.OpenModeFlag.ReadOnly):
                job.fail(QWebEngineUrlRequestJob.Error.UrlNotFound)
                return
            data = resource.readAll()
            resource.close()
        else:
            data = QByteArray((ASSETS / relative).read_bytes())
        buffer = QBuffer(job)
        buffer.setData(data)
        buffer.open(QIODevice.OpenModeFlag.ReadOnly)
        job.reply(mime.encode('ascii'), buffer)


class AssetInterceptor(QWebEngineUrlRequestInterceptor):
    def interceptRequest(self, info):
        info.block(not allowed_url(info.requestUrl()))


class TerminalProxy(QObject):
    """Only this narrow object is visible to one renderer; no session selector."""
    frame = Signal(str, int, str)
    command = Signal(str, str, str)

    def __init__(self, pane):
        super().__init__(pane)
        self._pane = pane

    @Property(str, constant=True)
    def generation(self):
        return self._pane.token

    @Slot(str)
    def ready(self, token):
        if self._pane.valid(token):
            if self._pane.ready:
                self._pane.fail('Unexpected renderer reload. Session disconnected.')
                return
            self._pane.ready = True
            self._pane.apply_theme()

    @Slot(str, str)
    def input(self, token, encoded):
        pane = self._pane
        if pane.graphical or not pane.valid(token) or len(encoded) > 4 * ((CHUNK + 2) // 3):
            return
        try:
            data = base64.b64decode(encoded, validate=True)
        except (ValueError, binascii.Error):
            return
        if not data or len(data) > CHUNK:
            return
        if not pane.session.send(data):
            pane.fail('Input queue refused data. Session closed to avoid lost keystrokes.')

    @Slot(str, int, int)
    def resize(self, token, cols, rows):
        if self._pane.valid(token) and 2 <= cols <= 1000 and 2 <= rows <= 1000:
            self._pane.session.resize(cols, rows)

    @Slot(str, int)
    def acknowledge(self, token, sequence):
        pane = self._pane
        if (pane.valid(token) and pane.inflight == sequence
                and pane.session.acknowledge(sequence)):
            pane.inflight = None

    @Slot(str, str, str)
    def copySelection(self, token, nonce, text):
        pane = self._pane
        if (pane.valid(token) and nonce and nonce == pane.copy_nonce
                and len(text.encode('utf-8')) <= 65536):
            pane.copy_nonce = ''
            QGuiApplication.clipboard().setText(text)


class TerminalPane(QObject):
    changed = Signal()

    def __init__(self, owner, session):
        super().__init__(owner)
        if not renderer_environment_safe():
            raise RuntimeError('Unapproved WebEngine runtime flags')
        self.owner, self.session = owner, session
        self.token = secrets.token_hex(24)
        self.revoked, self.ready, self.inflight = False, False, None
        self.copy_nonce, self.pending_paste = '', None
        self.notice = ''
        self.graphical_purpose = getattr(session.context, 'purpose', '')
        self.graphical = self.graphical_purpose in GRAPHICAL_PURPOSES
        self.approval_subject = ''
        self.account_phase = 'starting'
        self.account_challenge = ''
        self.account_stream = bytearray()
        self.skip_account_line = False
        self.account_sent_password = False
        self.browser_login = None
        self.browser_opened = False
        self.login_line = bytearray()
        self.skip_login_line = False
        self.expect_login_link = False
        self.cleanup_done = False
        self.view_alive, self.retiring = False, False
        self._proxy = TerminalProxy(self)
        self._channel = QWebChannel(self)
        self._channel.registerObject('terminal', self._proxy)
        self._profile = QQuickWebEngineProfile(self)
        self._profile.setOffTheRecord(True)
        self._handler = AssetHandler(self._profile)
        self._interceptor = AssetInterceptor(self._profile)
        self._profile.installUrlSchemeHandler(b'cloudstick-terminal', self._handler)
        self._profile.setUrlRequestInterceptor(self._interceptor)
        self._profile.downloadRequested.connect(lambda download: download.cancel())

    @Property(QObject, constant=True)
    def profile(self):
        return self._profile

    @Property(QObject, constant=True)
    def channel(self):
        return self._channel

    @Property(QObject, constant=True)
    def nativeProxy(self):
        # QML adapts this narrow proxy to QQmlWebChannel; never publish the pane.
        return self._proxy

    @Property(str, constant=True)
    def url(self):
        return ORIGIN + '/index.html'

    @Property('QVariantMap', notify=changed)
    def state(self):
        ctx, status = self.session.context, self.session.status()
        endpoint = ctx.endpoint
        return dict(name=ctx.name, route=ctx.mode, authentication=ctx.authentication,
                    identity=f'{endpoint.username}@{endpoint.host}:{endpoint.port}',
                    fingerprint=fingerprint(ctx.public_key),
                    status=status.state, evidence=status.authentication,
                    detail=self.notice or status.code or 'No authenticated-shell evidence.',
                    revoked=self.revoked, canReconnect=self.session.wait(0),
                    pastePending=self.pending_paste is not None,
                    guided=getattr(ctx, 'purpose', 'shell') != 'shell',
                    graphical=self.graphical, accountPhase=self.account_phase, approvalSubject=self.approval_subject,
                    browserOpened=self.browser_opened,
                    browserSignIn=self.browser_login is not None and not self.revoked
                    and status.state == 'unconfirmed')

    @Slot(QObject)
    def attachRenderer(self, view):
        # Native QML seam only; this object is never on the WebChannel.
        if not self.view_alive:
            self.view_alive = True
            view.destroyed.connect(self.rendererDestroyed)

    @Slot()
    def rendererDestroyed(self):
        self.view_alive = False
        self.disconnectSession()
        if self.retiring:
            self.deleteLater()

    def valid(self, token):
        return not self.revoked and secrets.compare_digest(self.token, token)

    def apply_theme(self):
        if self.ready and not self.revoked:
            self._proxy.command.emit(self.token, 'theme', self.owner.theme)

    def handle_account_event(self, line):
        if not line.startswith(PREFIX):
            return   # OpenSSH and sudo notices are never displayed or logged.
        code, value = parse_account_event(line)
        current = self.account_phase
        if code == 'administrator' and current == 'starting' and not self.account_sent_password:
            self.account_phase, self.account_challenge = 'administrator', value
        elif code == 'confirm-connect' and current == 'starting' and self.graphical_purpose == 'tailscale-graphical':
            self.account_phase, self.account_challenge = 'confirm', value
        elif code == 'confirm-public' and current == 'starting' and self.graphical_purpose == 'public-graphical':
            self.account_challenge, self.approval_subject = value.split(' ', 1)
            self.account_phase = 'confirm-public'
        elif code == 'browser' and current in ('connecting', 'browser') and self.graphical_purpose == 'tailscale-graphical':
            self.account_phase, self.browser_login = 'browser', value
            self.browser_opened = False
        elif code == 'helper-finished' and (
            (self.graphical_purpose == 'tailscale-graphical'
             and ((value == 'preserved' and current == 'starting')
                  or (value == 'connected' and current in ('connecting', 'browser'))))
            or (self.graphical_purpose == 'public-graphical'
                and value == 'public-configured' and current == 'publishing')
        ):
            self.account_phase = 'helper-finished'
            self.browser_login = None
        else:
            raise ValueError('Unexpected account event')
        self.changed.emit()

    def consume_account_output(self, data):
        for index, part in enumerate(data.split(b'\n')):
            if index:
                if not self.skip_account_line:
                    self.handle_account_event(bytes(self.account_stream).removesuffix(b'\r'))
                self.account_stream.clear()
                self.skip_account_line = False
            if not self.skip_account_line:
                if len(self.account_stream) + len(part) > LINE_LIMIT:
                    if bytes(self.account_stream + part).startswith(PREFIX):
                        raise ValueError('Oversized account event')
                    self.account_stream.clear()
                    self.skip_account_line = True
                else:
                    self.account_stream.extend(part)

    def send_account_reply(self, phase, reply, next_phase):
        if (not self.graphical or self.revoked or self.account_phase != phase
                or not self.account_challenge or self.session.wait(0)
                or getattr(self.owner, 'operation_guard', lambda: False)()):
            return False
        challenge = self.account_challenge.encode('ascii')
        self.account_challenge = ''
        self.account_phase = next_phase
        if not self.session.send(challenge + b' ' + reply + b'\n'):
            self.fail('Device input could not be delivered. Run diagnostics before you try again.')
            return False
        self.changed.emit()
        return True

    @Slot(str)
    def submitPiAdministrator(self, password):
        if self.account_phase != 'administrator':
            return
        try:
            value = password.encode('utf-8')
        except UnicodeEncodeError:
            value = b''
        if not 1 <= len(value) <= 256 or not password.isprintable():
            self.notice = 'Enter a Pi administrator password of up to 256 bytes.'
            self.changed.emit()
            return
        if self.send_account_reply('administrator', value, 'starting'):
            self.account_sent_password = True

    @Slot()
    def approveGraphicalConnection(self):
        self.send_account_reply('confirm', b'approve', 'connecting')

    @Slot()
    def approveGraphicalPublication(self):
        self.send_account_reply('confirm-public', b'approve', 'publishing')

    def poll_graphical(self, cleaned):
        frame = self.session.output()
        if frame is not None:
            try:
                if not self.revoked:
                    self.consume_account_output(frame.data)
            except (ValueError, UnicodeError):
                self.account_phase = 'review'
                self.fail('The device returned an unexpected prompt or rejected administrator authorization.')
            finally:
                self.session.acknowledge(frame.sequence)
        elif cleaned and self.account_phase not in ('finished', 'review'):
            status = self.session.status()
            self.account_phase = ('finished' if self.account_phase == 'helper-finished'
                                  and status.returncode == 0 and not status.output_incomplete else 'review')
            self.account_challenge = ''
            self.account_stream.clear()
            self.clear_browser_prompt()
            self.changed.emit()

    def observe_browser_prompt(self, data):
        if getattr(self.session.context, 'purpose', None) != 'tailscale-signin':
            return
        # Accept only a complete, bounded line following the upstream CLI's
        # browser prompt. Never open a URL or transmit input on receipt.
        for index, part in enumerate(data.split(b'\n')):
            if index:
                if not self.skip_login_line:
                    line = bytes(self.login_line).strip(b' \t\r')
                    if self.expect_login_link and TAILSCALE_LOGIN_LINE.fullmatch(line):
                        self.browser_login = line.decode('ascii')
                        self.browser_opened = False
                        self.expect_login_link = False
                        self.changed.emit()
                    elif line:
                        self.expect_login_link = line == TAILSCALE_LOGIN_PROMPT
                self.login_line.clear()
                self.skip_login_line = False
            if not self.skip_login_line:
                if len(self.login_line) + len(part) <= 256:
                    self.login_line.extend(part)
                else:
                    self.login_line.clear()
                    self.skip_login_line = True
                    self.expect_login_link = False

    @Slot()
    def openBrowserSignIn(self):
        guard = getattr(self.owner, 'operation_guard', lambda: False)
        if (guard() or not self.browser_login or self.revoked
                or self.session.status().state != 'unconfirmed' or self.session.wait(0)):
            return
        if QDesktopServices.openUrl(QUrl(self.browser_login)):
            self.browser_login = None
            self.browser_opened = True
            self.notice = 'Finish signing in in your browser. Then return here to check the result.'
        else:
            self.notice = 'The browser did not open. You can try the browser button again.'
        self.changed.emit()

    def poll(self):
        cleaned = self.session.wait(0)
        if self.session.events() or cleaned != self.cleanup_done:
            self.cleanup_done = cleaned
            if cleaned and not self.graphical:
                self.clear_browser_prompt()
            self.changed.emit()
            self.owner.changed.emit()
        if self.graphical:
            self.poll_graphical(cleaned)
            return
        if not self.ready or self.revoked or self.inflight is not None:
            return
        frame = self.session.output()
        if frame is not None:
            if len(frame.data) > CHUNK:
                self.fail('Transport frame exceeds renderer bound.')
                return
            if not cleaned:
                self.observe_browser_prompt(frame.data)
            self.inflight = frame.sequence
            self._proxy.frame.emit(self.token, frame.sequence,
                                   base64.b64encode(frame.data).decode('ascii'))

    def clear_browser_prompt(self):
        self.browser_login = None
        self.browser_opened = False
        self.login_line.clear()
        self.skip_login_line = False
        self.expect_login_link = False

    @Slot()
    def disconnectSession(self):
        self.revoked = True
        self.ready = False
        self.clear_browser_prompt()
        self.account_challenge = ''
        self.approval_subject = ''
        self.account_stream.clear()
        self.pending_paste, self.copy_nonce = None, ''
        self.session.close()
        self.changed.emit()
        self.owner.changed.emit()

    def fail(self, reason):
        self.notice = reason
        self.disconnectSession()

    @Slot()
    def rendererFailed(self):
        self.fail('Terminal renderer unavailable or stopped. Session disconnected.')

    @Slot()
    def copy(self):
        if self.ready and not self.revoked and not self.graphical:
            self.copy_nonce = secrets.token_hex(16)
            self._proxy.command.emit(self.token, 'copy', self.copy_nonce)

    @Slot()
    def paste(self):
        if not self.ready or self.revoked or self.graphical:
            return
        text = QGuiApplication.clipboard().text()
        if not text or len(text.encode('utf-8')) > 16000:
            self.notice = 'Clipboard is empty or exceeds the 16 KB paste limit.'
        elif any(ord(c) < 32 or ord(c) == 127 or 0x80 <= ord(c) < 0xa0
                 or c in '\u2028\u2029' for c in text):
            self.pending_paste = text
        else:
            self._proxy.command.emit(self.token, 'paste', text)
        self.changed.emit()

    @Slot(bool)
    def confirmPaste(self, accepted):
        text, self.pending_paste = self.pending_paste, None
        if accepted and text is not None and self.ready and not self.revoked:
            self._proxy.command.emit(self.token, 'paste', text)
        self.changed.emit()

    @Slot()
    def clearScrollback(self):
        if self.ready and not self.revoked:
            self._proxy.command.emit(self.token, 'clear', '')

    @Slot(str)
    def touchKey(self, key):
        # Renderer maps fixed user-directed keys using xterm's current modes.
        if self.ready and not self.revoked and key in ('Esc', 'Tab', 'Ctrl+C', 'Up', 'Down', 'Left', 'Right'):
            self._proxy.command.emit(self.token, 'key', key)


class SessionModel(QAbstractListModel):
    def __init__(self, parent):
        super().__init__(parent)
        self.panes = []

    def roleNames(self):
        return {Qt.ItemDataRole.UserRole: b'modelData'}

    def rowCount(self, parent=None):
        return 0 if parent is not None and parent.isValid() else len(self.panes)

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if role == Qt.ItemDataRole.UserRole and index.isValid() and 0 <= index.row() < len(self.panes):
            return self.panes[index.row()]
        return None

    def append(self, pane):
        self.beginInsertRows(QModelIndex(), len(self.panes), len(self.panes))
        self.panes.append(pane)
        self.endInsertRows()

    def remove(self, index):
        self.beginRemoveRows(QModelIndex(), index, index)
        self.panes.pop(index)
        self.endRemoveRows()


class TerminalController(QObject):
    changed = Signal()
    verifyRequested = Signal(str, str, str)

    def __init__(self, routes, *, available=False, session_factory=None,
                 agent_resolver=None, password_guard=lambda: False, parent=None):
        super().__init__(parent)
        self.routes, self.available = routes, available
        self.factory = session_factory or TerminalSession.create
        self.requires_agent_context = session_factory is None
        self.agent_resolver, self.password_guard = agent_resolver, password_guard
        self.theme = 'Light'
        self._model = SessionModel(self)
        self.panes = self._model.panes
        self.message = ('Choose a registered device and explicitly connect.' if available else
                        'Optional terminal renderer unavailable; Overview and Devices remain available.')
        self.closed = False
        self.timer = QTimer(self)
        self.timer.setInterval(20)
        self.timer.timeout.connect(self.poll)
        self.timer.start()

    @Property('QVariantMap', notify=changed)
    def state(self):
        return dict(available=self.available, message=self.message,
                    authChoices=list(CHOICES), count=len(self.panes),
                    accountBusy=any(getattr(pane.session.context, 'purpose', 'shell') != 'shell'
                                    and not pane.session.wait(0) for pane in self.panes))

    @Property(QObject, constant=True)
    def model(self):
        return self._model

    @Property('QVariantList', notify=changed)
    def sessions(self):
        return list(self.panes)

    def password_busy(self):
        # Transport cannot yet confirm authentication: retain prompt exclusion
        # conservatively until its password session has fully cleaned up.
        return any(p.session.context.authentication == PASSWORD and not p.session.wait(0)
                   for p in self.panes)

    @Slot(str, str, str)
    def connectDevice(self, name, route, authentication):
        self._connect(name, route, authentication)

    @Slot(str, str, str)
    def connectFilen(self, name, route, authentication):
        self._connect(name, route, authentication, purpose='filen-signin')

    @Slot(str, str, str)
    def enableFilenBackup(self, name, route, authentication):
        self._connect(name, route, authentication, purpose='filen-backup')

    @Slot(str, str, str)
    def connectTailscale(self, name, route, authentication):
        self._connect(name, route, authentication, purpose='tailscale-signin')

    @Slot(str, str, str)
    def connectTailscaleGraphically(self, name, route, authentication):
        self._connect(name, route, authentication, purpose='tailscale-graphical')

    @Slot(str, str, str)
    def prepareFilenFolder(self, name, route, authentication):
        self._connect(name, route, authentication, purpose='filen-folder')

    @Slot(str, str, str)
    def enablePublicWebsite(self, name, route, authentication):
        self._connect(name, route, authentication, purpose='public-website')

    @Slot(str, str, str)
    def enablePublicWebsiteGraphically(self, name, route, authentication):
        self._connect(name, route, authentication, purpose='public-graphical')

    def _connect(self, name, route, authentication, *, purpose='shell'):
        if getattr(self, 'operation_guard', lambda: False)():
            self.message = 'Review the interrupted laptop update before connecting a device.'
            self.changed.emit()
            return
        if self.closed or not self.available:
            return
        if purpose != 'shell' and self.state['accountBusy']:
            self.message = 'Finish the existing account action before starting another.'
            self.changed.emit()
            return
        if len(self.panes) >= 4:
            self.message = 'Four sessions maximum. Close a cleaned-up tab first.'
        elif authentication == CHOICES[0] and self.requires_agent_context and self.agent_resolver is None:
            self.message = 'Existing SSH key context is unavailable from the launcher. No connection started.'
        elif route not in ('local', 'tailscale') or authentication not in CHOICES:
            self.message = 'Choose an explicit route and authentication.'
        elif authentication == PASSWORD and (self.password_busy() or self.password_guard()):
            self.message = 'Finish the existing password session or dashboard prompt first.'
        else:
            session = None
            try:
                options = dict(mode=route, authentication=authentication, approved=True,
                               theme=self.theme, agent_resolver=self.agent_resolver)
                if purpose != 'shell':
                    options['purpose'] = purpose
                session = self.factory(self.routes, name, **options)
                pane = TerminalPane(self, session)
                self._model.append(pane)
                if not session.start():
                    pane.fail('Transport refused session start.')
                self.message = ('Filen sign-in: enter Pi administrator and Filen credentials only in this tab. '
                                'Updated Pi helper required. Backup remains disabled; no success inferred from exit.'
                                if purpose == 'filen-signin' else
                                'Filen backup: verify the displayed source and destination before approving uploads. '
                                'An active service does not prove a completed backup.'
                                if purpose == 'filen-backup' else
                                'Tailscale setup started. Follow the device prompts until the browser sign-in button appears.'
                                if purpose in ('tailscale-signin', 'tailscale-graphical') else
                                'Filen folder: check the intended account and installed destination in the private session. No upload is enabled.'
                                if purpose == 'filen-folder' else
                                'Public website: separate internet-exposure approval and existing website-origin/authentication guards are required.'
                                if purpose in ('public-website', 'public-graphical') else
                                'Interactive account shell. Commands you type can change this device.')
            except (OSError, ValueError, RuntimeError, sqlite3.Error):
                if session is not None:
                    session.close()
                self.message = 'Session could not start safely. Verify route, identity and authentication.'
        self.changed.emit()

    @Slot(int)
    def verifyGuidedSetup(self, index):
        if not 0 <= index < len(self.panes) or getattr(self, 'operation_guard', lambda: False)():
            return
        pane = self.panes[index]
        context = pane.session.context
        if getattr(context, 'purpose', 'shell') == 'shell' or not pane.session.wait(0):
            return
        try:
            if identity_context(self.routes.registry, self.routes, context.name, context.mode) != context.identity:
                raise ValueError('Device identity changed')
        except LOCAL_ERRORS + (AttributeError, KeyError):
            self.message = 'This saved device changed. Check its identity in Devices before running diagnostics.'
            self.changed.emit()
            return
        self.verifyRequested.emit(context.name, context.mode, context.authentication)

    @Slot(int)
    def closeTab(self, index):
        if 0 <= index < len(self.panes):
            pane = self.panes[index]
            pane.disconnectSession()
            if pane.session.wait(0):
                pane.retiring = True
                self._model.remove(index)
                self.changed.emit()
                if not pane.view_alive:
                    pane.deleteLater()
            else:
                self.message = 'Disconnecting. Close tab again after cleanup completes.'
                self.changed.emit()

    @Slot(int)
    def reconnect(self, index):
        if 0 <= index < len(self.panes):
            pane = self.panes[index]
            if not pane.revoked or not pane.session.wait(0):
                self.message = 'Disconnect and wait for cleanup before an explicit reconnect.'
                self.changed.emit()
                return
            ctx = pane.session.context
            if getattr(ctx, 'purpose', 'shell') != 'shell':
                self.message = 'Account action is not replayed. Check its outcome before starting another sign-in.'
                self.changed.emit()
                return
            self.closeTab(index)
            self.connectDevice(ctx.name, ctx.mode, ctx.authentication)

    def set_theme(self, theme):
        if theme != self.theme:
            self.theme = theme
            for pane in self.panes:
                pane.apply_theme()

    @Slot()
    def poll(self):
        for pane in self.panes:
            pane.poll()

    @Slot()
    def close(self):
        self.closed = True
        self.timer.stop()
        for pane in self.panes:
            pane.disconnectSession()
