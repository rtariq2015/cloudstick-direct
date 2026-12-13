"""Actual offscreen QML integration; all transport/process execution fails closed.

Use a private disposable HOME/XDG_RUNTIME_DIR and the approved Qt Python runtime.
No real registry, discovery, credentials, subprocess, or network is permitted.
"""
import builtins
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from PySide6.QtCore import Q_ARG, QMetaObject, QObject, Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine, QQmlEngine, QQmlExpression
from PySide6.QtQuickControls2 import QQuickStyle
from PySide6.QtTest import QTest

from appearance import DARK, LIGHT
import dashboard
import discovery
import qt_dashboard as qt
from connection_routes import ConnectionRoutes
from device_registry import Registry, fingerprint
from ssh_auth import CHOICES, KEY, PASSWORD, PasswordSession
from ssh_connection import Device
from test_device_registry import synthetic_key
from test_system_monitor import fixture
from system_monitor import validate_report

APP = None


class QtManagerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        global APP
        QQuickStyle.setStyle("Basic")
        APP = QGuiApplication.instance() or QGuiApplication([])
        APP.setQuitOnLastWindowClosed(False)

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="manager-qt-test-")
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name)
        self.directory.chmod(0o700)
        for target in ("subprocess.run", "subprocess.Popen", "socket.socket", "socket.getaddrinfo"):
            guard = patch(target, side_effect=AssertionError("Real process/network forbidden"))
            guard.start()
            self.addCleanup(guard.stop)
        self.registry = Registry(self.directory / "registry")
        self.resolver = Mock(return_value="Light")
        self.bridge = qt.ManagerBridge(self.registry, system_theme_resolver=self.resolver)
        self.engine = QQmlApplicationEngine()
        self.warnings = []
        self.engine.warnings.connect(lambda items: self.warnings.extend(i.toString() for i in items))
        self.window = qt.load_window(self.engine, self.bridge)
        self.assertIsNotNone(self.window, self.warnings)
        self.assertEqual(self.window.property("selectedPage"), "Home")
        self.window.setProperty("selectedPage", "Overview")
        QTest.qWait(30)
        self.assertEqual(self.warnings, [])
        self.addCleanup(self.cleanup_window)

    def cleanup_window(self):
        self.bridge.close()
        self.window.close()
        self.engine.deleteLater()
        QTest.qWait(10)
        self.assertEqual(self.warnings, [])

    def item(self, name):
        # QQuick visual children are not always QObject children (Repeater delegates).
        def search(obj):
            if obj.objectName() == name:
                return obj
            children = obj.childItems() if hasattr(obj, "childItems") else obj.children()
            for child in children:
                found = search(child)
                if found is not None:
                    return found
            return None
        result = search(self.window.contentItem()) or self.window.findChild(QObject, name)
        self.assertIsNotNone(result, name)
        return result

    def click(self, name, modifiers=Qt.NoModifier):
        item = self.item(name)
        point = item.mapToScene(item.boundingRect().center()).toPoint()
        QTest.mouseClick(self.window, Qt.LeftButton, modifiers, point)
        QTest.qWait(20)

    def enroll(self, name="Synthetic", value=1, host="synthetic.invalid", private=""):
        key = synthetic_key(value)
        self.registry.enroll(name, Device(host), key, fingerprint(key), private_address=private)
        self.bridge.reload()
        self.bridge.selectDevice(name)
        QTest.qWait(15)

    def wait_job(self):
        deadline = time.monotonic() + 2
        while self.bridge.busy and time.monotonic() < deadline:
            QTest.qWait(10)
        self.assertFalse(self.bridge.busy)

    def test_device_checklist_is_scoped_and_retained_without_replay(self):
        from qt_checklist import Checklist
        from setup_diagnostics import validate_report
        from test_setup_diagnostics import fixture
        self.enroll()
        self.window.setProperty('selectedPage', 'Home')
        self.bridge.deliver('diagnostics', self.bridge.name(), 'local',
                            validate_report(dict(fixture(), first_boot='locally-installed')))
        self.bridge.changed.emit()
        checklist = self.bridge.checklist
        self.assertFalse(checklist.state['ready'])
        checklist.skip('backup')
        self.assertTrue(checklist.state['ready'])
        restored = Checklist(self.bridge)
        self.assertTrue(restored.state['ready'])
        for phase in ('commissioning', 'recovery-required'):
            self.bridge.deliver('diagnostics', self.bridge.name(), 'local',
                                validate_report(dict(fixture(), first_boot=phase)))
            self.bridge.changed.emit()
            self.assertFalse(restored.state['ready'])
            self.assertFalse(restored.state['installed'])
            self.assertEqual(restored.state['recovery'], phase == 'recovery-required')
        self.bridge.selectDevice('')
        self.assertFalse(restored.state['ready'])
        self.assertFalse(self.bridge.busy)

    def test_startup_empty_no_dispatch_and_disabled_controls(self):
        self.assertEqual(self.bridge.names, [])
        self.assertFalse(self.bridge.state["canCheck"])
        self.assertIsNone(self.bridge.report)
        self.assertEqual(len(self.bridge.snapshot()["services"]), 8)
        with patch.object(self.bridge.routes, "inspect") as inspect:
            QTest.qWait(150)
            self.bridge.check("monitoring")
            inspect.assert_not_called()
        self.assertFalse(self.item("refreshStatus").property("enabled"))

    def test_enrollment_real_qml_keyboard_trust_rejection_and_save(self):
        self.click("navDevices")
        self.click("addDevice")
        self.assertTrue(self.bridge.wizard)
        field = self.item("field_host")
        field.forceActiveFocus()
        for char in "synthetic.invalid":
            QTest.keyClick(self.window, char)
        self.assertEqual(self.bridge.form["host"], "synthetic.invalid")
        self.assertEqual(self.item("advanceEnrollment").property("text"), "Connect and save")
        self.click("advanceEnrollment")
        self.assertEqual(self.bridge.step, 1)
        self.assertEqual(self.item("advanceEnrollment").property("text"), "Verify and connect")
        self.click("advanceEnrollment")
        self.assertIn("independent", self.bridge.feedback)
        self.assertEqual(self.registry.names(), [])
        self.bridge.acknowledge(True)
        key = synthetic_key()
        with patch("device_integration.read_enrollment_key", return_value=key), patch.object(PasswordSession, "run") as sign_in:
            self.bridge.setField("expected", fingerprint(synthetic_key(2)))
            self.click("advanceEnrollment")
            self.wait_job()
            self.assertIn("identity was rejected", self.bridge.feedback)
            self.assertTrue(self.bridge.wizard)
            sign_in.assert_not_called()

            self.bridge.setField("expected", fingerprint(key))
            sign_in.return_value = subprocess.CompletedProcess([], 255, "", "Permission denied")
            self.click("advanceEnrollment")
            self.wait_job()
            self.assertIn("authentication failed", self.bridge.feedback)
            self.assertEqual(self.registry.names(), [])

            sign_in.return_value = subprocess.CompletedProcess([], 0, json.dumps(
                dict(hostname="Synthetic", architecture="aarch64", model="Raspberry Pi Zero 2 W")), "")
            self.click("advanceEnrollment")
            self.wait_job()
        self.assertFalse(self.bridge.wizard)
        self.assertEqual(self.registry.names(), ["Synthetic"])
        self.assertEqual(self.bridge.selection, ["Synthetic"])
        self.assertIn("observed route: local", self.bridge.result)
        self.assertEqual(self.bridge.authentication, PASSWORD)

    def test_connect_and_save_reuses_verified_device_and_saves_verified_private_route(self):
        self.enroll(host="192.0.2.7")
        self.bridge.openEnrollment()
        self.bridge.setField("host", "192.0.2.7")
        self.bridge.setField("tailscale", "100.64.0.12")
        output = json.dumps(dict(hostname="Synthetic", architecture="aarch64", model="Raspberry Pi Zero 2 W"))

        def sign_in(argv, **options):
            self.assertIn("pi@100.64.0.12", argv)
            self.assertIn("StrictHostKeyChecking=yes", argv)
            pin = next(item.split("=", 1)[1] for item in argv if item.startswith("UserKnownHostsFile="))
            self.assertIn(synthetic_key(), Path(pin).read_text())
            return subprocess.CompletedProcess(argv, 0, output, "")

        with patch("device_integration.read_enrollment_key") as lookup, patch.object(
                PasswordSession, "run", side_effect=sign_in) as password:
            self.click("advanceEnrollment")
            self.wait_job()
            lookup.assert_not_called()
            password.assert_called_once()
        self.assertFalse(self.bridge.wizard)
        self.assertEqual(self.registry.names(), ["Synthetic"])
        self.assertEqual(self.bridge.routes.get_tailscale("Synthetic"), "100.64.0.12")
        self.assertIn("observed route: tailscale", self.bridge.result)

    def test_cancel_enrollment_drops_delayed_success_without_saving(self):
        self.bridge.openEnrollment()
        self.bridge.setField("host", "192.0.2.8")
        self.click("advanceEnrollment")
        key = synthetic_key()
        self.bridge.setField("expected", fingerprint(key))
        self.bridge.acknowledge(True)
        release = threading.Event()
        result = dict(status="CONNECTED", connected=True, enrollment_key=key,
                      identity=dict(hostname="Synthetic"), connection_route="local")
        with patch.object(qt, "check_enrollment", side_effect=lambda *args: (release.wait(2), result)[1]):
            self.click("advanceEnrollment")
            self.assertTrue(self.bridge.enrollment_connecting)
            session = self.bridge.password_session
            self.click("closeEnrollment")
            self.assertTrue(session.cancelled)
            release.set()
            self.wait_job()
        self.assertFalse(self.bridge.wizard)
        self.assertEqual(self.registry.names(), [])

    def test_enrollment_validation_and_partial_route_failure(self):
        self.bridge.openEnrollment()
        self.bridge.advanceEnrollment()
        self.assertIn("Address", self.bridge.feedback)
        for field, value in dict(name="Synthetic", host="synthetic.invalid", tailscale="100.64.0.7",
                                 public_key=synthetic_key(), expected=fingerprint(synthetic_key())).items():
            self.bridge.setField(field, value)
        self.bridge.acknowledge(True)
        self.bridge.advanceEnrollment()
        with patch.object(self.bridge.routes, "register_tailscale", side_effect=OSError("SECRET")):
            self.bridge.saveEnrollmentOffline()
        self.assertIn("NOT saved", self.bridge.result)
        self.assertNotIn("SECRET", self.bridge.result)
        self.assertIsNone(self.bridge.routes.get_tailscale("Synthetic"))
        self.bridge.savePrivateAddress("192.0.2.2")
        self.assertIn("not saved", self.bridge.result)
        self.bridge.savePrivateAddress("100.64.0.7")
        self.assertEqual(ConnectionRoutes(Registry(self.registry.directory)).get_tailscale("Synthetic"), "100.64.0.7")
        self.assertIn("unverified", self.bridge.result)

    def test_discovery_explicit_untrusted_opt_in_and_stale_wizard(self):
        candidate = discovery.Candidate("synthetic.local", "192.0.2.7", 2222)
        with patch.object(discovery, "discover", return_value={"status": "COMPLETED", "candidates": [candidate]}) as discover:
            self.bridge.openEnrollment()
            discover.assert_not_called()
            self.bridge.discover()
            self.wait_job()
            discover.assert_called_once_with()
        self.assertEqual(self.bridge.form["host"], "")
        self.bridge.useCandidate(0)
        self.assertEqual(self.bridge.form["host"], "synthetic.local")
        self.assertEqual(self.bridge.form["port"], "2222")
        self.assertEqual(self.registry.names(), [])
        self.assertIn("untrusted", self.bridge.feedback)
        release = threading.Event()
        with patch.object(discovery, "discover", side_effect=lambda: (release.wait(1), {"status": "COMPLETED", "candidates": [candidate]})[1]):
            self.bridge.discover()
            self.bridge.closeEnrollment()
            self.bridge.openEnrollment()  # Shared busy slot refuses a new wizard until delivery.
            self.assertFalse(self.bridge.wizard)
            release.set()
            self.wait_job()
        self.bridge.openEnrollment()
        self.assertEqual(self.bridge.candidates, [])

    def test_tailscale_button_requires_explicit_choice_and_cancel_discards_results(self):
        candidate = discovery.Candidate("synthetic.example.ts.net", "100.64.0.12", 22, source="tailscale")
        release = threading.Event()
        self.window.resize(720, 600)
        self.bridge.openEnrollment()
        self.item("enrollmentDiscovery").setProperty("expanded", True)
        QTest.qWait(20)
        with patch.object(discovery, "discover_tailscale",
                          side_effect=lambda: (release.wait(1), {"status": "COMPLETED", "candidates": [candidate]})[1]) as search:
            self.click("discoverTailscaleButton")
            self.assertTrue(self.bridge.state["discovering"])
            self.assertFalse(self.item("discoverButton").isEnabled())
            self.click("cancelDiscovery")
            release.set()
            self.wait_job()
            search.assert_called_once_with()
        self.assertIn("cancelled", self.bridge.feedback)
        self.assertEqual(self.bridge.candidates, [])
        with patch.object(discovery, "discover_tailscale", return_value={"status": "COMPLETED", "candidates": [candidate]}):
            self.click("discoverTailscaleButton")
            self.wait_job()
        self.assertEqual(self.bridge.form["host"], "")
        self.bridge.acknowledge(True)
        self.assertTrue(QMetaObject.invokeMethod(self.item("candidateChoice"), "activated", Q_ARG(int, 0)))
        self.assertEqual(self.bridge.form["host"], "")
        self.assertEqual(self.bridge.form["tailscale"], "100.64.0.12")
        self.assertFalse(self.bridge.form["acknowledged"])
        self.bridge.setField("name", "Test-Pi")
        self.click("advanceEnrollment")
        self.assertEqual(self.bridge.step, 1)
        self.assertTrue(self.item("importPairing").isVisible())
        self.bridge.previousEnrollment()
        QTest.qWait(20)
        self.bridge.setField("host", "192.0.2.7")
        self.bridge.setField("port", "2200")
        self.assertTrue(QMetaObject.invokeMethod(self.item("candidateChoice"), "activated", Q_ARG(int, 0)))
        self.assertEqual(self.bridge.form["host"], "192.0.2.7")
        self.assertEqual(self.bridge.form["port"], "2200")
        self.click("advanceEnrollment")
        self.assertEqual(self.bridge.step, 1)
        self.assertFalse(self.item("enrollmentFeedback").isVisible())
        self.assertEqual(self.registry.names(), [])

    def test_import_pairing_and_remember_selected_device(self):
        self.enroll()
        self.bridge.openEnrollment()
        self.bridge.setField('tailscale', '100.64.0.9')
        self.bridge.advanceEnrollment()
        file = self.directory / 'CloudStick-pairing.pub'
        key = synthetic_key(3)
        file.write_text(key + '\n')
        self.bridge.importPairing(qt.QUrl.fromLocalFile(str(file)))
        self.wait_job()
        self.assertEqual(self.bridge.form['expected'], fingerprint(key))
        self.assertFalse(self.bridge.form['acknowledged'])
        self.bridge.acknowledge(True)
        answer = dict(status='CONNECTED', connected=True, connection_route='tailscale',
                      enrollment_key=key, identity=dict(hostname='Remote'))
        with patch.object(qt, 'check_enrollment', return_value=answer) as check:
            self.bridge.advanceEnrollment()
            self.wait_job()
        self.assertEqual(check.call_args.args[2], key)
        self.assertEqual(self.bridge.name(), 'Remote')
        self.assertEqual(self.bridge.mode, 'tailscale')
        self.window.setProperty('selectedPage', 'Files')
        QTest.qWait(30)
        self.assertEqual(self.item('filesDevice').property('currentText'), 'Remote')
        self.assertEqual(self.item('filesWorkspace').property('authentication'), PASSWORD)
        reopened = qt.ManagerBridge(self.registry, system_theme_resolver=lambda: 'Light')
        self.addCleanup(reopened.close)
        self.assertEqual((reopened.name(),reopened.mode,reopened.authentication), ('Remote','tailscale',PASSWORD))
        reopened.openEnrollment()
        reopened.savedAddresses()
        reopened.useCandidate(next(i for i,c in enumerate(reopened.candidates) if c.hostname == 'Remote'))
        self.assertEqual(reopened.form['tailscale'], '100.64.0.9')

    def test_actual_refresh_dispatch_once_metrics_and_service_mapping(self):
        self.enroll()
        report = validate_report(fixture())
        report["connection_route"] = "local"
        release = threading.Event()
        with patch.object(self.bridge.routes, "inspect", side_effect=lambda *a, **k: (release.wait(1), report)[1]) as inspect:
            self.click("refreshStatus")
            self.bridge.check("monitoring")  # Shared slot must refuse a duplicate.
            release.set()
            self.wait_job()
            inspect.assert_called_once_with("Synthetic", qt.read_device.__globals__["inspect_remote"], mode="automatic")
        self.assertTrue(self.bridge.state["hasReport"])
        data = self.bridge.snapshot()
        self.assertEqual(data["cpu_percent"], report["cpu_percent"])
        self.assertEqual(data["memory_total_bytes"], report["memory_total"])
        self.assertEqual(data["root_available_bytes"], report["storage_available"])
        self.assertEqual(data["uptime_seconds"], report["uptime_seconds"])
        self.assertIn("manager receipt", self.bridge.result)
        self.assertEqual(len(data["services"]), 8)
        for row in data["services"]:
            self.assertEqual((row["health"], row["tag"]), qt.service_presentation(row["state"]))
        self.assertIn("not live", self.bridge.result)
        self.assertEqual(self.item("metric_CPU").property("value"), "18.5%")
        self.assertEqual(self.item("metric_RAM").property("value"), "50.0%")
        self.assertEqual(self.item("metric_Root disk").property("value"), "25.0%")
        self.assertEqual(self.item("metric_Temperature").property("value"), "43.0 °C")

    def test_website_restart_requires_review_and_checks_the_approved_device(self):
        self.enroll()
        self.bridge.setRoute("local")
        self.bridge.service_agent_resolver = lambda: ("/synthetic-agent", "synthetic")
        report = validate_report(fixture())
        report["services"][qt.service_control.WEBSITE] = "active"
        self.window.setProperty("selectedPage", "Services")
        self.bridge.deliver("monitoring", "Synthetic", "local", report)
        button = self.item("reviewWebsiteRestart")
        self.assertTrue(button.isEnabled())
        context = self.bridge.context
        with patch.object(qt.service_control, "restart_website", return_value={"status": "WEBSITE_RESTART_VERIFIED"}) as restart:
            button.clicked.emit()
            dialog = self.window.findChild(QObject, "websiteRestartConsent")
            self.assertTrue(dialog.property("visible"))
            dialog.reject()
            restart.assert_not_called()
            button.clicked.emit()
            self.bridge.setRoute("automatic")
            dialog.accept()
            restart.assert_not_called()
            self.bridge.setRoute("local")
            self.bridge.deliver("monitoring", "Synthetic", "local", report)
            button.clicked.emit()
            dialog.accept()
            self.wait_job()
            restart.assert_called_once_with(self.bridge.routes, "Synthetic", mode="local",
                                            approved=True, context=context, agent="/synthetic-agent")
        self.assertIn("password prompt responded", self.bridge.website_result)
        self.assertFalse(button.isEnabled())

    def test_website_restart_result_is_invalidated_while_and_after_switching_devices(self):
        self.enroll()
        self.enroll(name="Different", value=2, host="different.invalid")
        self.bridge.selectDevice("Synthetic")
        self.bridge.setRoute("local")
        self.bridge.service_agent_resolver = lambda: ("/synthetic-agent", "synthetic")
        report = validate_report(fixture())
        report["services"][qt.service_control.WEBSITE] = "active"
        self.window.setProperty("selectedPage", "Services")
        button = self.item("reviewWebsiteRestart")
        started, release = threading.Event(), threading.Event()

        def restart(*args, **kwargs):
            started.set()
            release.wait(2)
            return {"status": "WEBSITE_RESTART_VERIFIED"}

        with patch.object(qt.service_control, "restart_website", side_effect=restart):
            self.bridge.deliver("monitoring", "Synthetic", "local", report)
            button.clicked.emit()
            dialog = self.window.findChild(QObject, "websiteRestartConsent")
            dialog.accept()
            self.assertTrue(started.wait(1))
            self.bridge.selectDevice("Different")
            self.assertEqual(self.bridge.website_result, "")
            self.assertTrue(self.bridge.website_restarting)
            release.set()
            self.wait_job()
            self.assertEqual(self.bridge.website_result, "")
            self.assertFalse(self.bridge.website_restarting)

            self.bridge.selectDevice("Synthetic")
            self.bridge.deliver("monitoring", "Synthetic", "local", report)
            button.clicked.emit()
            dialog.accept()
            self.wait_job()
            self.assertIn("password prompt responded", self.bridge.website_result)
            self.bridge.selectDevice("Different")
            self.assertEqual(self.bridge.website_result, "")

    def test_unavailable_report_clears_values_without_fabrication(self):
        self.enroll()
        self.bridge.deliver("monitoring", "Synthetic", "local", validate_report(fixture()))
        for status in ("CONNECTION_UNAVAILABLE", "AUTHENTICATION_REQUIRED", "HOST_IDENTITY_REJECTED", "unknown"):
            self.bridge.deliver("monitoring", "Synthetic", "local", {"status": status, "stderr": "SECRET"})
            data = self.bridge.snapshot()
            for key in ("cpu_percent", "temperature_c", "memory_total_bytes", "root_total_bytes", "uptime_seconds"):
                self.assertIsNone(data[key])
            self.assertTrue(all(row["health"] == "Unknown" for row in data["services"]))
            self.assertNotIn("SECRET", self.bridge.result)

    def test_rendered_service_semantic_colors_both_themes(self):
        self.enroll()
        self.window.setWidth(1440)
        self.window.setHeight(1600)
        self.item("overviewAdvanced").setProperty("expanded", True)
        # Every semantic role is mixed with success/failure in each rendered view.
        batches = (
            (("active", "Running", "success"), ("inactive", "Stopped", "muted"),
             ("failed", "Failed", "danger"), ("activating", "Starting", "transition"),
             ("reloading", "Reloading", "transition"), ("deactivating", "Stopping", "transition"),
             ("not-installed", "Not installed", "warning"), ("masked", "Masked", "purple")),
            (("running", "Running", "success"), ("stopped", "Stopped", "muted"),
             ("failed", "Failed", "danger"), ("stopping", "Stopping", "transition"),
             ("unknown", "Unknown", "muted"), ("unavailable", "Unavailable", "muted"),
             ("maintenance", "Maintenance", "transition"), ("unexpected", "Unknown", "muted")),
        )

        def luminance(color):
            channels = [color.redF(), color.greenF(), color.blueF()]
            linear = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in channels]
            return sum(v * weight for v, weight in zip(linear, (0.2126, 0.7152, 0.0722)))

        def check_rows(expected):
            QTest.qWait(40)
            image = self.window.grabWindow()
            self.assertFalse(image.isNull())
            # Offscreen software grabs may report DPR 1 even at 150% scaling.
            scale = image.width() / self.window.width()
            background = self.window.property("surface")
            observed = []
            for row, (raw, label, token) in zip(self.bridge.snapshot()["services"], expected):
                with self.subTest(theme=self.bridge.theme, state=raw):
                    dot = self.item("serviceDot_" + row["label"])
                    text = self.item("serviceStatus_" + row["label"])
                    color = dot.property("color")
                    observed.append(color.name())
                    self.assertEqual(color.name(), palette[token])
                    self.assertEqual(text.property("color"), color)
                    self.assertEqual(text.property("text"), raw + " · " + label)
                    light, dark = sorted((luminance(color), luminance(background)), reverse=True)
                    self.assertGreaterEqual((light + 0.05) / (dark + 0.05), 4.5)
                    center = dot.mapToScene(dot.boundingRect().center())
                    self.assertEqual(image.pixelColor(int(center.x() * scale), int(center.y() * scale)), color)
                    # Inspect actual glyph pixels too, allowing antialiasing at 10px.
                    origin = text.mapToScene(text.boundingRect().topLeft())
                    distances = []
                    for y in range(int(origin.y() * scale), int((origin.y() + text.height()) * scale)):
                        for x in range(int(origin.x() * scale), int((origin.x() + text.width()) * scale)):
                            pixel = image.pixelColor(x, y)
                            distances.append(max(abs(a - b) for a, b in zip(
                                (pixel.red(), pixel.green(), pixel.blue()),
                                (color.red(), color.green(), color.blue()))))
                    self.assertLess(min(distances), 35, "Status glyphs must render in the semantic color")
            return observed

        for batch in batches:
            report = validate_report(fixture())
            report["services"] = {unit: state[0] for unit, state in zip(qt.SERVICE_LABELS, batch)}
            self.bridge.deliver("monitoring", "Synthetic", "local", report)
            for theme, palette in (("Light", LIGHT), ("Dark", DARK)):
                self.bridge.setAppearance(theme)
                colors = check_rows(batch)
                self.assertEqual(len({colors[0], colors[2], colors[3]}), 3)

        for theme, palette in (("Light", LIGHT), ("Dark", DARK)):
            self.bridge.setAppearance(theme)
            for report in (None, {"status": "CONNECTION_UNAVAILABLE"}):
                self.bridge.report = report
                self.bridge.changed.emit()
                check_rows((("unknown", "Unknown", "muted"),) * 8)

    def test_auth_choices_exact_password_session_cancel_and_stale_completion(self):
        self.enroll()
        self.assertEqual(self.bridge.state["authChoices"], list(CHOICES))
        self.bridge.setAuthentication(PASSWORD)
        release = threading.Event()
        with patch.object(self.bridge.routes, "inspect", side_effect=lambda *a, **k: (release.wait(1), {"status": "CONNECTED", "connected": True})[1]) as inspect:
            self.bridge.check("connection")
            session = self.bridge.password_session
            self.assertIsInstance(session, qt.PasswordSession)
            self.bridge.setAuthentication(KEY)
            self.assertTrue(session.cancelled)
            release.set()
            self.wait_job()
            self.assertIs(inspect.call_args.kwargs["password_session"], session)
            self.assertEqual(inspect.call_args.kwargs["authentication"], PASSWORD)
        self.assertEqual(self.bridge.last_tests, {})
        self.assertIsNone(self.bridge.report)

    def test_selection_route_identity_and_cancel_stale_deliveries(self):
        self.enroll()
        for change in (lambda: self.bridge.setRoute("local"), lambda: self.bridge.selectDevice(""),
                       lambda: self.bridge.routes.register_tailscale("Synthetic", "100.64.0.8"), self.bridge.cancel):
            self.bridge.selectDevice("Synthetic")
            self.bridge.setRoute("automatic")
            release = threading.Event()
            with patch.object(self.bridge.routes, "inspect", side_effect=lambda *a, gate=release, **k: (gate.wait(1), validate_report(fixture()))[1]):
                self.bridge.check("monitoring")
                change()
                release.set()
                self.wait_job()
            self.assertIsNone(self.bridge.report)

    def test_multi_selection_no_network_fanout_and_keyboard(self):
        self.enroll()
        self.enroll("Second", 2, "second.invalid")
        self.click("navDevices")
        self.click("device_Synthetic")
        self.click("device_Second", Qt.ControlModifier)
        self.assertEqual(set(self.bridge.selection), {"Synthetic", "Second"})
        self.assertFalse(self.bridge.state["canCheck"])
        with patch.object(self.bridge.routes, "inspect") as inspect:
            for kind in ("connection", "compatibility", "monitoring"):
                self.bridge.check(kind)
            inspect.assert_not_called()
        row = self.item("device_Second")
        row.forceActiveFocus()
        QTest.keyClick(self.window, Qt.Key_Space)
        QTest.qWait(20)
        self.assertEqual(self.bridge.selection, ["Second"])
        self.bridge.selectRow("Synthetic", False, True)
        self.assertEqual(set(self.bridge.selection), {"Synthetic", "Second"})

    def test_explicit_connection_compatibility_bounded_results(self):
        self.enroll()
        self.click("navDevices")
        with patch.object(self.bridge.routes, "inspect", return_value={"status": "CONNECTED", "connected": True, "connection_route": "local", "identity": {"hostname": "synthetic"}}) as inspect:
            self.click("testConnection")
            self.wait_job()
            inspect.assert_called_once_with("Synthetic", qt.inspect_device, mode="automatic")
        self.assertIn("not live", self.bridge.last_tests["Synthetic"])
        with patch.object(self.bridge.routes, "inspect", return_value={"status": "COMPATIBILITY_REVIEW_REQUIRED", "checks": {"supported_hardware": True}, "stderr": "SECRET"}) as inspect:
            self.item("deviceConnectionDetails").setProperty("expanded", True)
            QTest.qWait(30)
            button = self.item("testCompatibility")
            self.assertTrue(button.isVisible() and button.isEnabled())
            self.assertTrue(QMetaObject.invokeMethod(button, "clicked"))
            self.wait_job()
            inspect.assert_called_once_with("Synthetic", qt.compatibility.inspect_remote, mode="automatic")
        self.assertIn("Raspberry Pi Zero 2 W: Passed", self.bridge.result)
        self.assertIn("ARM64: Unavailable", self.bridge.result)
        self.assertNotIn("SECRET", self.bridge.result)
        self.bridge.deliver("connection", "Synthetic", "automatic", {
            "status": "CONNECTED", "connected": True,
            "identity": {"hostname": "<b>untrusted text</b>"}})
        QTest.qWait(10)
        # A remote string must stay plain text, never become QML rich text/resources.
        result = self.item("deviceResult")
        expression = QQmlExpression(QQmlEngine.contextForObject(result), result, "textFormat === Text.PlainText")
        self.assertEqual(expression.evaluate(), (True, False))
        self.assertIn("<b>untrusted text</b>", result.property("text"))

    def test_settings_rename_copy_link_and_backup_navigation(self):
        from setup_diagnostics import validate_report
        from test_setup_diagnostics import fixture
        self.enroll()
        self.window.setProperty('selectedPage', 'Settings')
        self.assertTrue(QMetaObject.invokeMethod(self.item('settingsRename'), 'clicked'))
        dialog = self.window.findChild(QObject, 'renameDeviceDialog')
        self.assertTrue(dialog.property('visible'))
        self.window.findChild(QObject, 'newDeviceLabel').setProperty('text', 'Test Office')
        QMetaObject.invokeMethod(self.window.findChild(QObject, 'saveDeviceLabel'), 'clicked')
        self.assertEqual(self.bridge.state['selectedLabel'], 'Test Office')
        origin = 'https://test.fixture.ts.net'
        self.bridge.deliver('diagnostics', self.bridge.name(), 'local', validate_report(dict(fixture(), public_origin=origin)))
        with patch.object(qt.QGuiApplication, 'clipboard') as clipboard:
            self.bridge.copyConfiguredWebsite()
            clipboard.return_value.setText.assert_called_once_with(origin)
            self.bridge.selectDevice('')
            self.bridge.copyConfiguredWebsite()
            clipboard.return_value.setText.assert_called_once()
        self.bridge.selectDevice('Synthetic')
        QMetaObject.invokeMethod(self.item('settingsBackup'), 'clicked')
        self.assertEqual(self.window.property('selectedPage'), 'Backup')

    def test_rename_and_rejected_identity_keep_the_registered_key(self):
        self.enroll()
        self.window.setProperty("selectedPage", "Devices")
        saved = self.registry.get("Synthetic")
        self.assertTrue(QMetaObject.invokeMethod(self.item("renameDevice"), "clicked"))
        dialog = self.window.findChild(QObject, "renameDeviceDialog")
        self.assertTrue(dialog.property("visible"))
        self.window.findChild(QObject, "newDeviceLabel").setProperty("text", "Studio Pi")
        self.assertTrue(QMetaObject.invokeMethod(self.window.findChild(QObject, "saveDeviceLabel"), "clicked"))
        self.assertEqual(self.registry.get("Synthetic"), saved)
        self.assertEqual(self.registry.display_labels(), {"Synthetic": "Studio Pi"})

        self.bridge.deliver("connection", "Synthetic", "local", {"status": "HOST_IDENTITY_REJECTED"})
        self.assertTrue(self.bridge.state["identityIssue"])
        self.assertTrue(QMetaObject.invokeMethod(self.item("reviewDeviceIdentity"), "clicked"))
        self.assertTrue(self.window.findChild(QObject, "deviceIdentityGuide").property("visible"))
        self.assertEqual(self.registry.get("Synthetic"), saved)

    def test_theme_persistence_and_state_retention_focus_no_polling(self):
        self.enroll()
        self.bridge.setRoute("tailscale")
        self.bridge.setAuthentication(PASSWORD)
        self.bridge.deliver("monitoring", "Synthetic", "tailscale", validate_report(fixture()))
        report = self.bridge.report
        self.bridge.setAppearance("Dark")
        self.assertEqual(self.bridge.theme, "Dark")
        self.bridge.setAppearance("Light")
        self.assertEqual(self.bridge.theme, "Light")
        self.assertIs(self.bridge.report, report)
        self.assertEqual(self.bridge.selection, ["Synthetic"])
        self.assertEqual(self.bridge.mode, "tailscale")
        self.assertEqual(self.bridge.authentication, PASSWORD)
        self.assertEqual(qt.Appearance(self.registry.directory / "appearance.json", lambda: "Dark").choice, "Light")
        self.resolver.return_value = "Dark"
        self.bridge.setAppearance("Follow system")
        self.assertEqual(self.bridge.theme, "Dark")
        calls = self.resolver.call_count
        QTest.qWait(200)
        self.assertEqual(self.resolver.call_count, calls)
        self.bridge.resolveAppearance()
        self.assertEqual(self.resolver.call_count, calls + 1)

    def test_layout_six_sizes_both_themes_modal_scroll_keyboard_and_pixels(self):
        for width, height in ((1280, 900), (1440, 900), (1024, 768), (900, 700), (720, 900), (720, 600)):
            for theme in ("Light", "Dark"):
                with self.subTest(size=(width, height), theme=theme):
                    self.window.setWidth(width)
                    self.window.setHeight(height)
                    self.bridge.setAppearance(theme)
                    QTest.qWait(30)
                    self.assertEqual(self.window.width(), width)
                    self.assertFalse(self.window.grabWindow().isNull())
                    for name in ("deviceChoice", "routeChoice", "authChoice"):
                        self.assertGreater(self.item(name).width(), 230, name)
                    sidebar = self.item("collapseButton")
                    pos = sidebar.mapToScene(sidebar.boundingRect().center())
                    self.assertGreaterEqual(pos.y(), 0)
                    self.assertLessEqual(pos.y() + sidebar.height() / 2, height)
                    # Expanding the compact sidebar must keep its footer reachable too.
                    if (width, height) == (720, 600):
                        self.window.setProperty("collapsed", False)
                        QTest.qWait(10)
                        expanded_pos = sidebar.mapToScene(sidebar.boundingRect().center())
                        self.assertLessEqual(expanded_pos.y() + sidebar.height() / 2, height)
                        self.window.setProperty("collapsed", True)
                        QTest.qWait(10)
                    scroll = self.item("overviewScroll")
                    self.assertLessEqual(scroll.width(), width)
                    self.bridge.openEnrollment()
                    QTest.qWait(10)
                    wizard_scroll = self.item("enrollmentScroll")
                    self.item("enrollmentDiscovery").setProperty("expanded", True)
                    self.item("enrollmentAdvanced").setProperty("expanded", True)
                    self.bridge.discovery_result({"status": "COMPLETED", "candidates": [
                        discovery.Candidate("synthetic.local", "192.0.2.7", 22),
                    ]})
                    QTest.qWait(10)
                    last = self.item("field_port")
                    last.forceActiveFocus()
                    QTest.qWait(10)
                    if height == 600:
                        self.assertGreater(wizard_scroll.property("contentHeight"), wizard_scroll.height())
                        self.assertGreater(wizard_scroll.property("contentY"), 0)
                    QTest.keyClick(self.window, Qt.Key_Escape)
                    QTest.qWait(10)
                    self.assertFalse(self.bridge.wizard)
        self.assertEqual(self.warnings, [])

    def test_navigation_placeholders_and_modal_theme_keyboard(self):
        self.window.setProperty("advancedOpen", True)
        QTest.qWait(30)  # Let the navigation layout settle before hit testing.
        for page in ("Home", "Overview", "Devices", "Installation", "Files", "Terminal", "Services", "Backup", "Updates", "Diagnostics", "Settings"):
            self.click("nav" + page)
            self.assertEqual(self.window.property("selectedPage"), page)
        self.bridge.openEnrollment()
        QTest.qWait(20)
        first = self.item("field_host")
        first.forceActiveFocus()
        QTest.keyClick(self.window, Qt.Key_Tab)
        QTest.qWait(10)
        self.assertTrue(self.item("field_tailscale").hasActiveFocus())
        for theme in ("Dark", "Light"):
            self.bridge.setAppearance(theme)
            QTest.qWait(10)
            self.assertEqual(self.window.property("dark"), theme == "Dark")
            self.assertTrue(self.bridge.wizard)
            self.assertEqual(self.bridge.step, 0)
            self.assertFalse(self.window.grabWindow().isNull())
        self.click("closeEnrollment")
        self.assertFalse(self.bridge.wizard)

    def test_worker_exception_and_discovery_failure_are_bounded(self):
        self.enroll()
        with patch.object(self.bridge.routes, "inspect", side_effect=OSError("PRIVATE ERROR")):
            self.bridge.check("connection")
            self.wait_job()
        self.assertNotIn("PRIVATE ERROR", self.bridge.result)
        self.assertIn("could not complete safely", self.bridge.result)
        self.bridge.openEnrollment()
        with patch.object(discovery, "discover", return_value={"status": "DISCOVERY_TIMEOUT", "stderr": "PRIVATE ERROR"}):
            self.bridge.discover()
            self.wait_job()
        self.assertIn("timed out", self.bridge.feedback)
        self.assertNotIn("PRIVATE ERROR", self.bridge.feedback)
        self.assertEqual(self.bridge.candidates, [])

    def test_reload_invalidates_changed_local_context(self):
        self.enroll()
        self.bridge.deliver("monitoring", "Synthetic", "automatic", validate_report(fixture()))
        self.bridge.routes.register_tailscale("Synthetic", "100.64.0.9")
        self.bridge.reload()
        self.assertIsNone(self.bridge.report)
        self.assertEqual(self.bridge.private_address, "100.64.0.9")

    def test_verified_launch_failure_can_retry_and_close_window(self):
        import desktop_update
        c = self.bridge.update_controller
        c.installing = c.recovery = True
        c.expected, c.preserved = object(), {}
        c.claim.write_bytes(b'synthetic')
        c.changed.emit()
        QTest.qWait(50)
        self.assertEqual(self.window.property('selectedPage'), 'Updates')
        self.assertFalse(self.window.close())
        with (patch.object(desktop_update, 'verify_installed'),
              patch.object(desktop_update, 'restart_manager', side_effect=OSError()) as launch):
            c.verifyAndRestart()
            QTest.qWait(50)
            retry = self.item('retryVerifiedLaunch')
            self.assertTrue(retry.isVisible() and retry.isEnabled())
            retry.forceActiveFocus()
            QTest.keyClick(self.window, Qt.Key_Space)
            self.assertEqual(launch.call_count, 2)
        self.assertTrue(self.window.close())
        self.assertEqual(c.completed_claim.read_bytes(), b'synthetic')

    def test_close_cancels_session_and_drops_completion(self):
        self.enroll()
        self.bridge.setAuthentication(PASSWORD)
        release = threading.Event()
        with patch.object(self.bridge.routes, "inspect", side_effect=lambda *a, **k: (release.wait(1), {"status": "CONNECTED"})[1]):
            self.bridge.check("connection")
            session = self.bridge.password_session
            self.bridge.close()
            self.assertTrue(session.cancelled)
            self.assertFalse(self.bridge.timer.isActive())
            release.set()
            QTest.qWait(30)
            self.bridge.poll()
        self.assertEqual(self.bridge.last_tests, {})


class EntrypointTests(unittest.TestCase):
    def test_root_rejected_before_registry(self):
        with patch.object(os, "geteuid", return_value=0), patch.object(dashboard, "Registry") as registry:
            with self.assertRaisesRegex(SystemExit, "regular laptop user"):
                dashboard.main()
            registry.assert_not_called()

    def test_missing_qt_no_registry_or_legacy_instantiation(self):
        original = builtins.__import__
        def guarded(name, *args, **kwargs):
            if name == "qt_dashboard":
                raise ImportError("synthetic absent Qt")
            return original(name, *args, **kwargs)
        with patch.object(os, "geteuid", return_value=1000), patch.object(sys, "argv", ["dashboard.py"]), patch("builtins.__import__", side_effect=guarded), patch.object(dashboard, "Registry") as registry:
            self.assertEqual(dashboard.main(), 2)
            registry.assert_not_called()

    def test_normal_dispatch_and_explicit_legacy(self):
        with patch.object(os, "geteuid", return_value=1000), patch.object(sys, "argv", ["dashboard.py"]), patch.object(qt, "main", return_value=0) as main, patch.object(dashboard, "Registry") as registry:
            self.assertEqual(dashboard.main(), 0)
            main.assert_called_once_with()
            registry.assert_not_called()
        with patch.object(os, "geteuid", return_value=1000), patch.object(sys, "argv", ["dashboard.py", "--legacy-tk"]), patch("tkinter.Tk") as root, patch.object(dashboard, "Dashboard") as legacy, patch.object(dashboard, "Registry"), patch.object(qt, "main") as main:
            self.assertEqual(dashboard.main(), 0)
            legacy.assert_called_once()
            root.return_value.mainloop.assert_called_once()
            main.assert_not_called()


if __name__ == "__main__":
    unittest.main()
