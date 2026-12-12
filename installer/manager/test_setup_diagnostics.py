import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import setup_diagnostics as diagnostics
import test_system_monitor


def fixture():
    return dict(system=test_system_monitor.fixture(), website_http=401, health_http=200,
                readonly_usb=True, tailscale='connected', installer_version='0.6.0+candidate6')


class DiagnosticTests(unittest.TestCase):
    def test_success_does_not_claim_functional_backup_or_full_installation(self):
        report = diagnostics.validate_report(fixture())
        rows = diagnostics.rows(report)
        self.assertEqual([r['state'] for r in rows].count('healthy'), 5)
        self.assertEqual([r['state'] for r in rows].count('not-tested'), 4)
        self.assertFalse(report['changes_performed'])

    def test_missing_and_failed_are_distinct(self):
        data = fixture()
        data.update(website_http=200, health_http=None, readonly_usb=None, tailscale='logged-out')
        rows = diagnostics.rows(diagnostics.validate_report(data))
        self.assertEqual([r['state'] for r in rows[:4]], ['failed', 'unavailable', 'unavailable', 'failed'])

    def test_remote_strings_and_invalid_types_cannot_enter_support_export(self):
        for key, value in [('website_http', True), ('readonly_usb', 1), ('tailscale', 'secret@example.invalid'),
                           ('installer_version', 'password=secret'), ('extra_credentials', 'secret')]:
            data = fixture()
            data[key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                diagnostics.validate_report(data)

    def test_export_uses_allowlist_and_private_exclusive_file(self):
        data = diagnostics.validate_report(fixture())
        data.update(host='private.invalid', token='DO-NOT-EXPORT', raw_logs='confidential')
        with tempfile.TemporaryDirectory() as directory:
            path = diagnostics.export_report(Path(directory), data, '2026-12-12 13:00:00 UTC')
            text = path.read_text()
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            for forbidden in ('DO-NOT-EXPORT', 'confidential', 'private.invalid'):
                self.assertNotIn(forbidden, text)
            document = json.loads(text)
            self.assertEqual(document['units']['storage_total'], 'bytes')
            self.assertEqual(document['received_at_utc'], '2026-12-12 13:00:00 UTC')

    def test_unsafe_export_directory_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            os.chmod(directory, 0o755)
            with self.assertRaises(ValueError):
                diagnostics.export_report(Path(directory), diagnostics.validate_report(fixture()), '2026-12-12 13:00:00 UTC')

    def test_probe_uses_existing_strict_host_transport_without_running_here(self):
        with patch.object(diagnostics.system_monitor, 'inspect_fixed_probe', return_value={'status':'CONNECTION_TIMEOUT'}) as run:
            self.assertEqual(diagnostics.inspect_remote('device', 'pinned-hosts'), {'status':'CONNECTION_TIMEOUT'})
        self.assertIs(run.call_args.args[2], diagnostics.PROBE)
        self.assertIs(run.call_args.args[3], diagnostics.validate_report)
        compile(diagnostics.PROBE, '<diagnostic-probe>', 'exec')


if __name__ == '__main__':
    unittest.main()
