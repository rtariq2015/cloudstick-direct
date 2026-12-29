"""Disposable Qt installer integration; no target or privileged operations."""
from pathlib import Path
import os
import tempfile
import time
import unittest
import sys
from unittest.mock import Mock, patch
import copy
import hashlib
import json
import threading

from PySide6.QtCore import QCoreApplication, QUrl
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine, QQmlComponent
from PySide6.QtQuickControls2 import QQuickStyle
from PySide6.QtTest import QTest
from shiboken6 import delete

from device_registry import Registry
from qt_dashboard import ManagerBridge, load_window
from qt_installation import (DEFAULTS, InstallationController, invoke_backend, manifest_digest)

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
        self.controller.setMethod("pi-console")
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
        self.controller.close()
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
        self.controller.setMode("publisher-signature")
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
        self.assertEqual(self.controller.mode, "github-release")
        self.assertFalse(self.item("installAdvancedControls").isVisible())
        self.assertFalse(self.item("installPublisherKey").isVisible())
        if os.environ.get("CLOUDSTICK_INSTALL_CAPTURE_DIR"):
            self.capture_guidance(Path(os.environ["CLOUDSTICK_INSTALL_CAPTURE_DIR"]), "github-default", (0,))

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
        self.controller.setMode("publisher-signature")
        self.backend.return_value = dict(authenticated_release=dict(publisher_authenticated=False, sha256="a" * 64))
        for key in ("package", "manifest", "signature", "public_key", "expected_version", "expected_commit"):
            self.controller.setField(key, "synthetic")
        self.controller.acknowledgeTrust(True)
        self.controller.verifyRelease()
        wait(lambda: not self.controller.busy)
        self.assertFalse(self.controller.state["verified"])

    def test_validated_plan_request_clears_disabled_filen_destination(self):
        self.authorize_fixture()
        plan = invoke_backend("plan", dict(DEFAULTS, filen_destination="", release_sha256="a" * 64, verification_method="publisher-signature"))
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
            self.controller.setMode("publisher-signature")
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
                self.capture_guidance(Path(capture_dir), "signed")
        finally:
            ReleaseCliTests.doClassCleanups()
            sys.path.remove(str(setup))

    def capture_guidance(self, directory, mode, steps=range(6)):
        """Capture real QML with synthetic CLI receipts; never a product replay."""
        directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.capture_component = QQmlComponent(self.engine)
        self.capture_component.setData(b'''import QtQuick
Rectangle {
    width: Math.min(430, parent.width); height: 30; color: "#684b00"; z: 99999
    Text { anchors.centerIn: parent; color: "white"; font.pixelSize: 12
        text: "SYNTHETIC LOCAL FIXTURE - NO INSTALLATION" }
}''', QUrl.fromLocalFile(str(Path(__file__).resolve())))
        self.capture_badge = self.capture_component.createWithInitialProperties(
            {"parent": self.window.contentItem()})
        self.assertIsNotNone(self.capture_badge)
        old_step = self.controller.step
        try:
            for theme in ("Light", "Dark"):
                self.bridge.setAppearance(theme)
                for width, height in ((1280, 900), (720, 600)):
                    self.window.resize(width, height)
                    for step in steps:
                        if step == 4 and not self.controller.fields["enable_filen"]:
                            continue
                        # Only the test selects pages directly for capture. Product uses gates.
                        self.controller.step = step
                        self.controller.console_index = 0
                        self.controller.changed.emit()
                        scroll = self.item("installationScroll")
                        QTest.qWait(80)
                        positions = [0, max(0, scroll.property("contentHeight") - scroll.height())]
                        for position, offset in enumerate(positions):
                            scroll.setProperty("contentY", offset)
                            QTest.qWait(80)
                            image = self.window.grabWindow()
                            self.assertFalse(image.isNull())
                            output = directory / f"{mode}-{theme.lower()}-{width}-step{step + 1}-{position}.png"
                            self.assertFalse(output.exists())
                            self.assertTrue(image.save(str(output), "PNG"))
        finally:
            self.controller.step = old_step
            self.controller.changed.emit()
            delete(self.capture_badge)

    def checksum_receipt(self, **changes):
        release = dict(schema=1, product="cloudstick-installer", version="1.0", architecture="all",
                       filename="cloudstick-installer_1.0_all.deb", source_commit="a" * 40,
                       sha256="a" * 64, size=32)
        return dict(schema=1, status="CHECKSUM_PACKAGE_STAGED", verification_method="sha256",
                    checksum_verified=True, publisher_authenticated=False, release=release,
                    manifest_sha256=manifest_digest(release), provenance="local-candidate",
                    artifact=dict(path=str(self.bridge.registry.directory / "installer-releases" / ("a" * 64 + ".deb")),
                                  sha256="a" * 64, size=32, mode="0400"),
                    installation_authorized=False, installation_performed=False,
                    package_executed=False, **changes)

    def descriptor(self):
        receipt = self.checksum_receipt()
        return dict(schema=1, repository="rtariq2015/cloudstick-direct", release_id=12,
                    tag="v1.0", manifest_asset_id=34, package_asset_id=56,
                    release=receipt["release"], manifest_sha256=receipt["manifest_sha256"])

    def local_fixture(self):
        self.controller.setMode("local-candidate")
        self.controller.setField("package", "/synthetic/cloudstick-installer_1.0_all.deb")
        self.controller.setField("manifest", "/synthetic/release.manifest.json")
        self.backend.return_value = self.checksum_receipt()
        self.controller.verifyRelease()
        wait(lambda: not self.controller.busy)
        self.assertTrue(self.controller.state["verified"])

    def deliver(self, action, value):
        self.controller.results.put((self.controller.epoch, action, value))
        self.controller.poll()

    def test_local_checksum_default_needs_no_publisher_fields(self):
        self.local_fixture()
        action, request = self.backend.call_args.args
        self.assertEqual(action, "stage-checksum")
        self.assertEqual(set(request), {"package", "manifest", "staging_dir"})
        self.assertFalse(self.controller.trust_confirmed)
        self.assertFalse(self.item("installAdvancedControls").isVisible())
        self.assertIn("not independently authenticated", self.controller.message)
        self.assertNotIn("authenticated_release", self.controller.verified)

    def test_checksum_receipt_gate_rejects_incomplete_forged_or_mismatched_fields(self):
        self.controller.setMode("local-candidate")
        good = self.checksum_receipt()
        changes = [("schema", True), ("status", "CHECKSUM_PACKAGE_VERIFIED"),
                   ("verification_method", "publisher-signature"), ("checksum_verified", 1),
                   ("publisher_authenticated", True), ("installation_authorized", True),
                   ("installation_performed", True), ("package_executed", True),
                   ("manifest_sha256", "b" * 64), ("provenance", "github-release"),
                   ("authenticated_release", {}), ("release", None)]
        for key, value in changes:
            with self.subTest(key=key):
                bad = copy.deepcopy(good)
                bad[key] = value
                self.deliver("stage-checksum", bad)
                self.assertFalse(self.controller.state["verified"])
        for key, value in (("size", 33), ("size", True), ("sha256", "b" * 64),
                           ("mode", "0600"), ("path", "/synthetic/wrong.deb")):
            with self.subTest(artifact=key):
                bad = copy.deepcopy(good)
                bad["artifact"][key] = value
                self.deliver("stage-checksum", bad)
                self.assertFalse(self.controller.state["verified"])
        for key in good:
            bad = copy.deepcopy(good)
            del bad[key]
            self.deliver("stage-checksum", bad)
            self.assertFalse(self.controller.state["verified"], key)

    def test_preferences_clear_plan_and_package_inputs_revoke_checksum(self):
        self.local_fixture()
        self.controller.recipe = {"status": "PLAN_READY"}
        self.controller.setField("shared_folder", "Next")
        self.assertIsNone(self.controller.recipe)
        self.assertTrue(self.controller.state["verified"])
        self.controller.setField("manifest", "/changed/manifest.json")
        self.assertFalse(self.controller.state["verified"])
        self.controller.buildPlan()
        self.assertEqual(self.backend.call_count, 1)
        self.controller.setMode("github-release")
        self.assertFalse(self.controller.state["canVerify"])

    def test_github_explicit_load_resolve_download_and_frozen_identity(self):
        descriptor = self.descriptor()
        self.backend.return_value = dict(status="RELEASES_AVAILABLE", releases=[
            dict(id=12, tag="v1.0", name="", prerelease=True)])
        self.controller.loadReleases()
        wait(lambda: not self.controller.busy)
        self.assertFalse(self.controller.state["canVerify"])
        self.assertEqual(self.controller.release_id, 0)
        self.controller.selectRelease(12)
        self.backend.return_value = dict(status="RELEASE_RESOLVED", descriptor=descriptor)
        self.controller.resolveRelease()
        wait(lambda: not self.controller.busy)
        self.assertTrue(self.controller.state["canVerify"])
        if os.environ.get("CLOUDSTICK_INSTALL_CAPTURE_DIR"):
            self.capture_guidance(Path(os.environ["CLOUDSTICK_INSTALL_CAPTURE_DIR"]), "github-resolved", (0,))
        receipt = self.checksum_receipt()
        receipt.update(provenance="github-release", **{k: descriptor[k] for k in (
            "repository", "release_id", "tag", "manifest_asset_id", "package_asset_id")})
        for key in ("release_id", "package_asset_id", "manifest_asset_id", "tag", "repository"):
            bad = copy.deepcopy(receipt)
            bad[key] = "changed"
            self.deliver("fetch-release", bad)
            self.assertFalse(self.controller.state["verified"])
        self.backend.return_value = receipt
        self.controller.verifyRelease()
        wait(lambda: not self.controller.busy)
        self.assertTrue(self.controller.state["verified"])
        self.assertEqual(self.backend.call_args.args[0], "fetch-release")
        self.assertEqual(self.backend.call_args.args[1]["descriptor"], descriptor)
        self.controller.selectRelease(12)
        self.assertFalse(self.controller.state["verified"])
        self.assertFalse(self.controller.state["canVerify"])

    def test_github_empty_error_missing_and_invalid_descriptor_disable_download(self):
        self.backend.return_value = dict(status="NO_PUBLISHED_RELEASE", releases=[])
        self.controller.loadReleases()
        wait(lambda: not self.controller.busy)
        self.assertIn("No published release", self.controller.release_state)
        if os.environ.get("CLOUDSTICK_INSTALL_CAPTURE_DIR"):
            self.capture_guidance(Path(os.environ["CLOUDSTICK_INSTALL_CAPTURE_DIR"]), "github-no-release", (0,))
        self.assertFalse(self.controller.state["canVerify"])
        self.backend.side_effect = ValueError("private upstream content must not appear")
        self.controller.loadReleases()
        wait(lambda: not self.controller.busy)
        self.assertIn("unavailable", self.controller.release_state)
        self.assertNotIn("private upstream", self.controller.message)
        self.backend.side_effect = None
        self.controller.release_id = 12
        for value in (dict(status="REJECTED"), dict(status="RELEASE_RESOLVED", descriptor={}),
                      dict(status="RELEASE_RESOLVED", descriptor={**self.descriptor(), "release_id": 13}),
                      dict(status="RELEASE_RESOLVED", descriptor={**self.descriptor(), "url": "https://invalid"})):
            self.deliver("resolve-release", value)
            self.assertFalse(self.controller.state["canVerify"])

    def test_edits_discard_inflight_result_and_close_drops_late_result(self):
        entered, finish = threading.Event(), threading.Event()
        def delayed(*_):
            entered.set()
            finish.wait(3)
            return self.checksum_receipt()
        self.controller.setMode("local-candidate")
        self.controller.setField("package", "/synthetic/package")
        self.controller.setField("manifest", "/synthetic/manifest")
        self.backend.side_effect = delayed
        self.controller.verifyRelease()
        self.assertTrue(entered.wait(1))
        self.controller.setField("manifest", "/changed/manifest")
        self.assertTrue(self.controller.busy)
        finish.set()
        wait(lambda: not self.controller.busy)
        self.assertFalse(self.controller.state["verified"])
        self.controller.close()
        self.deliver("stage-checksum", self.checksum_receipt())
        self.assertFalse(self.controller.state["verified"])

    def test_guided_gates_and_device_ack_is_not_verification(self):
        self.controller.nextStep()
        self.assertEqual(self.controller.step, 0)
        self.local_fixture()
        self.controller.nextStep()
        self.assertEqual(self.controller.step, 1)
        self.controller.nextStep()
        self.assertEqual(self.controller.step, 1)
        self.controller.reviewFreshDevice(True)
        self.bridge.result = "Changed selected-device result"
        self.bridge.changed.emit()
        self.assertFalse(self.controller.state["freshReviewed"])
        self.controller.reviewFreshDevice(True)
        self.controller.nextStep()
        self.assertEqual(self.controller.step, 2)
        self.assertIsNone(self.controller.recipe)
        self.assertIsNone(self.controller.local_status)

    def test_actual_checksum_cli_fixture_stages_and_plans_with_filen(self):
        # Disposable bytes and externally written canonical expected manifest; no signer.
        package = Path(self.temp.name) / "cloudstick-installer_1.0_all.deb"
        package.write_bytes(b"synthetic non executable checksum fixture")
        package.chmod(0o600)
        release = self.checksum_receipt()["release"]
        release.update(sha256=hashlib.sha256(package.read_bytes()).hexdigest(), size=package.stat().st_size)
        manifest = Path(self.temp.name) / "release.manifest.json"
        manifest.write_text(json.dumps(release, sort_keys=True, separators=(",", ":")) + "\n")
        self.controller.setMode("local-candidate")
        self.controller.setField("package", str(package))
        self.controller.setField("manifest", str(manifest))
        self.controller.setField("enable_filen", True)
        self.controller.setField("filen_destination", "/Backup/QA")
        self.controller.backend = invoke_backend
        self.controller.verifyRelease()
        wait(lambda: not self.controller.busy)
        self.assertTrue(self.controller.state["verified"], self.controller.message)
        staged_path = Path(self.controller.state["verifiedArtifact"])
        self.assertEqual(staged_path.read_bytes(), package.read_bytes())
        self.assertEqual(staged_path.stat().st_mode & 0o777, 0o400)
        self.controller.buildPlan()
        wait(lambda: not self.controller.busy)
        self.assertIsNotNone(self.controller.recipe, self.controller.message)
        self.assertEqual(self.controller.recipe["verification_method"], "sha256")
        self.assertFalse(self.controller.recipe["installation_performed"])
        self.assertEqual(self.controller.recipe["release_sha256"], release["sha256"])
        self.assertEqual(self.controller.recipe["settings"]["filen_destination"], "/Backup/QA")
        if os.environ.get("CLOUDSTICK_INSTALL_CAPTURE_DIR"):
            self.capture_guidance(Path(os.environ["CLOUDSTICK_INSTALL_CAPTURE_DIR"]), "checksum")

    def test_filen_deferred_auth_only_and_acknowledgements_never_prove_backup(self):
        self.local_fixture()
        self.controller.setField("enable_filen", True)
        self.controller.setField("filen_destination", "/Backup/QA")
        self.controller.backend = invoke_backend
        self.controller.buildPlan()
        wait(lambda: not self.controller.busy)
        original = copy.deepcopy(self.controller.recipe)
        for sign_in, expected in (("deferred", ["authenticate_filen", "activate_filen"]),
                                  ("preserved", ["activate_filen"]),
                                  ("signed-in", ["activate_filen"])):
            with self.subTest(sign_in=sign_in):
                self.controller.step, self.controller.console_index = 4, 0
                self.controller.recipe = copy.deepcopy(original)
                self.controller.acknowledged = []
                self.controller.filen_sign_in = "unknown"
                self.assertFalse(self.controller.state["canAcknowledge"])
                self.assertEqual(self.controller.state["consoleStage"]["id"], "configure_filen")
                self.controller.setFilenSignIn(sign_in)
                self.controller.acknowledgeConsoleStep()
                seen = []
                while self.controller.state["consoleStage"]:
                    seen.append(self.controller.state["consoleStage"]["id"])
                    self.controller.acknowledgeConsoleStep()
                self.assertEqual(seen, expected)
                self.assertIn("remain unverified", self.controller.message)
                self.assertIsNone(self.controller.local_status)
                self.assertFalse(self.controller.recipe["installation_performed"])
                self.controller.nextStep()
                self.assertEqual(self.controller.step, 5)
                self.assertIn("does not establish", self.item("installVerificationPending").property("text"))
        self.backend.assert_called_once()

    def test_invalid_filen_destination_cannot_produce_plan(self):
        self.local_fixture()
        self.controller.setField("enable_filen", True)
        self.controller.setField("filen_destination", "/Backup/../wrong")
        self.controller.backend = invoke_backend
        self.controller.buildPlan()
        wait(lambda: not self.controller.busy)
        self.assertIsNone(self.controller.recipe)
        self.assertIn("No installation was performed", self.controller.message)

    def test_all_guided_pages_themes_and_compact_layout_have_no_qml_warnings(self):
        for theme in ("Light", "Dark"):
            self.bridge.setAppearance(theme)
            for width, height in ((1280, 860), (720, 600)):
                self.window.resize(width, height)
                for step in range(6):
                    self.controller.step = step
                    self.controller.changed.emit()
                    QCoreApplication.processEvents()
                    scroll = self.item("installationScroll")
                    self.assertGreater(scroll.width(), 0)
                    self.assertEqual(self.item("installStepTitle").property("text"),
                                     f"{step + 1} of 6 · {self.controller.state['steps'][step]}")
        self.assertEqual(self.warnings, [])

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
                self.assertGreater(scroll.property("contentHeight"), 0)
        self.assertEqual(self.warnings, [])

    def test_closed_controller_drops_late_result(self):
        self.controller.results.put((self.controller.epoch, "stage", staged()))
        self.controller.close()
        self.controller.poll()
        self.assertFalse(self.controller.state["verified"])


class InstallerCLIContractTests(unittest.TestCase):
    def test_fixed_backend_allowlist_argv_and_no_credential_fields(self):
        response = Mock(returncode=0, stdout=b'{"status":"SYNTHETIC"}')
        with patch("qt_installation.subprocess.run", return_value=response) as run:
            for action, request, command in (
                ("list-releases", {}, "list-github-releases"),
                ("resolve-release", {"release_id": 12}, "resolve-github-release"),
                ("fetch-release", {"descriptor": {"synthetic": True}, "staging_dir": "/synthetic"}, "fetch-stage-github-release"),
                ("stage-checksum", {"package": "/p", "manifest": "/m", "staging_dir": "/s"}, "stage-checksum-release"),
            ):
                invoke_backend(action, request)
                args, kwargs = run.call_args
                self.assertEqual(args[0][:3], ["/usr/bin/python3", "-I", "-B"])
                self.assertEqual(args[0][4], command)
                self.assertNotIn("shell", kwargs)
                self.assertNotIn("--trusted-public-key", args[0])
                self.assertNotIn("--signature", args[0])
                if action == "fetch-release":
                    self.assertEqual(json.loads(kwargs["input"]), {"descriptor": {"synthetic": True}})
                else:
                    self.assertIsNone(kwargs["input"])
            before = run.call_count
            for action in ("install", "execute", "authenticate-filen", "activate-filen", "ssh"):
                with self.assertRaises(ValueError):
                    invoke_backend(action, {})
            self.assertEqual(run.call_count, before)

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
