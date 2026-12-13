"""Offline unit contracts. All transport calls are mocked or disposable local processes."""
import json
import os
import signal
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import compatibility
import ssh_auth as auth
import ssh_askpass as askpass
import ssh_connection as ssh
import system_monitor
from connection_routes import ConnectionRoutes
from device_registry import Registry, fingerprint
from test_device_registry import synthetic_key
from test_compatibility import fixture as compatibility_fixture
from test_system_monitor import fixture as monitor_fixture

IDENTITY = {"hostname": "synthetic", "architecture": "aarch64", "model": "Raspberry Pi Zero 2 W"}
TRUST = "/tmp/cloudstick-trust-synthetic/known_hosts"


class PasswordContracts(unittest.TestCase):
    def assert_stopped(self, pid):
        deadline = time.monotonic() + 0.5
        while time.monotonic() < deadline:
            try:
                if Path(f"/proc/{pid}/stat").read_text().split()[2] == "Z":
                    return
            except (FileNotFoundError, ProcessLookupError):
                return
            time.sleep(0.005)
        self.fail("Disposable child remained running after process-group cleanup")

    def test_key_arguments_exactly_unchanged(self):
        device = ssh.Device("synthetic.invalid")
        self.assertEqual(auth.probe_arguments(device, None), ssh.ssh_arguments(device))
        self.assertEqual(auth.probe_arguments(device, TRUST), ssh.ssh_arguments(device, TRUST))
        self.assertIs(auth.selected_probe(ssh.inspect_device), ssh.inspect_device)

    def test_password_only_explicit_and_pinned(self):
        with self.assertRaises(ValueError):
            auth.probe_arguments(ssh.Device("synthetic.invalid"), None, auth.PasswordSession())
        with self.assertRaises(ssh.ConnectionBlocked):
            auth.probe_arguments(ssh.Device("synthetic.invalid"), "/tmp/arbitrary", auth.PasswordSession())
        args = auth.probe_arguments(ssh.Device("synthetic.invalid"), TRUST, auth.PasswordSession())
        for option in ("BatchMode=no", "PasswordAuthentication=yes", "PreferredAuthentications=password",
                       "PubkeyAuthentication=no", "IdentityAgent=none", "NumberOfPasswordPrompts=1",
                       "KbdInteractiveAuthentication=no", "StrictHostKeyChecking=yes",
                       "HostKeyAlias=cloudstick-enrolled", "GlobalKnownHostsFile=/dev/null",
                       "KnownHostsCommand=none", "UpdateHostKeys=no", "ForwardAgent=no"):
            self.assertIn(option, args)
        self.assertNotIn("BatchMode=yes", args)

    def test_no_password_for_arbitrary_probe(self):
        with self.assertRaises(ValueError):
            auth.selected_probe(lambda: None, auth.PASSWORD)
        with self.assertRaises(ValueError):
            auth.selected_probe(ssh.inspect_device, "automatic")

    def test_minimal_environment_fixed_helper_no_agent_or_hooks(self):
        with patch.dict(os.environ, {"DISPLAY": ":42.0", "XAUTHORITY": "/tmp/synthetic-authority",
                                    "SSH_AUTH_SOCK": "/tmp/not-used", "PYTHONPATH": "bad",
                                    "SSH_ASKPASS": "/tmp/untrusted", "SECRET": "canary"}, clear=True):
            env = auth.password_environment("Dark")
        self.assertEqual(set(env), {"PATH", "LC_ALL", "DISPLAY", "XAUTHORITY", "SSH_ASKPASS",
                                    "SSH_ASKPASS_REQUIRE", "CLOUDSTICK_ASKPASS_THEME", "CLOUDSTICK_ASKPASS_OWNED"})
        self.assertEqual(env["SSH_ASKPASS"], str(auth.HELPER))
        self.assertEqual(env["CLOUDSTICK_ASKPASS_THEME"], "Dark")
        self.assertNotIn("canary", repr(env))

    def test_invalid_display_rejected_before_process(self):
        for display in ("", "remote:0", ":0\n", "$(bad)", ":123456"):
            with self.subTest(display=display), patch.dict(os.environ, {"DISPLAY": display}, clear=True), patch.object(auth.subprocess, "Popen") as run:
                with self.assertRaises(OSError):
                    auth.PasswordSession().run(["unused"], timeout=1)
                run.assert_not_called()

    def test_invalid_authority_rejected(self):
        for authority in ("relative", "/tmp/line\n", "/" + "a"*4096):
            with patch.dict(os.environ, {"DISPLAY": ":1", "XAUTHORITY": authority}, clear=True):
                with self.assertRaises(OSError):
                    auth.password_environment()

    def test_missing_helper_rejected_before_ssh(self):
        with patch.object(auth, "HELPER", Path("/tmp/nonexistent-synthetic-askpass-helper")), patch.object(auth.subprocess, "Popen") as run:
            with self.assertRaises(OSError):
                auth.PasswordSession().run(["unused"], timeout=1)
            run.assert_not_called()

    def test_standalone_helper_never_prompts_or_outputs(self):
        with patch.object(askpass, "owned_ssh_parent", return_value=None), patch.object(askpass.tk, "Tk") as root, patch.object(askpass.sys.stdout, "write") as output:
            self.assertEqual(askpass.main(), 1)
            root.assert_not_called()
            output.assert_not_called()

    def test_password_input_bounds(self):
        for value in ("", "a"*1025, "line\nbreak", "nul\x00", "delete\x7f"):
            self.assertFalse(askpass.valid_response(value))
        self.assertTrue(askpass.valid_response("synthetic-only"))
        self.assertTrue(askpass.valid_response("a"*1024))

    def test_display_failure_no_response_and_nonzero(self):
        with patch.object(askpass, "owned_ssh_parent", return_value=1234), patch.object(askpass, "abort_owned_ssh") as abort, patch.object(askpass.tk, "Tk", side_effect=askpass.tk.TclError("sensitive server text")), patch.object(askpass.sys.stdout, "write") as output:
            self.assertEqual(askpass.main(), 1)
            abort.assert_called_once()
            output.assert_not_called()

    def test_all_three_real_probe_validators_and_commands(self):
        for probe, data, status, timeout in ((ssh.inspect_device, IDENTITY, "CONNECTED", 25),
                (compatibility.inspect_remote, compatibility_fixture(), "PRELIMINARY_COMPATIBLE", 30),
                (system_monitor.inspect_remote, monitor_fixture(), "MONITORING_COMPLETE", 90)):
            with self.subTest(probe=probe.__module__):
                session = Mock()
                session.run.return_value = subprocess.CompletedProcess([], 0, json.dumps(data), "")
                report = auth.selected_probe(probe, auth.PASSWORD, session)(ssh.Device("synthetic.invalid"), TRUST)
                self.assertEqual(report["status"], status)
                args = session.run.call_args.args[0]
                self.assertIn("PreferredAuthentications=password", args)
                self.assertIn("/usr/bin/python3 -I -B -c", args[-1])
                self.assertEqual(session.run.call_args.kwargs["timeout"], timeout)
                self.assertEqual(session.run.call_args.kwargs["output_limit"], 8192 if timeout == 25 else 16384)

    def test_timeout_wrong_password_host_failure_no_error_echo(self):
        for outcome, status in ((subprocess.TimeoutExpired("synthetic", 1), "CONNECTION_TIMEOUT"),
                (subprocess.CompletedProcess([], 255, "", "Permission denied sensitive-canary"), "AUTHENTICATION_REQUIRED"),
                (subprocess.CompletedProcess([], 255, "", "Host key verification failed sensitive-canary"), "HOST_IDENTITY_REJECTED")):
            session = Mock()
            if isinstance(outcome, Exception):
                session.run.side_effect = outcome
            else:
                session.run.return_value = outcome
            report = ssh.inspect_device(ssh.Device("synthetic.invalid"), TRUST, password_session=session)
            self.assertEqual(report["status"], status)
            self.assertNotIn("sensitive-canary", repr(report))

    def test_cancel_kills_only_owned_ssh_group_before_eof(self):
        for owned, parent, group, executable, expected in (
                ("1", 1234, 1234, "/usr/bin/ssh", True),
                ("0", 1234, 1234, "/usr/bin/ssh", False),
                ("1", 1234, 9999, "/usr/bin/ssh", False),
                ("1", 1234, 1234, "/usr/bin/python3", False),
                ("1", 1, 1, "/usr/bin/ssh", False)):
            with patch.dict(os.environ, {"CLOUDSTICK_ASKPASS_OWNED": owned}, clear=True), patch.object(askpass.os, "getppid", return_value=parent), patch.object(askpass.os, "getpgrp", return_value=group), patch.object(askpass.os, "readlink", return_value=executable), patch.object(askpass.os, "killpg") as kill:
                askpass.abort_owned_ssh()
                self.assertEqual(kill.called, expected)
                if expected:
                    kill.assert_called_once_with(1234, signal.SIGKILL)

    def test_killed_password_ssh_is_auth_failure_not_route_fallback(self):
        process = Mock(pid=1234, returncode=-9)
        self.enterContext(patch.object(auth, "bounded_probe_output", return_value=("", "")))
        with patch.object(auth, "password_environment", return_value={}), patch.object(auth.subprocess, "Popen", return_value=process), patch.object(auth.os, "killpg"):
            report = ssh.inspect_device(ssh.Device("synthetic.invalid"), TRUST, password_session=auth.PasswordSession())
        self.assertEqual(report["status"], "AUTHENTICATION_REQUIRED")

    def test_missing_pin_never_launches_prompt(self):
        session = Mock()
        for probe in (ssh.inspect_device, compatibility.inspect_remote, system_monitor.inspect_remote):
            with self.assertRaises(ValueError):
                probe(ssh.Device("synthetic.invalid"), None, password_session=session)
        session.run.assert_not_called()

    def test_registered_device_no_reenrollment_auth_failure_no_fallback(self):
        with tempfile.TemporaryDirectory() as td:
            registry = Registry(Path(td)/"registry")
            key = synthetic_key()
            registry.enroll("Synthetic", ssh.Device("synthetic.invalid"), key, fingerprint(key))
            routes = ConnectionRoutes(registry)
            routes.register_tailscale("Synthetic", "100.64.0.1")
            before = registry.path.read_bytes()
            for error, status in (("Permission denied", "AUTHENTICATION_REQUIRED"), ("Host key verification failed", "HOST_IDENTITY_REJECTED")):
                session = Mock()
                session.run.return_value = subprocess.CompletedProcess([], 255, "", error)
                report = routes.inspect("Synthetic", ssh.inspect_device, authentication=auth.PASSWORD, password_session=session)
                self.assertEqual(report["status"], status)
                session.run.assert_called_once()
                self.assertEqual(len(report["connection_attempts"]), 1)
                self.assertEqual(registry.get("Synthetic")["public_key"], key)
            self.assertEqual(before, registry.path.read_bytes())

    def test_cancelled_session_cannot_launch_or_fallback(self):
        session = auth.PasswordSession()
        session.cancel()
        with patch.object(auth, "password_environment", return_value={}), patch.object(auth.subprocess, "Popen") as run:
            with self.assertRaises(OSError):
                session.run(["unused"], timeout=1)
            run.assert_not_called()

    def test_cleanup_success_failure_timeout_and_cancel(self):
        for outcome in (("bounded-output", ""), subprocess.TimeoutExpired("ssh", 1)):
            process = Mock(pid=1234, returncode=0)
            collect = self.enterContext(patch.object(auth, "bounded_probe_output"))
            if isinstance(outcome, Exception):
                collect.side_effect = outcome
            else:
                collect.return_value = outcome
            with patch.object(auth, "password_environment", return_value={"DISPLAY": ":1"}), patch.object(auth.subprocess, "Popen", return_value=process) as popen, patch.object(auth.os, "killpg") as kill:
                session = auth.PasswordSession()
                if isinstance(outcome, Exception):
                    with self.assertRaises(subprocess.TimeoutExpired):
                        session.run(["/usr/bin/ssh"], timeout=25)
                else:
                    result = session.run(["/usr/bin/ssh"], timeout=25)
                    self.assertEqual(result.stdout, "bounded-output")
                self.assertTrue(popen.call_args.kwargs["start_new_session"])
                self.assertFalse(popen.call_args.kwargs["shell"])
                self.assertGreater(collect.call_args.args[1], 84)
                kill.assert_called_once_with(1234, signal.SIGKILL)
                process.wait.assert_called_once()
                process.stdout.close.assert_called_once()
                self.assertIsNone(session.process)
        session = auth.PasswordSession()
        session.process = Mock(pid=1234)
        with patch.object(auth.os, "killpg") as kill:
            session.cancel()
            kill.assert_called_once_with(1234, signal.SIGKILL)

    def test_bounded_route_process_count(self):
        process = Mock(pid=1234, returncode=255)
        self.enterContext(patch.object(auth, "bounded_probe_output", return_value=("", "Connection refused")))
        with patch.object(auth, "password_environment", return_value={}), patch.object(auth.subprocess, "Popen", return_value=process) as popen, patch.object(auth.os, "killpg"):
            session = auth.PasswordSession()
            session.run(["unused"], timeout=1)
            session.run(["unused"], timeout=1)
            with self.assertRaises(OSError):
                session.run(["unused"], timeout=1)
            self.assertEqual(popen.call_count, 2)

    def test_real_disposable_child_cleanup_after_parent_failure(self):
        code = "import subprocess; p=subprocess.Popen(['/usr/bin/sleep','30'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); print(p.pid); raise SystemExit(1)"
        with patch.object(auth, "password_environment", return_value={"PATH": "/usr/bin:/bin"}):
            result = auth.PasswordSession().run(["/usr/bin/python3", "-I", "-c", code], timeout=2)
        self.assertEqual(result.returncode, 1)
        self.assert_stopped(int(result.stdout))

    def test_real_disposable_child_cleanup_on_timeout(self):
        # No SSH, sockets or GUI. A shell-free synthetic parent spawns one sleeper.
        with tempfile.TemporaryDirectory() as td:
            pidfile = Path(td)/"pid"
            code = "import subprocess,time,pathlib; p=subprocess.Popen(['/usr/bin/sleep','30']); pathlib.Path("+repr(str(pidfile))+").write_text(str(p.pid)); time.sleep(30)"
            with patch.object(auth, "password_environment", return_value={"PATH": "/usr/bin:/bin"}), patch.object(auth, "PROMPT_SECONDS", 0):
                with self.assertRaises(subprocess.TimeoutExpired):
                    auth.PasswordSession().run(["/usr/bin/python3", "-I", "-c", code], timeout=0.3)
            pid = int(pidfile.read_text())
            # An unreaped zombie is dead, not an orphaned running prompt.
            self.assert_stopped(pid)


if __name__ == "__main__":
    unittest.main(verbosity=2)
