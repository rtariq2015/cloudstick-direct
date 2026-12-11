"""Focused normal CLI contract; synthetic files and injected network only."""

import contextlib
import http.client
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import unified_install as adapter
from test_release_checksum import fixture


def request(**changes):
    return {"release_sha256": "a" * 64, "shared_folder": "QA", "enable_filen": False,
            "enable_tailscale": False, "filen_destination": "", "operating_mode": "preserve",
            **changes}


class NormalCLITests(unittest.TestCase):
    def cli(self, *args):
        return subprocess.run([sys.executable, "-I", "-B", adapter.__file__, *args],
                              capture_output=True, timeout=15, check=False)

    def test_actual_isolated_verify_and_stage_without_keys(self):
        with tempfile.TemporaryDirectory() as directory:
            package, raw, release = fixture(directory)
            manifest = Path(directory) / "release.manifest.json"
            manifest.write_bytes(raw)
            for command in ("verify-checksum-release", "stage-checksum-release"):
                args = [command, "--package", str(package), "--manifest", str(manifest)]
                if command.startswith("stage"):
                    args += ["--staging-dir", str(Path(directory) / "stage")]
                result = self.cli(*args)
                self.assertEqual(result.returncode, 0, result.stderr)
                receipt = json.loads(result.stdout)
                self.assertEqual(receipt["release"], release)
                self.assertEqual(receipt["verification_method"], "sha256")
                self.assertFalse(receipt["publisher_authenticated"])
                self.assertNotIn("authenticated_release", receipt)

    def test_rejection_sanitizes_private_paths_and_never_stages(self):
        with tempfile.TemporaryDirectory() as directory:
            package, raw, _ = fixture(directory)
            manifest = Path(directory) / "manifest"
            manifest.write_bytes(raw)
            package.write_bytes(b"corrupt")
            stage = Path(directory) / "stage"
            result = self.cli("stage-checksum-release", "--package", str(package),
                              "--manifest", str(manifest), "--staging-dir", str(stage))
            self.assertEqual(result.returncode, 1)
            self.assertFalse(stage.exists())
            self.assertEqual(json.loads(result.stdout)["error_code"], "REQUEST_REJECTED")
            self.assertNotIn(directory.encode(), result.stdout + result.stderr)

    def test_explicit_method_binds_digest_old_contract_unchanged(self):
        old = adapter.plan_request(request())
        signed = adapter.plan_request(request(verification_method="publisher-signature"))
        normal = adapter.plan_request(request(verification_method="sha256"))
        self.assertNotEqual(signed["plan_digest"], normal["plan_digest"])
        self.assertNotEqual(old["plan_digest"], signed["plan_digest"])
        self.assertNotIn("verification_method", old["settings"])
        self.assertEqual(normal["verification_method"], "sha256")
        self.assertIn("checksum candidate", normal["prerequisites"][0])
        self.assertNotIn("signing public key", normal["stages"][0]["detail"])
        for value in (False, [], "md5", None):
            with self.assertRaises(ValueError):
                adapter.plan_request(request(verification_method=value))

    def test_filen_signin_conditional_whole_source_no_false_transfer_claim(self):
        result = adapter.plan_request(request(verification_method="sha256", enable_filen=True,
                                              filen_destination="/Backup/QA"))
        stages = {stage["id"]: stage for stage in result["stages"]}
        self.assertIn("/mnt/cloudstick_ro", stages["configure_filen"]["detail"])
        self.assertEqual(stages["authenticate_filen"]["condition"],
                         "sign-in-deferred-during-configure-filen")
        self.assertIn("never overwrite", stages["authenticate_filen"]["detail"])
        self.assertIn("distinct", stages["activate_filen"]["detail"])
        self.assertEqual(stages["activate_filen"]["argv"], adapter.HELPER + ["activate-filen"])
        self.assertTrue(result["physical_console_required"])
        self.assertFalse(result["installation_performed"])

    def test_list_and_resolve_routing_injected_only(self):
        for argv, method, returned in (
                (["list-github-releases"], "list_releases", {"status": "NO_PUBLISHED_RELEASE", "releases": []}),
                (["resolve-github-release", "--release-id", "3"], "resolve", {"fixture": True})):
            output = io.StringIO()
            with patch.object(adapter.GitHubReleases, method, return_value=returned), contextlib.redirect_stdout(output):
                self.assertEqual(adapter.main(argv), 0)
            result = json.loads(output.getvalue())
            self.assertEqual(result, returned if method == "list_releases" else
                             {"status": "RELEASE_RESOLVED", "descriptor": returned})

    def test_fetch_request_exact_fields_and_sanitized_errors(self):
        class Stdin:
            buffer = io.BytesIO(b'{"descriptor":{},"token":"secret-fixture"}')
        output = io.StringIO()
        with patch.object(adapter.sys, "stdin", Stdin()), contextlib.redirect_stdout(output):
            self.assertEqual(adapter.main(["fetch-stage-github-release", "--staging-dir", "unused"]), 1)
        self.assertEqual(json.loads(output.getvalue())["status"], "REJECTED")
        self.assertNotIn("secret-fixture", output.getvalue())

    def test_bad_flags_and_ids_no_network(self):
        for args in (("resolve-github-release", "--release-id", "wat"),
                     ("list-github-releases", "--url", "https://example.invalid"),
                     ("verify-checksum-release",)):
            result = self.cli(*args)
            self.assertEqual(result.returncode, 2)
            self.assertEqual(json.loads(result.stdout)["error_code"], "INVALID_ARGUMENTS")


    def test_transport_http_exception_sanitized_by_cli(self):
        output = io.StringIO()
        with patch.object(adapter.GitHubReleases, "list_releases",
                          side_effect=http.client.BadStatusLine("private fixture")), \
                contextlib.redirect_stdout(output):
            self.assertEqual(adapter.main(["list-github-releases"]), 1)
        self.assertEqual(json.loads(output.getvalue())["error_code"], "REQUEST_REJECTED")
        self.assertNotIn("private fixture", output.getvalue())


if __name__ == "__main__":
    unittest.main()
