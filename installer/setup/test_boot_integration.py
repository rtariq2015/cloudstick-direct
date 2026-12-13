import unittest
from unittest.mock import patch

import local_install


class TestBootIntegration(unittest.TestCase):

    def test_ready_configuration_accepted(self):
        with patch.object(
            local_install,
            "inspect_boot_readiness",
            return_value={
                "state": "READY",
                "ready": True,
            },
        ):
            local_install.require_boot_readiness()

    def test_unready_configurations_rejected(self):
        for state in (
            "CONFIGURATION_REQUIRED",
            "CONFIGURATION_UNAVAILABLE",
            "CONTROLLER_NOT_READY",
            "REVIEW_REQUIRED",
        ):
            with self.subTest(state=state):
                with patch.object(
                    local_install,
                    "inspect_boot_readiness",
                    return_value={
                        "state": state,
                        "ready": False,
                    },
                ):
                    with self.assertRaises(
                        local_install.LocalInstallBlocked
                    ):
                        local_install.require_boot_readiness()

    def test_preparation_blocked_when_boot_unready(self):
        with (
            patch.object(
                local_install,
                "inspect_boot_readiness",
                return_value={
                    "state": "CONTROLLER_NOT_READY",
                    "ready": False,
                },
            ),
            patch.object(
                local_install.subprocess, "run"
            ) as run,
        ):
            with self.assertRaises(
                local_install.LocalInstallBlocked
            ):
                local_install.prepare_local("QA")

            run.assert_not_called()


if __name__ == "__main__":
    unittest.main(verbosity=2)
