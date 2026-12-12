import subprocess
import unittest
from unittest.mock import patch

import discovery


FIXTURE = (
    "=;wlan0;IPv4;CloudStick-Test;"
    "_ssh._tcp;local;cloudstick-test.local;"
    "192.168.1.100;22;\n"
)


class TestDiscovery(unittest.TestCase):

    def test_candidate_found(self):
        results = discovery.parse_discovery(
            FIXTURE
        )

        self.assertEqual(len(results), 1)
        self.assertEqual(
            results[0].hostname,
            "cloudstick-test.local",
        )

    def test_candidate_not_verified(self):
        result = discovery.parse_discovery(
            FIXTURE
        )[0]

        self.assertFalse(result.verified)

    def test_duplicate_removed(self):
        results = discovery.parse_discovery(
            FIXTURE * 3
        )

        self.assertEqual(len(results), 1)

    def test_other_service_ignored(self):
        results = discovery.parse_discovery(
            FIXTURE.replace(
                "_ssh._tcp", "_http._tcp"
            )
        )

        self.assertEqual(results, [])

    def test_invalid_hostname_rejected(self):
        results = discovery.parse_discovery(
            FIXTURE.replace(
                "cloudstick-test.local",
                "bad;hostname.local",
            )
        )

        self.assertEqual(results, [])

    def test_invalid_address_rejected(self):
        for address in (
            "127.0.0.1",
            "0.0.0.0",
            "224.0.0.1",
            "8.8.8.8",
            "not-an-ip",
        ):
            with self.subTest(address=address):
                results = discovery.parse_discovery(
                    FIXTURE.replace(
                        "192.168.1.100",
                        address,
                    )
                )

                self.assertEqual(results, [])

    def test_invalid_port_rejected(self):
        for port in ("0", "65536", "-1"):
            with self.subTest(port=port):
                results = discovery.parse_discovery(
                    FIXTURE.replace(
                        ";22;", f";{port};"
                    )
                )

                self.assertEqual(results, [])

    def test_oversized_output_rejected(self):
        with self.assertRaises(ValueError):
            discovery.parse_discovery(
                "x" * (
                    discovery.MAX_OUTPUT + 1
                )
            )

    def test_missing_avahi(self):
        with patch.object(
            discovery.subprocess,
            "run",
            side_effect=FileNotFoundError,
        ):
            report = discovery.discover()

        self.assertEqual(
            report["status"],
            "DISCOVERY_TOOL_MISSING",
        )

    def test_timeout(self):
        with patch.object(
            discovery.subprocess,
            "run",
            side_effect=subprocess.TimeoutExpired(
                "avahi-browse", 15
            ),
        ):
            report = discovery.discover()

        self.assertEqual(
            report["status"],
            "DISCOVERY_TIMEOUT",
        )

    def test_discovery_success(self):
        result = subprocess.CompletedProcess(
            ["avahi-browse"],
            0,
            FIXTURE,
            "",
        )

        with patch.object(
            discovery.subprocess,
            "run",
            return_value=result,
        ) as run:
            report = discovery.discover()

        self.assertEqual(
            report["status"], "COMPLETED"
        )

        self.assertEqual(
            len(report["candidates"]), 1
        )

        self.assertFalse(
            run.call_args.kwargs["shell"]
        )

    def test_discovery_failure(self):
        result = subprocess.CompletedProcess(
            ["avahi-browse"], 1, "", "error"
        )

        with patch.object(
            discovery.subprocess,
            "run",
            return_value=result,
        ):
            report = discovery.discover()

        self.assertEqual(
            report["status"],
            "DISCOVERY_UNAVAILABLE",
        )

    def test_manual_selection(self):
        candidate = discovery.parse_discovery(
            FIXTURE
        )[0]

        device = discovery.select_candidate(
            candidate
        )

        self.assertEqual(
            device.host,
            "cloudstick-test.local",
        )
        self.assertEqual(device.username, "pi")
        self.assertFalse(candidate.verified)

    def test_candidate_limit(self):
        output = "".join(
            FIXTURE.replace(
                "cloudstick-test.local",
                f"cloudstick-{i}.local",
            )
            for i in range(
                discovery.MAX_CANDIDATES + 1
            )
        )

        with self.assertRaises(ValueError):
            discovery.parse_discovery(output)


if __name__ == "__main__":
    unittest.main(verbosity=2)
