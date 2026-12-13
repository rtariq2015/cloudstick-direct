import json
import subprocess
import unittest
from unittest.mock import patch

import admin
import filen_service
import tailscale_setup


class TestFoundationCorrections(unittest.TestCase):

    def test_administrator_operations(self):
        for operation in (
            "install-local",
            "install-core",
            "install-tailscale",
            "activate-funnel",
            "configure-filen",
            "authenticate-filen",
            "activate-filen",
        ):
            self.assertEqual(
                admin.validate_operation(operation),
                operation,
            )

    def test_obsolete_operation_rejected(self):
        with self.assertRaises(
            admin.AdministratorBlocked
        ):
            admin.validate_operation(
                "configure-tailscale"
            )

    def test_filen_rapid_restart_limit(self):
        unit = filen_service.render_service(
            "/CloudStick-Test"
        )
        self.assertIn(
            "StartLimitIntervalSec=300", unit
        )
        self.assertIn("StartLimitBurst=3", unit)
        self.assertNotIn(
            "StartLimitIntervalSec=0", unit
        )

    def test_tailscale_login_required(self):
        result = subprocess.CompletedProcess(
            ["tailscale", "status"],
            1,
            json.dumps({
                "BackendState": "NeedsLogin",
                "Self": None,
            }),
            "",
        )

        with patch.object(
            tailscale_setup.subprocess,
            "run",
            return_value=result,
        ):
            data = tailscale_setup.run_json(
                "status", "--json"
            )

        status = tailscale_setup.summarize_status(
            data
        )
        self.assertTrue(status["login_required"])

    def test_unexpected_exit_one_rejected(self):
        result = subprocess.CompletedProcess(
            ["tailscale", "status"],
            1,
            '{"BackendState":"Running"}',
            "",
        )

        with patch.object(
            tailscale_setup.subprocess,
            "run",
            return_value=result,
        ):
            with self.assertRaises(ValueError):
                tailscale_setup.run_json(
                    "status", "--json"
                )

    def test_route_failure_rejected(self):
        result = subprocess.CompletedProcess(
            ["tailscale", "funnel", "status"],
            1,
            "{}",
            "",
        )

        with patch.object(
            tailscale_setup.subprocess,
            "run",
            return_value=result,
        ):
            with self.assertRaises(
                subprocess.CalledProcessError
            ):
                tailscale_setup.run_json(
                    "funnel", "status", "--json"
                )

    def test_other_status_failure_rejected(self):
        result = subprocess.CompletedProcess(
            ["tailscale", "status"],
            2,
            "{}",
            "",
        )

        with patch.object(
            tailscale_setup.subprocess,
            "run",
            return_value=result,
        ):
            with self.assertRaises(
                subprocess.CalledProcessError
            ):
                tailscale_setup.run_json(
                    "status", "--json"
                )


if __name__ == "__main__":
    unittest.main(verbosity=2)
