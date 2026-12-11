import unittest
from unittest.mock import patch

import filen_activate as activation
import privileged_helper as helper


class TestFilenEnable(unittest.TestCase):

    def test_unprivileged_activation_blocked(self):
        with (
            patch.object(
                activation.os, "geteuid",
                return_value=1000,
            ),
            patch.object(
                activation, "system_command"
            ) as command,
        ):
            with self.assertRaises(
                activation.FilenActivationBlocked
            ):
                activation.activate_filen_backup()

            command.assert_not_called()

    def test_existing_service_rejected(self):
        with (
            patch.object(
                activation.os.path,
                "lexists",
                return_value=True,
            ),
            patch.object(
                activation, "system_command"
            ) as command,
        ):
            with self.assertRaises(
                activation.FilenActivationBlocked
            ):
                activation.require_service_absent()

            command.assert_not_called()

    def test_existing_systemd_unit_rejected(self):
        with (
            patch.object(
                activation.os.path,
                "lexists",
                return_value=False,
            ),
            patch.object(
                activation,
                "system_command",
                return_value="loaded",
            ),
        ):
            with self.assertRaises(
                activation.FilenActivationBlocked
            ):
                activation.require_service_absent()

    def test_fixed_activation_dispatch(self):
        with (
            patch.object(helper.os, "geteuid",
                         return_value=0),
            patch.object(helper.sys, "flags") as flags,
            patch.object(helper, "verify_trusted_tree"),
            patch.object(helper.sys.stdin, "isatty",
                         return_value=True),
            patch.object(helper, "check_metadata"),
            patch.object(helper.os, "open",
                         return_value=99),
            patch.object(helper.os, "fstat") as info,
            patch.object(helper.os, "close"),
            patch.object(helper.fcntl, "flock"),
            patch.object(helper.os.path, "lexists",
                         return_value=False),
            patch.object(helper.subprocess, "run") as run,
        ):
            flags.isolated = 1
            info.return_value.st_mode = 0o100600
            info.return_value.st_nlink = 1

            helper.execute("activate-filen")

            run.assert_called_once()

            command = run.call_args.args[0]

            self.assertIn(
                "activate_filen_backup()",
                command[4],
            )

            self.assertEqual(len(command), 5)

    def test_remote_activation_requires_explicit_cloud_consent(self):
        from contextlib import ExitStack
        with ExitStack() as stack:
            stack.enter_context(patch.object(activation.os, "geteuid", return_value=0))
            flags = stack.enter_context(patch.object(activation.sys, "flags"))
            flags.isolated = 1
            stack.enter_context(patch.object(activation, "__file__",
                "/usr/lib/cloudstick-installer/setup/filen_activate.py"))
            stack.enter_context(patch.object(activation, "verify_trusted_tree"))
            guard = stack.enter_context(patch.object(activation, "verify_local_installation"))
            stack.enter_context(patch.object(activation, "check_root_directory"))
            stack.enter_context(patch.object(activation, "require_service_absent"))
            stack.enter_context(patch.object(activation, "verified_service_configuration",
                return_value=("/Synthetic-Empty-Test", "synthetic service")))
            stack.enter_context(patch.object(activation, "verify_native_authentication"))
            stack.enter_context(patch("builtins.input", return_value="no"))
            write = stack.enter_context(patch.object(activation.os, "open"))
            command = stack.enter_context(patch.object(activation, "system_command"))
            with self.assertRaises(activation.FilenActivationBlocked):
                activation.activate_filen_backup(via_ssh=True)
            guard.assert_called_once_with(ssh_account_setup=True)
            write.assert_not_called()
            command.assert_not_called()


if __name__ == "__main__":
    unittest.main(verbosity=2)
