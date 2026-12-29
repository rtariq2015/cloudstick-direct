import tempfile
import unittest

from pathlib import Path
from unittest.mock import patch

import boot_install
import boot_writer
import privileged_helper as helper


class TestBootInstall(unittest.TestCase):

    def test_unprivileged_installation_blocked(self):
        with (
            patch.object(
                boot_install.os, "geteuid",
                return_value=1000,
            ),
            patch.object(
                boot_install,
                "write_configuration",
            ) as write,
        ):
            with self.assertRaises(
                boot_install.BootInstallBlocked
            ):
                boot_install.configure_boot()

            write.assert_not_called()

    def test_configuration_proposal(self):
        result = boot_install.configuration_proposal(
            b"arm_64bit=1\n"
        )

        self.assertTrue(
            result.endswith(
                "[all]\ndtoverlay=dwc2\n"
            )
        )

    def test_existing_configuration_protected(self):
        for original in (
            b"dtoverlay=dwc2\n",
            b"dtoverlay=dwc2,dr_mode=host\n",
            b"include custom.txt\n",
        ):
            with self.subTest(original=original):
                with self.assertRaises(
                    boot_install.BootInstallBlocked
                ):
                    boot_install.configuration_proposal(
                        original
                    )

    def test_changed_configuration_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            target = root / "config.txt"

            target.write_bytes(b"arm_64bit=1\n")

            with self.assertRaises(
                boot_writer.BootWriteBlocked
            ):
                boot_writer.write_configuration(
                    root,
                    expected_original=b"changed",
                )

            self.assertEqual(
                target.read_bytes(),
                b"arm_64bit=1\n",
            )

            self.assertFalse(
                (root / "config.txt.cloudstick-original").exists()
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
            patch.object(helper, "check_recovery_state"),
            patch.object(helper.os, "open", return_value=99),
            patch.object(helper.os, "fstat") as info,
            patch.object(helper.os, "close"),
            patch.object(helper.fcntl, "flock"),
            patch.object(helper.subprocess, "run") as run,
        ):
            flags.isolated = 1
            info.return_value.st_mode = 0o100600
            info.return_value.st_nlink = 1

            helper.execute("configure-usb-boot")

            run.assert_called_once()

            command = run.call_args.args[0]

            self.assertIn(
                "configure_boot()", command[4]
            )

    def test_extra_argument_rejected(self):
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
                helper.execute(
                    "configure-usb-boot", "unexpected"
                )

            run.assert_not_called()


if __name__ == "__main__":
    unittest.main(verbosity=2)
