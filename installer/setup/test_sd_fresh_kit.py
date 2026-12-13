"""Local packages and synthetic target trees only. No native installation."""
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import tarfile
import unittest
from unittest.mock import patch

import sd_firstboot as first
import sd_install as sd
import test_sd_product_bundle as bundles


@unittest.skipUnless(os.getenv("CLOUDSTICK_TEST_FRESH_CORE") and os.getenv("CLOUDSTICK_TEST_HELPER_DEB"),
                     "Requires locally built fresh core and helper")
class FreshKitTests(unittest.TestCase):
    def setUp(self):
        self.base = bundles.ProductBundleTests()
        self.addCleanup(self.base.doCleanups)
        self.base.setUp()
        self.f = self.base.fixture
        self.core = Path(os.environ["CLOUDSTICK_TEST_FRESH_CORE"])
        self.request = self.base.request
        self.request.update(release=sd.FRESH_RELEASE.copy(), artifact=str(self.core))
        self.request["settings"]["release_sha256"] = sd.FRESH_RELEASE["sha256"]

    def plan(self):
        return sd.make_plan(self.request, self.base.product, self.f.root, self.f.boot)["plan"]

    def test_actual_folder_staging_and_saved_boot_receipts(self):
        import desktop_update as update
        folder = self.f.path / "kit"
        folder.mkdir()
        for path in (self.core, self.base.package):
            shutil.copyfile(path, folder / path.name)
        (folder / "manager.manifest.json").write_bytes(update.canonical(self.base.release))
        # Simulate only the laptop installation. Both package readers run on real bytes.
        def laptop(*args, **kwargs):
            return sd.Tree(str(self.base.extracted / "usr/lib/cloudstick-installer"), lambda: None)
        with patch.object(update, "Tree", laptop), patch.object(update, "verify_installed") as installed:
            kit = update.stage_fresh_kit(folder, self.f.path / "stage")
            installed.assert_called_once()
            (folder / self.core.name).write_bytes(b"0" * self.core.stat().st_size)
            with self.assertRaises(RuntimeError):
                update.stage_fresh_kit(folder, self.f.path / "stage")
        self.request["artifact"] = kit["pi_core"]["artifact"]["path"]
        self.request["helper"]["artifact"] = kit["manager"]["artifact"]["path"]
        plan, result = self.base.prepared()
        self.assertFalse(result["receipt"]["commissioned"])
        first.verify_saved(self.f.root, self.f.boot, self.base.product, plan, result["receipt"])
        first.write_completion_receipt(self.f.root, plan, self.base.release["version"])
        receipt = json.loads(self.f.root.read("var/lib/cloudstick-public-status/installation.json")[0])
        self.assertEqual(receipt["core_sha256"], sd.FRESH_RELEASE["sha256"])
        self.assertEqual(receipt["functional_tests"], "pending")
        with self.assertRaises(RuntimeError):
            sd.apply_transaction(plan, self.base.product, self.f.root, self.f.boot)

    def test_guardian_payload_and_native_inventory_match_only_selected_core(self):
        sd.verify_artifact(str(self.core), self.request["release"])
        raw = subprocess.run(["/usr/bin/dpkg-deb", "--fsys-tarfile", str(self.core)],
                             capture_output=True, check=True, timeout=30).stdout
        with tarfile.open(fileobj=io.BytesIO(raw)) as archive:
            actual = {m.name.removeprefix("./"): {"sha256": sd.sha(archive.extractfile(m).read()),
                                                   "mode": m.mode} for m in archive if m.isfile()}
        self.assertEqual(actual, sd.fresh_inventory())
        prefix = "usr/lib/cloudstick-installer/"
        self.assertEqual({n for n in actual if actual[n] != sd.CANDIDATE3_FILES[n]},
                         {prefix + n for n in sd.FRESH_HASHES})
        self.f.candidate_fixture()
        with self.assertRaises(RuntimeError):
            sd.inert_installer(self.f.root, installed_release=sd.FRESH_RELEASE)
        for name in sd.FRESH_HASHES:
            (self.f.path / "root" / prefix / name).write_bytes((sd.BASE / name).read_bytes())
        status = self.f.path / "root/var/lib/dpkg/status"
        status.write_text(status.read_text().replace("0.6.0+candidate3", sd.FRESH_RELEASE["version"]))
        observed = sd.inert_installer(self.f.root, installed_release=sd.FRESH_RELEASE)
        self.assertEqual(observed["inventory_digest"], sd.digest(actual))
        with self.assertRaises(RuntimeError):
            sd.inert_installer(self.f.root)

    def test_existing_card_is_protected(self):
        self.f.candidate_fixture()
        original = sd.inert_installer(self.f.root)
        with self.assertRaisesRegex(RuntimeError, "empty installation"):
            self.plan()
        self.assertEqual(sd.inert_installer(self.f.root), original)
        self.f.root.absent(sd.STATE)

    def test_missing_helper_changed_release_or_changed_plan_are_refused(self):
        plan = self.plan()
        plan["snapshot"]["inert_installer"] = {"version": "0.6.0+candidate3"}
        plan.pop("digest")
        plan["digest"] = sd.digest(plan)
        with self.assertRaises(RuntimeError):
            sd.validate_plan(plan, self.base.product)
        self.request.pop("helper")
        with self.assertRaisesRegex(RuntimeError, "matching account"):
            self.plan()
        with self.assertRaises(RuntimeError):
            sd.pinned_release(dict(sd.FRESH_RELEASE, sha256=sd.PACKAGE_SHA))
        self.f.root.absent(sd.STATE)
