import unittest
from unittest.mock import patch

import privileged_helper as helper
import local_install


class TestLocalDispatch(unittest.TestCase):

    def test_unprivileged_local_installation(self):
        with (
            patch.object(local_install.os, "geteuid",
                         return_value=1000),
            patch.object(local_install, "run_sequence") as run,
        ):
            with self.assertRaises(
                local_install.LocalInstallBlocked
            ):
                local_install.install_local("QA")

            run.assert_not_called()

    def test_unprivileged_helper(self):
        with (
            patch.object(helper.os, "geteuid",
                         return_value=1000),
            patch.object(helper.subprocess, "run") as run,
        ):
            with self.assertRaises(
                helper.InstallationBlocked
            ):
                helper.execute("install-local", "QA")

            run.assert_not_called()

    def test_fixed_dispatch(self):
        with (
            patch.object(helper.os, "geteuid",
                         return_value=0),
            patch.object(helper.sys, "flags") as flags,
            patch.object(helper, "verify_trusted_tree"),
            patch.object(helper.sys.stdin, "isatty",
                         return_value=True),
            patch.object(helper, "check_metadata"),
            patch.object(helper.os, "open", return_value=99),
            patch.object(helper.os, "fstat") as info,
            patch.object(helper.os, "close"),
            patch.object(helper.fcntl, "flock"),
            patch.object(helper.subprocess, "run") as run,
        ):
            flags.isolated = 1
            info.return_value.st_mode = 0o100600
            info.return_value.st_nlink = 1

            helper.execute("install-local", "QA")

            run.assert_called_once()

            command = run.call_args.args[0]

            self.assertEqual(
                command[:4],
                ["/usr/bin/python3", "-I", "-B", "-c"],
            )

            self.assertIn(
                "install_local(sys.argv[1])", command[4]
            )

            self.assertEqual(command[5], "QA")

    def test_invalid_folder_blocked(self):
        with (
            patch.object(helper.os, "geteuid",
                         return_value=0),
            patch.object(helper.sys, "flags") as flags,
            patch.object(helper, "verify_trusted_tree"),
            patch.object(helper.sys.stdin, "isatty",
                         return_value=True),
            patch.object(helper.subprocess, "run") as run,
        ):
            flags.isolated = 1

            with self.assertRaises(
                helper.InstallationBlocked
            ):
                helper.execute("install-local", "../QA")

            run.assert_not_called()


if __name__ == "__main__":
    unittest.main(verbosity=2)
