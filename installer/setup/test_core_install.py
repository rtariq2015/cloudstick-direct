#!/usr/bin/env python3

import unittest
from unittest.mock import patch, MagicMock

import privileged_helper as helper


class TestCoreInstall(unittest.TestCase):

    def test_preparation_failure_stops_commissioning(self):
        with (
            patch.object(helper.os, "geteuid", return_value=0),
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

            run.side_effect = RuntimeError(
                "Synthetic preparation failure"
            )

            with self.assertRaises(RuntimeError):
                helper.execute("install-core", "QA")

            self.assertEqual(run.call_count, 1)
            self.assertIn(
                "from local_install import install_local",
                run.call_args.args[0][-2],
            )

    def test_installation_order(self):
        with (
            patch.object(helper.os, "geteuid", return_value=0),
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

            helper.execute("install-core", "QA")

            self.assertEqual(run.call_count, 1)

            command = run.call_args.args[0]

            self.assertIn(
                "from local_install import install_local",
                command[-2],
            )
            self.assertEqual(command[-1], "QA")

    def test_unprivileged_installation_blocked(self):
        with (
            patch.object(helper.os, "geteuid", return_value=1000),
            patch.object(helper.subprocess, "run") as run,
        ):
            with self.assertRaises(helper.InstallationBlocked):
                helper.execute("install-core", "QA")

            run.assert_not_called()


if __name__ == "__main__":
    unittest.main(verbosity=2)
