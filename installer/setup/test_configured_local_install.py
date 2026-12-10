"""Test explicit local options without network or privileged operations."""
import json
import subprocess
import sys
import unittest
from unittest.mock import patch
import local_install
import tailscale_activate as activation
import privileged_helper as helper


class ConfiguredInstallTests(unittest.TestCase):
    def test_local_skips_login_and_prompt(self):
        with patch("builtins.input") as prompt, patch.object(activation, "read_status") as status:
            self.assertIsNone(activation.select_website_origin("local"))
            prompt.assert_not_called()
            status.assert_not_called()

    def test_connect_cannot_silently_become_local(self):
        with patch("builtins.input", return_value=""), patch.object(activation, "read_status") as status:
            with self.assertRaises(activation.TailscaleActivationBlocked):
                activation.select_website_origin("connect")
            status.assert_not_called()

    def test_connect_retains_native_confirmation(self):
        connected = {"BackendState": "Running", "Self": {
            "Online": True, "DNSName": "cloudstick-test.example.ts.net."}}
        with patch("builtins.input", return_value="CONNECT-TAILSCALE") as prompt, \
             patch.object(activation, "read_status", return_value=connected), \
             patch.object(activation, "require_empty_routes"), \
             patch.object(activation.subprocess, "run") as run:
            self.assertEqual(activation.select_website_origin("connect"),
                             "https://cloudstick-test.example.ts.net")
            prompt.assert_called_once()
            run.assert_not_called()

    def test_invalid_mode_rejected(self):
        with self.assertRaises(activation.TailscaleActivationBlocked):
            activation.select_website_origin("unexpected")

    def test_preparation_passes_explicit_mode(self):
        with patch.object(local_install, "verify_core_readiness"), \
             patch.object(local_install, "select_website_origin", return_value=None) as origin, \
             patch.object(local_install.subprocess, "run") as run:
            local_install.prepare_local("QA-Test", "local")
            origin.assert_called_once_with("local")
            self.assertIn("QA-Test", run.call_args.args[0])
            self.assertIn("https://cloudstick.invalid", run.call_args.args[0])

    def test_unprivileged_execution_remains_blocked(self):
        with patch.object(helper.os, "geteuid", return_value=1000), \
             patch.object(helper.subprocess, "run") as run:
            with self.assertRaises(helper.InstallationBlocked):
                helper.execute("install-local", "QA", "local")
            run.assert_not_called()

    def test_fixed_helper_dispatch_with_mode(self):
        with patch.object(helper.os, "geteuid", return_value=0), \
             patch.object(helper.sys, "flags") as flags, \
             patch.object(helper, "verify_trusted_tree"), \
             patch.object(helper.sys.stdin, "isatty", return_value=True), \
             patch.object(helper, "check_metadata"), \
             patch.object(helper, "check_recovery_state"), \
             patch.object(helper.os, "open", return_value=99), \
             patch.object(helper.os, "fstat") as info, \
             patch.object(helper.os, "close"), \
             patch.object(helper.fcntl, "flock"), \
             patch.object(helper.subprocess, "run") as run:
            flags.isolated = 1
            info.return_value.st_mode = 0o100600
            info.return_value.st_nlink = 1
            helper.execute("install-local", "QA", "local")
            command = run.call_args.args[0]
            self.assertIn("install_local(sys.argv[1], sys.argv[2])", command[4])
            self.assertEqual(command[5:], ["QA", "local"])

        # Execute the actual generated body in a fresh isolated process. Only a
        # synthetic importer is available, and it requires the fixed path setup.
        # No installed helper, root operation or installation engine is executed.
        harness = '''
import importlib.abc
import importlib.util
import json
import sys
body, *args = sys.argv[1:]
class Stub(importlib.abc.MetaPathFinder, importlib.abc.Loader):
    def find_spec(self, fullname, path=None, target=None):
        if fullname == "local_install":
            if sys.path[0] != "/usr/lib/cloudstick-installer/setup":
                raise RuntimeError("Missing fixed bootstrap")
            return importlib.util.spec_from_loader(fullname, self)
    def create_module(self, spec):
        return None
    def exec_module(self, module):
        module.install_local = lambda *values: print(json.dumps(list(values)))
sys.meta_path.insert(0, Stub())
sys.argv = ["-c", *args]
exec(compile(body, "<generated-helper-body>", "exec"), {})
'''
        result = subprocess.run(
            [sys.executable, "-I", "-B", "-c", harness, command[4], *command[5:]],
            check=True, capture_output=True, text=True, timeout=15,
        )
        self.assertEqual(json.loads(result.stdout), ["QA", "local"])

    def test_mode_rejected_for_unrelated_operation(self):
        with patch.object(helper.os, "geteuid", return_value=0), \
             patch.object(helper.sys, "flags") as flags, \
             patch.object(helper, "verify_trusted_tree"), \
             patch.object(helper.subprocess, "run") as run:
            flags.isolated = 1
            with self.assertRaises(helper.InstallationBlocked):
                helper.execute("activate-funnel", None, "connect")
            run.assert_not_called()


if __name__ == "__main__":
    unittest.main(verbosity=2)
