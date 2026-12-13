"""Production QML with synthetic targets only; no media, privilege or SSH calls."""
import copy
import hashlib
import itertools
import json
import os
import stat
import threading
import subprocess
import sys
import unittest
from unittest.mock import patch

from PySide6.QtCore import QCoreApplication, QMetaObject, Q_ARG
from PySide6.QtQml import QQmlEngine, QQmlExpression

import test_qt_installation as legacy
from test_qt_installation import QtInstallationTests, wait
from qt_installation import (SD_ARGV, SD_ADMIN_ARGV, apply_sd, invoke_backend,
                             _invoke_sd_administrator, installed_sd_helper, SD_PI_PACKAGE, manifest_digest,
                             SD_BOOTSTRAP_DIRECTORY, SD_BOOTSTRAP_FILES, SD_STATE_DIRECTORY, SD_UNIT, SD_LINK)


REAL_POPEN = subprocess.Popen


class SyntheticSD:
    """Deliberately inert backend: all target paths are disposable fixture dirs."""
    def __init__(self, directory):
        self.calls = []
        self.blocked = False
        self.missing = []
        self.finish = None
        self.result = "SD_OFFLINE_PREPARED"
        self.pending = ["Native Pi package/dependency readiness",
                        "Native maintenance account and application configuration creation",
                        "Native NEW USB image creation and verified local commissioning",
                        "Separately approved Filen/Tailscale account sign-in and cloud activation",
                        "Physical USB qualification"]
        self.reuse = dict(version="0.6.0+candidate3", inventory_digest="b" * 64,
                          dpkg_records="retained_without_modification")
        root, boot = directory / "synthetic-root", directory / "synthetic-boot"
        root.mkdir()
        boot.mkdir()
        self.target = dict(id="synthetic-test-card", root_mount=str(root), boot_mount=str(boot),
                           binding=dict(model="SYNTHETIC TEST CARD", capacity_bytes=64 * 1024**3))

    def __call__(self, action, request):
        self.calls.append((action, copy.deepcopy(request)))
        if action == "sd-discover":
            return dict(status="SD_CARDS_LISTED", cards=[dict(
                id=self.target["id"], label="SYNTHETIC TEST CARD · 64 GiB · fixture only", target=self.target)])
        if action == "sd-inspect":
            return dict(status="SD_TARGET_BLOCKED" if self.blocked else "SD_TARGET_READY", target=self.target,
                        checks=[dict(name="Synthetic PiOS 13 / aarch64 / detached USB", ok=not self.blocked,
                                     detail="Disposable fixture metadata only; no hardware observation")],
                        missing_packages=self.missing)
        if action == "sd-plan":
            plan = copy.deepcopy(request)
            plan["settings"] = {k: v for k, v in plan["settings"].items() if k not in ("device_label", "capacity_gib")}
            plan.pop("artifact")
            plan["schema"] = 2
            plan["snapshot"] = dict(artifact=request["artifact"], inert_installer=copy.deepcopy(self.reuse))
            files = {n: dict(mode=0o644, sha256=hashlib.sha256(("synthetic-" + n).encode()).hexdigest())
                     for n in SD_BOOTSTRAP_FILES}
            admission = dict(schema=1, files=files)
            plan["product_digest"] = hashlib.sha256(json.dumps(admission, sort_keys=True,
                separators=(",", ":"), ensure_ascii=True).encode()).hexdigest()
            plan["writes"] = dict(package=SD_STATE_DIRECTORY + "/candidate3.deb",
                bootstrap={SD_BOOTSTRAP_DIRECTORY + "/" + n: record for n, record in files.items()},
                bootstrap_admission=SD_BOOTSTRAP_DIRECTORY + "/admission.json", records=SD_STATE_DIRECTORY,
                firstboot_unit=SD_UNIT, firstboot_enable_link=SD_LINK,
                boot=["config.txt", "config.txt.cloudstick-original", "config.txt.cloudstick-new"],
                staging_only=True, native_pending=self.pending)
            if 'helper' in request:
                plan['schema'] = 3
                plan['helper'] = dict(request['helper'], admission_sha256='9' * 64)
                plan['writes'].update(helper_package=SD_STATE_DIRECTORY + '/manager-runtime.deb',
                    helper_admission=SD_STATE_DIRECTORY + '/manager-admission.json',
                    helper_completion_receipt='var/lib/cloudstick-public-status/installation.json',
                    helper_native_action='Native dpkg upgrade to the admitted account runtime after core commissioning')
            plan["digest"] = hashlib.sha256(json.dumps(plan, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()).hexdigest()
            return dict(status="SD_PLAN_READY", plan=plan,
                        summary=["SYNTHETIC: stage exact candidate3 and separate bootstrap on the fixture card",
                                 "Stage preferences and salted hashes; native Pi setup remains pending"],
                        pending=self.pending, installation_performed=False)
        if action == "sd-apply":
            if self.finish:
                self.finish.wait(5)
            return dict(status=self.result, phase="prepared-offline", installation_performed=False,
                        receipt=dict(schema=2, phase="prepared-offline", product_digest=request["plan"]["product_digest"],
                        release=request["plan"]["release"], plan_digest=request["plan"]["digest"], target_id=request["confirm_target_id"],
                        offline_prepared=True, boot_verified=False, commissioned=False, account_cloud_pending=True), completed=["Synthetic exact inventory verified"],
                        pending=self.pending)
        raise AssertionError("Unexpected backend action")


def fake_hashes(username, password, maintenance):
    # Fake passwords only; username stays in the private hash object, never QVariant state.
    if len(password) < 12 or len(maintenance) < 12 or password == maintenance:
        raise ValueError("synthetic invalid credentials")
    return dict(web=dict(username=username, password_hash=hashlib.sha256(password.encode()).hexdigest()),
                maintenance=dict(hash=hashlib.sha256(maintenance.encode()).hexdigest()))


class QtSDInstallationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if legacy.APP is None:
            legacy.QtInstallationTests.setUpClass()
    item = QtInstallationTests.item
    close = QtInstallationTests.close
    def checksum_receipt(self, **changes):
        receipt = legacy.QtInstallationTests.checksum_receipt(self, **changes)
        receipt["release"].update(SD_PI_PACKAGE, filename="cloudstick-installer_0.6.0+candidate3_all.deb")
        receipt["manifest_sha256"] = manifest_digest(receipt["release"])
        receipt["artifact"].update(sha256=SD_PI_PACKAGE["sha256"], size=SD_PI_PACKAGE["size"],
            path=str(self.bridge.registry.directory / "installer-releases" / (SD_PI_PACKAGE["sha256"] + ".deb")))
        return receipt

    def setUp(self):
        legacy.QtInstallationTests.setUp(self)
        self.controller.setMethod("sd-card")
        self.synthetic = SyntheticSD(self.bridge.registry.directory.parent)
        self.controller.backend = self.synthetic
        self.controller.credential_hasher = fake_hashes
        # Any accidental production call, including legacy invocation, fails locally.
        self.guard = patch("subprocess.run", side_effect=AssertionError("No production calls in SD tests"))
        self.guard.start()
        self.addCleanup(self.guard.stop)
        self.popen_guard = patch("subprocess.Popen", side_effect=AssertionError("No elevated subprocess"))
        self.popen_guard.start()
        self.addCleanup(self.popen_guard.stop)

    def package(self):
        self.controller.setMode("local-candidate")
        receipt = self.checksum_receipt()
        self.controller.results.put((self.controller.epoch, "stage-checksum", receipt))
        self.controller.poll()
        self.assertTrue(self.controller.state["verified"])
        self.controller.nextStep()
        self.assertEqual(self.controller.step, 1)

    def click(self, name):
        button = self.item(name)
        self.assertTrue(button.isEnabled(), name)
        self.assertTrue(QMetaObject.invokeMethod(button, "clicked"))
        QCoreApplication.processEvents()

    def inspected(self):
        self.package()
        self.click("sdScan")
        wait(lambda: not self.controller.busy)
        self.assertIsNone(self.controller.target)
        self.controller.selectCard(self.synthetic.target["id"])
        self.click("sdInspect")
        wait(lambda: not self.controller.busy)
        self.assertTrue(self.controller.state["sd"]["inspected"])
        self.click("sdToSettings")

    def planned(self):
        self.inspected()
        self.controller.submitCredentials("synthetic-website-user", "synthetic-web-password", "synthetic-maint-password")
        self.click("sdToReview")
        self.click("sdBuildPlan")
        wait(lambda: not self.controller.busy)
        self.assertTrue(self.controller.state["sd"]["planReady"], self.controller.message)

    def confirmed(self):
        self.planned()
        self.controller.confirmSdTarget(True)
        self.controller.consentFirstboot(True)
        self.assertTrue(self.controller.state["sd"]["canApply"])

    def test_progressive_card_settings_review_keep_writes_behind_existing_consents(self):
        self.package()
        self.assertTrue(self.item("sdScan").isVisible())
        self.assertFalse(self.item("sdUsername").isVisible())
        self.assertFalse(self.item("sdPrepare").isVisible())
        self.assertFalse(self.item("sdToSettings").isEnabled())
        self.click("sdScan")
        wait(lambda: not self.controller.busy)
        self.controller.selectCard(self.synthetic.target["id"])
        self.click("sdInspect")
        wait(lambda: not self.controller.busy)
        self.click("sdToSettings")
        self.assertTrue(self.item("sdUsername").isVisible())
        self.assertFalse(self.item("sdScan").isVisible())
        self.assertFalse(self.item("sdToReview").isEnabled())
        self.controller.submitCredentials("synthetic-user", "synthetic-web-password", "synthetic-maint-password")
        self.click("sdToReview")
        self.assertTrue(self.item("sdBuildPlan").isVisible())
        self.assertFalse(self.item("sdUsername").isVisible())
        self.assertFalse(self.item("sdPrepare").isEnabled())
        self.click("sdBuildPlan")
        wait(lambda: not self.controller.busy)
        self.assertFalse(self.item("sdPrepare").isEnabled())
        self.controller.confirmSdTarget(True)
        self.assertFalse(self.item("sdPrepare").isEnabled())
        self.controller.consentFirstboot(True)
        self.assertTrue(self.item("sdPrepare").isEnabled())
        self.assertNotIn("sd-apply", [a for a, _ in self.synthetic.calls])

    def test_resume_without_registered_pi_opens_devices_without_replaying_card_writes(self):
        self.click("installResumeOnPi")
        self.assertEqual(self.window.property("selectedPage"), "Devices")
        self.assertEqual(self.synthetic.calls, [])
        self.assertFalse(self.controller.apply_claimed)

    def test_method_and_card_selection_are_explicit_offline_without_registered_device(self):
        self.assertEqual(self.controller.method, "sd-card")
        self.assertIn("recommended", self.item("installMethod").property("currentText"))
        self.assertEqual(self.synthetic.calls, [])
        self.assertFalse(self.controller.state["sd"]["canPlan"])
        self.inspected()
        self.assertEqual([a for a, _ in self.synthetic.calls], ["sd-discover", "sd-inspect"])
        self.assertEqual(self.bridge.state["selection"], [])
        self.controller.setMethod("pi-console")
        self.assertEqual(self.controller.step, 0)
        self.assertFalse(self.item("sdScan").isVisible())

    def test_startup_discovery_and_selection_never_request_administrator_access(self):
        self.assertEqual(self.synthetic.calls, [])
        self.package()
        with patch("qt_installation.subprocess.run") as run:
            run.return_value.returncode = 0
            run.return_value.stdout = json.dumps(self.synthetic("sd-discover", {})).encode()
            self.controller.backend = invoke_backend
            self.click("sdScan")
            wait(lambda: not self.controller.busy)
            self.controller.selectCard(self.synthetic.target["id"])
            self.assertEqual(run.call_count, 1)
            self.assertEqual(run.call_args.args[0][-1], "sd-discover")
            self.assertNotIn("/usr/bin/pkexec", run.call_args.args[0])
        self.assertFalse(self.controller.state["sd"]["inspected"])
        self.assertIn("administrator", self.item("sdAdministratorAccess").property("text"))
        self.assertIn("laptop", self.item("sdAdministratorAccess").property("text"))

    def test_authentication_cancel_never_completes_protected_actions(self):
        self.authentication_failure(126)

    def test_authentication_refusal_never_completes_protected_actions(self):
        self.authentication_failure(127)

    def authentication_failure(self, code):
        # Production QML; intercept exact privileged argv with inert children.
        self.confirmed()
        good_plan = copy.deepcopy(self.controller.sd_plan)
        for action, button in (("sd-inspect", "sdInspect"), ("sd-plan", "sdBuildPlan"),
                               ("sd-apply", "sdPrepare")):
            with self.subTest(action=action, code=code):
                if action == "sd-plan":
                    self.controller.inspection = self.synthetic("sd-inspect", {})
                    self.controller.submitCredentials("synthetic-user", "synthetic-web-password", "synthetic-maint-password")
                if action == "sd-apply":
                    self.controller.sd_plan = copy.deepcopy(good_plan)
                    self.controller.confirmSdTarget(True)
                    self.controller.consentFirstboot(True)
                def emitter(argv, *, action=action, **kwargs):
                    self.assertEqual(argv, SD_ADMIN_ARGV[action])
                    return REAL_POPEN([sys.executable, "-I", "-B", "-c",
                        "import sys; sys.stdin.buffer.read(); sys.exit(" + str(code) + ")"], **kwargs)
                self.controller.backend = invoke_backend
                with patch("qt_installation.installed_sd_helper", return_value=True), patch(
                        "qt_installation.subprocess.Popen", side_effect=emitter):
                    self.click(button)
                    wait(lambda: not self.controller.busy)
                self.assertIsNone(self.controller.sd_plan)
                self.assertFalse(self.controller.state["sd"]["canApply"])
                self.assertNotEqual(self.controller.sd_phase, "prepared-offline")
                self.assertIn("authentication", self.controller.message.lower())
                if action == "sd-inspect":
                    self.assertFalse(self.controller.state["sd"]["inspected"])
        self.assertTrue(self.controller.apply_claimed)
        self.controller.prepareSdCard()
        self.assertFalse(self.controller.state["sd"]["canApply"])

    def test_missing_pi_packages_are_truthfully_deferred_to_consented_firstboot(self):
        self.synthetic.missing = ["synthetic-pi-package"]
        self.inspected()
        self.assertEqual(self.controller.state["sd"]["missingPackages"], ["synthetic-pi-package"])
        self.assertIn("first boot", self.item("sdMissingPackages").property("text"))
        self.assertFalse(self.controller.state["sd"]["canApply"])

    def test_actual_pure_backend_credential_helper_uses_existing_hash_semantics(self):
        from qt_installation import hash_sd_credentials
        value = hash_sd_credentials("synthetic-user", "synthetic-web-password", "synthetic-maint-password")
        self.assertEqual(set(value), {"web", "maintenance"})
        self.assertEqual(value["web"]["iterations"], 600000)
        self.assertEqual(len(value["web"]["password_hash"]), 64)
        self.assertNotEqual(value["web"]["salt"], value["maintenance"]["salt"])
        self.assertNotIn("synthetic-web-password", json.dumps(value))
        self.assertNotIn("synthetic-maint-password", json.dumps(value))

    def test_blocked_wrong_card_and_missing_dependencies_stop_plan(self):
        self.package()
        self.controller.scanCards()
        wait(lambda: not self.controller.busy)
        self.controller.selectCard("unknown-card")
        self.assertIsNone(self.controller.target)
        self.controller.selectCard(self.synthetic.target["id"])
        for blocked, missing in ((True, []), (True, ["synthetic-dependency"])):
            self.synthetic.blocked, self.synthetic.missing = blocked, missing
            self.controller.inspectCard()
            wait(lambda: not self.controller.busy)
            self.assertFalse(self.controller.state["sd"]["inspected"])
            self.controller.buildSdPlan()
            self.controller.prepareSdCard()
        self.assertFalse(any(a in ("sd-plan", "sd-apply") for a, _ in self.synthetic.calls))

    def test_sd_pin_rejects_other_verified_packages_without_changing_download_verification(self):
        self.inspected()
        self.controller.submitCredentials("synthetic-user", "synthetic-web-password", "synthetic-maint-password")
        good = copy.deepcopy(self.controller.verified["release"])
        for key, value in (("version", "9.0"), ("size", 348341), ("sha256", "f" * 64), ("source_commit", "f" * 40)):
            with self.subTest(key=key):
                self.controller.verified["release"] = {**good, key: value}
                self.assertFalse(self.controller.state["sd"]["canPlan"])
                self.controller.buildSdPlan()
                self.assertNotIn("sd-plan", [a for a, _ in self.synthetic.calls])
        self.controller.verified["release"] = good
        self.assertTrue(self.controller.state["sd"]["canPlan"])
        identity = self.item("sdPackageIdentity").property("text")
        for expected in ("candidate3", "348340", SD_PI_PACKAGE["sha256"], "157 files", "reused unchanged", "separate reviewed identity"):
            self.assertIn(expected, identity)

    def test_plan_review_two_consents_and_no_apply_on_acknowledgement(self):
        self.planned()
        self.controller.prepareSdCard()
        self.controller.acknowledgeConsoleStep()
        self.assertFalse(any(a == "sd-apply" for a, _ in self.synthetic.calls))
        self.controller.confirmSdTarget(True)
        self.assertFalse(self.controller.state["sd"]["canApply"])
        self.controller.consentFirstboot(True)
        request_plan = copy.deepcopy(self.controller.sd_plan)
        self.click("sdPrepare")
        wait(lambda: not self.controller.busy)
        self.assertEqual(self.synthetic.calls[-1][1]["plan"], request_plan)
        self.assertEqual(self.synthetic.calls[-1][1]["confirm_target_id"], self.synthetic.target["id"])
        self.assertEqual(self.controller.sd_phase, "prepared-offline")
        self.assertIn("Current Pi health is unknown", self.controller.message)
        self.controller.prepareSdCard()
        self.assertEqual(sum(a == "sd-apply" for a, _ in self.synthetic.calls), 1)

    def test_settings_release_secret_target_and_context_changes_invalidate(self):
        self.planned()
        for mutate in (lambda: self.controller.setField("shared_folder", "new-test-folder"),
                       lambda: self.controller.credentialsEdited(),
                       lambda: self.controller.selectCard(self.synthetic.target["id"]),
                       lambda: self.controller.setField("manifest", "/synthetic/changed-manifest")):
            self.controller.sd_plan = dict(plan_digest="b" * 64)
            self.controller.target_confirmed = self.controller.firstboot_consent = True
            mutate()
            self.assertFalse(self.controller.state["sd"]["canApply"])
            self.assertIsNone(self.controller.sd_plan)
        self.controller.sd_plan = dict(plan_digest="b" * 64)
        self.bridge.result = "synthetic context changed"
        self.bridge.changed.emit()
        self.assertIsNone(self.controller.sd_plan)
        self.assertIsNone(self.controller._credential_hashes)

    def test_stale_inspection_is_ignored_after_setting_edit(self):
        self.package()
        self.controller.scanCards()
        wait(lambda: not self.controller.busy)
        self.controller.selectCard(self.synthetic.target["id"])
        entered, finish = threading.Event(), threading.Event()
        def delayed(action, request):
            entered.set()
            finish.wait(3)
            return self.synthetic(action, request)
        self.controller.backend = delayed
        self.controller.inspectCard()
        self.assertTrue(entered.wait(1))
        self.controller.setField("shared_folder", "changed-during-check")
        finish.set()
        wait(lambda: not self.controller.busy)
        self.assertFalse(self.controller.state["sd"]["inspected"])
        self.assertIsNone(self.controller.sd_plan)

    def test_masked_local_credentials_clear_and_never_reach_qvariant_or_summary(self):
        self.inspected()
        username, web, maintenance = "synthetic-website-user", "synthetic-web-password", "synthetic-maint-password"
        for name, value in (("sdUsername", username), ("sdPassword", web), ("sdMaintenance", maintenance)):
            field = self.item(name)
            self.assertTrue(QQmlExpression(QQmlEngine.contextForObject(field), field, "echoMode === 2").evaluate()[0])
            field.setProperty("text", value)
        self.click("sdHashCredentials")
        for name in ("sdUsername", "sdPassword", "sdMaintenance"):
            self.assertEqual(self.item(name).property("text"), "")
        self.click("sdBuildPlan")
        wait(lambda: not self.controller.busy)
        public = json.dumps(self.controller.state)
        for secret in (username, web, maintenance):
            self.assertNotIn(secret, public)
        self.assertNotIn("credential_hashes", self.controller.state["sd"]["planText"])
        sent = json.dumps(self.synthetic.calls)
        self.assertNotIn(web, sent)
        self.assertNotIn(maintenance, sent)
        self.controller.selectCard(self.synthetic.target["id"])
        self.assertIsNone(self.controller._credential_hashes)
        self.controller.submitCredentials(username, web, web)
        self.assertIsNone(self.controller._credential_hashes)

    def test_apply_background_prevents_duplicates_navigation_close_and_edits(self):
        self.confirmed()
        self.synthetic.finish = threading.Event()
        self.click("sdPrepare")
        self.assertTrue(self.controller.busy)
        self.assertFalse(self.controller.state["sd"]["canApply"])
        self.window.close()
        QCoreApplication.processEvents()
        self.assertFalse(self.bridge.closed)
        self.assertFalse(self.controller.closed)
        self.window.setProperty("selectedPage", "Devices")
        QCoreApplication.processEvents()
        self.assertEqual(self.window.property("selectedPage"), "Installation")
        old = self.controller.fields["shared_folder"]
        self.controller.setField("shared_folder", "unsafe-edit")
        self.assertEqual(self.controller.fields["shared_folder"], old)
        self.controller.prepareSdCard()
        self.synthetic.finish.set()
        wait(lambda: not self.controller.busy)
        self.assertEqual(sum(a == "sd-apply" for a, _ in self.synthetic.calls), 1)

    def test_review_unknown_failure_and_exit_only_never_success_or_retry(self):
        self.confirmed()
        for value in (None, {"status": "SD_OFFLINE_PREPARED"},
                      {"status": "SD_REVIEW_REQUIRED", "receipt": {"operation": "synthetic-retained"}},
                      {"status": "SD_HELPER_MISSING"}):
            self.controller.accept_sd("sd-apply", value)
            self.assertNotEqual(self.controller.sd_phase, "prepared-offline")
            self.assertFalse(self.controller.state["sd"]["canApply"])
        self.assertIn("reviewed updated Manager package", self.controller.message)

    def test_light_dark_compact_retain_plan_and_consents_without_qml_warnings(self):
        self.confirmed()
        before = copy.deepcopy(self.controller.sd_plan)
        for theme in ("Light", "Dark"):
            self.bridge.setAppearance(theme)
            for width, height in ((1280, 860), (720, 600)):
                self.window.resize(width, height)
                QCoreApplication.processEvents()
                self.assertTrue(self.item("sdPrepare").isEnabled())
                self.assertTrue(self.item("sdConfirmTarget").property("checked"))
                self.assertEqual(self.controller.sd_plan, before)
        self.assertEqual(self.warnings, [])

    def test_technical_details_collapsed_explicitly_revealed_and_redacted(self):
        self.confirmed()
        plan = copy.deepcopy(self.controller.sd_plan)
        self.assertFalse(self.item("sdTechnicalDetails").property("checked"))
        self.assertFalse(self.item("sdExactPlan").isVisible())
        self.click("sdTechnicalDetails")
        self.assertTrue(self.item("sdExactPlan").isVisible())
        text = self.item("sdExactPlan").property("text")
        for secret in ("credential_hashes", "synthetic-website-user", "synthetic-web-password",
                       "synthetic-maint-password", *[hashlib.sha256(p.encode()).hexdigest()
                        for p in ("synthetic-web-password", "synthetic-maint-password")]):
            self.assertNotIn(secret, text)
        self.assertEqual(json.loads(text)["digest"], plan["digest"])
        self.assertEqual(self.controller.sd_plan, plan)
        self.click("sdTechnicalDetails")
        self.click("sdPrepare")
        wait(lambda: not self.controller.busy)
        self.assertFalse(self.item("sdReceipt").isVisible())
        self.assertFalse(self.item("sdExactPlan").isVisible())
        self.click("sdTechnicalDetails")
        self.assertTrue(self.item("sdReceipt").isVisible())
        self.assertIn(plan["digest"], self.item("sdReceipt").property("text"))
        self.assertEqual(self.synthetic.calls[-1][1]["plan"], plan)
        self.assertEqual(self.warnings, [])

    def test_plain_review_keeps_card_identity_preferences_and_pending_truth_visible(self):
        self.confirmed()
        review = self.item("sdCardReview")
        confirmation = self.item("sdConfirmTarget")
        for item in (review, confirmation):
            self.assertTrue(item.isVisible())
            for value in ("SYNTHETIC TEST CARD", "64 GiB"):
                self.assertIn(value, item.property("text"))
        self.assertFalse(self.item("sdCardTechnicalId").isVisible())
        self.click("sdTechnicalDetails")
        self.assertIn(self.synthetic.target["id"], self.item("sdCardTechnicalId").property("text"))
        preferences = self.item("sdPreferencesReview")
        self.assertTrue(preferences.isVisible())
        for value in (self.controller.fields["shared_folder"], "Website login", "blank 16 GiB"):
            self.assertIn(value, preferences.property("text"))
        self.assertIn("laptop’s administrator password", self.item("sdAdministratorAccess").property("text"))
        consent = self.item("sdConsentFirstboot").property("text")
        for value in ("first boot", "dependencies", "maintenance account", "blank 16 GiB", "local services", "stay separate"):
            self.assertIn(value, consent)
        self.assertEqual(self.item("sdPrepare").property("text"), "Prepare card")

    def test_primary_phase_headings_are_plain_language_in_production_qml(self):
        self.planned()
        for phase, expected in (("review", "Review installation"), ("applying", "Preparing card"),
                                ("prepared-offline", "Safely eject your card"),
                                ("review-required", "Preparation stopped—review needed"),
                                ("outcome-unknown", "Preparation stopped—review needed")):
            self.controller.sd_phase = phase
            self.controller.changed.emit()
            QCoreApplication.processEvents()
            self.assertEqual(self.item("sdPhaseHeading").property("text"), expected)
        self.controller.sd_phase = "review"
        self.controller.changed.emit()

    def test_sd_preserve_only_copy_replaces_dropdown_without_changing_legacy_controls(self):
        self.inspected()
        self.assertFalse(self.item("installOperatingMode").isVisible())
        self.assertTrue(self.item("sdPreserveMode").isVisible())
        self.assertEqual(self.item("sdPreserveMode").property("text"),
                         "Keep the Pi’s current desktop/headless setup")
        self.assertEqual(self.controller.fields["operating_mode"], "preserve")
        self.controller.setMethod("pi-console")
        self.controller.step = 2
        self.controller.changed.emit()
        QCoreApplication.processEvents()
        mode = self.item("installOperatingMode")
        self.assertTrue(mode.isVisible())
        self.assertFalse(self.item("sdPreserveMode").isVisible())
        self.assertEqual(mode.property("count"), 3)
        for index, value in enumerate(("preserve", "headless", "desktop")):
            mode.setProperty("currentIndex", index)
            self.assertTrue(QMetaObject.invokeMethod(mode, "activated", Q_ARG(int, index)))
            self.assertEqual(self.controller.fields["operating_mode"], value)

    def test_signed_verification_preserves_canonical_release_for_sd_plan(self):
        self.inspected()
        self.controller.setMode("publisher-signature")
        release = self.checksum_receipt()["release"]
        value = {"authenticated_release": {**{k: release[k] for k in ("version", "source_commit", "sha256", "size")},
                   "publisher_authenticated": True}, "artifact": self.checksum_receipt()["artifact"],
                 "installation_performed": False}
        self.controller.results.put((self.controller.epoch, "stage", value))
        self.controller.poll()
        self.assertEqual(self.controller.verified["release"], release)
        self.controller.submitCredentials("synthetic-user", "synthetic-web-password", "synthetic-maint-password")
        self.controller.buildSdPlan()
        wait(lambda: not self.controller.busy)
        self.assertTrue(self.controller.state["sd"]["planReady"], self.controller.message)
        self.assertEqual(self.synthetic.calls[-1][1]["settings"]["verification_method"], "publisher-signature")

    def test_success_receipt_must_bind_reviewed_target_plan_and_pending_state(self):
        self.confirmed()
        self.controller.apply_digest = self.controller.sd_plan["digest"]
        self.controller.apply_bootstrap_digest = self.controller.sd_plan["product_digest"]
        self.controller.apply_release = self.controller.sd_plan["release"]
        valid = {"schema": 2, "phase": "prepared-offline", "product_digest": self.controller.apply_bootstrap_digest,
                 "release": self.controller.apply_release, "plan_digest": self.controller.apply_digest,
                 "target_id": self.synthetic.target["id"], "offline_prepared": True,
                 "boot_verified": False, "commissioned": False, "account_cloud_pending": True}
        for key, changed in (("plan_digest", "wrong-plan"), ("target_id", "wrong-card"),
                             ("boot_verified", True), ("commissioned", True),
                             ("offline_prepared", False), ("account_cloud_pending", False),
                             ("schema", 1), ("phase", "commissioned"), ("product_digest", "f" * 64),
                             ("release", {**self.controller.apply_release, "sha256": "f" * 64})):
            receipt = {**valid, key: changed}
            self.controller.accept_sd("sd-apply", {"status": "SD_OFFLINE_PREPARED", "phase": "prepared-offline",
                "installation_performed": False, "receipt": receipt, "completed": ["Synthetic write verification"], "pending": ["First boot pending"]})
            self.assertEqual(self.controller.sd_phase, "outcome-unknown", key)
            self.assertEqual(self.controller.sd_receipt, receipt)

    def test_mismatched_plan_is_not_reviewable(self):
        self.planned()
        good = copy.deepcopy(self.controller.sd_plan)
        for key in ("schema", "product_digest", "snapshot", "writes", "target", "settings", "release", "credential_hashes", "first_boot_completion", "digest"):
            plan = copy.deepcopy(good)
            plan[key] = None
            self.controller.sd_plan = None
            self.controller.accept_sd("sd-plan", dict(status="SD_PLAN_READY", plan=plan, summary=[], pending=[]))
            self.assertIsNone(self.controller.sd_plan, key)

    def test_native_inventory_and_reuse_are_reviewed_without_offline_install_claims(self):
        self.confirmed()
        plan = self.controller.sd_plan
        self.assertEqual(plan["schema"], 2)
        writes = self.controller.state["sd"]["offlineWrites"]
        for path in (SD_STATE_DIRECTORY + "/candidate3.deb", SD_UNIT, SD_LINK,
                     SD_BOOTSTRAP_DIRECTORY + "/admission.json",
                     *[SD_BOOTSTRAP_DIRECTORY + "/" + n for n in SD_BOOTSTRAP_FILES]):
            self.assertTrue(any(path in item for item in writes), path)
        for prohibited in ("etc/passwd", "etc/shadow", "usr/lib/cloudstick-installer/", ".img"):
            self.assertNotIn(prohibited, "\n".join(writes))
        self.assertIn("157 product files", self.item("sdPackageState").property("text"))
        self.assertIn(plan["product_digest"], self.item("sdBootstrapIdentity").property("text"))
        self.assertIn("staging setup files", self.item("sdConfirmTarget").property("text"))
        self.click("sdPrepare")
        wait(lambda: not self.controller.busy)
        self.assertEqual(self.item("sdPhaseHeading").property("text"), "Safely eject your card")
        self.assertIn("installation pending on Pi", self.controller.message)
        self.assertFalse(self.controller.sd_receipt["commissioned"])
        self.assertFalse(self.controller.sd_receipt["boot_verified"])
        self.assertFalse(any(a == "sd-eject" for a, _ in self.synthetic.calls))

    def test_absent_candidate3_is_pending_native_installation(self):
        self.synthetic.reuse = None
        self.planned()
        self.assertIn("candidate3 absent", self.item("sdPackageState").property("text"))
        self.assertIn("installed natively on Pi", self.item("sdPackageState").property("text"))

    def test_schema2_rejects_recomputed_overlay_or_changed_bootstrap_inventory(self):
        self.planned()
        good = copy.deepcopy(self.controller.sd_plan)
        for mutate in (lambda p: p.update(schema=1),
                       lambda p: p.update(product_digest="f" * 64),
                       lambda p: p["writes"].update(staging_only=False),
                       lambda p: p["writes"].update(accounts=["etc/passwd"]),
                       lambda p: p["writes"].update(package="tmp/foreign.deb"),
                       lambda p: p["writes"]["bootstrap"].update({SD_BOOTSTRAP_DIRECTORY + "/sd_install.py":
                           dict(mode=0o644, sha256="f" * 64)})):
            plan = copy.deepcopy(good)
            mutate(plan)
            plan["digest"] = hashlib.sha256(json.dumps({k: v for k, v in plan.items() if k != "digest"},
                sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()).hexdigest()
            self.controller.sd_plan = None
            self.controller.accept_sd("sd-plan", dict(status="SD_PLAN_READY", plan=plan,
                summary=["Synthetic staging"], pending=self.synthetic.pending))
            self.assertIsNone(self.controller.sd_plan)
            self.assertFalse(self.controller.state["sd"]["canApply"])

    def test_retained_review_preserves_completed_and_unknown_claims(self):
        from qt_installation import InstallationController
        for raw, expected in ((json.dumps(dict(schema=1, phase="prepared-offline", target_id="1"*64,
                                                plan_digest="2"*64)), "prepared-offline"),
                              ("unreadable", "unreadable")):
            path = self.controller.write_record
            path.write_text(raw)
            path.chmod(0o600)
            reopened = InstallationController(self.bridge, backend=self.synthetic)
            try:
                state = reopened.state["sd"]
                self.assertTrue(state["locked"])
                self.assertEqual(state["previousWrite"], expected)
                reopened.prepareSdCard()
                self.assertEqual(path.read_text(), raw)
                self.assertFalse(state["canEject"])
                self.assertEqual(self.synthetic.calls, [])
            finally:
                reopened.close()

    def prior_card(self):
        record = dict(schema=1, phase="prepared-offline", target_id="1"*64, plan_digest="2"*64)
        path = self.controller.write_record
        path.write_text(json.dumps(record))
        path.chmod(0o600)
        self.controller.load_card_history()
        self.controller.changed.emit()
        QCoreApplication.processEvents()
        self.synthetic.target["id"] = "3"*64
        self.synthetic.reuse = None
        return record

    def reopened(self):
        from qt_installation import InstallationController
        other = InstallationController(self.bridge, backend=self.synthetic)
        self.addCleanup(other.close)
        return other

    def test_another_card_gui_requires_confirmation_and_keeps_first_receipt(self):
        self.window.resize(720, 600)
        first = self.prior_card()
        self.click("reviewPreviousInstallation")
        wait(lambda: self.item("previousCardSafe").isVisible())
        button = self.item("setupAnotherCard")
        self.assertFalse(button.isEnabled())
        self.controller.beginAnotherCard(False)
        self.assertTrue(self.controller.apply_claimed)
        self.item("previousCardSafe").setProperty("checked", True)
        self.assertTrue(button.isEnabled())
        point = button.mapToScene(button.boundingRect().bottomRight())
        self.assertLessEqual(point.y(), self.window.height())
        self.assertLessEqual(point.x(), self.window.width())
        self.click("setupAnotherCard")
        self.assertFalse(self.controller.apply_claimed)
        self.assertFalse(self.controller.state["sd"]["canApply"])
        self.assertEqual(self.synthetic.calls, [])
        path = self.controller.write_record
        self.assertEqual(path.read_text(), json.dumps(first))
        self.assertTrue(self.reopened().apply_claimed)
        self.planned()
        self.controller.confirmSdTarget(True)
        self.controller.prepareSdCard()
        self.assertEqual(path.read_text(), json.dumps(first))
        self.controller.consentFirstboot(True)
        self.click("sdPrepare")
        wait(lambda: not self.controller.busy)
        self.assertEqual(self.controller.sd_phase, "prepared-offline", self.controller.message)
        records = json.loads(path.read_text())["records"]
        self.assertEqual(records, [first, dict(schema=1, phase="prepared-offline",
                         target_id="3"*64, plan_digest=self.controller.apply_digest)])
        self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
        other = self.reopened()
        self.assertTrue(other.state["sd"]["canStartAnother"])
        other.beginAnotherCard(True)
        for record in records:
            other.cards = [dict(id=record["target_id"], target=dict(id=record["target_id"]))]
            other.selectCard(record["target_id"])
            other.inspectCard()
            self.assertIsNone(other.target)
        self.assertEqual([a for a, _ in self.synthetic.calls].count("sd-apply"), 1)

    def test_additional_card_rejects_uncertain_or_invalid_history(self):
        first = self.prior_card()
        path = self.controller.write_record
        second = dict(first, target_id="3"*64, plan_digest="4"*64)
        for record in (dict(first, phase="outcome-unknown"), dict(first, phase="review-required"),
                       dict(first, schema=True), dict(first, extra=True),
                       dict(schema=2, records=[dict(first, phase="review-required"), second]),
                       dict(schema=2, records=[first, first]),
                       dict(schema=2, records=[first, dict(second, phase="outcome-unknown")])):
            path.write_text(json.dumps(record))
            other = self.reopened()
            other.beginAnotherCard(True)
            self.assertTrue(other.apply_claimed)
            self.assertFalse(other.state["sd"]["canStartAnother"])
        path.write_text('{"phase":"review-required",' + json.dumps(first)[1:])
        self.assertEqual(self.reopened().previous_write, "unreadable")
        path.write_text(json.dumps(first))
        path.chmod(0o644)
        self.assertEqual(self.reopened().previous_write, "unreadable")
        path.chmod(0o600)
        os.link(path, path.with_suffix(".link"))
        self.assertEqual(self.reopened().previous_write, "unreadable")
        self.assertFalse(self.synthetic.calls)

    def test_changed_history_before_review_or_dispatch_blocks_new_write(self):
        first = self.prior_card()
        stale = self.reopened()
        self.controller.beginAnotherCard(True)
        self.confirmed()
        path = self.controller.write_record
        changed = json.dumps(dict(first, phase="outcome-unknown"))
        path.write_text(changed)
        stale.beginAnotherCard(True)
        self.assertTrue(stale.apply_claimed)
        self.click("sdPrepare")
        self.assertEqual(self.controller.sd_phase, "review-required")
        self.assertEqual(path.read_text(), changed)
        self.assertNotIn("sd-apply", [a for a, _ in self.synthetic.calls])

    def test_additional_card_claim_durable_before_dispatch_and_stale_result_blocked(self):
        first = self.prior_card()
        self.controller.beginAnotherCard(True)
        self.confirmed()
        path = self.controller.write_record
        self.synthetic.finish = threading.Event()
        try:
            self.click("sdPrepare")
            wait(lambda: any(a == "sd-apply" for a, _ in self.synthetic.calls))
            records = json.loads(path.read_text())["records"]
            self.assertEqual(records[0], first)
            self.assertEqual(records[1]["phase"], "outcome-unknown")
            other = self.reopened()
            other.beginAnotherCard(True)
            self.assertTrue(other.apply_claimed)
            changed = json.dumps(dict(schema=2, records=[first, dict(records[1], phase="review-required")]))
            path.write_text(changed)
        finally:
            self.synthetic.finish.set()
        wait(lambda: not self.controller.busy)
        self.assertEqual(self.controller.sd_phase, "outcome-unknown")
        self.assertEqual(path.read_text(), changed)
        self.assertFalse(self.controller.state["sd"]["canEject"])

    def test_another_card_rejects_preexisting_installer(self):
        self.prior_card()
        self.controller.beginAnotherCard(True)
        self.synthetic.reuse = dict(version="0.6.0+candidate3")
        self.inspected()
        self.controller.submitCredentials("synthetic-website-user", "synthetic-web-password", "synthetic-maint-password")
        self.click("sdToReview")
        self.click("sdBuildPlan")
        wait(lambda: not self.controller.busy)
        self.assertIsNone(self.controller.sd_plan)
        self.assertIn("already contains", self.controller.message)

    def test_parallel_controller_existing_claim_blocks_second_write(self):
        self.confirmed()
        self.controller.write_record.write_text("synthetic prior claim")
        self.click("sdPrepare")
        self.assertEqual(self.controller.sd_phase, "review-required")
        self.assertEqual(self.controller.write_record.read_text(), "synthetic prior claim")
        self.assertNotIn("sd-apply", [a for a, _ in self.synthetic.calls])

    def test_eject_running_blocks_window_close_and_navigation(self):
        self.confirmed()
        self.click("sdPrepare")
        wait(lambda: not self.controller.busy)
        entered, finish = threading.Event(), threading.Event()
        def delayed(*args, **kwargs):
            entered.set()
            finish.wait(3)
            return dict(status="failed", unmounted=0)
        with patch("qt_installation.eject_selected", side_effect=delayed):
            self.controller.confirmEject(True)
            self.controller.ejectCard()
            self.assertTrue(entered.wait(1))
            self.window.close()
            QCoreApplication.processEvents()
            self.assertFalse(self.controller.closed)
            self.window.setProperty("selectedPage", "Devices")
            QCoreApplication.processEvents()
            self.assertEqual(self.window.property("selectedPage"), "Installation")
            finish.set()
            wait(lambda: not self.controller.busy)

    def test_eject_requires_success_and_confirmation_and_never_retries(self):
        self.confirmed()
        with patch("qt_installation.eject_selected", return_value=dict(status="ejected", unmounted=2)) as eject:
            self.controller.confirmEject(True)
            self.controller.ejectCard()
            eject.assert_not_called()
            self.click("sdPrepare")
            wait(lambda: not self.controller.busy)
            self.assertFalse(self.item("sdEject").isEnabled())
            self.controller.confirmEject(True)
            self.click("sdEject")
            wait(lambda: not self.controller.busy)
            self.assertEqual(self.controller.eject_status, "ejected")
            self.assertIn("verified unmounted", self.controller.message)
            self.controller.ejectCard()
            self.assertEqual(eject.call_count, 1)
            self.assertEqual(eject.call_args.args[0], self.synthetic.target)
            self.assertFalse(self.controller.state["sd"]["canApply"])

    def test_uncertain_write_is_durable_and_blocks_fresh_controller(self):
        from qt_installation import InstallationController
        self.confirmed()
        self.synthetic.result = "SD_OUTCOME_UNKNOWN"
        self.click("sdPrepare")
        wait(lambda: not self.controller.busy)
        record = json.loads(self.controller.write_record.read_text())
        self.assertEqual(record["phase"], "outcome-unknown")
        self.assertNotIn("credential", json.dumps(record))
        fresh = InstallationController(self.bridge, backend=self.synthetic)
        try:
            self.assertTrue(fresh.apply_claimed)
            self.assertEqual(fresh.sd_phase, "outcome-unknown")
            self.assertFalse(fresh.state["sd"]["canEject"])
            self.assertFalse(fresh.state["sd"]["canApply"])
        finally:
            fresh.close()

    def test_missing_durable_claim_blocks_write_before_transport(self):
        self.confirmed()
        with patch.object(self.controller, "retain_write_state", side_effect=OSError("synthetic")):
            self.click("sdPrepare")
        self.assertEqual(self.controller.sd_phase, "review-required")
        self.assertNotIn("sd-apply", [a for a, _ in self.synthetic.calls])

    def test_eject_failures_and_unknown_write_never_enable_retry_or_removal(self):
        self.confirmed()
        self.click("sdPrepare")
        wait(lambda: not self.controller.busy)
        for status in ("busy", "auth-required", "failed", "unavailable"):
            self.controller.eject_status = "idle"  # isolated synthetic outcome scenarios only
            self.controller.confirmEject(True)
            with patch("qt_installation.eject_selected", return_value=dict(status=status, unmounted=1)):
                self.controller.ejectCard()
                wait(lambda: not self.controller.busy)
            self.assertFalse(self.controller.state["sd"]["canEject"])
            self.assertIn("do not remove", self.controller.message.lower())
        self.controller.sd_phase = "outcome-unknown"
        self.controller.eject_status = "idle"
        self.assertFalse(self.controller.state["sd"]["canEject"])


class SDTransportTests(unittest.TestCase):
    def test_bounded_transport_drains_both_pipes_and_requires_final_result(self):
        real_popen = subprocess.Popen
        receipt = {"plan_digest": "synthetic-bound-plan"}
        final = {"status": "SD_REVIEW_REQUIRED", "receipt": receipt}
        fixtures = [
            ("import sys; sys.stdin.buffer.read(); print(" + repr(json.dumps(final)) + ")", "SD_REVIEW_REQUIRED"),
            ("import sys; sys.stdin.buffer.read(); print(" + repr(json.dumps(final, indent=2)) + ")", "SD_REVIEW_REQUIRED"),
            ("import sys; sys.stdin.buffer.read(); print('" + '{"event":"progress"}' + "'); print(" + repr(json.dumps({"event": "result", "result": final})) + ")", "SD_REVIEW_REQUIRED"),
            ("import sys; sys.stdin.buffer.read(); sys.stderr.write('synthetic-discarded-' * 100000); print(" + repr(json.dumps(final)) + ")", "SD_REVIEW_REQUIRED"),
            ("import sys; sys.stdin.buffer.read(); sys.stdout.write('x' * 1100000)", "SD_OUTCOME_UNKNOWN"),
            ("import sys; sys.stdin.buffer.read()", "SD_OUTCOME_UNKNOWN"),
            ("import sys; sys.stdin.buffer.read(); print(" + repr(json.dumps(final)) + "); sys.exit(1)", "SD_OUTCOME_UNKNOWN"),
        ]
        # Even plausible stdout cannot turn authentication failure into success.
        for code in (126, 127):
            fixtures.append(("import sys; sys.stdin.buffer.read(); print(" + repr(json.dumps(final)) + "); sys.exit(" + str(code) + ")", "SD_OUTCOME_UNKNOWN"))
        for action, (script, expected) in itertools.product(SD_ADMIN_ARGV, fixtures):
            with self.subTest(action=action, expected=expected, size=len(script)):
                def synthetic_process(argv, *, script=script, action=action, **kwargs):
                    self.assertEqual(argv, SD_ADMIN_ARGV[action])
                    self.assertNotIn("shell", kwargs)
                    return real_popen([sys.executable, "-I", "-B", "-c", script], **kwargs)
                with patch("qt_installation.installed_sd_helper", return_value=True), patch("qt_installation.subprocess.Popen", side_effect=synthetic_process):
                    value = invoke_backend(action, {"synthetic_only": True})
                self.assertEqual(value["status"], expected)
                self.assertNotIn("synthetic-discarded", json.dumps(value))
                if "sys.exit" in script:
                    self.assertEqual(value["receipt"], receipt)

    def test_missing_helper_never_invokes_pkexec_or_source_tree(self):
        with patch("qt_installation.installed_sd_helper", return_value=False), patch("subprocess.Popen") as popen:
            self.assertEqual(apply_sd({})["status"], "SD_HELPER_MISSING")
            popen.assert_not_called()
        self.assertEqual(SD_ARGV, ("/usr/bin/pkexec", "--disable-internal-agent", "/usr/bin/python3", "-I", "-B",
                                  "/usr/lib/cloudstick-installer/setup/unified_install.py", "sd-apply"))

    def test_discovery_uses_unprivileged_cli_json_without_elevation(self):
        from unittest.mock import Mock
        with patch("qt_installation.subprocess.run", return_value=Mock(returncode=0, stdout=b'{"status":"SYNTHETIC"}')) as run, patch("subprocess.Popen") as popen:
            invoke_backend("sd-discover", {"synthetic": True})
            args, kwargs = run.call_args
            self.assertEqual(args[0][-1], "sd-discover")
            self.assertNotIn("/usr/bin/pkexec", args[0])
            self.assertEqual(json.loads(kwargs["input"]), {"synthetic": True})
            self.assertNotIn("shell", kwargs)
            popen.assert_not_called()

    def test_all_three_actions_use_only_fixed_installed_argv_and_json_stdin(self):
        request = {"action": "status", "path": "/synthetic/attacker.py", "target": {"id": "fixture"}}
        for action in ("sd-inspect", "sd-plan", "sd-apply"):
            with self.subTest(action=action):
                expected = ("/usr/bin/pkexec", "--disable-internal-agent", "/usr/bin/python3", "-I", "-B",
                            "/usr/lib/cloudstick-installer/setup/unified_install.py", action)
                def emitter(argv, *, expected=expected, **kwargs):
                    self.assertEqual(argv, expected)
                    self.assertEqual(set(kwargs), {"stdin", "stdout", "stderr"})
                    return REAL_POPEN([sys.executable, "-I", "-B", "-c",
                        "import json,sys; value=json.load(sys.stdin); print(json.dumps(dict(status='SYNTHETIC', request=value)))"], **kwargs)
                with patch("qt_installation.installed_sd_helper", return_value=True), patch(
                        "qt_installation.subprocess.Popen", side_effect=emitter), patch(
                        "qt_installation.subprocess.run", side_effect=AssertionError("No unprivileged protected command")):
                    result = invoke_backend(action, request)
                self.assertEqual(result["request"], request)
                self.assertEqual(result["status"], "SYNTHETIC")

    def test_administrator_action_allowlist_rejects_paths_and_discovery_before_process(self):
        for action in ("sd-discover", "status", "sd-plan; status", "/synthetic/tool.py", "--help", "sd-apply extra"):
            with self.subTest(action=action), patch("subprocess.Popen") as popen, patch(
                    "qt_installation.installed_sd_helper") as trusted:
                with self.assertRaises(ValueError):
                    _invoke_sd_administrator(action, {})
                popen.assert_not_called()
                trusted.assert_not_called()
        with patch("subprocess.Popen") as popen, patch("subprocess.run") as run:
            with self.assertRaises(ValueError):
                invoke_backend("/synthetic/tool.py", {})
            popen.assert_not_called()
            run.assert_not_called()

    def test_all_protected_actions_fail_closed_for_missing_or_unsafe_helper(self):
        for action in SD_ADMIN_ARGV:
            with patch("qt_installation.installed_sd_helper", return_value=False), patch("subprocess.Popen") as popen:
                self.assertEqual(invoke_backend(action, {})["status"], "SD_HELPER_MISSING")
                popen.assert_not_called()
        for mode, uid in ((stat.S_IFREG | 0o666, 0), (stat.S_IFLNK | 0o777, 0),
                          (stat.S_IFREG | 0o644, 1000)):
            info = os.stat_result((mode, 0, 0, 1, uid, 0, 0, 0, 0, 0))
            with patch("pathlib.Path.lstat", return_value=info):
                self.assertFalse(installed_sd_helper())


del QtInstallationTests  # do not collect the imported accepted legacy suite twice


if __name__ == "__main__":
    unittest.main(verbosity=2)
