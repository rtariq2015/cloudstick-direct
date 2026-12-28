import subprocess
import unittest
from unittest.mock import call, patch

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
            report = discovery.discover_avahi()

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
            report = discovery.discover_avahi()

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
            report = discovery.discover_avahi()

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
            report = discovery.discover_avahi()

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


class TestReadOnlyDiscovery(unittest.TestCase):
    def test_local_candidates_are_on_the_single_connected_private_network(self):
        link = {"ifname": "wlan0", "flags": ["UP"], "addr_info": [
            {"local": "192.168.40.5", "family": "inet", "scope": "global", "prefixlen": 24},
        ]}
        records = [
            {"dst": dst, "state": state, "dev": dev, "lladdr": "00:00:5e:00:53:01"}
            for dst, state, dev in (
                ("192.168.40.11", ["STALE"], "wlan0"),
                ("192.168.40.12", ["FAILED"], "wlan0"),
                ("192.168.40.13", ["REACHABLE"], "eth0"),
                ("192.168.40.255", ["REACHABLE"], "wlan0"),
                ("192.168.41.11", ["REACHABLE"], "wlan0"),
                ("100.64.0.1", ["REACHABLE"], "wlan0"),
            )
        ]
        with patch.object(discovery, "advertised", return_value=[]), patch.object(discovery, "local_interface", return_value="wlan0"), \
             patch.object(discovery, "read_json", side_effect=[[], [link], records]) as command:
            report = discovery.discover()
        self.assertEqual(report, {"status": "COMPLETED", "interface": "wlan0", "service_search": True, "candidates": [
            discovery.Candidate("192.168.40.11", "192.168.40.11", 22, source="neighbor"),
        ]})
        self.assertEqual(command.mock_calls, [
            call(discovery.IP, "-j", "-4", "route", "show", "default"),
            call(discovery.IP, "-j", "-4", "address", "show", "dev", "wlan0"),
            call(discovery.IP, "-j", "-4", "neigh", "show", "dev", "wlan0"),
        ])

    def test_no_suitable_link_does_not_read_other_networks(self):
        with patch.object(discovery, "local_interface", return_value=None), \
             patch.object(discovery, "read_json", return_value=[]) as command:
            self.assertEqual(discovery.discover()["status"], "DISCOVERY_NO_LOCAL_LINK")
        command.assert_called_once_with(discovery.IP, "-j", "-4", "route", "show", "default")

    def test_tailscale_only_returns_local_daemon_peers_as_untrusted_ipv4(self):
        status = {"BackendState": "Running", "Self": {"TailscaleIPs": ["100.64.0.1"]}, "Peer": {
            "remote": {"DNSName": "test.example.ts.net.", "TailscaleIPs": ["fd7a:115c:a1e0::10", "100.64.0.12"]},
            "bad": {"TailscaleIPs": ["192.168.40.5", "8.8.8.8"]},
        }}
        with patch.object(discovery, "read_json", return_value=status) as command:
            report = discovery.discover_tailscale()
        command.assert_called_once_with(discovery.TAILSCALE, "status", "--json")
        self.assertEqual(report["candidates"], [
            discovery.Candidate("test.example.ts.net", "100.64.0.12", 22, source="tailscale"),
        ])
        self.assertEqual(discovery.select_candidate(report["candidates"][0]).host, "100.64.0.12")

    def test_discovery_failures_are_distinct(self):
        self.assertEqual(discovery.tailscale_candidates({"BackendState": "NeedsLogin"})["status"],
                         "DISCOVERY_TAILSCALE_SIGN_IN")
        for error, status in [
            (FileNotFoundError(), "DISCOVERY_TAILSCALE_MISSING"),
            (OSError(), "DISCOVERY_TAILSCALE_UNAVAILABLE"),
            (subprocess.TimeoutExpired("tailscale", 3), "DISCOVERY_TIMEOUT"),
            (ValueError(), "INVALID_DISCOVERY_RESPONSE"),
        ]:
            with self.subTest(status=status), patch.object(discovery, "read_json", side_effect=error):
                self.assertEqual(discovery.discover_tailscale(), {"status": status, "candidates": []})


if __name__ == "__main__":
    unittest.main(verbosity=2)
