import unittest
from unittest.mock import patch

import filen_activate as activation
import privileged_helper as helper


class TestFilenActivation(unittest.TestCase):

    def test_unprivileged_installation_blocked(self):
        with (
            patch.object(
                activation.os, "geteuid",
                return_value=1000,
            ),
            patch.object(
                activation, "download_verified"
            ) as download,
        ):
            with self.assertRaises(
                activation.FilenActivationBlocked
            ):
                activation.install_filen(
                    "/CloudStick-02-Backup"
                )

            download.assert_not_called()

    def test_invalid_destination_blocked(self):
        with patch.object(
            activation, "download_verified"
        ) as download:
            with self.assertRaises(ValueError):
                activation.install_filen(
                    "/../backup"
                )

            download.assert_not_called()

    def test_profile_runs_as_pi(self):
        with patch.object(
            activation, "run_as_pi"
        ) as run:
            activation.create_native_profile()

            run.assert_called_once()

            self.assertIn(
                "allow_pi_home=True",
                run.call_args.args[0],
            )

    def test_authentication_is_native(self):
        with patch.object(
            activation, "run_as_pi"
        ) as run:
            activation.authenticate_native_profile()

            run.assert_called_once()

            code = run.call_args.args[0]

            self.assertIn(
                "authentication_command()", code
            )

            self.assertIn(
                "verify_auth_file", code
            )

            self.assertIn(
                "verification_command()", code
            )

    def test_fixed_dispatch(self):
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

            helper.execute(
                "configure-filen",
                "/CloudStick-02-Backup",
            )

            run.assert_called_once()

            command = run.call_args.args[0]

            self.assertIn(
                "install_filen(sys.argv[1])",
                command[4],
            )

            self.assertEqual(
                command[5],
                "/CloudStick-02-Backup",
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
