import unittest

from unittest.mock import patch

import filen_activate as activation
import privileged_helper as helper


class TestFilenResume(unittest.TestCase):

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

            helper.execute("authenticate-filen")

            run.assert_called_once()

            command = run.call_args.args[0]

            self.assertEqual(
                command[:4],
                ["/usr/bin/python3", "-I", "-B", "-c"],
            )

            self.assertIn(
                "resume_filen_authentication()",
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
                    "authenticate-filen",
                    "/Different-Destination",
                )

            run.assert_not_called()


if __name__ == "__main__":
    unittest.main(verbosity=2)
