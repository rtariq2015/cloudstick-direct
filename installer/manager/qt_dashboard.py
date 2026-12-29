"""Qt presentation for explicitly invoked Manager operations.

The queue timer only delivers results. Optional quiet checks use the setup controller.
No credential value enters this module or QML. PasswordSession owns ASKPASS.
"""
import hashlib
import json
import os
import queue
import sys
import time
from pathlib import Path

from PySide6.QtCore import QObject, Property, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QFont, QGuiApplication, QDesktopServices
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuickControls2 import QQuickStyle

import compatibility
import discovery
import setup_diagnostics
import service_control
from appearance import DARK, LIGHT, Appearance, service_presentation, system_theme
from connection_routes import ConnectionRoutes, MODES, validate_tailscale_address
from dashboard import SERVICE_LABELS, measurements, read_device
from device_integration import (
    LOCAL_ERRORS, Completion, FormError, UIJobs, check_enrollment, confirmed_fingerprint,
    enrollment_connection, finish_enrollment, identity_context, message, prepare_enrollment,
    receipt, save_enrollment, trusted_pairing_file,
)
from device_registry import EnrollmentBlocked, Registry, fingerprint, validate_public_key
from local_website import LocalWebsite
from qt_files import FilesController
from qt_accounts import Accounts
from terminal_session import existing_agent_context
from ssh_auth import CHOICES, KEY, PASSWORD, PasswordSession
from ssh_connection import inspect_device

try:
    import qt_terminal
except (ImportError, OSError):
    qt_terminal = None

CHECK_LABELS = {
    "supported_hardware": "Raspberry Pi Zero 2 W",
    "supported_architecture": "ARM64",
    "supported_os_version": "Debian / Raspberry Pi OS 13",
    "sufficient_storage": "Enough free system storage",
    "pi_account_matches": "Required pi account",
    "systemd_running": "systemd running",
    "fresh_installation_candidate": "No existing installation found",
}
FORM_DEFAULTS = dict(name="", host="", username="pi", port="22", tailscale="",
                     public_key="", expected="", acknowledged=False)


class ManagerBridge(QObject):
    changed = Signal()

    def __init__(self, registry, *, appearance_path=None, system_theme_resolver=system_theme):
        super().__init__()
        self.registry = registry
        self.routes = ConnectionRoutes(registry)
        self.appearance = Appearance(appearance_path or registry.directory / "appearance.json",
                                     system_theme_resolver)
        self.theme = self.appearance.resolve()
        self.results = queue.Queue()
        self.busy = False
        self.closed = False
        self.selection_epoch = 0
        self.diagnosing = False
        self.diagnostic_notice = ""
        self.diagnostic_revision = 0
        self.password_session = None
        self.jobs = UIJobs(self)
        self.selection = []
        self.mode = "automatic"
        self.authentication = KEY
        self.report = None
        self.report_receipt = ""
        self.website_restarting = False
        self.website_result = ""
        self.local_site = None
        self.local_starting = False
        self.local_message = ""
        self.diagnostics = None
        self.site_time = None
        self.diagnostic_receipt = ""
        self.last_tests = {}
        self.private_tests = {}
        self.status = "No reading. Select a device and explicitly refresh."
        self.result = "Registered does not mean connected. Checks require exactly one device."
        self.names = []
        self.labels = {}
        self.identity_issue = False
        self.device_check = ""
        self.details = "No device selected."
        self.private_address = ""
        self.context = None
        self.wizard = False
        self.wizard_epoch = 0
        self.step = 0
        self.form = dict(FORM_DEFAULTS)
        self.enrollment_auth = PASSWORD
        self.enrollment_connecting = False
        self.prepared_key = ""
        self.feedback = ""
        self.preview = "Derived fingerprint: unavailable"
        self.candidates = []
        self.discovering = False
        self.reload()
        try:
            previous = self.registry.connection_preferences()
            if previous and previous[0] in self.names:
                self.selectDevice(previous[0])
                self.restore_preferences()
                self.show_details()
        except LOCAL_ERRORS:
            self.status = "Check your connection settings in Devices."
        self.timer = QTimer(self)
        self.timer.setInterval(50)
        self.timer.timeout.connect(self.poll)
        self.timer.start()

    def name(self):
        return self.selection[0] if len(self.selection) == 1 else ""

    def snapshot(self):
        report = self.report or {}
        complete = report.get("status") == "MONITORING_COMPLETE"
        data = dict(cpu_percent=None, memory_total_bytes=None, memory_available_bytes=None,
                    root_total_bytes=None, root_available_bytes=None, temperature_c=None,
                    uptime_seconds=None, boot_target="", last_refreshed=self.report_receipt,
                    virtual_usb="Unavailable · not measured", services=[])
        if complete:
            data.update(cpu_percent=report.get("cpu_percent"),
                        memory_total_bytes=report.get("memory_total"),
                        memory_available_bytes=report.get("memory_available"),
                        root_total_bytes=report.get("storage_total"),
                        root_available_bytes=report.get("storage_available"),
                        temperature_c=report.get("temperature_c"),
                        uptime_seconds=report.get("uptime_seconds"), boot_target=report.get("boot_target", ""))
        for unit, label in SERVICE_LABELS.items():
            state = report.get("services", {}).get(unit, "unknown") if complete else "unknown"
            health, tag = service_presentation(state)
            data["services"].append(dict(label=label, state=state, health=health, tag=tag))
        return data

    @Property("QVariantMap", notify=changed)
    def state(self):
        theme = DARK if self.theme == "Dark" else LIGHT
        return dict(names=self.names, selection=self.selection, selected=self.name(), mode=self.mode,
                    authentication=self.authentication, authChoices=list(CHOICES), busy=self.busy,
                    canCheck=bool(self.name()) and not self.busy, theme=self.theme,
                    canCancel=self.busy and not self.website_restarting,
                    localStarting=self.local_starting,
                    localAddress=self.local_site.address() if self.local_site and not self.local_starting else "",
                    localMessage=self.local_message,
                    websiteRestarting=self.website_restarting, websiteResult=self.website_result,
                    websiteApproval=self.website_approval(),
                    appearance=self.appearance.choice, status=self.status, result=self.result,
                    details=self.details, privateAddress=self.private_address,
                    privateOnly=bool(self.context and self.context[3] == self.private_address),
                    selectedLabel=self.labels.get(self.name(), self.name()),
                    identityIssue=self.identity_issue, deviceCheck=self.device_check,
                    rows=[dict(name=n, label=self.labels.get(n, n),
                               receipt=self.last_tests.get(n, "Check not run")) for n in self.names],
                    data=self.snapshot(), hasReport=self.report is not None,
                    diagnosing=self.busy and self.diagnosing, diagnosticNotice=self.diagnostic_notice,
                    diagnosticRows=setup_diagnostics.rows(self.diagnostics),
                    sharedSummary=setup_diagnostics.shared_summary(self.diagnostics),
                    installationStage=setup_diagnostics.installation_stage(self.diagnostics),
                    diagnosticReceipt=self.diagnostic_receipt,
                    canExportDiagnostics=bool(self.diagnostics) and not self.busy,
                    diagnosticVersion=(self.diagnostics or {}).get('installer_version', ''),
                    configuredWebsite=self.site("public_origin"), privateWebsite=self.site("private_origin"),
                    serviceColors=dict(active=theme["success"], inactive=theme["muted"],
                                       failed=theme["danger"], transition=theme["transition"],
                                       **{"not-installed": theme["warning"]},
                                       masked=theme["purple"], unknown=theme["muted"]),
                    preparedPairing=bool(self.prepared_key), wizard=self.wizard, step=self.step, form=self.form, feedback=self.feedback,
                    preview=self.preview,
                    enrollmentAuth=self.enrollment_auth, enrollmentConnecting=self.enrollment_connecting,
                    discovering=self.discovering,
                    candidates=[self.candidate_label(candidate) for candidate in self.candidates])

    @staticmethod
    def candidate_label(candidate):
        if candidate.source == "neighbor":
            return f"{candidate.address} · Recently seen"
        if candidate.source == "tailscale":
            return f"{candidate.hostname} · {candidate.address}"
        return f"{candidate.hostname} · {candidate.address}:{candidate.port}"

    def update_job_controls(self):
        if not self.busy:
            self.discovering = self.diagnosing = False
        self.changed.emit()

    def cancel_password(self):
        if self.password_session is not None:
            self.password_session.cancel()
            self.password_session = None

    @Slot()
    def stopDiagnostics(self):
        # Discard only this reading. Keep any open website and account session intact.
        if self.busy and self.diagnosing:
            self.diagnosing = False
            self.cancel_password()
            self.diagnostic_notice = "Check cancelled."
            self.changed.emit()

    def invalidate(self):
        self.diagnosing = False
        self.diagnostic_notice = ""
        self.drop_local_site()
        self.selection_epoch += 1
        if hasattr(self, 'accounts'):
            if self.accounts.busy:
                self.accounts.cancel()
            else:
                self.accounts.reset()
                self.accounts.changed.emit()
        self.identity_issue = False
        self.device_check = ""
        self.website_result = ""
        self.cancel_password()
        self.report = None
        self.report_receipt = ""
        self.diagnostics = None
        self.site_time = None
        self.diagnostic_receipt = ""
        self.status = "Selection changed. Refresh for a new reading."
        self.result = "Selection changed. Start an explicit check for a new result."
        self.show_details()
        self.changed.emit()

    def show_details(self):
        self.context = None
        self.private_address = ""
        self.details = "Select exactly one device for details and read-only checks."
        if not self.name():
            return
        try:
            record = self.registry.get(self.name())
            self.private_address = self.routes.get_tailscale(self.name()) or ""
            self.context = identity_context(self.registry, self.routes, self.name(), self.mode)
            private_result = self.private_tests.get((self.name(), self.private_address), "unverified")
            if record["host"] == self.private_address:
                self.details = f"{self.name()} · Private access only · {self.private_address} · {private_result}"
                return
            self.details = (f"{self.name()} · registered, not a live connection\n"
                            f"Local: {record['username']}@{record['host']} · SSH port {record['port']}\n"
                            f"Pinned host fingerprint: {record['fingerprint']}\n"
                            f"Private address: {self.private_address or 'Not saved'} · {private_result}")
        except LOCAL_ERRORS:
            self.details = "Registered device details are unavailable. No connection was made."

    @Slot()
    def reload(self):
        try:
            self.names = self.registry.names()
            self.labels = self.registry.display_labels()
            selected = [n for n in self.selection if n in self.names]
            if not selected and not self.selection and self.names:
                selected = [self.names[0]]
            old_context = self.context
            changed = selected != self.selection
            self.selection = selected
            self.show_details()
            if changed or old_context != self.context:
                self.invalidate()
        except LOCAL_ERRORS:
            self.names = []
            self.selection = []
            self.invalidate()
            self.status = "Private device registry unavailable. No connection was made."
        self.changed.emit()

    @Slot(str, str, result=bool)
    def renameSelectedDevice(self, name, label):
        if self.busy or name != self.name() or not self.context or not self.context_matches(self.context):
            return False
        try:
            self.registry.set_display_label(name, self.context[2], label)
            self.labels = self.registry.display_labels()
        except LOCAL_ERRORS:
            return False
        self.changed.emit()
        return True

    def restore_preferences(self):
        if not self.name():
            return
        self.mode, self.authentication = 'automatic', KEY
        try:
            saved = self.registry.connection_preferences(self.name())
            if saved and saved[1] in MODES and saved[2] in CHOICES:
                self.mode, self.authentication = saved[1:]
            elif self.registry.get(self.name())['host'] == self.routes.get_tailscale(self.name()):
                self.mode = 'tailscale'
        except LOCAL_ERRORS:
            self.status = "Could not read saved connection choices."

    def save_preferences(self):
        if self.name() and self.context:
            try:
                self.registry.remember_connection(self.name(), self.context[2], self.mode, self.authentication)
            except LOCAL_ERRORS:
                self.status = "Could not save the connection choices."
                self.changed.emit()

    @Slot(str)
    def selectDevice(self, name):
        selection = [name] if name in self.names else []
        if selection != self.selection:
            self.selection = selection
            self.restore_preferences()
            self.invalidate()
            self.save_preferences()

    @Slot(str, bool, bool)
    def selectRow(self, name, additive, range_select):
        if name not in self.names:
            return
        if range_select and self.selection:
            start, end = sorted((self.names.index(self.selection[0]), self.names.index(name)))
            selected = self.names[start:end + 1]
        elif additive:
            selected = [n for n in self.selection if n != name] if name in self.selection else self.selection + [name]
        else:
            selected = [name]
        if selected != self.selection:
            self.selection = selected
            self.restore_preferences()
            self.invalidate()
            self.save_preferences()

    @Slot(str)
    def setRoute(self, mode):
        if mode in MODES and mode != self.mode:
            self.mode = mode
            self.invalidate()
            self.save_preferences()

    @Slot()
    def trySavedKey(self):
        """Only remember key mode after an explicit check against the saved identity."""
        if (self.busy or self.closed or self.wizard or self.identity_issue or not self.context
                or self.authentication != PASSWORD or self.update_controller.operationsBlocked
                or self.update_controller.operation_active() or not self.context_matches(self.context)):
            return
        context, epoch = self.context, self.selection_epoch
        self.status = "Checking whether this computer already has a sign-in key for this Pi…"

        def work():
            if self.service_agent_resolver is None:
                return {}
            agent, _ = self.service_agent_resolver()

            def probe(device, known_hosts):
                return inspect_device(device, known_hosts, agent=agent, agent_only=True)

            return self.routes.inspect(context[0], probe, mode=context[1])

        def complete(report):
            if report.get("status") == "CONNECTED" and report.get("connected") is True:
                self.setAuthentication(KEY)
                self.deliver("connection", context[0], context[1], report)
                self.status = "Sign-in key verified. Manager can reuse it while it is available."
            elif report.get("status") == "HOST_IDENTITY_REJECTED":
                self.deliver("connection", context[0], context[1], report)
            else:
                self.status = "No working sign-in key found. Continue with your Pi password."

        self.jobs.start(work, complete, lambda: self.selection_epoch == epoch and self.context_matches(context))

    @Slot(str)
    def setAuthentication(self, authentication):
        if authentication in CHOICES and authentication != self.authentication:
            self.authentication = authentication
            self.invalidate()
            self.save_preferences()

    @Slot(str)
    def setAppearance(self, choice):
        try:
            self.appearance.save(choice)
            self.theme = self.appearance.resolve()
            if self.appearance.error:
                self.status = self.appearance.error
        except (OSError, ValueError):
            self.status = "Appearance preference could not be saved."
        self.changed.emit()

    @Slot()
    def resolveAppearance(self):
        self.theme = self.appearance.resolve()
        self.changed.emit()

    @Slot()
    def cancel(self):
        if self.website_restarting:
            return
        self.invalidate()
        self.status = "Check cancelled. Waiting for the bounded worker to finish." if self.busy else "No active check."
        self.changed.emit()

    def context_matches(self, context):
        try:
            return context == identity_context(self.registry, self.routes, context[0], context[1])
        except LOCAL_ERRORS:
            return False

    def website_approval(self):
        if (self.closed or self.busy or not self.context or self.mode not in ("local", "tailscale")
                or self.authentication != KEY or getattr(self, "service_agent_resolver", None) is None):
            return ""
        updates = getattr(self, 'update_controller', None)
        if updates is not None and (updates.operationsBlocked or updates.operation_active()):
            return ""
        services = (self.report or {}).get("services", {})
        if services.get(service_control.WEBSITE) != "active":
            return ""
        data = json.dumps([self.context, self.selection_epoch, self.report_receipt]).encode()
        return hashlib.sha256(data).hexdigest()

    @Slot(str)
    def restartWebsite(self, approval):
        if not approval or approval != self.website_approval():
            return
        context = self.context
        epoch = self.selection_epoch
        self.website_restarting = True
        self.website_result = f"Restarting the website on {context[0]}. CloudStick will then check that it responds."
        self.report = None
        self.report_receipt = ""
        self.diagnostics = None
        self.diagnostic_receipt = ""

        def work():
            try:
                agent, _ = self.service_agent_resolver()
            except LOCAL_ERRORS + (RuntimeError,):
                return {"status": "WEBSITE_KEY_UNAVAILABLE"}
            try:
                return service_control.restart_website(self.routes, context[0], mode=context[1],
                                                       approved=True, context=context, agent=agent)
            except LOCAL_ERRORS:
                return {"status": "WEBSITE_TARGET_UNAVAILABLE"}

        self.jobs.start(work, lambda result: self.website_restart_finished(context, epoch, result))

    def website_restart_finished(self, context, epoch, result):
        self.website_restarting = False
        if epoch != self.selection_epoch or not self.context_matches(context):
            self.website_result = ""
            return
        self.website_result = {
            "WEBSITE_RESTART_VERIFIED": "Website restarted. Its password prompt responded.",
            "WEBSITE_NOT_AVAILABLE": "This CloudStick does not have the supported website service.",
            "WEBSITE_REVIEW_REQUIRED": "The website was inactive. Run diagnostics before proceeding.",
            "RESTART_NOT_CONFIRMED": "The device did not confirm the restart. Run diagnostics before trying again.",
            "WEBSITE_KEY_UNAVAILABLE": "The existing SSH key is unavailable. Check your connection in Devices.",
            "WEBSITE_TARGET_UNAVAILABLE": "The device changed or could not be verified. Check it in Devices.",
        }.get(result.get("status"), "The restart outcome is unknown. Run diagnostics before trying again.")

    @Slot(str)
    def check(self, kind):
        if hasattr(self, 'update_controller') and (self.update_controller.state['installing'] or self.update_controller.state['recovery']):
            return
        if self.closed or self.busy or not self.name() or kind not in ("monitoring", "connection", "compatibility", "diagnostics"):
            return
        name, mode, epoch, auth = self.name(), self.mode, self.selection_epoch, self.authentication
        try:
            context = identity_context(self.registry, self.routes, name, mode)
        except LOCAL_ERRORS:
            if kind in ("diagnostics", "monitoring", "connection"):
                self.diagnostics = None
                self.diagnostic_receipt = ""
                self.site_time = None
            self.status = "Registered device details are unavailable. No connection was made."
            self.diagnostic_notice = self.status
            self.changed.emit()
            return
        if (auth != KEY and ((hasattr(self, "accounts") and self.accounts.password_busy()) or (hasattr(self, "terminal_controller")
                and self.terminal_controller.password_busy()) or
                (hasattr(self, "files_controller") and self.files_controller.password_busy()))):
            self.status = "Finish the existing Terminal or Files password session before another password prompt."
            self.diagnostic_notice = self.status
            self.changed.emit()
            return
        self.cancel_password()
        session = None if auth == KEY else PasswordSession(self.theme)
        self.password_session = session
        self.status = f"Checking {name} · {mode}. No remote changes requested."
        self.result = self.status
        self.diagnostic_notice = ""
        self.diagnosing = kind == "diagnostics"
        if self.diagnosing:
            self.report = None
            self.report_receipt = ""
            self.device_check = ""
            if hasattr(self, "accounts"):
                self.accounts.website_time = None
                self.accounts.changed.emit()
            self.site_time = None
            self.diagnostics = None
            self.diagnostic_receipt = ""
        if kind == "monitoring":
            self.report = None
            self.report_receipt = ""
            work = (lambda: read_device(self.routes, name, mode)) if auth == KEY else (
                lambda: read_device(self.routes, name, mode, authentication=auth, password_session=session))
        else:
            probe = (inspect_device if kind == "connection" else setup_diagnostics.inspect_remote
                     if kind == "diagnostics" else compatibility.inspect_remote)
            work = (lambda: self.routes.inspect(name, probe, mode=mode)) if auth == KEY else (
                lambda: self.routes.inspect(name, probe, mode=mode, authentication=auth, password_session=session))
        self.jobs.start(work, lambda report: self.deliver(kind, name, mode, report),
                        lambda: not self.closed and epoch == self.selection_epoch and self.selection == [name]
                        and (kind != "diagnostics" or self.diagnosing)
                        and mode == self.mode and auth == self.authentication and self.context_matches(context))

    def deliver(self, kind, name, mode, report):
        self.cancel_password()
        observed = report.get("connection_route", "Unavailable")
        when = receipt()
        status = report.get("status")
        expected = {"connection": "CONNECTED", "monitoring": "MONITORING_COMPLETE",
                    "diagnostics": "DIAGNOSTICS_COMPLETE"}
        if kind in expected:
            success = status == expected[kind] and (kind != "connection" or report.get("connected") is True)
            if hasattr(self, "checklist"):
                self.checklist.observe(kind, status if success or status == "HOST_IDENTITY_REJECTED"
                                       else "UNCONFIRMED", when)
            if not success:
                # Invalidate the installation decision before notifying any
                # dependent view. Reconnecting alone cannot restore Continue.
                self.diagnostics = None
                self.diagnostic_receipt = ""
                self.site_time = None
                if hasattr(self, "accounts"):
                    self.accounts.website_time = None
                    self.accounts.changed.emit()
            self.identity_issue = status == "HOST_IDENTITY_REJECTED"
            if self.identity_issue:
                self.drop_local_site()
                self.report = self.diagnostics = None
                self.report_receipt = self.diagnostic_receipt = ""
            self.device_check = ("Identity needs review" if self.identity_issue else
                                 "Last check reached this device" if success else
                                 "Last connection check failed")
        lines = [f"{name} · requested {mode} · observed route: {observed}",
                 f"Last {kind} check received: {when} (manager receipt)", message(report)]
        if kind == "monitoring":
            self.report = report if report.get("status") == "MONITORING_COMPLETE" else None
            self.report_receipt = when
            self.status = f"Last-read snapshot received via {observed}. Refresh for a new reading." if self.report else message(report)
            if self.report:
                lines.append(" · ".join(f"{label}: {value}" for label, value in zip(
                    ("CPU", "RAM", "Root disk", "Temperature"), measurements(report))))
                lines.append("Last-read values, not live. View services on Overview.")
        elif kind == "diagnostics":
            self.diagnostic_revision += 1
            self.diagnostics = report if report.get('status') == 'DIAGNOSTICS_COMPLETE' else None
            self.site_time = time.monotonic() if self.diagnostics else None
            self.diagnostic_receipt = when if self.diagnostics else ''
            if self.diagnostics:
                self.report = report['system']
                self.report_receipt = when
                self.status = 'Checks received. Review each result below; untested functions remain unverified.'
                lines.append('Service readings do not establish completed installation or backup integrity.')
            else:
                self.status = "Couldn’t check your CloudStick. Check your connection and sign-in method."
                if status == "AUTHENTICATION_REQUIRED" and self.authentication != KEY:
                    self.status = "Pi sign-in didn’t finish. Try again and use Alt+Tab to find the Pi password window."
                self.diagnostic_notice = self.status
        elif kind == "connection":
            ok = report.get("status") == "CONNECTED" and report.get("connected") is True
            self.last_tests[name] = ("Last test succeeded" if ok else "Last test failed") + f" · {when} · not live"
            if observed == "tailscale":
                self.private_tests[(name, self.private_address)] = self.last_tests[name]
                self.show_details()
            for key, label in (("hostname", "Observed hostname"), ("model", "Hardware"), ("architecture", "Architecture")):
                lines.append(f"{label}: {report.get('identity', {}).get(key, 'Unavailable')}")
            self.status = message(report)
        else:
            for key, label in (("hardware", "Hardware"), ("kernel", "Kernel"),
                               ("available_storage", "Free system storage (bytes)"),
                               ("available_memory", "Available memory (bytes)"),
                               ("usb_controller_available", "USB controller available")):
                lines.append(f"{label}: {report.get(key, 'Unavailable')}")
            checks = report.get("checks", {})
            for key, label in CHECK_LABELS.items():
                value = "Unavailable" if key not in checks else "Passed" if checks[key] is True else "Needs review"
                lines.append(f"{label}: {value}")
            lines.append("OS version / architecture text: unavailable in this assessment. No installation is authorized.")
            self.status = message(report)
        self.result = "\n".join(lines)
        self.changed.emit()

    @Slot(result="QVariantMap")
    def previewDiagnostics(self):
        if (self.closed or self.busy or not self.diagnostics or not self.context
                or not self.context_matches(self.context)):
            return {}
        try:
            summary, document = setup_diagnostics.report_preview(self.diagnostics, self.diagnostic_receipt)
        except (ValueError, KeyError, TypeError):
            return {}
        token = hashlib.sha256(f"{self.selection_epoch}/{self.diagnostic_revision}/{document}".encode()).hexdigest()
        return {"summary": summary, "document": document, "token": token}

    @Slot(str, result=bool)
    def exportDiagnostics(self, token):
        preview = self.previewDiagnostics()
        if not token or token != preview.get("token"):
            self.status = 'The device or results changed. Open a new report preview.'
            self.changed.emit()
            return False
        try:
            path = setup_diagnostics.export_report(self.registry.directory, self.diagnostics, self.diagnostic_receipt)
        except (OSError, ValueError, KeyError, TypeError):
            self.status = 'Could not save the support report. Check your private application storage.'
            self.changed.emit()
            return False
        self.diagnostic_revision += 1
        self.status = 'Support report saved to ' + str(path)
        self.changed.emit()
        return True

    def drop_local_site(self, message=""):
        if self.local_site:
            self.local_site.close()
        self.local_site = None
        self.local_starting = False
        self.local_message = message

    @Slot()
    def closeLocalSite(self):
        self.drop_local_site("Link closed. You can close the browser tab.")
        self.changed.emit()

    @Slot(bool)
    def useLocalSite(self, copy):
        updates = self.update_controller
        if (self.closed or self.busy or self.identity_issue or self.wizard
                or updates.busy or updates.operationsBlocked or not self.context
                or not self.context_matches(self.context)):
            self.local_message = "Check the selected CloudStick and finish any open task first."
            self.changed.emit()
            return
        if self.local_site:
            self.show_local_site(copy)
            return
        if copy or updates.operation_active():
            self.local_message = "Finish the current task, then open the website on this computer."
            self.changed.emit()
            return
        try:
            site = LocalWebsite(self.routes, self.context, self.authentication, self.theme,
                                self.service_agent_resolver)
        except LOCAL_ERRORS:
            self.local_message = "Choose the device again and check its connection."
            self.changed.emit()
            return
        epoch = self.selection_epoch
        self.local_site = site
        self.local_starting = True
        self.local_message = "Connecting to your Pi and checking the website password screen…"

        def complete(report):
            if self.local_site is not site:
                site.close()
                return
            self.local_starting = False
            if (epoch != self.selection_epoch or report.get("ready") is not True
                    or not self.context_matches(site.route.context)):
                self.drop_local_site(site.result)
                return
            self.show_local_site(False)

        self.jobs.start(site.start, complete)

    def show_local_site(self, copy):
        site = self.local_site
        url = site.address()
        if not url or not self.context_matches(site.route.context) or not site.alive():
            self.drop_local_site("Connection ended. Open the website again.")
        elif copy:
            QGuiApplication.clipboard().setText(url)
            self.local_message = "Link copied. It only works on this computer."
        elif QDesktopServices.openUrl(QUrl(url)):
            self.local_message = "Use your website login in the browser. Keep Manager open."
        else:
            self.local_message = "Copy the link and open it in your browser."
        self.changed.emit()

    def site(self, field):
        if (self.site_time is None or time.monotonic() - self.site_time >= 300
                or self.identity_issue or not self.diagnostics or self.diagnostics.get("website_http") != 401):
            return ""
        return self.diagnostics.get(field, "")

    @Slot(bool, bool)
    def useWebsite(self, private, copy):
        url = self.site("private_origin" if private else "public_origin")
        if not url or not self.context or self.busy or not self.context_matches(self.context):
            self.status = "Check website settings again to refresh the address."
        elif copy:
            QGuiApplication.clipboard().setText(url)
            self.status = "Website link copied."
        elif not QDesktopServices.openUrl(QUrl(url)):
            self.status = "Could not open a browser. Copy the link instead."
        self.changed.emit()

    @Slot()
    def copyConfiguredWebsite(self):
        self.useWebsite(False, True)

    @Slot()
    def openConfiguredWebsite(self):
        self.useWebsite(False, False)

    @Slot(str)
    def savePrivateAddress(self, address):
        if self.busy or not self.name():
            return
        try:
            address = validate_tailscale_address(address)
            self.routes.register_tailscale(self.name(), address)
        except LOCAL_ERRORS:
            self.result = "Private address was not saved. Use a distinct 100.64.0.0/10 address or full MagicDNS name; check private storage."
        else:
            self.last_tests.pop(self.name(), None)
            self.private_tests.pop((self.name(), address), None)
            self.invalidate()
            self.result = "Private address saved · unverified. No connection was made."
        self.changed.emit()

    @Slot()
    def findForSetup(self):
        if self.busy or self.closed or self.wizard or self.update_controller.operationsBlocked:
            return
        self.openEnrollment()
        self.prepared_key = getattr(self.installation_controller, "card_identity", "")
        if self.prepared_key:
            self.form["host"] = self.installation_controller.network_hint
        self.discover()

    @Slot()
    def openEnrollment(self):
        if self.busy or self.closed:
            return
        self.wizard_epoch += 1
        self.wizard = True
        self.prepared_key = ""
        self.form = dict(FORM_DEFAULTS)
        self.enrollment_auth = PASSWORD
        self.step = 0
        self.feedback = ""
        self.preview = "Derived fingerprint: unavailable"
        self.candidates = []
        self.changed.emit()

    @Slot()
    def closeEnrollment(self):
        if self.enrollment_connecting:
            self.cancel_password()
            self.enrollment_connecting = False
        self.discovering = False
        self.candidates = []
        self.wizard = False
        self.prepared_key = ""
        self.wizard_epoch += 1
        self.changed.emit()

    @Slot(str, str)
    def setField(self, key, value):
        if self.wizard and not self.busy and key in FORM_DEFAULTS and key != "acknowledged":
            self.form[key] = value

    @Slot(str)
    def setEnrollmentAuth(self, authentication):
        if self.wizard and not self.busy and authentication in CHOICES:
            self.enrollment_auth = authentication
            self.changed.emit()

    @Slot(bool)
    def acknowledge(self, value):
        if self.wizard and not self.busy:
            self.form["acknowledged"] = value

    @Slot(QUrl)
    def importPairing(self, url):
        if self.prepared_key or not self.wizard or self.busy or self.step != 1 or not url.isLocalFile() or url.host():
            return
        epoch = self.wizard_epoch
        self.form.update(expected="", public_key="", acknowledged=False)
        self.feedback = "Checking the selected public pairing file…"
        path = url.toLocalFile()

        def deliver(result):
            if not result.get("public_key"):
                self.feedback = "Choose a valid CloudStick public pairing file from trusted media."
            else:
                self.form.update(result)
                self.feedback = "Pairing file read. Confirm its source before connecting."
            self.changed.emit()

        self.jobs.start(lambda: trusted_pairing_file(path), deliver,
                        lambda: self.wizard and epoch == self.wizard_epoch and self.step == 1)

    @Slot()
    def previewFingerprint(self):
        try:
            self.preview = "Derived fingerprint: " + fingerprint(self.form["public_key"])
        except LOCAL_ERRORS:
            self.preview = "Enter a valid Ed25519 public host key without a comment."
        self.changed.emit()

    @Slot()
    def previousEnrollment(self):
        if self.wizard and not self.busy and self.step == 1:
            self.step = 0
            self.form.update(public_key="", expected="", acknowledged=False)
            self.preview = "Derived fingerprint: unavailable"
            self.feedback = ""
            self.changed.emit()

    @Slot()
    def advanceEnrollment(self):
        if not self.wizard or self.busy:
            return
        update = getattr(self, "update_controller", None)
        if update is not None and (update.state["installing"] or update.state["recovery"]):
            self.feedback = "Finish the Manager update before connecting to a device."
            self.changed.emit()
            return
        try:
            connection = enrollment_connection(
                *(self.form[k] for k in ("name", "host", "username", "port", "tailscale"))
            )
            existing = self.routes.find_enrollment(connection.device, connection.tailscale)
            if self.prepared_key:
                if existing and existing[0]["public_key"] != self.prepared_key:
                    raise FormError("That address belongs to a different saved CloudStick. Check the device before continuing.")
                self.form.update(public_key=self.prepared_key, expected=fingerprint(self.prepared_key))
            if self.step == 0 and (not existing or self.prepared_key):
                self.step = 1
                self.feedback = ""
                self.changed.emit()
                return
            if existing:
                record, _ = existing
                expected, key = record["fingerprint"], record["public_key"]
            else:
                expected, key = "", ""
            if self.step == 1:
                if not self.form["acknowledged"]:
                    raise FormError("Confirm that you checked the fingerprint independently.")
                confirmed = confirmed_fingerprint(self.form["expected"])
                if expected and confirmed != expected:
                    raise FormError("The entered fingerprint differs from the saved device identity.")
                expected = confirmed
                if not key and self.form["public_key"].strip():
                    key = validate_public_key(self.form["public_key"].strip())
        except (FormError, EnrollmentBlocked) as error:
            self.feedback = str(error)
            self.changed.emit()
            return
        except LOCAL_ERRORS:
            self.feedback = "The device details could not be checked. Review the fields and try again."
            self.changed.emit()
            return

        auth = self.enrollment_auth
        if auth == PASSWORD and any(controller is not None and controller.password_busy()
                                    for controller in (getattr(self, "accounts", None), getattr(self, "terminal_controller", None),
                                                       getattr(self, "files_controller", None))):
            self.feedback = "Finish the current password prompt before connecting another device."
            self.changed.emit()
            return
        epoch = self.wizard_epoch
        session = PasswordSession(self.theme) if auth == PASSWORD else None
        self.password_session = session
        self.enrollment_connecting = True
        self.feedback = ("Checking identity. Enter the Pi password when prompted."
                         if session else "Checking identity and signing in with your SSH key…")
        self.jobs.start(lambda: check_enrollment(connection, expected, key, auth, session),
                        lambda report: self.enrollment_connected(connection, existing, expected, auth, report),
                        lambda: self.wizard and epoch == self.wizard_epoch)

    def enrollment_connected(self, connection, existing, expected, auth, report):
        self.enrollment_connecting = False
        self.cancel_password()
        if report.get("status") != "CONNECTED" or report.get("connected") is not True:
            self.feedback = message(report)
            return
        try:
            name = finish_enrollment(self.registry, self.routes, connection, existing, expected, report)
        except LOCAL_ERRORS:
            self.feedback = "SSH connected, but Manager could not save this entry. Check for a duplicate or changed device."
            return
        self.reload()
        self.selectDevice(name)
        self.setRoute(connection.route)
        self.setAuthentication(auth)
        self.save_preferences()
        self.deliver("connection", name, connection.route, report)
        self.closeEnrollment()
        if hasattr(self, "checklist"):
            self.checklist.paired.emit()

    @Slot()
    def saveEnrollmentOffline(self):
        if self.prepared_key or not self.wizard or self.busy or self.step != 1:
            return
        update = getattr(self, "update_controller", None)
        if update is not None and (update.state["installing"] or update.state["recovery"]):
            self.feedback = "Finish the Manager update before saving a device."
            self.changed.emit()
            return
        try:
            values = [self.form[k] for k in ("name", "host", "username", "port", "tailscale",
                                                    "public_key", "expected", "acknowledged")]
            draft = prepare_enrollment(*values)
            saved, self.feedback = save_enrollment(self.registry, self.routes, draft)
            if saved:
                self.reload()
                self.selectDevice(draft.name)
                self.result = self.feedback
                self.closeEnrollment()
                return
        except FormError as error:
            self.feedback = str(error)
        self.changed.emit()

    @Slot()
    def savedAddresses(self):
        if self.busy or not self.wizard or self.step:
            return
        rows = []
        try:
            for name in self.names[:32]:
                record = self.registry.get(name)
                private = self.routes.get_tailscale(name)
                if record["host"] != private:
                    rows.append(discovery.Candidate(name, record["host"], record["port"], source="saved"))
                if private:
                    rows.append(discovery.Candidate(name, private, record["port"], source="saved-private"))
        except LOCAL_ERRORS:
            self.feedback = "Review the saved device details before connecting."
        else:
            self.candidates = rows
            self.feedback = "Choose a saved connection. Manager will check the saved identity."
        self.changed.emit()

    @Slot()
    def discover(self):
        self.start_discovery(discovery.discover, "Looking for CloudSticks and recent devices on your local network…")

    @Slot()
    def discoverTailscale(self):
        self.start_discovery(discovery.discover_tailscale, "Reading this laptop’s Tailscale device list…")

    def start_discovery(self, work, status):
        if self.closed or self.busy or not self.wizard or self.step != 0:
            return
        epoch = self.wizard_epoch
        self.candidates = []
        self.discovering = True
        self.feedback = status
        self.jobs.start(work, self.discovery_result,
                        lambda: self.wizard and epoch == self.wizard_epoch and not self.closed)

    @Slot()
    def cancelDiscovery(self):
        if self.discovering:
            self.discovering = False
            self.wizard_epoch += 1
            self.feedback = "Device search cancelled."
            self.changed.emit()

    def discovery_result(self, report):
        self.candidates = report.get("candidates", []) if report.get("status") == "COMPLETED" else []
        if self.prepared_key:
            hint = self.form["host"]
            matches = [i for i, c in enumerate(self.candidates) if c.source == "cloudstick"
                       and (not hint or c.hostname == hint)]
            if len(matches) == 1:
                self.useCandidate(matches[0])
                self.feedback = "Found a possible CloudStick. Continue to check it against the card you prepared."
                self.changed.emit()
                return
            if hint and hint == self.installation_controller.network_hint:
                self.feedback = "The card supplied a local name. You can check this address even if the search missed the Pi."
                self.changed.emit()
                return
        if report.get("status") == "COMPLETED":
            self.feedback = ("Choose a device or enter an address. Its identity still needs verification."
                             if self.candidates else "No matches. The device may still be online. Check for guest network isolation or enter its address.")
            if report.get("interface"):
                detail = "Service search unavailable. " if not report.get("service_search") else ""
                self.feedback = f"Network {report['interface']} · " + detail + self.feedback
        else:
            self.feedback = message(report)
        self.changed.emit()

    @Slot(int)
    def useCandidate(self, index):
        if self.busy or not self.wizard or self.step != 0 or not 0 <= index < len(self.candidates):
            return
        try:
            candidate = self.candidates[index]
            if candidate.source.startswith("saved"):
                record = self.registry.get(candidate.hostname)
                current = record["host"] if candidate.source == "saved" else self.routes.get_tailscale(candidate.hostname)
                if candidate.address != current or record["port"] != candidate.port:
                    raise ValueError("Changed saved address")
            else:
                device = discovery.select_candidate(candidate, self.form["username"])
        except LOCAL_ERRORS:
            self.feedback = "Candidate or username invalid. Enter connection details manually."
        else:
            if candidate.source in ("saved", "saved-private"):
                self.form.update(name=record["name"], host=candidate.address if candidate.source == "saved" else "",
                                 tailscale=candidate.address if candidate.source == "saved-private" else "",
                                 username=record["username"], port=str(candidate.port))
                self.feedback = "Saved address selected."
            elif candidate.source == "tailscale":
                self.form["tailscale"] = device.host
                self.feedback = "Private address selected. A local address is optional."
            else:
                self.form.update(host=device.host, port=str(device.port), tailscale="")
                self.feedback = "Candidate copied · untrusted. Verify its identity independently before saving."
            self.form.update(public_key="", expected="", acknowledged=False)
            self.preview = "Derived fingerprint: unavailable"
        self.changed.emit()

    @Slot()
    def poll(self):
        if self.closed:
            return
        if self.local_site and not self.local_starting and not self.local_site.alive():
            self.drop_local_site("The website link closed. Open it again when you need it.")
            self.changed.emit()
        try:
            completion = self.results.get_nowait()
        except queue.Empty:
            return
        if isinstance(completion, Completion):
            self.jobs.complete(completion)

    @Slot()
    def close(self):
        if self.closed:
            return
        self.closed = True
        self.drop_local_site()
        if hasattr(self, "accounts"):
            self.accounts.close()
        if hasattr(self, "terminal_controller"):
            self.terminal_controller.close()
        if hasattr(self, "files_controller"):
            self.files_controller.close()
        if hasattr(self, "installation_controller"):
            self.installation_controller.close()
        if hasattr(self, 'update_controller'):
            self.update_controller.close()
        self.cancel_password()
        self.wizard = False
        self.prepared_key = ""
        self.wizard_epoch += 1
        self.timer.stop()


def load_window(engine, bridge, *, terminal_controller=None, files_controller=None, agent_resolver=None,
                installation_controller=None):
    if installation_controller is None:
        from qt_installation import InstallationController
        installation_controller = InstallationController(bridge, parent=bridge)
    bridge.installation_controller = installation_controller
    bridge.service_agent_resolver = agent_resolver
    from qt_updates import UpdateController
    bridge.update_controller = UpdateController(bridge, parent=bridge)
    bridge.changed.connect(bridge.update_controller.changed.emit)
    installation_controller.changed.connect(bridge.update_controller.changed.emit)
    engine.rootContext().setContextProperty('updates', bridge.update_controller)
    bridge.update_controller.restartReady.connect(QGuiApplication.quit)
    engine.rootContext().setContextProperty("installationController", installation_controller)
    available = qt_terminal is not None and qt_terminal._PREPARED
    if terminal_controller is None and qt_terminal is not None:
        terminal_controller = qt_terminal.TerminalController(
            bridge.routes, available=available, agent_resolver=agent_resolver,
            password_guard=lambda: bridge.busy or bridge.password_session is not None, parent=bridge)
    if files_controller is None:
        files_controller = FilesController(bridge.routes, agent_resolver=agent_resolver, parent=bridge)
    files_controller.operation_guard = lambda: bridge.update_controller.operationsBlocked or bridge.website_restarting
    files_controller.selection_epoch = lambda: bridge.selection_epoch
    bridge.files_controller = files_controller
    files_controller.changed.connect(bridge.update_controller.changed.emit)
    bridge.accounts = Accounts(bridge, agent_resolver)
    bridge.accounts.changed.connect(bridge.update_controller.changed.emit)
    engine.rootContext().setContextProperty("accounts", bridge.accounts)
    from qt_checklist import Checklist
    bridge.checklist = Checklist(bridge)
    engine.rootContext().setContextProperty("checklist", bridge.checklist)
    original_files_guard = files_controller.password_guard
    files_controller.password_guard = lambda: (original_files_guard() or bridge.accounts.password_busy() or bridge.busy or
        bridge.password_session is not None or
        (terminal_controller is not None and terminal_controller.password_busy()))
    if terminal_controller is not None:
        terminal_controller.operation_guard = lambda: bridge.update_controller.operationsBlocked or bridge.website_restarting
        terminal_controller.changed.connect(bridge.update_controller.changed.emit)
        original_guard = terminal_controller.password_guard
        terminal_controller.password_guard = lambda: (original_guard() or bridge.accounts.password_busy() or bridge.busy or
            bridge.password_session is not None or files_controller.password_busy())
    files_controller.theme = bridge.theme
    bridge.changed.connect(lambda: setattr(files_controller, "theme", bridge.theme))
    engine.rootContext().setContextProperty("filesController", files_controller)
    if terminal_controller is not None:
        bridge.terminal_controller = terminal_controller
        terminal_controller.set_theme(bridge.theme)
        bridge.changed.connect(lambda: terminal_controller.set_theme(bridge.theme))
    engine.rootContext().setContextProperty("terminalAvailable", available)
    engine.rootContext().setContextProperty("terminalController", terminal_controller)
    engine.rootContext().setContextProperty("manager", bridge)
    engine.load(QUrl.fromLocalFile(str(Path(__file__).with_name("qml") / "Main.qml")))
    if engine.rootObjects() and bridge.update_controller.recovery:
        engine.rootObjects()[0].setProperty('selectedPage', 'Updates')
    return engine.rootObjects()[0] if engine.rootObjects() else None


def main():
    if os.geteuid() == 0:
        raise SystemExit("Run the manager as your regular laptop user.")
    if qt_terminal is not None:
        qt_terminal.prepare_renderer()
    QQuickStyle.setStyle("FluentWinUI3")
    app = QGuiApplication([sys.argv[0]])
    app.setFont(QFont("Inter", 11))
    try:
        bridge = ManagerBridge(Registry(Path.home() / ".cloudstick-manager"))
    except LOCAL_ERRORS:
        print("Cannot open the private device registry.", file=sys.stderr)
        return 1
    engine = QQmlApplicationEngine()
    window = load_window(engine, bridge, agent_resolver=(
        existing_agent_context))
    try:
        from runtime_preferences import remember_runtime
        remember_runtime(bridge.registry.directory)
    except (OSError, ValueError):
        pass
    if window is None:
        bridge.close()
        print("Qt Manager QML could not load.", file=sys.stderr)
        return 2
    app.aboutToQuit.connect(bridge.close)
    bridge.update_controller.start_automatic()
    result = app.exec()
    bridge.close()
    return result


if __name__ == "__main__":
    raise SystemExit(main())
