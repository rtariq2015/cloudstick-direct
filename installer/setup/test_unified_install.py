"""Synthetic headless CLI integration; no network, host probes or installation."""

import hashlib
import io
import json
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import unified_install as adapter
from recovery import save_checkpoint
from release_auth import canonical


def request(**changes):
    return {"release_sha256": "a" * 64, "shared_folder": "QA",
            "enable_filen": False, "enable_tailscale": False,
            "filen_destination": "", "operating_mode": "preserve", **changes}


class PlanTests(unittest.TestCase):
    def cli(self, data, *args):
        return subprocess.run(
            [sys.executable, "-I", "-B", str(Path(adapter.__file__).resolve()),
             *(args or ("plan",))], input=data, capture_output=True, timeout=15, check=False,
        )

    def test_isolated_cli_from_outside_repository(self):
        with tempfile.TemporaryDirectory() as td:
            result = subprocess.run(
                [sys.executable, "-I", "-B", str(Path(adapter.__file__).resolve()), "plan"],
                input=json.dumps(request()).encode(), capture_output=True, cwd=td, timeout=15, check=False,
                env={"PATH": "/usr/bin:/bin", "PYTHONPATH": td},
            )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, b"")
        plan = json.loads(result.stdout)
        self.assertEqual(plan["status"], "PLAN_READY")
        self.assertFalse(plan["installation_performed"])
        self.assertFalse(plan["remote_privileged_installation"])
        self.assertTrue(plan["physical_console_required"])

    def test_planning_never_calls_operations_or_probes(self):
        with patch("subprocess.run", side_effect=AssertionError("execution forbidden")), \
             patch("engine.inspect_host", side_effect=AssertionError("probe forbidden")), \
             patch("local_install.inspect_host", side_effect=AssertionError("probe forbidden")), \
             patch("builtins.input", side_effect=AssertionError("prompt forbidden")), \
             patch("builtins.open", side_effect=AssertionError("file read forbidden")):
            result = adapter.plan_request(request())
        core = next(x for x in result["stages"] if x["id"] == "core")
        self.assertEqual(core["argv"], adapter.HELPER + [
            "install-core", "--shared-folder", "QA", "--tailscale-mode", "local"])
        self.assertIn("dependencies, tailscale, prepare, commission", core["detail"])
        self.assertTrue(all(x["requires_human"] for x in result["stages"]))

    def test_full_optional_stages_use_existing_helpers(self):
        plan = adapter.plan_request(request(enable_filen=True, filen_destination="/Backup/QA",
                                            enable_tailscale=True, operating_mode="desktop"))
        commands = [s["argv"] for s in plan["stages"] if s["argv"]]
        self.assertIn(adapter.HELPER + ["configure-filen", "--shared-folder", "/Backup/QA"], commands)
        self.assertIn(adapter.HELPER + ["authenticate-filen"], commands)
        self.assertIn(adapter.HELPER + ["activate-filen"], commands)
        self.assertIn(adapter.HELPER + ["activate-funnel"], commands)
        self.assertIn(adapter.HELPER + ["boot-desktop"], commands)
        self.assertIn("already installed", next(s["detail"] for s in plan["stages"]
                                               if s["id"] == "boot_mode"))

    def test_digest_binds_every_setting_and_normalizes_defaults(self):
        baseline = adapter.plan_request(request())["plan_digest"]
        self.assertEqual(baseline, adapter.plan_request(request(device_label="", capacity_gib=16))
                         ["plan_digest"])
        changes = [{"release_sha256": "b" * 64}, {"shared_folder": "Other"},
                   {"enable_tailscale": True}, {"enable_filen": True, "filen_destination": "/QA"},
                   {"operating_mode": "headless"}, {"device_label": "Lab Pi"}]
        for change in changes:
            with self.subTest(change=change):
                self.assertNotEqual(baseline, adapter.plan_request(request(**change))["plan_digest"])
        first = request(enable_filen=True, filen_destination="/QA")
        second = {**first, "filen_destination": "/Other"}
        self.assertNotEqual(adapter.plan_request(first)["plan_digest"],
                            adapter.plan_request(second)["plan_digest"])

    def test_reject_unknown_credentials_hostile_values_and_types(self):
        changes = [{"website_password": "private-marker"}, {"shared_folder": "../QA"},
                   {"shared_folder": "QA;id"}, {"shared_folder": "CON"},
                   {"enable_filen": 1}, {"enable_tailscale": "false"},
                   {"filen_destination": False}, {"operating_mode": []},
                   {"release_sha256": "A" * 64}, {"capacity_gib": True},
                   {"capacity_gib": 32}, {"capacity_gib": 16.0},
                   {"device_label": "a\nsecret"}, {"device_label": "x" * 65}]
        for change in changes:
            with self.subTest(change=change):
                result = self.cli(json.dumps(request(**change)).encode())
                self.assertEqual(result.returncode, 1)
                self.assertEqual(json.loads(result.stdout)["status"], "REJECTED")
                self.assertNotIn(b"private-marker", result.stdout + result.stderr)

    def test_bounded_duplicate_malformed_and_missing_fields(self):
        invalid = [b"x" * 16385, b"\xff", b"{}", b"[]", b"null", b"{", b"",
                   json.dumps(request()).encode().replace(b'"QA"', b'"QA", "shared_folder":"Other"')]
        for raw in invalid:
            with self.subTest(raw=raw[:30]):
                result = self.cli(raw)
                self.assertEqual(result.returncode, 1)
                self.assertEqual(json.loads(result.stdout)["status"], "REJECTED")
        with self.assertRaises(ValueError):
            adapter.read_request(io.BytesIO(b" " * 16385))

    def test_no_execution_cli_and_usage_json(self):
        for command in ("install", "resume", "repair", "launch"):
            result = self.cli(b"", command)
            self.assertEqual(result.returncode, 2)
            self.assertEqual(json.loads(result.stdout)["status"], "REJECTED")
        for args in (("--help",), ("plan", "--help"), ("verify-release",)):
            result = self.cli(b"", *args)
            self.assertEqual(result.returncode, 2)
            self.assertEqual(json.loads(result.stdout)["status"], "REJECTED")


class StatusTests(unittest.TestCase):
    def test_no_checkpoint_is_unknown(self):
        with tempfile.TemporaryDirectory() as td:
            result = adapter.local_status(td)
            self.assertEqual(result["status"], "UNKNOWN")
            self.assertIsNone(result["installed"])
            self.assertEqual(adapter.local_status(Path(td) / "missing")["status"], "UNKNOWN")

    def test_every_incomplete_checkpoint_stops(self):
        with tempfile.TemporaryDirectory() as td:
            for stage, state in (("prepare", "COMPLETED"), ("commission", "FAILED"),
                                 ("commission", "IN_PROGRESS"), ("prepare", "REVIEW_REQUIRED")):
                save_checkpoint(td, stage, state)
                self.assertEqual(adapter.local_status(td)["status"], "REVIEW_REQUIRED")

    def test_completed_core_never_infers_installed_or_invokes_postconditions(self):
        with tempfile.TemporaryDirectory() as td:
            save_checkpoint(td, "commission", "COMPLETED")
            with patch("subprocess.run", side_effect=AssertionError("no probes")):
                result = adapter.local_status(td)
            self.assertEqual(result["status"], "NEEDS_PHYSICAL_CONSOLE_VERIFICATION")
            self.assertIsNone(result["installed"])
            self.assertFalse(result["installation_performed"])
            self.assertEqual(stat.S_IMODE(Path(td).stat().st_mode), 0o700)
            self.assertEqual(stat.S_IMODE((Path(td) / "checkpoint.json").stat().st_mode), 0o600)

    def test_permission_and_unsafe_state_honest(self):
        with patch.object(adapter, "load_checkpoint", side_effect=PermissionError):
            self.assertEqual(adapter.local_status("unused")["status"],
                             "NEEDS_PHYSICAL_CONSOLE_VERIFICATION")
        with tempfile.TemporaryDirectory() as td:
            (Path(td) / "checkpoint.json").symlink_to(Path(td) / "missing")
            self.assertEqual(adapter.local_status(td)["status"], "REVIEW_REQUIRED")
            (Path(td) / "checkpoint.json").unlink()
            Path(td).chmod(0o755)
            self.assertEqual(adapter.local_status(td)["status"], "REVIEW_REQUIRED")


class ReleaseCliTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        cls.folder = Path(cls.temp.name)
        key = cls.folder / "disposable-key"
        subprocess.run(["/usr/bin/ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(key)],
                       check=True, capture_output=True, timeout=15)
        cls.public = cls.folder / "trust.pub"
        cls.public.write_text(" ".join(key.with_suffix(".pub").read_text().split()[:2]) + "\n")
        cls.package = cls.folder / "cloudstick-installer_1.0_all.deb"
        cls.package.write_bytes(b"Synthetic non-executable package fixture")
        cls.package.chmod(0o600)
        cls.data = {"schema": 1, "product": "cloudstick-installer", "version": "1.0",
                    "architecture": "all", "filename": cls.package.name,
                    "source_commit": "a" * 40, "size": cls.package.stat().st_size,
                    "sha256": hashlib.sha256(cls.package.read_bytes()).hexdigest()}
        cls.manifest = cls.folder / "manifest.json"
        cls.manifest.write_bytes(canonical(cls.data))
        signed = subprocess.run(["/usr/bin/ssh-keygen", "-Y", "sign", "-f", str(key),
                                 "-n", "cloudstick-release"], input=cls.manifest.read_bytes(),
                                check=True, capture_output=True, timeout=15)
        cls.signature = cls.folder / "manifest.sig"
        cls.signature.write_bytes(signed.stdout)

    def cli(self, command, *extra):
        return subprocess.run(
            [sys.executable, "-I", "-B", str(Path(adapter.__file__).resolve()), command,
             "--package", str(self.package), "--manifest", str(self.manifest),
             "--signature", str(self.signature), "--trusted-public-key", str(self.public),
             "--expected-version", "1.0", "--expected-commit", "a" * 40, *extra],
            capture_output=True, timeout=20, check=False)

    def test_actual_signed_verification_and_immutable_staging(self):
        verified = self.cli("verify-release")
        self.assertEqual(verified.returncode, 0, verified.stderr)
        result = json.loads(verified.stdout)
        self.assertEqual(result["authenticated_release"]["sha256"], self.data["sha256"])
        self.assertFalse(result["installation_performed"])
        with tempfile.TemporaryDirectory() as td:
            staging = Path(td) / "staged"
            staged = self.cli("stage-release", "--staging-dir", str(staging))
            self.assertEqual(staged.returncode, 0, staged.stderr)
            result = json.loads(staged.stdout)
            self.assertEqual(result["status"], "PACKAGE_STAGED")
            artifact = Path(result["artifact"]["path"])
            self.assertEqual(artifact.read_bytes(), self.package.read_bytes())
            self.assertEqual(stat.S_IMODE(artifact.stat().st_mode), 0o400)
            reused = self.cli("stage-release", "--staging-dir", str(staging))
            self.assertEqual(json.loads(reused.stdout)["status"], "PACKAGE_REUSED")
            artifact.chmod(0o600)
            self.assertEqual(self.cli("stage-release", "--staging-dir", str(staging)).returncode, 1)

    def test_wrong_identity_never_creates_staging(self):
        with tempfile.TemporaryDirectory() as td:
            staging = Path(td) / "rejected"
            result = self.cli("stage-release", "--staging-dir", str(staging),
                              "--expected-commit", "b" * 40)
            self.assertEqual(result.returncode, 1)
            self.assertFalse(staging.exists())

    def test_tampered_signature_and_untrusted_key_fail(self):
        with tempfile.TemporaryDirectory() as td:
            bad = Path(td) / "bad.sig"
            bad.write_bytes(b"invalid signature")
            self.assertEqual(self.cli("verify-release", "--signature", str(bad)).returncode, 1)
            # A well-formed, unrelated public key is not accepted as the signer.
            key = Path(td) / "other"
            subprocess.run(["/usr/bin/ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(key)],
                           check=True, capture_output=True, timeout=15)
            public = Path(td) / "other-trust.pub"
            public.write_text(" ".join(key.with_suffix(".pub").read_text().split()[:2]))
            self.assertEqual(self.cli("verify-release", "--trusted-public-key", str(public)).returncode, 1)

    def test_symlink_release_input_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            link = Path(td) / "manifest"
            link.symlink_to(self.manifest)
            self.assertEqual(self.cli("verify-release", "--manifest", str(link)).returncode, 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
