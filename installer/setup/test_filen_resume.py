import stat
import unittest
from types import SimpleNamespace

from unittest.mock import patch

import filen_activate as activation
import privileged_helper as helper


class TestFilenResume(unittest.TestCase):
    operation = "authenticate-filen"
    expected_call = "resume_filen_authentication()"

    def test_unprivileged_resume_blocked(self):
        with (
            patch.object(
                activation.os, "geteuid",
                return_value=1000,
            ),
            patch.object(
                activation,
                "authenticate_native_profile",
            ) as auth,
        ):
            with self.assertRaises(
                activation.FilenActivationBlocked
            ):
                activation.resume_filen_authentication()

            auth.assert_not_called()

    def test_fixed_authentication_dispatch(self):
        with (
            patch.object(
                helper.os, "geteuid",
                return_value=0,
            ),
            patch.object(helper.sys, "flags") as flags,
            patch.object(helper, "verify_trusted_tree"),
            patch.object(
                helper.sys.stdin, "isatty",
                return_value=True,
            ),
            patch.object(helper, "check_metadata"),
            patch.object(helper.os, "open",
                         return_value=99),
            patch.object(helper.os, "fstat") as info,
            patch.object(helper.os, "close"),
            patch.object(helper.fcntl, "flock"),
            patch.object(
                helper.os.path, "lexists",
                return_value=False,
            ),
            patch.object(
                helper.subprocess, "run"
            ) as run,
        ):
            flags.isolated = 1
            info.return_value.st_mode = 0o100600
            info.return_value.st_nlink = 1

            helper.execute(self.operation)

            run.assert_called_once()

            command = run.call_args.args[0]

            self.assertEqual(
                command[:4],
                ["/usr/bin/python3", "-I", "-B", "-c"],
            )

            self.assertIn(
                self.expected_call,
                command[4],
            )

            self.assertEqual(len(command), 5)

    def test_destination_override_rejected(self):
        with (
            patch.object(
                helper.os, "geteuid",
                return_value=0,
            ),
            patch.object(helper.sys, "flags") as flags,
            patch.object(helper, "verify_trusted_tree"),
            patch.object(
                helper.sys.stdin, "isatty",
                return_value=True,
            ),
            patch.object(
                helper.subprocess, "run"
            ) as run,
        ):
            flags.isolated = 1

            with self.assertRaises(
                helper.InstallationBlocked
            ):
                helper.execute(
                    self.operation,
                    "/Different-Destination",
                )

            run.assert_not_called()

    def test_ssh_account_setup_retains_guards_and_no_overwrite(self):
        from contextlib import ExitStack
        for exists in (False, True):
            with self.subTest(existing=exists), ExitStack() as stack:
                stack.enter_context(patch.object(activation.os, "geteuid", return_value=0))
                flags = stack.enter_context(patch.object(activation.sys, "flags"))
                flags.isolated = 1
                stack.enter_context(patch.object(activation, "__file__",
                    "/usr/lib/cloudstick-installer/setup/filen_activate.py"))
                stack.enter_context(patch.object(activation, "verify_trusted_tree"))
                guard = stack.enter_context(patch.object(activation, "verify_local_installation"))
                stack.enter_context(patch.object(activation, "check_root_directory"))
                stack.enter_context(patch.object(activation.Path, "lstat", return_value=
                    SimpleNamespace(st_mode=stat.S_IFREG | 0o600, st_uid=0, st_nlink=1)))
                stack.enter_context(patch.object(activation, "verify_binary"))
                stack.enter_context(patch.object(activation.os.path, "lexists", return_value=exists))
                stack.enter_context(patch("builtins.input", return_value="yes"))
                stack.enter_context(patch.object(activation, "run_as_pi"))
                auth = stack.enter_context(patch.object(activation, "authenticate_native_profile"))
                if exists:
                    with self.assertRaises(activation.FilenActivationBlocked):
                        activation.resume_filen_authentication(via_ssh=True)
                    auth.assert_not_called()
                else:
                    activation.resume_filen_authentication(via_ssh=True)
                    auth.assert_called_once_with()
                    self.assertEqual(guard.call_count, 2)
                for call in guard.call_args_list:
                    self.assertEqual(call.kwargs, {"ssh_account_setup": True})

    def test_remote_console_does_not_skip_installation_and_usb_guards(self):
        import json
        from pathlib import Path
        from contextlib import ExitStack
        for remote in (False, True):
            with self.subTest(remote=remote), ExitStack() as stack:
                stack.enter_context(patch.object(activation, "check_root_directory"))
                complete = stack.enter_context(patch.object(activation, "require_completed_local_installation"))
                stack.enter_context(patch.object(activation, "inspect_host", return_value={"checks": {
                    name: True for name in ("Supported Raspberry Pi", "Supported operating system",
                                            "Required Pi account", "Systemd available")}}))
                physical, detached = unittest.mock.Mock(), unittest.mock.Mock()
                stack.enter_context(patch.object(activation.runpy, "run_path", return_value={
                    "ROOT": Path("/synthetic"), "MARKER": "state",
                    "physical_console": physical, "detached": detached}))
                stack.enter_context(patch.object(activation.Path, "lstat", return_value=
                    SimpleNamespace(st_mode=stat.S_IFREG | 0o600, st_uid=0, st_nlink=1, st_size=32)))
                stack.enter_context(patch.object(activation.Path, "read_text", return_value=
                    json.dumps({"state": "LOCAL_COMMISSIONED"})))
                ssh = stack.enter_context(patch.object(activation, "require_ssh_console"))
                source = stack.enter_context(patch.object(activation, "verify_usb_source"))
                activation.verify_local_installation(ssh_account_setup=remote)
                complete.assert_called_once()
                detached.assert_called_once()
                source.assert_called_once()
                self.assertEqual(ssh.call_count, int(remote))
                self.assertEqual(physical.call_count, int(not remote))


class TestFilenSSHDispatch(TestFilenResume):
    operation = "authenticate-filen-ssh"
    expected_call = "resume_filen_authentication(via_ssh=True)"


class TestFilenSSHConsole(unittest.TestCase):
    def console(self, *, tty="/dev/pts/3", executable="/usr/sbin/sshd",
                mode=stat.S_IFREG | 0o755, uid=0, interactive=True):
        from contextlib import ExitStack
        stack = ExitStack()
        self.addCleanup(stack.close)
        stack.enter_context(patch.object(activation.sys.stdin, "isatty",
                                         return_value=interactive))
        stack.enter_context(patch.object(activation.sys.stdin, "fileno",
                                         return_value=0))
        stack.enter_context(patch.object(activation.os, "ttyname", return_value=tty))
        stack.enter_context(patch.object(activation.os, "getpid", return_value=10))
        stack.enter_context(patch.object(activation.os, "readlink",
                                         return_value=executable))
        stack.enter_context(patch.object(activation.Path, "stat",
            return_value=SimpleNamespace(st_mode=mode, st_uid=uid)))
        stack.enter_context(patch.object(activation.Path, "read_text",
                                         return_value="PPid: 1\n"))

    def test_real_server_executable_admitted(self):
        for executable in ("/usr/sbin/sshd", "/usr/lib/openssh/sshd-session"):
            with self.subTest(executable=executable):
                self.console(executable=executable)
                activation.require_ssh_console()

    def test_environment_cannot_admit_local_terminal(self):
        self.console(executable="/usr/bin/bash")
        with patch.dict(activation.os.environ, {"SSH_CONNECTION": "forged"}):
            with self.assertRaises(activation.FilenActivationBlocked):
                activation.require_ssh_console()

    def test_noninteractive_blocked(self):
        self.console(interactive=False)
        with self.assertRaises(activation.FilenActivationBlocked):
            activation.require_ssh_console()

    def test_physical_console_is_not_ssh(self):
        self.console(tty="/dev/tty2")
        with self.assertRaises(activation.FilenActivationBlocked):
            activation.require_ssh_console()

    def test_untrusted_sshd_binary_blocked(self):
        for mode, uid in ((stat.S_IFREG | 0o775, 0),
                          (stat.S_IFREG | 0o755, 1000),
                          (stat.S_IFLNK | 0o755, 0)):
            with self.subTest(mode=mode, uid=uid):
                self.console(mode=mode, uid=uid)
                with self.assertRaises(activation.FilenActivationBlocked):
                    activation.require_ssh_console()

    def test_disappearing_ancestor_fails_closed(self):
        self.console()
        with patch.object(activation.os, "readlink", side_effect=FileNotFoundError):
            with self.assertRaises(FileNotFoundError):
                activation.require_ssh_console()

    def test_authentication_cannot_run_without_root(self):
        with patch.object(activation.os, "geteuid", return_value=1000), \
             patch.object(activation, "authenticate_native_profile") as auth:
            with self.assertRaises(activation.FilenActivationBlocked):
                activation.resume_filen_authentication(via_ssh=True)
            auth.assert_not_called()


if __name__ == "__main__":
    unittest.main(verbosity=2)
