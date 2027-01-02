"""Offline Link updates. Exercise the real plan verifier with the existing lab issuer."""
import json
import tempfile
import time
import unittest
from contextlib import nullcontext
from pathlib import Path
from unittest.mock import patch

import device_update as d
import github_release as gh
import hub_update as hub
import test_github_release
from hub_protocol import Reply
from test_update_plan import path

import release

JOB = 'c' * 32
TOKEN = 'a' * 64


class Offers(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lab = test_github_release.github_fixture.Lab(cls.enterClassContext(tempfile.TemporaryDirectory()))

    def setUp(self):
        self.body, self.assets = path()
        self.responses = self.lab.offer(self.body)
        self.requests = []
        self.state = {'phase': 'ready', 'revision': 0}
        self.enterContext(patch.object(gh, 'SIGNER', test_github_release.github_fixture.IDENTITY))
        self.enterContext(patch.object(gh, 'AUTHORITY', self.lab.ca))
        self.enterContext(patch.object(gh, 'CA_SHA256', release.digest(self.lab.ca.read_bytes())))
        self.enterContext(patch.object(d, 'ROOT', Path(self.enterContext(tempfile.TemporaryDirectory()))))
        self.enterContext(patch.object(d, 'HOLD', d.ROOT / 'hold'))
        self.enterContext(patch.object(d, 'fetch', self.fetch))
        self.enterContext(patch.object(d, 'read_state', return_value=self.state))
        self.pair = self.enterContext(patch.object(d, 'installed', return_value=['1', '1']))
        self.recovery = self.enterContext(patch.object(hub.private_install, 'require_recovery'))
        self.kit = self.enterContext(patch.object(d.companions, 'verify'))
        self.enterContext(patch.object(d.site, 'read_live', return_value=(b'', b'', b'')))
        self.enterContext(patch.object(d.site, 'check_record'))
        self.core = self.body['steps'][0]['before']['core_sha256']
        self.enterContext(patch.object(d.site, 'FRESH_ORIGINS', (self.core,)))
        self.record = self.enterContext(patch.object(d, 'raw', return_value=self.receipt('1')))
        self.apply = self.enterContext(patch.object(d, 'apply_plan'))
        self.store = self.enterContext(patch.object(hub, 'store', side_effect=lambda item: item))
        self.enterContext(patch.object(d, 'active', return_value=True))
        self.enterContext(patch.object(d, 'report', side_effect=AssertionError('unexpected history change')))

    def receipt(self, helper):
        return json.dumps({'account_runtime_version': helper, 'core_sha256': self.core}).encode()

    def fetch(self, name):
        self.requests.append(name)
        if name not in self.responses:
            raise AssertionError('preview requested an installer')
        return self.responses[name]

    def test_real_verified_preview_without_installer_or_state_writes(self):
        reply, offer = hub.inspect()
        self.assertEqual((reply.desktop, reply.helper, reply.target, reply.state), ('1', '1', '3', 'available'))
        self.assertEqual(offer[1], self.body)
        self.assertEqual(Reply.parse(reply.wire()), reply)
        self.assertEqual(len(self.requests), 4)
        self.apply.assert_not_called()
        self.store.assert_not_called()
        self.assertFalse(list(d.ROOT.iterdir()))

    def test_block_damaged_or_wrong_install(self):
        self.kit.side_effect = ValueError
        self.assertEqual(hub.inspect()[0].state, 'blocked')
        self.kit.side_effect = None
        self.record.return_value = self.receipt('9')
        self.assertEqual(hub.inspect()[0].state, 'blocked')
        self.pair.return_value = ['1', '9']
        self.assertEqual(hub.inspect()[0].state, 'unsupported')
        self.apply.assert_not_called()

    def test_same_version_only_if_files_match(self):
        self.pair.return_value = ['3', '3']
        self.record.return_value = self.receipt('3')
        self.enterContext(patch.object(d.site, 'FRESH_ORIGINS', (self.body['steps'][-1]['after']['core_sha256'],)))
        self.core = d.site.FRESH_ORIGINS[0]
        self.record.return_value = self.receipt('3')
        self.assertEqual(hub.inspect()[0].state, 'current')
        self.kit.side_effect = ValueError
        self.assertEqual(hub.inspect()[0].state, 'blocked')

    def test_changed_verified_release_never_runs(self):
        initial = hub.inspect()[0]
        self.body['expires'] += 1
        self.responses = self.lab.offer(self.body)
        self.assertEqual(hub.execute(JOB, initial.key, int(time.monotonic())), 'changed')
        self.apply.assert_not_called()

    def test_replay_and_pending_recovery_stop(self):
        self.state.update(revision=9, phase='recovered')
        self.assertEqual(hub.inspect()[0].state, 'blocked')
        self.state['phase'] = 'trial'
        self.assertEqual(hub.inspect()[0].state, 'recovery')
        self.assertEqual(len(self.requests), 4)

    def test_invalid_record_and_unreachable_github(self):
        self.responses['latest'] = b'{}'
        self.assertEqual(hub.inspect()[0].state, 'rejected')
        with patch.object(d, 'fetch', side_effect=OSError):
            self.assertEqual(hub.inspect()[0].state, 'offline')
        self.apply.assert_not_called()

    def test_busy_drive_has_one_grace_period_only(self):
        offer = hub.inspect()[0]
        # A verifier subprocess also polls with time.sleep. Count only the updater's delay.
        with (patch.object(hub, 'time', wraps=time) as clock,
              patch.object(clock, 'sleep') as sleep,
              patch.object(d, 'idle', return_value=False) as idle):
            self.assertEqual(hub.execute(JOB, offer.key, int(time.monotonic())), 'unsafe')
            sleep.assert_called_once_with(60)
            self.assertEqual(idle.call_count, 2)
            self.apply.assert_not_called()

    def test_user_action_only_and_latest_verified_target(self):
        offer = hub.inspect()[0]
        def apply(state, plan, fetch, *, supervised, progress):
            self.assertTrue(supervised)
            self.assertEqual(plan, self.body)
            self.assertTrue(callable(fetch))
            self.pair.return_value = ['3', '3']
            progress('testing')
            d.read_state.return_value = {'phase': 'confirmed', 'revision': 9, 'transition': self.body['steps'][-1]}
            return 'confirmed'
        self.apply.side_effect = apply
        with patch.object(d, 'idle', return_value=True):
            self.assertEqual(hub.execute(JOB, offer.key, int(time.monotonic())), 'confirmed')
        self.apply.assert_called_once()

    def test_nonfinal_outcomes(self):
        original = self.state.copy()
        for phase, rev, expected in (('recovered', 8, 'recovered'), ('confirmed', 8, 'partial'),
                                     ('trial', 9, 'recovery'), ('confirmed', 9, 'recovery')):
            self.state.update(phase=phase, revision=rev)
            self.assertEqual(hub.outcome(original, self.body, ('3', '3'), 'confirmed'), expected)

    def test_detach_fixed_unit_and_duplicate_job_is_read_only(self):
        with patch.object(hub, 'last', return_value=None) as last, patch.object(d, 'command') as launch, \
                patch.object(d, 'phase', return_value='inactive'):
            ack = hub.enqueue(JOB, TOKEN)
            self.assertEqual(ack.state, 'queued')
            self.assertIn('--no-block', launch.call_args.args)
            self.assertEqual(launch.call_args.args[-5:-1], (hub.SCRIPT, 'worker', JOB, TOKEN))
            last.return_value = ack
            self.assertEqual(hub.enqueue(JOB, TOKEN), ack)
            launch.assert_called_once()

    def test_stale_job_or_foreign_reply(self):
        self.assertEqual(hub.execute(JOB, TOKEN, int(time.monotonic()) - 62), 'blocked')
        with patch.object(hub, 'last', return_value=Reply('queued', key=JOB)), \
                patch.object(d, 'phase', return_value='inactive'), patch.object(hub, 'locked', nullcontext):
            self.assertEqual(hub.status('0' * 32).state, 'unavailable')
            self.assertEqual(hub.status(JOB, reconcile=True).state, 'interrupted')
        self.apply.assert_not_called()
