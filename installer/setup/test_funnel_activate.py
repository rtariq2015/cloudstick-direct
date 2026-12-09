import copy
import os
import unittest

from unittest.mock import patch

import tailscale_activate as activation


ORIGIN = "https://cloudstick-test.example.ts.net"

ENDPOINT = "cloudstick-test.example.ts.net:443"

CONFIGURATION = {
    "TCP": {
        "443": {"HTTPS": True}
    },
    "Web": {
        ENDPOINT: {
            "Handlers": {
                "/": {
                    "Proxy": "http://127.0.0.1:8091"
                }
            }
        }
    },
    "AllowFunnel": {
        ENDPOINT: True
    },
}


class TestFunnelActivation(unittest.TestCase):

    def test_fixed_website_destination(self):
        command = activation.funnel_command()

        self.assertEqual(
            command[-1],
            "http://127.0.0.1:8091",
        )

        self.assertNotIn(
            "8092", " ".join(command)
        )

    def test_stop_command(self):
        self.assertEqual(
            activation.funnel_stop_command(),
            activation.funnel_command() + ["off"],
        )

    def test_expected_configuration(self):
        activation.verify_funnel_route(
            ORIGIN, CONFIGURATION
        )

    def test_maintenance_destination_rejected(self):
        data = copy.deepcopy(CONFIGURATION)

        data["Web"][ENDPOINT]["Handlers"]["/"][
            "Proxy"
        ] = "http://127.0.0.1:8092"

        with self.assertRaises(
            activation.TailscaleActivationBlocked
        ):
            activation.verify_funnel_route(
                ORIGIN, data
            )

    def test_additional_route_rejected(self):
        data = copy.deepcopy(CONFIGURATION)

        data["Web"][ENDPOINT]["Handlers"][
            "/maintenance"
        ] = {
            "Proxy": "http://127.0.0.1:8092"
        }

        with self.assertRaises(
            activation.TailscaleActivationBlocked
        ):
            activation.verify_funnel_route(
                ORIGIN, data
            )

    def test_unexpected_listener_rejected(self):
        data = copy.deepcopy(CONFIGURATION)

        data["TCP"]["8443"] = {"HTTPS": True}

        with self.assertRaises(
            activation.TailscaleActivationBlocked
        ):
            activation.verify_funnel_route(
                ORIGIN, data
            )

    def test_unprivileged_activation_rejected(self):
        with (
            patch.object(
                os, "geteuid", return_value=1000
            ),
            patch.object(
                activation.subprocess, "run"
            ) as run,
        ):
            with self.assertRaises(
                activation.TailscaleActivationBlocked
            ):
                activation.activate_funnel()

            run.assert_not_called()


if __name__ == "__main__":
    unittest.main(verbosity=2)
