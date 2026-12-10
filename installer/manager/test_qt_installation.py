"""Disposable Qt installer integration; no target or privileged operations."""
from pathlib import Path
import os
import tempfile
import time
import unittest
import sys
from unittest.mock import Mock, patch

from PySide6.QtCore import QCoreApplication, QPointF, QUrl
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine, QQmlComponent
from PySide6.QtQuickControls2 import QQuickStyle
from PySide6.QtTest import QTest
from shiboken6 import delete

from device_registry import Registry
from qt_dashboard import ManagerBridge, load_window
from qt_installation import DEFAULTS, InstallationController, invoke_backend

APP = None


def wait(predicate):
    end = time.monotonic() + 5
    while time.monotonic() < end:
        QCoreApplication.processEvents()
        if predicate():
            return
        time.sleep(.005)
    raise AssertionError("Disposable Qt result timed out")


def items(item):
    yield item
    for child in item.childItems():
        yield from items(child)


def staged():
    return dict(authenticated_release=dict(publisher_authenticated=True, sha256="a" * 64),
                artifact=dict(path="/synthetic/staged.deb", sha256="a" * 64),
                installation_performed=False)


class QtInstallationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        global APP
        QQuickStyle.setStyle("Basic")
        APP = QGuiApplication.instance() or QGuiApplication([])
        APP.setQuitOnLastWindowClosed(False)

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="installer-qt-")
        self.addCleanup(self.temp.cleanup)
        self.bridge = ManagerBridge(Registry(Path(self.temp.name) / "registry"),
                                    system_theme_resolver=lambda: "Light")
        self.backend = Mock(return_value=staged())
        self.controller = InstallationController(self.bridge, backend=self.backend)
        self.engine = QQmlApplicationEngine()
        self.warnings = []
        self.engine.warnings.connect(lambda warnings: self.warnings.extend(w.toString() for w in warnings))
        with patch("subprocess.run", side_effect=AssertionError("Startup must be offline")):
            self.window = load_window(self.engine, self.bridge, installation_controller=self.controller)
        self.assertIsNotNone(self.window, self.warnings)
        self.window.setProperty("selectedPage", "Installation")
        QCoreApplication.processEvents()
        self.addCleanup(self.close)

    def close(self):
        self.bridge.close()
        self.window.close()
        delete(self.engine)
        QCoreApplication.processEvents()
        self.assertEqual(self.warnings, [])

    def item(self, name):
        result = next((x for x in items(self.window.contentItem()) if x.objectName() == name), None)
        self.assertIsNotNone(result, name)
        return result

    def authorize_fixture(self):
        for key in ("package", "manifest", "signature", "public_key", "expected_version", "expected_commit"):
            self.controller.setField(key, "synthetic-" + key)
        self.controller.acknowledgeTrust(True)
        self.controller.verifyRelease()
        wait(lambda: not self.controller.busy)
        self.assertTrue(self.controller.state["verified"])

    def test_startup_and_trust_gate_do_not_execute_or_connect(self):
        self.backend.assert_not_called()
        self.controller.verifyRelease()
        self.controller.buildPlan()
        self.backend.assert_not_called()
        self.assertFalse(self.controller.state["verified"])
        self.assertIn("independently trusted", self.controller.message)

    def test_authenticate_stages_only_and_does_not_install(self):
        self.authorize_fixture()
        action, request = self.backend.call_args.args
        self.assertEqual(action, "stage")
        self.assertEqual(request["staging_dir"], str(self.bridge.registry.directory / "installer-releases"))
        self.assertNotIn("password", request)
        self.assertIn("does not authorize", self.controller.message)

    def test_changing_release_identity_revokes_trust_and_plan(self):
        self.authorize_fixture()
        self.controller.recipe = {"status": "PLAN_READY"}
        self.controller.setField("expected_commit", "changed")
        self.assertFalse(self.controller.state["verified"])
        self.assertFalse(self.controller.trust_confirmed)
        self.assertIsNone(self.controller.recipe)

    def test_unauthenticated_result_cannot_enable_plan(self):
        self.backend.return_value = dict(authenticated_release=dict(publisher_authenticated=False, sha256="a" * 64))
        for key in ("package", "manifest", "signature", "public_key", "expected_version", "expected_commit"):
            self.controller.setField(key, "synthetic")
        self.controller.acknowledgeTrust(True)
        self.controller.verifyRelease()
        wait(lambda: not self.controller.busy)
        self.assertFalse(self.controller.state["verified"])

    def test_validated_plan_request_clears_disabled_filen_destination(self):
        self.authorize_fixture()
        plan = invoke_backend("plan", dict(DEFAULTS, filen_destination="", release_sha256="a" * 64))
        self.backend.return_value = plan
        self.controller.buildPlan()
        wait(lambda: not self.controller.busy)
        action, request = self.backend.call_args.args
        self.assertEqual(action, "plan")
        self.assertEqual(request["filen_destination"], "")
        self.assertEqual(self.controller.recipe["status"], "PLAN_READY")
        self.assertFalse(self.controller.recipe["installation_performed"])
        self.assertTrue(self.controller.recipe["physical_console_required"])
        self.assertTrue(all(isinstance(s["command"], str) for s in self.controller.recipe["stages"]))

    def test_actual_signed_fixture_staging_through_qt_to_real_plan(self):
        # Reuse the accepted backend's disposable signer, never a production key.
        setup = Path(__file__).resolve().parents[1] / "setup"
        sys.path.insert(0, str(setup))
        from test_unified_install import ReleaseCliTests
        ReleaseCliTests.setUpClass()
        try:
            fixture = ReleaseCliTests
            self.controller.backend = invoke_backend
            for key, value in dict(package=str(fixture.package), manifest=str(fixture.manifest),
                                   signature=str(fixture.signature), public_key=str(fixture.public),
                                   expected_version="1.0", expected_commit="a" * 40).items():
                self.controller.setField(key, value)
            self.controller.acknowledgeTrust(True)
            self.controller.verifyRelease()
            wait(lambda: not self.controller.busy)
            self.assertTrue(self.controller.state["verified"], self.controller.message)
            self.assertEqual(self.controller.state["releaseSha256"], fixture.data["sha256"])
            artifact = Path(self.controller.state["verifiedArtifact"])
            self.assertEqual(artifact.read_bytes(), fixture.package.read_bytes())
            self.assertEqual(artifact.stat().st_mode & 0o777, 0o400)
            self.controller.buildPlan()
            wait(lambda: not self.controller.busy)
            self.assertEqual(self.controller.recipe["release_sha256"], fixture.data["sha256"])
            self.assertFalse(self.controller.recipe["installation_performed"])
            capture_dir = os.environ.get("CLOUDSTICK_INSTALL_CAPTURE_DIR")
            if capture_dir:
                self.capture_plan(Path(capture_dir))
        finally:
            ReleaseCliTests.doClassCleanups()
            sys.path.remove(str(setup))

    def capture_plan(self, directory):
        """Actual final-suite render evidence; no separate replay for screenshots."""
        directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.capture_component = QQmlComponent(self.engine)
        self.capture_component.setData(b'''import QtQuick
Rectangle {
    width: 430; height: 30; color: "#684b00"; z: 99999
    x: 850; y: 0
    Text { anchors.centerIn: parent; color: "white"; font.pixelSize: 12
        text: "SYNTHETIC LOCAL FIXTURE - NO INSTALLATION" }
}''', QUrl.fromLocalFile(str(Path(__file__).resolve())))
        self.capture_badge = self.capture_component.createWithInitialProperties(
            {"parent": self.window.contentItem()})
        self.assertIsNotNone(self.capture_badge)
        self.window.resize(1280, 900)
        for theme in ("Light", "Dark"):
            self.bridge.setAppearance(theme)
            QTest.qWait(80)
            scroll = self.item("installationScroll")
            scroll.setProperty("contentY", 0)
            point = self.item("installStage_core").mapToItem(scroll, QPointF(0, 0))
            scroll.setProperty("contentY", max(0, point.y() - 40))
            QTest.qWait(80)
            image = self.window.grabWindow()
            self.assertFalse(image.isNull())
            output = directory / (theme.lower() + "-installation-plan.png")
            self.assertFalse(output.exists())
            self.assertTrue(image.save(str(output), "PNG"))

    def test_local_status_is_not_remote_installation_success(self):
        self.backend.return_value = dict(status="NEEDS_PHYSICAL_CONSOLE_VERIFICATION", installed=None,
                                         installation_performed=False)
        self.controller.readLocalStatus()
        wait(lambda: not self.controller.busy)
        self.assertIsNone(self.controller.state["localStatus"]["installed"])
        self.assertIn("not the selected remote", self.controller.message)

    def test_layout_and_theme_controls_at_normal_and_compact_sizes(self):
        for theme in ("Light", "Dark"):
            self.bridge.setAppearance(theme)
            for width, height in ((1280, 860), (720, 600)):
                self.window.resize(width, height)
                QCoreApplication.processEvents()
                self.assertTrue(self.item("installationWorkspace").isVisible())
                for name in ("installPackage", "installVerifyRelease", "installBuildPlan", "installReadLocalStatus"):
                    self.assertGreater(self.item(name).width(), 0)
                scroll = self.item("installationScroll")
                self.assertGreater(scroll.property("contentHeight"), scroll.height())
        self.assertEqual(self.warnings, [])

    def test_closed_controller_drops_late_result(self):
        self.controller.results.put((self.controller.epoch, "stage", staged()))
        self.controller.close()
        self.controller.poll()
        self.assertFalse(self.controller.state["verified"])


class InstallerCLIContractTests(unittest.TestCase):
    def test_actual_fixed_cli_rejects_unsupported_capacity(self):
        with self.assertRaises(ValueError):
            invoke_backend("plan", dict(DEFAULTS, filen_destination="", release_sha256="a" * 64,
                                         capacity_gib=32))

    def test_actual_canonical_plan_has_no_execution_authority(self):
        result = invoke_backend("plan", dict(DEFAULTS, filen_destination="", release_sha256="a" * 64))
        self.assertEqual(result["status"], "PLAN_READY")
        self.assertFalse(result["installation_performed"])
        self.assertFalse(result["remote_privileged_installation"])
        self.assertEqual(len(result["plan_digest"]), 64)
        self.assertTrue(result["stages"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
