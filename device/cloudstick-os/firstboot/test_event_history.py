"""Isolated, synthetic history. No saved grants, real logs or network."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import cloudstick_mcp as mcp
import event_history as history
import maintenance


class Events(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(Path, 'home', return_value=self.root))
        self.file = self.root / '.cloudstick-events/history.json'
        self.enterContext(patch.object(mcp, 'capture', side_effect=OSError))

    def test_setup_failures_replace_old_success_without_logging_input(self):
        import setup_progress
        for step in setup_progress.MESSAGES:
            self.assertEqual(history.filtered({'setup': step}), {'setup': step})
        for step in ('ready', 'ssh-unconfirmed', 'interrupted-packages', 'untrusted detail'):
            self.assertTrue(history.observe({'setup': step}))
        self.assertEqual(json.loads(self.file.read_text())[-1][2], 'check')
        self.assertNotIn('untrusted detail', self.file.read_text())

    def test_home_check_metadata_is_limited_to_revision_and_fixed_states(self):
        self.assertTrue(history.record({'maintenance': 'home_held', 'home_revision': '2', 'home_outcome': 'restored'}))
        saved = self.file.read_bytes()
        for bad in ('private', '00', '-1', '1.0', '2147483648', '1' * 4096, 3, True):
            self.assertFalse(history.record({'home_revision': bad}))
        self.assertFalse(history.record({'home_outcome': 'other'}))
        self.assertEqual(saved, self.file.read_bytes())

    def test_paired_summary_reports_conflict_and_safe_eject(self):
        grant = {'enabled': True, 'digest': 'fixture'}
        with (patch.object(maintenance.state, 'grant', return_value=grant),
              patch.object(history, 'update_events', return_value=[])):
            session = mcp.Session(grant)
            verified = 'Last transfer verified'
            conflict = 'Check Filen conflict'
            for state in (verified, conflict, verified, 'Waiting for safe eject'):
                for _ in range(2):
                    history.observe({'activity': state, 'path': 'private-file'})
                summary = session.call({'name': maintenance.SUMMARY})['result']['structuredContent']
                self.assertEqual(summary['last_observed_changes']['activity']['state'], state)
                self.assertNotIn('private-file', str(summary))
            self.assertEqual([row[2] for row in summary['recent_problems']], [conflict])
            self.assertEqual(len(history.recent()['events']), 4)

    def test_changes(self):
        for _ in range(3):
            history.observe({'wifi': 'Connected', 'guardian': 'Running', 'address': 'sensitive', 'activity': 'Retry scheduled'})
        history.observe({'wifi': 'Disconnected', 'activity': 'private-name'})
        events = history.recent()['events']
        self.assertEqual(len(events), 4)
        self.assertEqual(events[-1]['state'], 'Disconnected')
        self.assertIn('guardian_timer', self.file.read_text())
        for secret in ('sensitive', 'private-name'):
            self.assertNotIn(secret, self.file.read_text())
        self.assertEqual(self.file.stat().st_mode & 0o777, 0o600)

    def test_reject_and_preserve_corruption(self):
        self.assertFalse(history.record({'update': 'secret'}))
        self.assertFalse(self.file.exists())
        history.record({'home_update': 'queued'})
        self.file.write_text('[[1,"activity","secret"]]')
        self.assertEqual(history.recent()['events'], [])
        self.assertFalse(history.record({'desktop': 'opened'}))
        self.assertIn('secret', self.file.read_text())

    def test_link_and_disk_failure(self):
        history.record({'home_update': 'queued'})
        before = self.file.read_bytes()
        with patch.object(history.os, 'replace', side_effect=OSError):
            self.assertFalse(history.record({'home_update': 'installed'}))
        self.assertEqual(self.file.read_bytes(), before)
        other = self.root / 'other'
        self.file.rename(other)
        self.file.symlink_to(other)
        self.assertEqual(history.recent()['history'], 'unavailable')
        self.assertFalse(history.record({'desktop': 'opened'}))
        self.assertEqual(other.read_bytes(), before)

    def test_rotation(self):
        with patch.object(history, 'LIMIT', 25):
            for _ in range(28):
                self.assertTrue(history.record({'desktop': 'opened'}))
        self.assertEqual(len(json.loads(self.file.read_text())), 25)
        self.assertEqual(len(history.recent()['events']), 24)

    def test_paired_only(self):
        params = {'name': maintenance.HISTORY}
        self.assertEqual(mcp.Session().call(params), mcp.INVALID)
        grant = {'enabled': True, 'digest': 'fixture'}
        session = mcp.Session(grant)
        self.assertEqual(session.call(dict(params, arguments={'path': '/'})), mcp.INVALID)
        history.record({'upgrade': 'recovered'})
        with patch.object(maintenance.state, 'grant', return_value=grant):
            result = session.call(params)['result']
            self.assertEqual(result['structuredContent']['events'][0]['state'], 'recovered')
        with patch.object(maintenance.state, 'grant', return_value=None):
            self.assertTrue(session.call(params)['result']['isError'])

    def test_collector_heartbeat_and_summary(self):
        with patch.object(history, 'update_events', return_value=[]), patch.object(history.time, 'time') as now:
            now.return_value = 100
            history.record({'collector': 'Checked', 'guardian_run': 'Failed'})
            now.return_value = 110
            history.record({'collector': 'Checked', 'guardian_run': 'Passed'})
            self.assertEqual(len(history.recent()['events']), 3)
            now.return_value = 1500
            self.assertFalse(history.summary()['collector_seen_within_20_minutes'])
            history.record({'collector': 'Checked'})
            summary = history.summary()
            self.assertTrue(summary['collector_seen_within_20_minutes'])
            self.assertEqual(summary['recent_problems'], [[100, 'guardian_run', 'Failed']])
            self.assertEqual(summary['last_observed_changes']['guardian_run']['state'], 'Passed')

    def test_history_preserves_legacy_states_without_claiming_success(self):
        import diagnostic_agent as agent
        self.assertEqual(agent.guardian('Passed'), 'Passed')
        for warning in agent.dashboard.readings.WARNINGS.values():
            self.assertEqual(agent.guardian(warning), 'Failed')
        for unknown in ('Run finished', 'No recent report', 'private detail', None):
            self.assertEqual(agent.guardian(unknown), 'Unknown')

    def test_quiet_collector_does_not_evict_incident(self):
        with patch.object(history.time, 'time') as now:
            now.return_value = 100
            self.assertTrue(history.record({'guardian_run': 'Failed', 'collector': 'Unavailable'}))
            for i in range(1, 520):
                now.return_value += 901
                self.assertTrue(history.record({'collector': 'Checked'}))
            rows = history.recent()['events']
            self.assertEqual([row['state'] for row in rows], ['Failed', 'Unavailable', 'Checked', 'Checked'])
            self.assertEqual(rows[-1]['time'], now.return_value)
            summary = history.summary()
            self.assertEqual(summary['last_observed_changes']['collector']['changed_at'], 1001)
            self.assertTrue(summary['collector_seen_within_20_minutes'])

    def test_long_outage_keeps_its_original_start(self):
        with patch.object(history.time, 'time') as now:
            for stamp, state in [(100, 'Checked'), (200, 'Unavailable'),
                                 (1300, 'Unavailable'), (2400, 'Unavailable')]:
                now.return_value = stamp
                self.assertTrue(history.record({'collector': state}))
            self.assertEqual(history.summary()['last_observed_changes']['collector']['changed_at'], 200)
            now.return_value = 2450
            history.record({'collector': 'Checked'})
            self.assertEqual([row['time'] for row in history.recent()['events']], [100, 200, 2400, 2450])

    def test_collector_filters_credentials(self):
        import diagnostic_agent as agent
        with patch.object(agent.dashboard, 'measure', return_value={'wifi': 'Disconnected', 'address': 'secret',
                                                                   'queue': 'patient-data'}), \
                patch.object(agent, 'guardian', return_value='Passed'):
            self.assertTrue(agent.collect())
        self.assertNotIn('secret', self.file.read_text())
        self.assertNotIn('patient-data', self.file.read_text())
        self.assertIn('Disconnected', self.file.read_text())

    def test_denied_summary(self):
        self.assertEqual(mcp.Session().call({'name': maintenance.SUMMARY}), mcp.INVALID)
        with patch.object(maintenance.state, 'grant', return_value=None):
            self.assertTrue(mcp.Session({'enabled': True, 'digest': 'x'}).call(
                {'name': maintenance.SUMMARY})['result']['isError'])

    def test_revocation_during_summary(self):
        grant = {'enabled': True, 'digest': 'fixture'}
        with (patch.object(maintenance.state, 'grant', side_effect=[grant, None]),
              patch.object(history, 'summary', return_value={'state': 'withheld'}) as summarize):
            result = mcp.Session(grant).call({'name': maintenance.SUMMARY})['result']
            summarize.assert_called_once()
            self.assertTrue(result['isError'])
            self.assertNotIn('withheld', str(result))

    def test_summary_refuses_paths_and_limits_update_output(self):
        grant = {'enabled': True, 'digest': 'fixture'}
        with (patch.object(maintenance.state, 'grant', return_value=grant),
              patch.object(history, 'update_events', return_value=[[n, 'confirmed'] for n in range(1, 129)])):
            session = mcp.Session(grant)
            args = {'name': maintenance.SUMMARY}
            self.assertEqual(session.call(dict(args, arguments={'path': '/'})), mcp.INVALID)
            result = session.call(args)['result']['structuredContent']
            self.assertEqual(len(result['device_update_history']), 12)
            self.assertEqual(result['device_update_history'][-1], [128, 'confirmed'])
