"""Crash and review checks using the extracted repair adapter without its listener."""
import json
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import verify_repairs as fixture

CORE = os.environ.get('CLOUDSTICK_TEST_CORE_TREE')


@unittest.skipUnless(CORE, 'Extract a verified fresh-card package and set CLOUDSTICK_TEST_CORE_TREE')
class RepairRecovery(unittest.TestCase):
    def setUp(self):
        payload = Path(CORE) / 'payload'
        for name in ('ADAPTER', 'SERVICE'):
            relative = getattr(fixture, name).relative_to('/')
            self.enterContext(patch.object(fixture, name, payload / relative))
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.record = self.root / 'job.json'
        self.runner = Mock(return_value=SimpleNamespace(returncode=0))
        self.connect(100)

    def connect(self, now):
        self.app, self.access = fixture.adapter(self.root, now, self.runner)
        self.session = self.access['session']
        self.action = {'action': 'restart', 'session': self.session, 'service': 'website'}

    def request(self):
        return self.app.request(self.action)

    def review(self, job):
        return self.app.request({'action': 'review', 'session': self.session, 'job': job})[0]

    def claim(self):
        status, _, job = self.request()
        self.assertEqual(status, 202)
        self.assertEqual(self.app.load_job(), job)
        return job

    def test_write_failure_stops_before_dispatch(self):
        with patch.object(Path, 'replace', side_effect=OSError), self.assertRaises(OSError):
            self.request()
        self.assertFalse(self.record.exists())
        self.runner.assert_not_called()

    def test_directory_sync_failure_leaves_claim(self):
        with patch.object(os, 'fsync', side_effect=[None, OSError()]), self.assertRaises(OSError):
            self.request()
        self.connect(300)
        self.assertEqual(self.request()[0], 409)
        self.assertEqual(self.app.load_job()['state'], 'pending')
        self.runner.assert_not_called()

    def test_outcome_write_failure_cannot_unlock_next_job(self):
        job = self.claim()
        with patch.object(Path, 'replace', side_effect=OSError):
            self.app.run_repair(job)
        count = self.runner.call_count
        self.assertGreater(count, 0)
        self.connect(231)
        self.assertEqual(self.request()[0], 409)
        self.assertEqual(self.review(job['id']), 200)
        self.assertEqual(self.review(job['id']), 409)
        self.assertEqual(self.runner.call_count, count)

    def test_timeout_is_unknown_until_explicit_review(self):
        self.runner.side_effect = fixture.subprocess.TimeoutExpired('fixture', 1)
        job = self.claim()
        self.app.run_repair(job)
        self.connect(190)
        self.assertEqual(self.app.load_job()['state'], 'unknown')
        self.assertEqual(self.access['recovery']['job'], job['id'])
        self.assertEqual(self.review('stale'), 409)
        self.assertEqual(self.request()[0], 409)
        self.assertEqual(self.review(job['id']), 200)
        self.assertNotEqual(self.claim()['id'], job['id'])
        self.assertEqual(self.review(job['id']), 409)
        self.runner.assert_called_once()

    def test_in_progress_cannot_be_cleared(self):
        job = self.claim()
        worker = SimpleNamespace(is_alive=lambda: True)
        with patch.dict(self.app.request.__globals__, {'active_job': worker}):
            self.assertEqual(self.review(job['id']), 409)
            self.assertEqual(self.request()[0], 429)
            status, result, _ = self.app.request({'action': 'status', 'job': job['id'], 'session': self.session})
            self.assertEqual((status, result['state']), (200, 'pending'))
            self.assertNotIn('recovery', result)
        self.assertEqual(self.app.load_job(), job)
        self.runner.assert_not_called()

    def test_review_requires_current_session(self):
        job = self.claim()
        self.app.request({'action': 'lock', 'session': self.session})
        self.assertEqual(self.review(job['id']), 401)
        self.connect(150)
        with patch.object(self.app.time, 'monotonic', return_value=451):
            self.assertEqual(self.review(job['id']), 401)
        self.assertEqual(self.app.load_job(), job)
        self.runner.assert_not_called()

    def test_damaged_record_preserved(self):
        for data in (b'{', b'{}', b'[]', b'{"state":"reviewed"}'):
            self.record.write_bytes(data)
            with self.assertRaises(ValueError):
                self.request()
            self.assertEqual(self.record.read_bytes(), data)
        self.runner.assert_not_called()

    def test_known_result_obeys_same_boot_delay(self):
        job = self.claim()
        self.app.run_repair(job)
        self.assertEqual(self.app.load_job()['state'], 'success')
        self.assertEqual(self.review(job['id']), 409)
        self.assertEqual(self.request()[0], 429)
        self.connect(131)
        self.assertIsNone(self.access['recovery'])
        self.assertNotEqual(self.claim()['id'], job['id'])

    def test_unknown_across_boot_and_clock_reset(self):
        job = self.claim()
        previous = dict(job, boot='previous')
        self.record.write_text(json.dumps(previous))
        self.connect(1)
        self.assertEqual(self.request()[0], 409)
        self.assertEqual(self.review(job['id']), 200)
        self.assertNotEqual(self.claim()['id'], job['id'])
        self.runner.assert_not_called()

    def check(self, **fields):
        return self.app.request(dict(action='check_repair', session=self.session, **fields))

    def test_check_after_lost_response_cannot_run_or_approve(self):
        job = self.claim()
        saved = self.record.read_bytes()
        for fields in ({}, {'job': job['id']}, {'job': 'stale'}):
            code, result, queued = self.check(**fields)
            self.assertEqual(code, 200)
            self.assertIsNone(queued)
            self.assertFalse(result['busy'])
            self.assertEqual(result['recovery']['job'], job['id'])
            self.assertEqual(self.record.read_bytes(), saved)
        self.assertEqual(self.request()[0], 409)
        self.runner.assert_not_called()

    def test_active_operation_is_busy_without_review(self):
        job = self.claim()
        with patch.dict(self.app.request.__globals__, active_job=Mock(is_alive=lambda: True)):
            self.assertEqual(self.check(), (200, {'busy': True, 'recovery': None}, None))
            self.assertEqual(self.review(job['id']), 409)
        self.assertEqual(self.check()[1]['recovery']['job'], job['id'])
        self.runner.assert_not_called()

    def test_status_cannot_identify_an_unrelated_result_as_success(self):
        job = self.claim()
        self.app.run_repair(job)
        count = self.runner.call_count
        self.assertEqual(self.check(job=job['id'])[1]['outcome'], 'success')
        self.assertEqual(self.check(job='different'), (200, {'busy': False, 'recovery': None}, None))
        self.assertNotIn('outcome', self.check()[1])
        self.assertEqual(self.runner.call_count, count)

    def test_status_cannot_extend_or_bypass_a_session(self):
        saved = (self.app.STATE / 'session.json').read_bytes()
        with patch.object(self.app.time, 'monotonic', return_value=399):
            self.assertEqual(self.check()[0], 200)
        self.assertEqual(saved, (self.app.STATE / 'session.json').read_bytes())
        with patch.object(self.app.time, 'monotonic', return_value=401):
            self.assertEqual(self.check()[0], 401)
        self.assertEqual(self.app.request({'action': 'check_repair'})[0], 401)
        self.runner.assert_not_called()
