import unittest

from tailscale_activate import (
    require_matching_installed_origin,
    TailscaleActivationBlocked,
)


class TestOriginIntegration(unittest.TestCase):

    ORIGIN = "https://cloudstick-test.example.ts.net"

    def test_matching_origin_accepted(self):
        require_matching_installed_origin(
            self.ORIGIN,
            {
                "state": "LOCAL_COMMISSIONED",
                "origin": self.ORIGIN,
            },
        )

    def test_placeholder_origin_rejected(self):
        with self.assertRaises(
            TailscaleActivationBlocked
        ):
            require_matching_installed_origin(
                self.ORIGIN,
                {
                    "state": "LOCAL_COMMISSIONED",
                    "origin": "https://cloudstick.invalid",
                },
            )

    def test_different_hostname_rejected(self):
        with self.assertRaises(
            TailscaleActivationBlocked
        ):
            require_matching_installed_origin(
                self.ORIGIN,
                {
                    "state": "LOCAL_COMMISSIONED",
                    "origin": "https://other.example.ts.net",
                },
            )

    def test_incomplete_installation_rejected(self):
        with self.assertRaises(
            TailscaleActivationBlocked
        ):
            require_matching_installed_origin(
                self.ORIGIN,
                {
                    "state": "PREPARED",
                    "origin": self.ORIGIN,
                },
            )

    def test_missing_origin_rejected(self):
        with self.assertRaises(
            TailscaleActivationBlocked
        ):
            require_matching_installed_origin(
                self.ORIGIN,
                {"state": "LOCAL_COMMISSIONED"},
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
