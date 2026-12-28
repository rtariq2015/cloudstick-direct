import json
import unittest
from datetime import UTC, datetime

from status_report import snapshot


class SnapshotTests(unittest.TestCase):
    def setUp(self):
        self.record = {
            "status": "DIAGNOSTICS_COMPLETE", "website_http": 401, "health_http": 503,
            "readonly_usb": None, "public_origin": "private-placeholder",
            "system": {"services": {
                "cloudstick-direct-ui.service": "active", "cloudstick-guardian.timer": "active",
                "cloudstick-filen-usb.service": "active", "tailscaled.service": "unknown"}},
        }
        self.stamp = datetime(2026, 12, 23, tzinfo=UTC)

    def test_independent_observations(self):
        data = snapshot(self.record, self.stamp, same_boot=True, monitor_active=True, port="ejected")
        self.assertNotIn("private-placeholder", json.dumps(data))
        fields = data["fields"]
        self.assertEqual(fields["health_http"]["value"], 503)
        self.assertEqual(fields["usb_last_event"]["value"], "ejected")
        self.assertIsNone(fields["read_only_mount"]["value"])
        self.assertIsNone(fields["tailscale_service"]["value"])
        self.assertEqual(fields["filen_service"]["value"], "active")
        self.assertEqual(fields["filen_verified"]["reason"], "comparison-required")

    def test_uncertain_boot_discards_readings(self):
        result = snapshot(self.record, self.stamp, same_boot=None, monitor_active=True, port="configured")
        for field in result["fields"].values():
            self.assertIsNone(field["value"])
            self.assertEqual(field["reason"], "boot-unconfirmed")

    def test_stale_or_unrecognised_port(self):
        for active, port in [(False, "detached"), (None, "recovered"), (True, "foreign")]:
            data = snapshot(self.record, self.stamp, same_boot=True, monitor_active=active, port=port)
            self.assertIsNone(data["fields"]["usb_last_event"]["value"])

    def test_missing_time_or_status(self):
        for report, time in [(self.record, self.stamp.replace(tzinfo=None)), ({}, self.stamp)]:
            with self.assertRaises(ValueError):
                snapshot(report, time, same_boot=True, monitor_active=True)

    def test_reboot_clears_a_previously_successful_observation(self):
        self.record.update(health_http=200, readonly_usb=True)
        first = snapshot(self.record, self.stamp, same_boot=True, monitor_active=True, port="recovered")
        after = snapshot(self.record, self.stamp, same_boot=False, monitor_active=True, port="recovered")
        self.assertIs(first["fields"]["read_only_mount"]["value"], True)
        self.assertTrue(all(field["value"] is None for field in after["fields"].values()))

    def test_service_failure_and_unknown_are_distinct(self):
        self.record["system"]["services"].update({
            "cloudstick-direct-ui.service": "failed", "cloudstick-filen-usb.service": "not-installed",
            "cloudstick-guardian.timer": "unknown",
        })
        result = snapshot(self.record, self.stamp, same_boot=True, monitor_active=False)
        fields = result["fields"]
        self.assertEqual(fields["website"]["value"], "failed")
        self.assertEqual(fields["filen_service"]["value"], "not-installed")
        self.assertEqual(fields["guardian"]["reason"], "service-unconfirmed")
        self.assertIsNone(fields["filen_verified"]["value"])
