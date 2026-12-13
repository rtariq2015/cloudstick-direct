import unittest
from unittest.mock import patch

import tailscale_activate as activation
import local_install


CONNECTED = {
    "BackendState": "Running",
    "Self": {
        "Online": True,
        "DNSName": "cloudstick-test.example.ts.net.",
    },
}


class TestTailscaleActivation(unittest.TestCase):

    def test_verified_origin(self):
        self.assertEqual(
            activation.verified_origin(CONNECTED),
            "https://cloudstick-test.example.ts.net",
        )

    def test_local_only_has_no_network_changes(self):
        with (
            patch("builtins.input", return_value=""),
            patch.object(
                activation, "read_status"
            ) as status,
            patch.object(
                activation.subprocess, "run"
            ) as run,
        ):
            self.assertIsNone(
                activation.select_website_origin()
            )

            status.assert_not_called()
            run.assert_not_called()

    def test_existing_connection_preserved(self):
        with (
            patch(
                "builtins.input",
                return_value="CONNECT-TAILSCALE",
            ),
            patch.object(
                activation, "read_status",
                return_value=CONNECTED,
            ),
            patch.object(
                activation, "require_empty_routes"
            ),
            patch.object(
                activation.subprocess, "run"
            ) as run,
        ):
            result = (
                activation.select_website_origin()
            )

            self.assertEqual(
                result,
                "https://cloudstick-test.example.ts.net",
            )

            run.assert_not_called()

    def test_native_login(self):
        with (
            patch(
                "builtins.input",
                return_value="CONNECT-TAILSCALE",
            ),
            patch.object(
                activation, "read_status",
                side_effect=[
                    {
                        "BackendState": "NeedsLogin",
                        "Self": None,
                    },
                    CONNECTED,
                ],
            ),
            patch.object(
                activation, "require_empty_routes"
            ),
            patch.object(
                activation.subprocess, "run"
            ) as run,
        ):
            result = (
                activation.select_website_origin()
            )

            run.assert_called_once()

            command = run.call_args.args[0]

            self.assertEqual(
                command,
                activation.login_command(),
            )

            self.assertNotIn("funnel", command)
            self.assertNotIn("serve", command)

            self.assertEqual(
                result,
                "https://cloudstick-test.example.ts.net",
            )

    def test_existing_routes_block_login(self):
        with (
            patch(
                "builtins.input",
                return_value="CONNECT-TAILSCALE",
            ),
            patch.object(
                activation, "read_status",
                return_value={
                    "BackendState": "NeedsLogin",
                },
            ),
            patch.object(
                activation, "require_empty_routes",
                side_effect=(
                    activation.TailscaleActivationBlocked(
                        "Existing routes"
                    )
                ),
            ),
            patch.object(
                activation.subprocess, "run"
            ) as run,
        ):
            with self.assertRaises(
                activation.TailscaleActivationBlocked
            ):
                activation.select_website_origin()

            run.assert_not_called()

    def test_origin_passed_to_provisioner(self):
        origin = (
            "https://cloudstick-test.example.ts.net"
        )

        with (
            patch.object(
                local_install,
                "verify_core_readiness",
            ),
            patch.object(
                local_install,
                "select_website_origin",
                return_value=origin,
            ),
            patch.object(
                local_install.subprocess, "run"
            ) as run,
        ):
            local_install.prepare_local("QA")

            command = run.call_args.args[0]

            self.assertIn(origin, command)
            self.assertIn("QA", command)

    def test_invalid_authorization_blocked(self):
        with (
            patch(
                "builtins.input",
                return_value="unexpected",
            ),
            patch.object(
                activation.subprocess, "run"
            ) as run,
        ):
            with self.assertRaises(
                activation.TailscaleActivationBlocked
            ):
                activation.select_website_origin()

            run.assert_not_called()


if __name__ == "__main__":
    unittest.main(verbosity=2)
