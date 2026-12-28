"""Foreground nonblocking product checks; explicit native package installation.

Automatic checks/downloads never execute an update or contact a Pi. A durable
claim prevents blind installation replay. Interrupted downloads use existing
private atomic staging; an interrupted installation requires reviewed recovery.
"""
import json
import os
import queue
import stat
import subprocess
import sys
import threading
import tempfile
from pathlib import Path

from PySide6 import __version__ as pyside_version
from PySide6.QtCore import QObject, Property, QTimer, QUrl, Signal, Slot, qVersion
from PySide6.QtGui import QDesktopServices

import desktop_update
from product_release import ProductReleases

DEFAULTS = {'schema': 1, 'channel': 'preview', 'automatic_checks': True, 'automatic_downloads': False}


class UpdateController(QObject):
    changed = Signal()
    restartReady = Signal()

    def __init__(self, manager, *, client_factory=ProductReleases, version_reader=desktop_update.installed_version,
                 compare=desktop_update.newer, compatibility_reader=desktop_update.compatible_components, parent=None):
        super().__init__(parent)
        self.manager, self.client_factory = manager, client_factory
        self.version_reader, self.compare = version_reader, compare
        self.compatibility_reader = compatibility_reader
        self.runtime_supported = (sys.platform == 'linux' and os.uname().machine == 'x86_64'
                                  and sys.version_info[:2] == (3,12)
                                  and pyside_version == '6.12.1' and qVersion() == '6.12.1')
        self.directory = manager.registry.directory
        self.preferences = dict(DEFAULTS)
        self.path = self.directory / 'updates.json'
        self.claim = self.directory / 'desktop-update-claim.json'
        self.closed = self.busy = self.installing = self.preparing_install = False
        self.relaunch_pending = False
        self.completed_claim = None
        self.installed = ''
        self.update_available = False
        self.compatible = False
        self.descriptor = self.staged = self.expected = None
        self.notes = ''
        self.message = 'Check for CloudStick updates.'
        self.setup_epoch = None
        self.results = queue.Queue()
        try:
            if self.path.exists():
                info = self.path.lstat()
                if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid()
                        or info.st_mode & 0o077 or info.st_nlink != 1 or info.st_size > 1024):
                    raise ValueError('Unsafe update preferences')
                value = json.loads(self.path.read_bytes())
                if (type(value) is not dict or set(value) != set(DEFAULTS) or type(value['schema']) is not int
                        or value['schema'] != 1 or value['channel'] not in ('stable', 'preview')
                        or type(value['automatic_checks']) is not bool or type(value['automatic_downloads']) is not bool):
                    raise ValueError('Invalid update preferences')
                self.preferences = value
        except (OSError, ValueError, KeyError, TypeError):
            self.preferences['automatic_checks'] = False
            self.preferences['automatic_downloads'] = False
            self.message = 'Update preferences need review. Automatic checks and downloads are off for this session.'
        self.recovery = os.path.lexists(self.claim)
        if self.recovery:
            self.message = 'A previous laptop update was started. Automatic replay is blocked. Preserve the private update record and packages for recovery review.'
        self.timer = QTimer(self)
        self.timer.setInterval(100)
        self.timer.timeout.connect(self.poll)
        self.timer.start()
        self.auto = QTimer(self)
        self.auto.setInterval(6 * 60 * 60 * 1000)
        self.auto.timeout.connect(self.automaticCheck)

    def operation_active(self, *, include_site=True):
        m = self.manager
        installation = getattr(m, 'installation_controller', None)
        files = getattr(m, 'files_controller', None)
        terminal = getattr(m, 'terminal_controller', None)
        pending_card = (installation is not None and getattr(installation, 'sd_phase', '') == 'prepared-offline'
                        and getattr(installation, 'eject_status', '') != 'ejected')
        return (m.busy or (include_site and getattr(m, 'local_site', None) is not None)
                or (hasattr(m, 'accounts') and (m.accounts.busy or m.accounts.writing)) or (installation is not None and installation.busy) or pending_card
                or (files is not None and files.state.get('locked', False))
                or (terminal is not None and any(not pane.session.wait(0) for pane in terminal.panes)))

    @Property(bool, notify=changed)
    def operationsBlocked(self):
        return self.installing or self.preparing_install or self.recovery

    @Property('QVariantMap', notify=changed)
    def state(self):
        product = (self.descriptor or {}).get('product', {})
        release = product.get('manager', {})
        matching = bool(self.staged and self.installed and release.get('version') == self.installed)
        active = self.operation_active()
        public_version = desktop_update.public_version(self.installed)
        display_version = public_version or ('Development build' if self.installed else 'Checking version')
        return dict(busy=self.busy, relaunchPending=self.relaunch_pending, installing=self.installing or self.preparing_install, recovery=self.recovery,
                    message=self.message, installedVersion=self.installed or 'Not detected / not checked',
                    installedProductVersion=display_version,
                    checkingForSetup=self.busy and self.setup_epoch is not None,
                    updateAvailable=self.update_available,
                    downloaded=bool(self.staged),
                    setupComponentMatches=bool(self.installed and release.get('version') == self.installed),
                    availableVersion=product.get('version', 'Not checked'), channel=self.preferences['channel'],
                    automaticChecks=self.preferences['automatic_checks'], automaticDownloads=self.preferences['automatic_downloads'],
                    releaseNotes=self.notes, canCheck=not active and not self.busy and not self.installing and not self.recovery,
                    canDownload=bool(self.descriptor) and not active and not self.busy and not self.installing and not self.recovery,
                    canUse=matching and self.compatible and self.runtime_supported and not active and not self.busy and not self.installing and not self.recovery,
                    runtimeStatus='Qualified desktop runtime' if self.runtime_supported else 'This runtime is not qualified; use the supported existing Qt environment',
                    compatibility='Verified installed files match' if self.compatible else 'Download matching components and verify this laptop first',
                    canInstall=bool(self.staged and self.installed and self.update_available and self.runtime_supported)
                               and not active and not self.busy and not self.installing and not self.recovery,
                    approvalIdentity=(self.descriptor or {}).get('manifest_sha256', ''),
                    advanced=json.dumps({'installed_manager_component':self.installed or None,
                                         'selected_release':product or None}, indent=2, sort_keys=True))

    def save(self):
        fd, temporary = tempfile.mkstemp(prefix='.updates-', dir=self.directory)
        try:
            with os.fdopen(fd, 'w') as stream:
                json.dump(self.preferences, stream)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, self.path)
            desktop_update.sync_directory(self.directory)
        finally:
            if os.path.lexists(temporary):
                os.unlink(temporary)

    @Slot(str)
    def setChannel(self, value):
        if value not in ('stable', 'preview') or self.busy or self.installing or self.recovery:
            return
        self.preferences['channel'] = value
        self.descriptor = self.staged = None
        self.update_available = False
        self.compatible = False
        self.notes = ''
        self.persist()

    def persist(self):
        try:
            self.save()
        except OSError:
            self.message = 'Preference was not saved. Check private storage before relying on automatic updates.'
            self.preferences['automatic_checks'] = self.preferences['automatic_downloads'] = False
        self.changed.emit()

    @Slot(bool)
    def setAutomaticChecks(self, value):
        if not self.installing and not self.recovery:
            self.preferences['automatic_checks'] = value is True
            self.persist()

    @Slot(bool)
    def setAutomaticDownloads(self, value):
        if not self.installing and not self.recovery:
            self.preferences['automatic_downloads'] = value is True
            self.persist()

    def start_automatic(self):
        # Called by the real entry point only, never by test/render constructors.
        self.auto.start()
        QTimer.singleShot(1000, self.initialCheck)

    @Slot()
    def initialCheck(self):
        if self.preferences['automatic_checks']:
            self.automaticCheck()
        elif not self.installed and not self.recovery:
            self.start('version', self.version_reader)

    @Slot()
    def automaticCheck(self):
        if self.preferences['automatic_checks'] and not self.recovery and not self.busy and not self.installing and not self.operation_active():
            self.check()

    def start(self, kind, work):
        if self.closed or self.busy or self.installing or (self.recovery and kind != 'recovery') or self.operation_active():
            self.message = 'Finish the current device, card, file or account operation before checking or updating.'
            self.changed.emit()
            return
        self.busy = True
        self.preparing_install = kind == 'install'
        if kind == 'check':
            self.descriptor = self.staged = None
            self.compatible = self.update_available = False
            self.notes = ''
        elif kind == 'download':
            self.staged = None
            self.compatible = False
        self.message = {'version': 'Reading the installed Manager version…',
                        'check':'Checking GitHub for a compatible CloudStick release…',
                        'download':'Downloading and verifying compatible components…',
                        'install':'Preparing verified recovery before opening the system package installer…',
                        'recovery':'Checking retained packages, installed files and saved settings. No installation is retried…'}[kind]
        self.changed.emit()
        def worker():
            try:
                self.results.put((kind, work(), None))
            except Exception:
                self.results.put((kind, None, 'The operation did not complete. No automatic retry. Check connectivity, release compatibility and private storage.'))
        threading.Thread(target=worker, name='cloudstick-product-' + kind, daemon=False).start()

    @Slot()
    def prepareForInstallation(self):
        installation = self.manager.installation_controller
        if (installation.apply_claimed or installation.step != 0 or installation.method != "sd-card"
                or not self.state["canCheck"]):
            return
        self.setup_epoch = installation.epoch
        self.check()

    @Slot()
    def leaveInstallation(self):
        self.setup_epoch = None

    @Slot()
    def check(self):
        channel = self.preferences['channel']
        def work():
            installed = self.version_reader()
            client = self.client_factory()
            releases = client.list_products(channel)
            descriptor = client.resolve_product(releases[0]['id']) if releases else None
            notes = ''
            if descriptor:
                body = client.metadata('/releases/' + str(descriptor['release_id'])).get('body')
                notes = body[:8192] if isinstance(body, str) else ''
            available = bool(descriptor and desktop_update.public_version(installed)
                             and self.compare(descriptor['product']['manager']['version'], installed))
            return installed, descriptor, notes, available
        self.start('check', work)

    @Slot()
    def download(self):
        if not self.state['canDownload']:
            return
        descriptor = json.loads(json.dumps(self.descriptor))
        def work():
            staged = self.client_factory().stage_components(descriptor, self.directory / 'product-releases')
            compatible = False
            if staged['product']['manager']['version'] == self.installed:
                compatible = self.compatibility_reader(staged) is True
            return staged, compatible
        self.start('download', work)

    @Slot()
    def useForInstallation(self):
        if self.state['canUse'] and not self.operation_active():
            self.manager.installation_controller.adoptProduct(self.staged)

    @Slot(str)
    def requestInstall(self, approved_identity):
        # Called only after the GUI's explicit checksum/administrator/restart consent.
        if not self.state['canInstall'] or not approved_identity or approved_identity != self.state['approvalIdentity']:
            return
        selected = json.loads(json.dumps(self.staged))
        installed = self.installed
        def work():
            key = desktop_update.laptop_component(selected['product'])
            candidate = selected['product'][key]
            if self.version_reader() != installed or not self.compare(candidate['version'], installed):
                raise RuntimeError('Downgrade or changed installed version')
            path = selected[key]['artifact']['path']
            expected = desktop_update.verify_download(path, candidate)
            # Require an independently downloaded, verified prior product package
            # before any privileged handoff. No rollback is fabricated for legacy installs.
            client = self.client_factory()
            previous = None
            for channel in ('stable', 'preview'):
                for item in client.list_products(channel):
                    descriptor = client.resolve_product(item['id'])
                    if descriptor['product']['manager']['version'] == installed:
                        directory = self.directory / 'product-releases'
                        if 'desktop' in descriptor['product'] and desktop_update.installed_control() == 'amd64':
                            previous = client.stage_desktop(descriptor, directory)
                            previous_key = 'desktop'
                        else:
                            previous = client.stage_manager(descriptor, directory)
                            previous_key = 'manager'
                        prior = desktop_update.verify_download(previous['artifact']['path'],
                                                               descriptor['product'][previous_key])
                        desktop_update.verify_installed(prior)
                        break
                if previous:
                    break
            if previous is None:
                raise RuntimeError('Verified previous package unavailable; use reviewed manual deployment')
            preserved, backup = desktop_update.backup_preferences(self.directory, candidate['sha256'])
            if self.version_reader() != installed:
                raise RuntimeError('Installed version changed before handoff; no installation started')
            fd = os.open(self.claim, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
            with os.fdopen(fd, 'w') as stream:
                json.dump({'schema':1, 'previous':previous, 'selected':selected, 'preserved':preserved, 'backup':backup,
                           'phase':'native-installer-handoff', 'automatic_retry':False}, stream)
                stream.flush(); os.fsync(stream.fileno())
            desktop_update.sync_directory(self.directory)
            return expected, path, preserved
        self.start('install', work)

    @Slot()
    def verifyAndRestart(self):
        if (self.closed or self.busy or not (self.installing or self.relaunch_pending)
                or self.expected is None or self.operation_active()):
            return
        try:
            desktop_update.verify_installed(self.expected)
            desktop_update.verify_preferences(self.directory, self.preserved)
        except (OSError, RuntimeError, ValueError):
            self.message = ('The installed update or saved settings could not be verified. '
                            'Check the system installer and keep the recovery files.')
            self.changed.emit()
            return
        try:
            if self.completed_claim is None:
                import time
                archive = self.directory / ('desktop-update-completed-' + str(time.time_ns()) + '.json')
                if os.path.lexists(archive):
                    raise FileExistsError
                os.rename(self.claim, archive)
                self.completed_claim = archive
                self.installing = False
                self.relaunch_pending = True
            if not self.completed_claim.is_file() or os.path.lexists(self.claim):
                raise RuntimeError
            desktop_update.sync_directory(self.directory)
        except (OSError, RuntimeError, ValueError):
            self.message = ('Update verified. Could not confirm the saved recovery record. '
                            'Keep the recovery files and check again before restarting.')
            self.changed.emit()
            return
        try:
            desktop_update.restart_manager()
        except (OSError, RuntimeError, ValueError):
            self.message = ('Update verified. Manager could not start. Retry the launch or close this window '
                            'and open Manager from the applications menu. Recovery files are saved.')
        else:
            self.relaunch_pending = False
            self.restartReady.emit()
        self.changed.emit()

    @Slot()
    def reviewRecovery(self):
        if self.recovery and self.completed_claim is None:
            self.start('recovery', lambda: desktop_update.pending_update(self.directory, self.version_reader))

    @Slot()
    def openRecoveryFolder(self):
        if self.recovery and not self.busy:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.directory)))

    @Slot()
    def poll(self):
        if self.closed:
            return
        try:
            kind, value, error = self.results.get_nowait()
        except queue.Empty:
            return
        self.busy = False
        self.preparing_install = False
        if error:
            self.setup_epoch = None
            self.recovery = os.path.lexists(self.claim)
            self.message = error + (' Preserve the update claim and packages for recovery review.' if self.recovery else '')
        elif kind == 'version':
            self.installed = value
            self.message = 'Check for CloudStick updates.'
        elif kind == 'check':
            self.installed, self.descriptor, self.notes, self.update_available = value
            self.staged = None
            self.compatible = False
            if not self.descriptor:
                self.message = 'No complete CloudStick release was found on this channel.'
            elif self.descriptor['product']['manager']['version'] == self.installed:
                self.message = 'This laptop has the matching release. You can verify its setup files.'
            elif self.update_available:
                self.message = 'An update is available for this laptop.'
            elif desktop_update.public_version(self.installed):
                self.message = 'This channel has no newer compatible update for this laptop.'
            elif self.installed:
                self.message = ('This laptop is running a development build. For SD setup, use a published '
                                'release with matching desktop and Pi components.')
            else:
                self.message = 'Manager could not confirm its installed version.'
            if self.setup_epoch is not None:
                if self.descriptor and self.descriptor['product']['manager']['version'] == self.installed:
                    self.download()
                    if self.busy:
                        return
                self.setup_epoch = None
        elif kind == 'download':
            self.staged, self.compatible = value
            if self.compatible:
                self.message = 'CloudStick setup files are verified.'
            elif self.update_available:
                self.message = 'Update downloaded. Review the update before installing it.'
            else:
                self.message = 'The downloaded files do not match this laptop for SD setup.'
            epoch, self.setup_epoch = self.setup_epoch, None
            if epoch is not None and self.state['canUse']:
                installation = self.manager.installation_controller
                if installation.epoch == epoch and installation.adoptProduct(self.staged):
                    installation.nextStep()
        elif kind == 'install':
            self.expected, path, self.preserved = value
            self.recovery = self.installing = True
            try:
                if self.operation_active():
                    raise RuntimeError('Device operation started before native installer handoff')
                desktop_update.open_native_installer(path)
                self.message = 'Finish the system installer and laptop administrator approval. Then choose Verify update and restart. Recovery packages are retained. No connected Pi is updated.'
            except (OSError, RuntimeError, subprocess.SubprocessError):
                self.installing = False
                self.message = 'The system package installer could not open. Preserve the private update claim and packages for recovery review. No automatic retry.'
        elif kind == 'recovery':
            classification, self.expected, self.preserved = value
            self.installed = self.expected.release_identity['version']
            if classification == 'new-verified':
                self.installing = True
                self.message = 'The new installed files and saved settings match. Choose Verify update and restart to finish; no installation will be retried.'
            else:
                import time
                os.rename(self.claim, self.directory / ('desktop-update-previous-intact-' + str(time.time_ns()) + '.json'))
                desktop_update.sync_directory(self.directory)
                self.recovery = False
                self.message = 'The previous installed version and settings are intact. No update was retried. You may check releases again and make a fresh explicit decision.'
        self.changed.emit()
        if kind == 'check' and not error and self.descriptor and self.update_available and self.preferences['automatic_downloads']:
            self.download()

    def close(self):
        self.closed = True
        self.timer.stop(); self.auto.stop()
