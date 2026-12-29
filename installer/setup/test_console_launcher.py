import unittest
from unittest.mock import patch

import console_launcher as launcher


PREFIX = (
    "sudo /usr/bin/python3 -I -B "
    "/usr/lib/cloudstick-installer/setup/"
    "privileged_helper.py "
)


class TestConsoleLauncher(unittest.TestCase):

    def test_valid_local_installation(self):
        result = launcher.validate_command(
            PREFIX
            + "install-local --shared-folder QA"
        )

        self.assertEqual(
            result[0], "/usr/bin/sudo"
        )

        self.assertEqual(
            result[-3:],
            [
                "install-local",
                "--shared-folder",
                "QA",
            ],
        )

    def test_valid_cloud_destination(self):
        result = launcher.validate_command(
            PREFIX
            + "configure-filen --shared-folder "
            "/CloudStick-02-Backup"
        )

        self.assertEqual(
            result[-1],
            "/CloudStick-02-Backup",
        )

    def test_arbitrary_commands_rejected(self):
        for command in (
            "sudo bash",
            PREFIX + "bash",
            PREFIX + "activate-filen extra",
            PREFIX + "install-local --shared-folder ../QA",
            PREFIX + "configure-filen --shared-folder /../test",
            PREFIX + "activate-funnel ; bash",
        ):
            with self.subTest(command=command):
                with self.assertRaises(Exception):
                    launcher.validate_command(command)

    def test_supported_terminal_commands(self):
        arguments = launcher.validate_command(
            PREFIX + "configure-usb-boot"
        )

        for terminal in launcher.TERMINALS:
            with self.subTest(terminal=terminal):
                result = launcher.terminal_command(
                    terminal, arguments
                )

                self.assertEqual(
                    result[0], terminal
                )

    def test_missing_package_blocks_launch(self):
        with (
            patch.object(
                launcher.Path,
                "is_file",
                return_value=False,
            ),
            patch.object(
                launcher.subprocess, "Popen"
            ) as launch,
        ):
            with self.assertRaises(
                launcher.ConsoleLaunchBlocked
            ):
                launcher.launch_console(
                    PREFIX + "configure-usb-boot"
                )

            launch.assert_not_called()

    def test_no_shell_execution(self):
        with (
            patch.object(
                launcher.Path,
                "is_file",
                return_value=True,
            ),
            patch.object(
                launcher.subprocess, "Popen"
            ) as launch,
        ):
            launcher.launch_console(
                PREFIX + "configure-usb-boot"
            )

            launch.assert_called_once()

            self.assertFalse(
                launch.call_args.kwargs["shell"]
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
