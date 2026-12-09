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


if __name__ == "__main__":
    unittest.main(verbosity=2)
