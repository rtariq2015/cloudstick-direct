#!/usr/bin/env python3

"""Additional privileged helper security regression tests."""

import os
import stat
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import privileged_helper as helper


class TestPrivilegedHelper(unittest.TestCase):

    def metadata(self, mode, uid=0):
        return SimpleNamespace(
            st_mode=mode,
            st_uid=uid,
        )

    def test_root_owned_file(self):
        helper.check_metadata(
            self.metadata(stat.S_IFREG | 0o644)
        )

    def test_root_owned_directory(self):
        helper.check_metadata(
            self.metadata(stat.S_IFDIR | 0o755),
            directory=True,
        )

    def test_wrong_owner(self):
        with self.assertRaises(
            helper.InstallationBlocked
        ):
            helper.check_metadata(
                self.metadata(
                    stat.S_IFREG | 0o644,
                    uid=1000,
                )
            )

    def test_writable_by_group(self):
        with self.assertRaises(
            helper.InstallationBlocked
        ):
            helper.check_metadata(
                self.metadata(stat.S_IFREG | 0o664)
            )

    def test_writable_by_everyone(self):
        with self.assertRaises(
            helper.InstallationBlocked
        ):
            helper.check_metadata(
                self.metadata(stat.S_IFREG | 0o666)
            )

    def test_symlink_rejected(self):
        with self.assertRaises(
            helper.InstallationBlocked
        ):
            helper.check_metadata(
                self.metadata(stat.S_IFLNK | 0o777)
            )

    def test_special_file_rejected(self):
        with self.assertRaises(
            helper.InstallationBlocked
        ):
            helper.check_metadata(
                self.metadata(stat.S_IFIFO | 0o600)
            )

    def test_development_execution_blocked(self):
        with patch.object(
            helper, "__file__",
            "/tmp/untrusted/privileged_helper.py",
        ):
            with self.assertRaises(
                helper.InstallationBlocked
            ):
                helper.verify_trusted_tree()

    def test_unprivileged_execution(self):
        with patch.object(
            helper.os, "geteuid", return_value=1000
        ):
            with patch.object(
                helper.subprocess, "run"
            ) as run:

                with self.assertRaises(
                    helper.InstallationBlocked
                ):
                    helper.execute(
                        "prepare-device", "QA"
                    )

                run.assert_not_called()

    def test_no_arbitrary_command_execution(self):
        for operation in (
            "bash",
            "rm",
            "configure-filen",
            "configure-tailscale",
            "install-dependencies",
        ):
            with self.subTest(operation=operation):
                with self.assertRaises(
                    helper.InstallationBlocked
                ):
                    helper.build_command(operation)

    def test_folder_injection_blocked(self):
        for folder in (
            "../QA",
            "QA;command",
            "QA\nInjected",
            "CON",
            "NUL",
            "",
        ):
            with self.subTest(folder=folder):
                with self.assertRaises(
                    helper.InstallationBlocked
                ):
                    helper.build_command(
                        "prepare-device", folder
                    )

    def test_commission_configuration_immutable(self):
        with self.assertRaises(
            helper.InstallationBlocked
        ):
            helper.build_command(
                "commission-device", "AnotherFolder"
            )

    def test_fixed_interpreter(self):
        command = helper.build_command(
            "prepare-device", "QA"
        )

        self.assertEqual(
            command[:3],
            ["/usr/bin/python3", "-I", "-B"],
        )

    def test_environment_is_restricted(self):
        self.assertEqual(
            set(helper.ENVIRONMENT),
            {"PATH", "HOME", "LANG"},
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
