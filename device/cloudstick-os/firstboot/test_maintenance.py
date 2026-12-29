"""Offline consent and adapter tests for the paired HTTPS endpoint."""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import cloudstick_link as link
import cloudstick_mcp as mcp
import home_updates
import link_state as state
import maintenance as jobs
import recovery_tools

SITE, WIFI, UPDATE = jobs.ACTIONS


class Maintenance(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        for key, path in [('ROOT', root), ('STATE', root / 'grant.json'),
                          ('KEY', root / 'key'), ('CERT', root / 'cert')]:
            self.enterContext(patch.object(state, key, path))
        self.enterContext(patch.object(state, 'active', return_value=True))
        self.enterContext(patch.object(home_updates, 'TRUST', root / 'publisher'))
        self.enterContext(patch.object(home_updates, 'STATE', root / 'state'))
        self.enterContext(patch.object(sys, 'path', [str(Path(__file__).resolve().parents[1]), *sys.path]))
        self.grant = {'generation': 'test', 'enabled': True, 'digest': 'test'}
        link.save(state.STATE, self.grant)

    def pending(self, action=SITE):
        result = jobs.request(self.grant, action)
        self.assertEqual(result['status'], 'pending')
        return jobs.current(self.grant)

    def test_busy_save_keeps_access_until_explicit_retry(self):
        item = self.pending()
        with patch.object(state, 'ACCESS_WAIT', .02), state.lock('state.lock'):
            with self.assertRaises(TimeoutError):
                state.change(self.grant, enabled=False)
            with self.assertRaises(TimeoutError):
                state.revoke(self.grant)
            with self.assertRaises(BlockingIOError):
                state.change(self.grant, enabled=True)
        self.assertEqual(state.grant(), self.grant)
        self.assertEqual(jobs.current(self.grant), item)
        state.revoke(self.grant)
        self.assertIsNone(state.grant())

    def test_recheck_pairing_after_save(self):
        replacement = dict(self.grant, generation='new')
        for operation in (lambda: state.change(self.grant, enabled=False),
                          lambda: state.revoke(self.grant)):
            link.save(state.STATE, self.grant)
            with (state.ROOT / 'state.lock').open('a') as held:
                state.fcntl.flock(held, state.fcntl.LOCK_EX)

                def finish_save(delay):
                    link.save(state.STATE, replacement)
                    held.close()

                with patch.object(state.time, 'sleep', side_effect=finish_save) as retry:
                    with self.assertRaises(ValueError):
                        operation()
                    retry.assert_called_once()
            self.assertEqual(state.grant(), replacement)

    def test_direct_only(self):
        self.assertEqual(len(mcp.describe()), 2)
        self.assertEqual(mcp.Session().call({'name': SITE}), mcp.INVALID)
        for tool in mcp.describe(self.grant):
            self.assertEqual(tool['annotations']['readOnlyHint'], tool['name'] not in jobs.ACTIONS)

    def test_no_parameters(self):
        session = mcp.Session(self.grant)
        for name in jobs.DESCRIPTIONS:
            self.assertEqual(session.call({'name': name, 'arguments': {'unit': 'other'}}), mcp.INVALID)
        self.assertIsNone(jobs.current(self.grant))

    def test_decline(self):
        with patch.object(jobs, 'perform') as run:
            item = self.pending()
            self.assertEqual(jobs.request(self.grant, WIFI)['status'], 'busy')
            jobs.decide(self.grant, item, False)
            run.assert_not_called()
        self.assertEqual(jobs.request(self.grant, jobs.STATUS)['status'], 'declined')

    def test_once_only(self):
        item = self.pending()
        with patch.object(jobs, 'perform', return_value='website_active') as run:
            jobs.decide(self.grant, item, True)
            with self.assertRaises(ValueError):
                jobs.decide(self.grant, item, True)
            run.assert_called_once_with(SITE)
        result = jobs.request(self.grant, jobs.STATUS)
        self.assertEqual(result, {k: item[k] for k in ('request_id', 'action')} | {'status': 'website_active'})

    def test_expiry(self):
        item = self.pending()
        with patch.object(state, 'expired', return_value=True), self.assertRaises(ValueError):
            jobs.decide(self.grant, item, True)

    def test_pause_resume(self):
        item = self.pending()
        paused = state.change(self.grant, enabled=False)
        resumed = state.change(paused, enabled=True)
        self.assertIsNone(jobs.current(resumed))
        with self.assertRaises(ValueError):
            jobs.decide(self.grant, item, True)

    def test_revoke(self):
        item = self.pending()
        state.revoke(self.grant)
        self.assertIsNone(jobs.current(self.grant))
        with self.assertRaises(ValueError):
            jobs.decide(self.grant, item, True)

    def test_stale_prompt(self):
        item = self.pending()
        with self.assertRaises(ValueError):
            jobs.decide(self.grant, dict(item, action=WIFI), True)

    def test_lost_result_needs_matching_local_review(self):
        self.pending(UPDATE)
        request = jobs.current(self.grant)
        with patch.object(jobs, 'perform', side_effect=SystemExit) as run, self.assertRaises(SystemExit):
            jobs.decide(self.grant, request, True)
        path = state.ROOT / 'maintenance.json'
        saved = path.read_bytes()
        abandoned = jobs.current(self.grant)
        self.assertEqual(abandoned['status'], 'interrupted')
        self.assertEqual(jobs.request(self.grant, jobs.STATUS)['status'], 'interrupted')
        with patch.object(jobs.time, 'monotonic', return_value=request['created'] + 86400):
            self.assertEqual(jobs.request(self.grant, SITE), {'status': 'busy'})
            with self.assertRaises(ValueError):
                jobs.acknowledge(self.grant, dict(abandoned, request_id='other'))
            with patch.object(state, 'active', return_value=False), self.assertRaises(ValueError):
                jobs.acknowledge(self.grant, abandoned)
            with self.assertRaises(ValueError):
                jobs.decide(self.grant, request, True)
            self.assertEqual(path.read_bytes(), saved)
            jobs.acknowledge(self.grant, abandoned)
            self.assertEqual(jobs.current(self.grant)['status'], 'unconfirmed')
            with self.assertRaises(ValueError):
                jobs.acknowledge(self.grant, abandoned)
            self.assertEqual(self.pending()['status'], 'pending')
        run.assert_called_once_with(UPDATE)

    def test_running_action_cannot_be_cleared(self):
        item = self.pending()
        def live(action):
            self.assertEqual(jobs.current(self.grant)['status'], 'running')
            self.assertEqual(jobs.request(self.grant, jobs.STATUS)['status'], 'running')
            with self.assertRaises(BlockingIOError):
                jobs.acknowledge(self.grant, dict(item, status='interrupted'))
            return 'website_active'
        with patch.object(jobs, 'perform', side_effect=live):
            jobs.decide(self.grant, item, True)
        self.assertEqual(jobs.current(self.grant)['status'], 'website_active')

    def test_unknown_survives_two_restarts_until_matching_review(self):
        with patch.object(jobs, 'boot', return_value='first') as boot, \
                patch.object(jobs.time, 'monotonic', return_value=1000000) as clock, \
                patch.object(jobs, 'perform', side_effect=SystemExit) as execute:
            first = self.pending()
            with self.assertRaises(SystemExit):
                jobs.decide(self.grant, first, True)
            record = state.ROOT / 'maintenance.json'
            original = record.read_bytes()
            previous = jobs.current(self.grant)
            for name in ('second', 'third'):
                boot.return_value = name
                clock.return_value = 3
                self.assertEqual(jobs.request(self.grant, jobs.STATUS)['status'], 'interrupted')
                with self.assertRaises(ValueError):
                    jobs.acknowledge(self.grant, previous)
                self.assertEqual(jobs.request(self.grant, UPDATE), {'status': 'busy'})
                previous = jobs.current(self.grant)
                self.assertEqual(previous['request_id'], first['request_id'])
                self.assertEqual(record.read_bytes(), original)
            with patch.object(jobs, 'save', side_effect=OSError), self.assertRaises(OSError):
                jobs.acknowledge(self.grant, previous)
            self.assertEqual(jobs.request(self.grant, SITE), {'status': 'busy'})
            jobs.acknowledge(self.grant, previous)
            self.assertEqual(jobs.current(self.grant)['status'], 'unconfirmed')
            self.assertNotEqual(self.pending(UPDATE)['request_id'], first['request_id'])
            with self.assertRaises(ValueError):
                jobs.acknowledge(self.grant, previous)
            execute.assert_called_once_with(SITE)

    def test_restart_expires_unused_approval(self):
        old = self.pending()
        with patch.object(jobs, 'boot', return_value='next'), patch.object(jobs, 'perform') as run:
            with self.assertRaises(ValueError):
                jobs.decide(self.grant, old, True)
            self.assertEqual(jobs.request(self.grant, jobs.STATUS), {'status': 'idle'})
            self.assertNotEqual(self.pending()['request_id'], old['request_id'])
            run.assert_not_called()

    def test_new_pair_cannot_acknowledge_another_pairs_interruption(self):
        first = self.pending()
        with patch.object(jobs, 'perform', side_effect=SystemExit), self.assertRaises(SystemExit):
            jobs.decide(self.grant, first, True)
        with patch.object(jobs, 'boot', return_value='next'):
            review = jobs.current(self.grant)
            other = dict(self.grant, generation='replacement')
            link.save(state.STATE, other)
            for grant in (self.grant, other):
                with self.assertRaises(ValueError):
                    jobs.acknowledge(grant, review)
            self.assertEqual(jobs.request(other, jobs.STATUS), {'status': 'review_required'})
            self.assertEqual(jobs.request(other, UPDATE), {'status': 'busy'})

    def test_pause_and_revoke_during_claim_keep_local_obligation(self):
        item = self.pending()
        def pause(action):
            paused = state.change(self.grant, enabled=False)
            self.resumed = state.change(paused, enabled=True)
            self.assertEqual(jobs.request(self.resumed, SITE), {'status': 'busy'})
            return 'website_active'
        with patch.object(jobs, 'perform', side_effect=pause) as execute, self.assertRaises(ValueError):
            jobs.decide(self.grant, item, True)
        execute.assert_called_once()
        previous = jobs.current(self.resumed)
        self.assertEqual(previous['request_id'], item['request_id'])
        state.revoke(self.resumed)
        with self.assertRaises(ValueError):
            jobs.acknowledge(None, previous)
        with patch.object(state, 'active', return_value=False):
            jobs.acknowledge(None, jobs.current(None))
        self.assertIsNone(state.grant())
        self.assertEqual(link.read(state.ROOT / 'maintenance.json')['status'], 'unconfirmed')

    def test_paused_review_never_reenables_access(self):
        first = self.pending()
        with patch.object(jobs, 'perform', side_effect=SystemExit), self.assertRaises(SystemExit):
            jobs.decide(self.grant, first, True)
        paused = state.change(self.grant, enabled=False)
        with patch.object(state, 'active', return_value=False):
            jobs.acknowledge(paused, jobs.current(paused))
        self.assertFalse(state.grant()['enabled'])
        with self.assertRaises(ValueError):
            jobs.request(paused, WIFI)


    def test_update_worker_untrusted_result(self):
        for report in ('{}', '["extra"]', '{"status":"home_current"}',
                       '{"status":"home_current","home_revision":true,"home_outcome":"installed"}',
                       '{"status":"home_current","home_revision":1,"home_outcome":"failed"}',
                       '{"status":"home_held","home_revision":1,"home_outcome":"restored","extra":1}'):
            with patch.object(home_updates, 'bounded_process', return_value=report):
                self.assertEqual(home_updates.check_offer(), 'check_unconfirmed')

    def test_abandoned_result_cannot_cross_pairing_or_reboot(self):
        item = self.pending()
        with patch.object(jobs, 'perform', side_effect=SystemExit), self.assertRaises(SystemExit):
            jobs.decide(self.grant, item, True)
        abandoned = jobs.current(self.grant)
        with patch.object(jobs, 'boot', return_value='other'), self.assertRaises(ValueError):
            jobs.acknowledge(self.grant, abandoned)
        state.revoke(self.grant)
        with self.assertRaises(ValueError):
            jobs.acknowledge(self.grant, abandoned)

    def test_write_failure(self):
        item = self.pending()
        with patch.object(jobs, 'perform') as run, patch.object(jobs, 'save', side_effect=OSError):
            with self.assertRaises(OSError):
                jobs.decide(self.grant, item, True)
            run.assert_not_called()

    def test_fixed_service_only(self):
        with patch('readings.service_status', return_value={jobs.WEBSITE: 'active'}), \
                patch.object(jobs.subprocess, 'run') as run:
            self.assertEqual(jobs.perform(SITE), 'website_active')
            self.assertEqual(run.call_args.args[0], ['/usr/bin/systemctl', 'try-restart', jobs.WEBSITE])
            with self.assertRaises(ValueError):
                jobs.perform('restart')
            run.assert_called_once()

    def test_inactive_service(self):
        with patch('readings.service_status', return_value={}), patch.object(jobs.subprocess, 'run') as run:
            self.assertEqual(jobs.perform(SITE), 'restart_skipped')
            run.assert_not_called()

    def test_wifi(self):
        with patch.object(recovery_tools, 'retry_scan', return_value=recovery_tools.SCAN_OK):
            self.assertEqual(jobs.perform(WIFI), 'scan_requested')

    def test_publisher_missing(self):
        with patch.object(home_updates, 'fetch') as fetch:
            self.assertEqual(jobs.perform(UPDATE), 'publisher_unconfigured')
            fetch.assert_not_called()

    def test_signed_offer_only(self):
        home_updates.TRUST.touch()
        with patch.object(home_updates, 'download', return_value='fixture'), \
                patch.object(home_updates, 'verify', return_value={'revision': 1}) as verify, \
                patch.object(home_updates, 'stage') as stage:
            with home_updates.live_home(None):
                self.assertEqual(home_updates.inspect_offer(), 'update_available')
            verify.assert_called_once_with('fixture')
            stage.assert_not_called()

    def test_check_failure(self):
        home_updates.TRUST.touch()
        with patch.object(home_updates, 'bounded_process', side_effect=OSError):
            self.assertEqual(jobs.perform(UPDATE), 'check_unconfirmed')

    def test_diagnostics(self):
        with patch.object(mcp, 'health', return_value={
            'filen': 'failed', 'usb_monitor': 'active', 'usb_readonly': None,
            'connectivity': 'unknown', 'backup_verification': 'not_checked', 'extra': 'ignored'
        }):
            result = mcp.direct_call(self.grant, jobs.BACKUP)['result']['structuredContent']
            self.assertNotIn('extra', result)
            self.assertEqual(result['needs_attention'], ['filen', 'check_safe_eject'])

    def test_status_during_write(self):
        item = self.pending()
        with state.lock('state.lock'):
            result = jobs.request(self.grant, jobs.STATUS)
            self.assertEqual(result['request_id'], item['request_id'])
            self.assertEqual(result['status'], 'pending')
            with self.assertRaises(BlockingIOError):
                jobs.request(self.grant, UPDATE)

    def test_update_worker_deadline(self):
        home_updates.TRUST.touch()
        with patch.object(home_updates.subprocess, 'Popen') as launch:
            proc = launch.return_value
            proc.communicate.return_value = (b'no_newer_update', None)
            proc.returncode = 0
            self.assertEqual(jobs.perform(UPDATE), 'no_newer_update')
            self.assertTrue(launch.call_args.kwargs['start_new_session'])
            self.assertEqual(launch.call_args.args[0][-1], '--check-offer')
            proc.communicate.assert_called_once_with(timeout=30)

    def test_download_worker_deadline(self):
        home_updates.TRUST.touch()
        with patch.object(home_updates, 'LOCAL', home_updates.TRUST.parent / 'absent'), \
                patch.object(home_updates.subprocess, 'Popen') as launch, \
                patch.object(home_updates.os, 'killpg') as kill:
            proc = launch.return_value
            proc.communicate.side_effect = home_updates.subprocess.TimeoutExpired('fixture', 20)
            with self.assertRaises(home_updates.subprocess.TimeoutExpired):
                home_updates.fetch()
            proc.communicate.assert_called_once_with(timeout=20)
            self.assertEqual(launch.call_args.args[0][-1], '--download')
            kill.assert_called_once_with(proc.pid, home_updates.signal.SIGKILL)
            proc.wait.assert_called_once_with(timeout=1)
            proc.stdout.close.assert_called_once()

    def test_timeout_already_exited(self):
        with patch.object(home_updates.subprocess, 'Popen') as launch, \
                patch.object(home_updates.os, 'killpg', side_effect=ProcessLookupError):
            proc = launch.return_value
            proc.communicate.side_effect = home_updates.subprocess.TimeoutExpired('fixture', 30)
            self.assertEqual(home_updates.check_offer(), 'check_unconfirmed')
            proc.wait.assert_called_once_with(timeout=1)
