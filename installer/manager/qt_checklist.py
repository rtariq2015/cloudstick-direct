"""Setup milestones and opt-in status checks. Progress never authorizes a write."""
import hashlib
import time

from ssh_auth import KEY
from setup_diagnostics import installation_stage

from PySide6.QtCore import QObject, Property, Signal, Slot

from qt_preferences import PrivateSettings


class Checklist(QObject):
    changed = Signal()
    paired = Signal()

    def __init__(self, manager):
        super().__init__(manager)
        self.manager = manager
        self.storage = PrivateSettings(manager.registry.directory / 'setup-progress.ini')
        self.key = ''
        self.last_account = self.last_diagnostics = None
        self.seen = ''
        self.last_probe = None
        self.last_success = None
        self.epoch = manager.selection_epoch
        manager.changed.connect(self.refresh)
        manager.accounts.changed.connect(self.refresh)
        self.refresh()

    def refresh(self):
        account = self.manager.accounts
        if account.test_key != self.key:
            self.key = account.test_key
            self.last_account = self.last_diagnostics = None
        if self.epoch != self.manager.selection_epoch:
            self.epoch = self.manager.selection_epoch
            self.seen = ''
            self.last_probe = self.last_success = None
        if self.key:
            report = self.manager.diagnostics
            if report and report is not self.last_diagnostics:
                self.last_diagnostics = report
                phase = report.get('first_boot', 'unavailable')
                installed = installation_stage(report)['canContinue']
                self.storage.setValue(self.key + 'recovery', phase in (
                    'recovery-required', 'package-busy', 'package-error', 'ssh-error', 'ssh-unconfirmed'))
                healthy = (installed and report.get('readonly_usb') is True and report.get('health_http') == 200
                           and report.get('website_http') == 401)
                self.storage.setValue(self.key + 'checked', self.manager.diagnostic_receipt if healthy else '')
                if report.get('tailscale') == 'connected':
                    self.storage.setValue(self.key + 'remote', 'connected')
                elif report.get('tailscale') == 'logged-out' and self.value('remote') == 'connected':
                    self.storage.setValue(self.key + 'remote', '')
            if account.phase == 'done' and account.context and account.context != self.last_account:
                self.last_account = account.context
                if account.result == 'private':
                    self.storage.setValue(self.key + 'remote', 'connected')
                if account.backup_state:
                    self.storage.setValue(self.key + 'backup',
                        'enabled' if account.backup_state == 'running' and account.result in
                        ('sample', 'running', 'cloud', 'waiting') else '')
                    folder = hashlib.sha256(account.destination.encode()).hexdigest()
                    if account.result == 'sample':
                        self.storage.setValue(self.key + 'verifiedFolder', folder)
                    elif (account.result in ('mismatch', 'missing', 'new') or
                          (account.destination and self.value('verifiedFolder') != folder)):
                        self.storage.setValue(self.key + 'verifiedFolder', None)
            elif account.phase != 'done':
                self.last_account = None
        self.changed.emit()

    def value(self, key):
        return self.storage.value(self.key + key, '', type=str) if self.key else ''

    @Slot(str)
    def skip(self, step):
        if self.key and step in ('remote', 'backup') and not self.value(step):
            self.storage.setValue(self.key + step, 'skipped')
            self.storage.sync()
            self.changed.emit()

    @Slot(str)
    def saveStep(self, step):
        if self.key and step in ('check', 'remote', 'public', 'filen', 'test', 'finish', ''):
            self.storage.setValue(self.key + 'step', step)
            self.changed.emit()

    def attempts(self):
        value = self.value('misses')
        return {'': 0, '0': 0, '1': 1}.get(value, 2)

    @Slot(bool)
    def watch(self, enabled):
        if self.key and (not enabled or self.manager.authentication == KEY):
            self.storage.setValue(self.key + 'watch', 'on' if enabled else '')
            self.changed.emit()
            if enabled:
                self.tick(False)

    def observe(self, kind, status, when):
        if not self.key or kind not in ('monitoring', 'diagnostics', 'connection'):
            return
        if status in ('MONITORING_COMPLETE', 'DIAGNOSTICS_COMPLETE', 'CONNECTED'):
            self.seen = when
            self.last_success = time.monotonic()
            if self.attempts():
                self.storage.setValue(self.key + 'misses', None)
        elif status == 'HOST_IDENTITY_REJECTED':
            self.storage.setValue(self.key + 'misses', '2')
            self.last_success = None
        else:
            self.last_success = None

    @Slot(bool, bool)
    def tick(self, minimized, suspended=False):
        m = self.manager
        now = time.monotonic()
        self.changed.emit()  # age the last successful reading even if checks are paused
        if m.site_time is not None and now - m.site_time >= 300:
            m.site_time = None
            m.changed.emit()
        if m.accounts.website_time is not None and not m.accounts.current_website():
            m.accounts.website_time = None
            m.accounts.changed.emit()
        if (suspended or not self.key or self.storage.failed or self.value('watch') != 'on'
                or m.authentication != KEY or m.closed or m.wizard or m.identity_issue
                or not m.context or m.password_session is not None or self.attempts() >= 2
                or m.update_controller.busy or m.update_controller.operationsBlocked
                or m.update_controller.operation_active(include_site=False)
                or not m.context_matches(m.context)):
            return
        if self.last_probe is not None and now - self.last_probe < (300 if minimized else 60):
            return
        # Claim before launch. Only a confirmed reading clears consecutive misses.
        if self.storage.setValue(self.key + 'misses', str(self.attempts() + 1)):
            self.last_probe = now
            m.check('monitoring')

    def prepared_print(self):
        from device_registry import fingerprint
        return fingerprint(self.manager.installation_controller.card_identity)

    @Property('QVariantMap', notify=changed)
    def state(self):
        # A saved receipt is history. Only the selected device's current
        # diagnostic report can offer Continue or mark the setup as ready.
        installed = bool(self.key and self.manager.diagnostic_receipt and
                         installation_stage(self.manager.diagnostics)['canContinue'])
        remote, backup = self.value('remote'), self.value('backup')
        checked = self.value('checked')
        sample = bool(self.value('verifiedFolder'))
        recovery = bool(self.key and self.storage.value(self.key + 'recovery', False, type=bool))
        ready = bool(not self.storage.failed and not recovery and installed and checked and remote in ('connected', 'skipped') and
                     (backup == 'skipped' or (backup == 'enabled' and sample)))
        return dict(saveFailed=self.storage.failed, recovery=recovery, installed=installed, remote=remote, backup=backup, checked=checked,
                    sample=sample, ready=ready, step=self.value('step'),
                    sameCard=bool(self.manager.context and getattr(self.manager.installation_controller, 'card_identity', '')
                                  and self.manager.context[2] == self.prepared_print()),
                    watch=self.value('watch') == 'on', paused=self.attempts() >= 2,
                    seen=self.seen, recent=self.last_success is not None and time.monotonic() - self.last_success < 90,
                    usb=(self.manager.diagnostics or {}).get('readonly_usb'),
                    protected=(self.manager.diagnostics or {}).get('website_http') == 401,
                    health=(self.manager.diagnostics or {}).get('health_http') == 200)
