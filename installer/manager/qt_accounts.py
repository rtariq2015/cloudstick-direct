"""One account operation on one saved device. No WebEngine, transcript or replay."""
from datetime import datetime
import hashlib
import os
from pathlib import Path
import secrets
import queue
import re
import sys
import threading
import time

from PySide6.QtCore import QObject, Property, QTimer, QUrl, Signal, Slot

from qt_preferences import PrivateSettings
from PySide6.QtGui import QDesktopServices, QGuiApplication

import discovery
from device_integration import SessionRoute, LOCAL_ERRORS
from ssh_auth import KEY, PASSWORD
from terminal_session import ACCOUNT_ACTIONS, SAMPLE_PROMPT, TerminalSession

setup_modules = str(Path(__file__).resolve().parents[1] / 'setup')
if setup_modules not in sys.path:
    sys.path.insert(0, setup_modules)
from account_events import LINE_LIMIT, PREFIX, parse, sample_file

ERRORS = {
    'prompt': 'Filen asked an unfamiliar question. Sign-in stopped without answering it. Check the device software version.',
    'rejected': 'Filen rejected the login. Check your email, password and verification code before signing in again.',
    'network': 'Filen could not be reached or verified. Check the CloudStick internet connection.',
    'timeout': 'The sign-in window expired. Check the current settings to continue.',
    'input': 'The response was invalid or cancelled. Check your entries and start a new check.',
    'profile': 'The saved account cannot be matched safely. Keep its files and ask the device administrator for help.',
    'destination': 'The saved backup folder is invalid. Use up to eight folders of 1–64 letters, digits, hyphens or underscores each.',
    'folder': 'Use an empty, dedicated Filen folder. Check that you can open it in Filen.',
    'usb-detach': 'The Pi could not confirm USB data is disconnected. Safely eject the drive and unplug the USB data cable. Keep power connected. If already unplugged, leave the files in place and check the device.',
    'usb-source': 'The Pi could not confirm its protected USB files are ready. Leave USB data disconnected and check storage. Keep your original file.',
    'guard': 'Keep the CloudStick powered, safely eject and unplug USB data. Check that the device software and read-only USB storage are ready.',
    'version': 'This device has an unsupported Filen version. Check device software before signing in.',
    'attempt': 'An earlier change was recorded. Check the current settings. If still unfinished, ask the device administrator to review it.',
    'starting': 'Backup is starting. Wait a moment and check backup status again.',
    'service': 'Backup settings or startup could not be verified. Check device diagnostics before making changes.',
    'changed': 'The device, account or backup settings changed. Check them again before continuing.',
    'pending': 'Waiting for device approval in Tailscale. Approve this CloudStick there, then check again.',
    'expired': 'Sign-in could not be confirmed. Check the saved connection before starting a new login.',
    'offline': 'The CloudStick is not reporting a Tailscale connection. Check its internet access.',
    'unknown': 'Setup was interrupted or this device lacks the required software. Check the device and its current settings before continuing.',
}
# Manager-side rejections. Only the helper's own 'prompt' code reports a Filen question.
REJECTED = {
    'reply': 'Manager could not read a reply from the CloudStick. Nothing was answered. '
             'Check that the device software matches Manager, then start a new check.',
    'sequence': 'The CloudStick sent an unexpected step ({code} during {phase}). Nothing was answered. '
                'Check that the device software matches Manager, then start a new check.',
    'device': 'The selected device or its connection changed during the check. Nothing was answered. '
              'Keep this device selected and start a new check.',
    'session': 'The connection to the CloudStick closed during the check. Nothing was answered. Start a new check.',
}


class Rejected(ValueError):
    """A fail-closed local rejection carrying its user-facing reason."""

    def __init__(self, reason, **detail):
        super().__init__(REJECTED[reason].format(**detail))


LOCAL = {
    'COMPLETED': 'Tailscale is running here. A private connection to this CloudStick has not been tested.',
    'DISCOVERY_TAILSCALE_SIGN_IN': 'Open Tailscale on this computer and sign in for private access.',
    'DISCOVERY_TAILSCALE_MISSING': 'Install Tailscale on this computer for private access.',
}
FIELDS = {'administrator', 'email', 'password', 'mfa'}
RESULTS = {
    'sample': 'USB backup verified. The test file on the CloudStick and a fresh download from Filen both match the original.',
    'cloud': 'Filen sign-in and folder access verified. No file transfer was tested.',
    'missing': 'The test file is not visible on this CloudStick yet. Check the USB drive and safely eject before checking again.',
    'waiting': 'The CloudStick sees your sample. It was not found in Filen yet. Check again after the next scan.',
    'mismatch': 'The sample does not match. Keep your original files and check the device and folder.',
    'network': ERRORS['network'],
    'folder': 'Cannot verify this folder. Review the selected backup folder.',
    'new': 'No account is connected. Choose Set up cloud backup.',
    'expired': 'Your Filen sign-in expired. Choose Check backup settings to sign in again.',
    'running': 'Automatic backup is enabled and running. A file transfer still needs verification.',
    'paused': 'Automatic backup is paused. No account or backup history was removed.',
    'private': 'This CloudStick is online in Tailscale. Use Devices to check a private connection from this computer.',
    'website': 'The configured website requested a password. Open it to sign in and check access.',
}


def usb_volume(fd):
    # A held mount root on the USB bus. The user still confirms the physical drive.
    info = os.fstat(fd)
    number = f'{os.major(info.st_dev)}:{os.minor(info.st_dev)}'
    device = (Path('/sys/dev/block') / number).resolve(strict=True)
    if not any(re.fullmatch('usb[0-9]+', parent.name) for parent in device.parents):
        return False
    mount_id = next(line.split()[1] for line in Path(f'/proc/self/fdinfo/{fd}').read_text().splitlines()
                    if line.startswith('mnt_id:'))
    for row in Path('/proc/self/mountinfo').read_text().splitlines():
        fields = row.split()
        if (fields[0] == mount_id and fields[2] == number and fields[3] == '/'
                and 'rw' in fields[5].split(',') and row.partition(' - ')[2].startswith('vfat ')):
            return info.st_ino == 1  # Linux FAT root inode
    return False


def write_sample(folder, token):
    name, content = sample_file(token)
    fd = os.open(folder, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        if not usb_volume(fd):
            raise ValueError('Unsupported test drive')
        target = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=fd)
        with os.fdopen(target, 'wb') as stream:
            stream.write(content.encode())
            stream.flush()
            os.fsync(stream.fileno())
    finally:
        os.close(fd)


class Accounts(QObject):
    changed = Signal()

    def __init__(self, manager, resolver, factory=TerminalSession.create):
        super().__init__(manager)
        self.manager, self.resolver, self.factory = manager, resolver, factory
        self.pending = queue.Queue()
        self.test_settings = PrivateSettings(manager.registry.directory / 'backup-check.ini')
        self.writes = queue.Queue()
        self.writing = False
        self.test_key = self.test_token = self.verified = self.sample_message = ''
        self.manager.changed.connect(self.refresh_test)
        self.refresh_test()
        self.session = None
        self.busy = False
        self.local = 'Private access needs Tailscale installed and signed in on this computer.'
        self.reset()
        self.timer = QTimer(self)
        self.timer.setInterval(30)
        self.timer.timeout.connect(self.poll)
        self.timer.start()

    def refresh_test(self):
        try:
            name = self.manager.name()
            fingerprint = self.manager.registry.get(name)['fingerprint'] if name else ''
        except LOCAL_ERRORS:
            fingerprint = ''
        key = hashlib.sha256(fingerprint.encode()).hexdigest() + '/' if fingerprint else ''
        if self.test_key != key:
            self.test_key = key
            self.test_token = self.test_settings.value(key + 'sample', '', type=str) if key else ''
            self.verified = self.test_settings.value(key + 'verified', '', type=str) if key else ''
            self.sample_message = ''
            pending = self.test_settings.value(key + 'pending', '', type=str) if key else ''
            if re.fullmatch('[0-9a-f]{32}', pending):
                self.test_token = pending
                self.sample_message = 'A sample write was interrupted. Safely eject and unplug USB data, then verify the sample before starting a new test.'
            self.changed.emit()

    @Slot(QUrl, str)
    def createSample(self, url, key):
        if (not key or self.writing or self.busy or key != self.test_key or self.manager.update_controller.operationsBlocked
                or not url.isLocalFile() or url.host()):
            return
        token, folder = secrets.token_hex(16), url.toLocalFile()
        if not self.test_settings.setValue(key + 'pending', token):
            self.sample_message = 'Could not save test progress. Check application storage before writing a sample.'
            self.changed.emit()
            return
        # From this point on, even an uncertain write must never fall back to
        # checking an older sample. Reopening uses the same pending identifier.
        self.test_token = token
        self.writing = True
        self.sample_message = 'Saving a small test file to the selected USB drive…'
        self.changed.emit()

        def write():
            saved = False
            try:
                write_sample(folder, token)
            except Exception:
                message = 'Could not confirm the write. Select the CloudStick USB drive itself, not a folder inside it. Check for a partial sample before starting again.'
            else:
                saved = True
                message = 'Sample saved. Safely eject and unplug USB data. Leave power connected. Allow up to five minutes for a scan.'
            self.writes.put((key, message, token if saved else ''))

        threading.Thread(target=write, daemon=False).start()

    def reset(self):
        self.backup_state = self.checked = ''

        self.phase = 'idle'
        self.name = self.message = self.identity = self.destination = self.challenge = ''
        self.website_time = None
        self.url = self.website = self.expected_site = self.result = self.action = ''
        self.answered_admin_challenges = set()
        self.running_checked = self.repair_paused = self.change_requested = False
        self.options = []
        self.buffer = bytearray()
        self.skip = False
        self.route_plan = None
        self.context = None
        self.mode = ''

    @Property('QVariantMap', notify=changed)
    def state(self):
        site = self.current_website()
        return dict(checked=self.checked, backupState=self.backup_state if self.checked else '',
                    verified=self.verified, testKey=self.test_key, hasSample=bool(self.test_token),
                    writing=self.writing, sampleMessage=self.sample_message, phase=self.phase, device=self.name, route=self.mode, busy=self.busy, message=self.message,
                    origin=self.expected_site if self.phase == 'public' else site, local=self.local, identity=self.identity, destination=self.destination,
                    options=self.options, browser=bool(self.url), website=bool(site),
                    result=self.result if self.phase == 'done' else '', action=self.action)

    def password_busy(self):
        return self.busy and self.auth == PASSWORD

    def same_device(self):
        m = self.manager
        try:
            return (m.name() == self.name and m.selection_epoch == self.epoch
                    and m.authentication == self.auth and self.route_plan.current()
                    and not m.update_controller.operationsBlocked)
        except LOCAL_ERRORS:
            return False

    @Slot(str)
    def start(self, action):
        m = self.manager
        if self.busy or self.writing or action not in ACCOUNT_ACTIONS or m.closed:
            return
        if action == 'guide-sample' and not self.test_token:
            return
        self.reset()
        self.name, self.auth, self.epoch = m.name(), m.authentication, m.selection_epoch
        self.action = action
        terminal = getattr(m, 'terminal_controller', None)
        if (not self.name or m.busy or m.password_session is not None or m.website_restarting
                or m.update_controller.operationsBlocked or m.files_controller.password_busy()
                or (terminal and (terminal.password_busy() or terminal.state['accountBusy']))):
            self.fail('Choose a device and finish any open connection or update first.')
            return
        try:
            plan = self.route_plan = SessionRoute(m.routes, self.name, m.mode, self.auth, m.theme)
            self.context = plan.context
        except LOCAL_ERRORS:
            self.fail(ERRORS['changed'])
            return
        self.busy = True
        self.phase = 'starting'
        self.deadline = time.monotonic() + 900
        self.changed.emit()
        pending = self.pending = queue.Queue()
        resolver = self.resolver if self.auth == KEY else None

        def prepare():
            try:
                local = discovery.discover_tailscale()['status'] if action == 'guide-private' else ''
                agent = resolver() if resolver else None
                route = plan.resolve(agent) if agent or plan.password else ''
                pending.put((True, local, agent, route))
            except Exception:
                pending.put((False, '', None, ''))

        threading.Thread(target=prepare, daemon=True).start()

    def begin(self, ready, local, agent, route):
        if local:
            self.local = LOCAL.get(local, 'Cannot check Tailscale here. Open it and check your sign-in.')
        if not ready:
            self.fail('Could not verify a connection. Check the saved device, network and sign-in in Devices.')
            return
        if self.auth == KEY and not agent:
            self.fail('Your saved sign-in key is unavailable. Choose password sign-in in Devices.')
            return
        if not self.same_device():
            self.fail(ERRORS['changed'])
            return
        self.mode = route
        initial = [agent]

        def revalidate():
            return initial.pop() if initial else self.resolver()

        try:
            self.session = self.factory(self.manager.routes, self.name, mode=self.mode, approved=True,
                authentication=self.auth, theme=self.manager.theme, purpose=self.action,
                agent_resolver=revalidate if agent else None)
            if self.expired():
                return
            if not self.same_device() or not self.session.start():
                self.fail(ERRORS['unknown'])
        except LOCAL_ERRORS + (RuntimeError,):
            self.fail(ERRORS['unknown'])
        self.changed.emit()

    def expired(self):
        if self.busy and self.phase != 'error' and time.monotonic() >= self.deadline:
            message = 'This check timed out. Check the current settings to continue.'
            if self.change_requested:
                message = ('Setup timed out. The outcome is unknown. '
                           'Check the current settings before making another change.')
            self.fail(message)
            return True
        return False

    def fail(self, message):
        self.url = self.challenge = self.website = self.result = ''
        if self.running_checked:
            message = ('Automatic backup was enabled and running at the last device check. '
                       'The final cloud check was interrupted or failed. Uploads may continue. '
                       'Check backup settings to pause them.')
        elif self.phase in ('publishing', 'enabling', 'pausing', 'pausing-expired', 'pausing-repair'):
            message += ' The change may already have taken effect. Check the current settings.'
        elif self.repair_paused:
            message += ' Backup was paused at the last check. Check its status before continuing.'
        self.phase, self.message = 'error', message
        if self.route_plan:
            self.route_plan.cancel()
        if self.session:
            self.session.close()
        else:
            self.busy = False
        self.changed.emit()

    @Slot()
    def cancel(self):
        if not self.busy or self.phase == 'error':
            return
        if self.session is None:
            self.fail('Connection check cancelled.')
            return
        self.fail('Stopped waiting. A change may already have happened. Check the current settings to continue.')

    def close(self):
        self.timer.stop()
        if self.route_plan:
            self.route_plan.cancel()
        if self.session:
            self.session.close()
        self.reset()

    def receive(self, code, value):
        phase = self.phase
        if code == 'account-error':
            if value == 'usb-detach' and self.action == 'guide-sample':
                self.fail('USB disconnection could not be confirmed. Keep separate power connected. '
                          'Safely eject the drive on the host, wait for ejection, then unplug only the USB data cable. '
                          'If already disconnected, check the device. Your sample is saved.')
                return
            if value == 'guard' and self.action == 'guide-sample':
                self.fail('The Pi could not complete the backup check. Keep power connected and USB data unplugged. '
                          'Check USB storage below. Your sample is saved for another check. No upload failure was confirmed.')
                return
            self.fail(ERRORS[value])
            return
        if phase == 'starting' and code == 'administrator':
            # A retry must be a fresh challenge in the same sample-check session.
            answered = self.answered_admin_challenges
            if value in answered:
                self.fail('The Pi repeated an earlier password request. Manager stopped without answering it again.')
                return
            if answered and (self.action != 'guide-sample' or len(answered) >= 2):
                self.fail('The Pi did not accept the administrator password. Manager stopped without sending another password.')
                return
            if answered and not self.same_device():
                raise Rejected('device')
            self.phase, self.challenge = code, value
            self.message = ('The Pi did not accept the administrator password. Check Caps Lock and enter '
                            'the Pi password again. You have one retry left.' if answered else '')
            self.changed.emit()
            return
        elif self.action in ('guide-check', 'guide-sample'):
            sample = self.action == 'guide-sample'
            if code == 'backup-state' and phase == 'starting':
                self.backup_state = value
                self.phase = 'sample-id' if sample else 'inspecting'
            elif code == 'sample-token' and phase == 'sample-id':
                if not self.same_device():
                    raise Rejected('device')
                sample_file(self.test_token)
                if not self.session.send((value + ' ' + self.test_token + '\n').encode()):
                    raise Rejected('session')
                self.phase = 'inspecting'
            elif code == 'filen-destination' and phase == 'inspecting':
                self.destination, self.phase = value, 'observed'
            elif code == 'backup-result' and phase == 'observed':
                if (sample and value == 'cloud') or (not sample and value in ('sample','missing','waiting','mismatch')):
                    raise ValueError
                self.phase, self.result = 'finishing', value
            else:
                raise ValueError
        elif self.action == 'guide-filen':
            self.filen(code, value)
        elif self.action == 'guide-private':
            if code == 'confirm-connect' and phase == 'starting':
                self.phase, self.challenge = 'connect', value
            elif code == 'browser' and phase in ('connecting', 'browser'):
                self.phase, self.url = 'browser', value
            elif code == 'helper-finished' and ((phase == 'starting' and value == 'preserved')
                    or (phase in ('connecting', 'browser') and value == 'connected')):
                self.phase, self.url = 'verifying', ''
            elif code == 'private-verified' and phase == 'verifying':
                self.phase, self.result = 'finishing', 'private'
            else:
                raise ValueError
        elif self.action == 'guide-website':
            if code == 'confirm-public' and phase == 'starting':
                self.challenge, self.expected_site = value.split(' ')
                self.phase = 'public'
            elif code == 'helper-finished' and phase == 'publishing' and value == 'public-configured':
                self.phase = 'verifying'
            elif code == 'website-verified' and (phase == 'starting' or
                    (phase == 'verifying' and self.expected_site == value)):
                self.phase, self.result, self.expected_site = 'finishing', 'website', value
            else:
                raise ValueError
        else:
            raise ValueError
        self.message = ''
        self.changed.emit()

    def filen(self, code, value):
        phase = self.phase
        if code == 'filen-paused' and phase == 'pausing-repair':
            self.phase, self.repair_paused = 'repair-stopped', True
        elif code == 'filen-login' and phase in ('starting', 'pausing-expired', 'repair-stopped'):
            self.challenge, self.phase = value.split(' ')
        elif code in ('filen-email', 'filen-password', 'filen-mfa') and phase == 'await-' + code[6:]:
            self.phase, self.challenge = code[6:], value
        elif code == 'filen-identity' and phase in ('starting', 'await-mfa', 'signing', 'repair-stopped'):
            if not value.isprintable():
                raise ValueError
            self.identity, self.phase = value, 'identified'
        elif code == 'filen-destination' and phase in ('identified', 'selecting', 'starting'):
            self.destination, self.phase = value, 'selected' if phase == 'selecting' else 'destination'
        elif code == 'filen-option' and phase == 'destination' and self.identity and len(self.options) < 60:
            self.options.append(value)
        elif code == 'filen-folder' and phase == 'destination' and self.identity:
            self.phase, self.challenge = 'folder', value
        elif code == 'filen-review' and phase in ('destination', 'selected'):
            token, action = value.split()
            if (action == 'restart') != self.repair_paused:
                raise ValueError
            if (action == 'enable') != (phase == 'selected') or (action in ('pause-expired', 'pause-offline', 'pause-repair')) == bool(self.identity):
                raise ValueError
            self.phase, self.challenge = action, token
        elif code == 'filen-running' and phase == 'enabling':
            self.phase, self.running_checked = 'checking-cloud', True
        elif code == 'filen-result' and (phase, value) in (('checking-cloud', 'running'), ('pausing', 'paused'), ('repair-stopped', 'paused')):
            self.phase, self.result = 'finishing', value
        else:
            raise ValueError

    @Slot(str)
    def submit(self, value):
        if self.expired() or not self.session or not self.challenge or self.session.wait(0):
            return
        if not self.same_device():
            self.fail(ERRORS['changed'])
            return
        phase = self.phase
        transitions = {'administrator': 'starting', 'new': 'await-email', 'expired': 'await-email',
            'email': 'await-password', 'password': 'await-mfa', 'mfa': 'signing', 'folder': 'selecting',
            'pause-repair': 'pausing-repair', 'restart': 'enabling',
            'enable': 'enabling', 'resume': 'enabling', 'pause': 'pausing', 'pause-offline': 'pausing', 'pause-expired': 'pausing-expired',
            'connect': 'connecting', 'public': 'publishing'}
        if phase not in transitions:
            return
        if (not value or not value.isprintable() or len(value.encode()) > 256
                or (phase == 'email' and not re.fullmatch(r'[^\s@]+@[^\s@]+', value))
                or (phase == 'mfa' and not re.fullmatch('[0-9]{6}', value))
                or (phase == 'folder' and value != 'default' and not re.fullmatch('(new|use) [A-Za-z0-9_-]{1,64}', value))
                or (phase not in FIELDS and phase != 'folder' and value != 'approve')):
            self.message = ('Enter a Pi administrator password of up to 256 bytes without control characters.'
                            if phase == 'administrator' else
                            'Check your entry. Use a valid email, six-digit code or supported folder name.')
            self.changed.emit()
            return
        token, self.challenge = self.challenge, ''
        self.message = ''
        self.phase = transitions[phase]
        if phase == 'administrator':
            self.answered_admin_challenges.add(token)
        elif phase not in FIELDS:
            self.change_requested = True
        # Only the sample administrator prompt belongs to sudo itself. The
        # helper still expects a challenge prefix for all other responses.
        direct = phase == 'administrator' and self.action == 'guide-sample'
        prefix = b'' if direct else token.encode() + b' '
        if not self.session.send(prefix + value.encode() + b'\n'):
            self.fail(ERRORS['unknown'])
        self.changed.emit()

    @Slot()
    def openLogin(self):
        if not self.expired() and self.url and self.phase == 'browser' and self.same_device() and not self.session.wait(0):
            if QDesktopServices.openUrl(QUrl(self.url)):
                self.url = ''
                self.message = 'Finish signing in in your browser. Manager will check the CloudStick automatically.'
            else:
                self.message = 'Could not open your browser. Check your default browser and try opening it again.'
            self.changed.emit()

    def current_website(self):
        if (self.website_time is None or time.monotonic() - self.website_time >= 300
                or self.manager.identity_issue or self.phase != 'done'):
            return ''
        return self.website

    @Slot(bool)
    def websiteAction(self, copy):
        if self.current_website() and self.same_device():
            if copy:
                QGuiApplication.clipboard().setText(self.website)
                self.message = 'Website link copied.'
            elif not QDesktopServices.openUrl(QUrl(self.website)):
                self.message = 'Could not open your browser. Copy the link instead.'
            self.changed.emit()

    def consume(self, data):
        for byte in data:
            if byte == 10:
                if not self.skip and self.buffer.startswith(SAMPLE_PROMPT):
                    if (self.action != 'guide-sample' or self.phase != 'starting'
                            or not self.session.matches_sample_prompt(bytes(self.buffer).removesuffix(b'\r'))):
                        raise ValueError
                    # sudo repeats its session prompt. Each manual entry gets a
                    # separate local challenge, never a cached password.
                    self.receive('administrator', secrets.token_hex(16))
                elif not self.skip and self.buffer.startswith(PREFIX):
                    code, value = parse(bytes(self.buffer).removesuffix(b'\r'))
                    if self.action == 'guide-sample' and code == 'administrator':
                        raise ValueError
                    phase = self.phase
                    try:
                        self.receive(code, value)
                    except Rejected:
                        raise
                    except ValueError:
                        raise Rejected('sequence', code=code, phase=phase) from None
                self.buffer.clear()
                self.skip = False
                if self.phase == 'error':
                    return
            elif not self.skip:
                self.buffer.append(byte)
                if len(self.buffer) > LINE_LIMIT:
                    if self.buffer.startswith((PREFIX, SAMPLE_PROMPT)):
                        raise ValueError
                    self.skip = True
                    self.buffer.clear()

    def poll(self):
        if self.writing and not self.writes.empty():
            key, message, token = self.writes.get_nowait()
            if token:
                if key == self.test_key:
                    self.test_token = token
                if self.test_settings.setValue(key + 'sample', token):
                    self.test_settings.setValue(key + 'pending', None)
                else:
                    message = 'Sample saved. Verify this sample after safe eject. Check storage on this computer.'
            self.writing = False
            if key == self.test_key:
                self.sample_message = message
            self.changed.emit()
        if not self.busy:
            return
        # Enforce the total deadline before preparation, queued data or exit.
        # Keep draining and acknowledging a closing session without accepting events.
        if self.expired() and self.session is None:
            return
        if self.session is None:
            try:
                self.begin(*self.pending.get_nowait())
            except queue.Empty:
                pass
            return
        session = self.session
        frame = session.output()
        if frame is not None:
            try:
                if self.phase != 'error':
                    self.consume(frame.data)
            except Rejected as exc:
                self.fail(str(exc))
            except (ValueError, UnicodeError):
                self.fail(REJECTED['reply'])
            finally:
                session.acknowledge(frame.sequence)
        elif session.wait(0):
            self.busy, self.session = False, None
            status = session.status()
            if self.phase == 'error':
                self.changed.emit()
            elif (self.phase == 'finishing' and status.returncode == 0 and not status.output_incomplete
                  and not self.buffer.startswith((PREFIX, SAMPLE_PROMPT)) and self.same_device()):
                self.phase, self.message = 'done', RESULTS[self.result]
                if self.action in ('guide-check', 'guide-sample', 'guide-filen'):
                    self.checked = datetime.now().astimezone().isoformat(timespec='seconds')
                    if self.action == 'guide-filen':
                        self.backup_state = self.result
                    if self.result == 'sample':
                        self.verified = self.checked
                        if self.test_settings.setValue(self.test_key + 'sample', self.test_token):
                            self.test_settings.setValue(self.test_key + 'pending', None)
                            self.sample_message = ''
                        if not self.test_settings.setValue(self.test_key + 'verified', self.checked):
                            self.message += ' Manager could not save this check for next time.'
                if self.result == 'website':
                    self.website = self.expected_site
                    self.website_time = time.monotonic()
                self.changed.emit()
            else:
                self.fail(ERRORS['unknown'])
