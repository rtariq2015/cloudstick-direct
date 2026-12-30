"""The same reader handles multiple releases. No network, credentials or root."""
import copy
import errno
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import device_update as device
import plan_release
import private_bundle as bundle
import private_install
import release
import update_plan as plan


def item(data, version):
    return dict(version=str(version), sha256=release.digest(data), size=len(data))


def descriptor(n):
    value = release.digest(str(n).encode())
    return dict(kit=value, core='cloudstick-installer_0.6.0_all.deb',
                core_sha256=value, watch=value, site=[value, value])


def path(private=False, count=2):
    assets, steps = {}, []
    now = int(time.time())
    for n in range(1, count + 1):
        files = {}
        for name in release.NAMES:
            v = n + int(name.startswith('new'))
            data = f'{name.split("-")[1]} {v}'.encode()
            files[name] = item(data, v)
            assets[plan.asset_name(files[name])] = data
        steps.append(dict(files=files, before=descriptor(n), after=descriptor(n+1), revision=7+n))
    return dict(channel=plan.PRIVATE if private else plan.PUBLIC, steps=steps, issued=now, expires=now+60,
                capability=plan.CAPABILITY, revision=7+count), assets


class Offers(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(cls.enterClassContext(tempfile.TemporaryDirectory()))
        cls.keys = [cls.tmp / name for name in ('publisher', 'test-approval')]
        cls.public = []
        for key in cls.keys:
            subprocess.run(['/usr/bin/ssh-keygen', '-q', '-t', 'ed25519', '-N', '',
                            '-C', 'offline-fixture', '-f', key], check=True, timeout=20)
            cls.public.append(' '.join(key.with_suffix('.pub').read_text().split()[:2]))

    def prepare(self, private):
        folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        body, assets = path(private)
        raw = release.canonical(body)
        (folder / 'plan.json').write_bytes(raw)
        for name, data in assets.items():
            (folder / name).write_bytes(data)
        for name, key, suffix in zip(('publisher', 'approval'), self.keys, ('', '-approval'), strict=True):
            sig = subprocess.run(['/usr/bin/ssh-keygen', '-Y', 'sign', '-n', body['channel']+suffix,
                                  '-f', key], check=True, timeout=20, input=raw, capture_output=True)
            (folder / (name+'.sig')).write_bytes(sig.stdout)
        return folder, body, assets

    def test_private_back_to_back(self):
        folder, body, assets = self.prepare(True)
        plan_release.seal(folder, *self.public)
        blob = (folder / 'CloudStick.csupdate').read_bytes()
        publisher, reviewer = self.public
        self.assertEqual(bundle.verify(blob, publisher, approval=reviewer), (body, assets))
        self.assertEqual((bundle.label('old', blob), bundle.label('new', blob)), ('1', '3'))
        for changed in (blob+b'x', blob[:-1], blob[:-1]+b'!', blob.replace(b'"revision":9', b'"revision":7')):
            with self.assertRaises(bundle.ERRORS):
                bundle.verify(changed, publisher, approval=reviewer)
        with self.assertRaises(bundle.ERRORS):
            bundle.verify(blob, publisher, approval=publisher)
        with patch.object(bundle, 'read_file', side_effect=FileNotFoundError), self.assertRaises(FileNotFoundError):
            bundle.verify(blob, publisher)

    def test_public_both_approvals_required_and_channel_bound(self):
        folder, body, _ = self.prepare(False)
        plan_release.seal(folder, *self.public)
        raw = (folder / release.ENVELOPE).read_bytes()
        publisher, reviewer = self.public
        self.assertEqual(release.verify(raw, publisher, approval=reviewer), body)
        with self.assertRaises(bundle.ERRORS):
            release.verify(raw, publisher, private=True, approval=reviewer)
        with self.assertRaises(bundle.ERRORS):
            release.verify(raw, reviewer, approval=publisher)
        (folder / 'approval.sig').write_bytes((folder / 'publisher.sig').read_bytes())
        with self.assertRaises(bundle.ERRORS):
            plan_release.seal(folder, *self.public)

    def test_no_seal_if_second_step_missing(self):
        folder, body, _ = self.prepare(True)
        (folder / plan.asset_name(body['steps'][-1]['files']['new-desktop.deb'])).unlink()
        with self.assertRaises(FileNotFoundError):
            plan_release.seal(folder, *self.public)
        self.assertFalse((folder / 'CloudStick.csupdate').exists())


class PathChecks(unittest.TestCase):
    def test_select_by_actual_pair(self):
        for count in (1, 2, 4):
            body, data = path(count=count)
            self.assertIs(plan.schema(body, time.time(), False), body)
            self.assertEqual(len(plan.assets(body)), 2*(count+1))
            self.assertEqual(set(plan.assets(body)), set(data))
            for n in range(count):
                self.assertEqual(device.plan_start(body['steps'], [str(n+1)]*2), n)
            self.assertIsNone(device.plan_start(body['steps'], ['1', '2']))

    def test_incompatible_or_unjoined_plans(self):
        for key, value in [('capability', 'unknown'), ('steps', []), ('revision', True),
                           ('revision', 10), ('steps', path(count=5)[0]['steps']), ('commands', []),
                           ('expires', int(time.time())-1)]:
            body, _ = path()
            body[key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                plan.schema(body, time.time(), False)
        for broken in ('start', 'sequence', 'filename', 'hash', 'size', 'downgrade', 'wrong site'):
            body, _ = path()
            first, second = body['steps']
            if broken == 'start':
                second['before']['watch'] = 'c'*64
            if broken == 'sequence':
                first['revision'] = second['revision']
            if broken == 'filename':
                first['before']['core'] = '../test.deb'
            if broken == 'hash':
                second['files']['old-helper.deb']['sha256'] = 'd'*64
            if broken == 'size':
                second['files']['new-desktop.deb']['size'] = True
            if broken == 'downgrade':
                second['files']['new-desktop.deb']['version'] = '1'
            if broken == 'wrong site':
                first['after']['site'].append('0'*64)
            with self.subTest(broken=broken), self.assertRaises(ValueError):
                plan.schema(body, time.time(), False)

    def test_unchanged_helper_and_kit(self):
        body, _ = path(count=1)
        first, = body['steps']
        first['files']['new-helper.deb'] = first['files']['old-helper.deb']
        first['after'] = first['before']
        self.assertIs(plan.schema(body, time.time(), False), body)
        first['files']['new-desktop.deb'] = first['files']['old-desktop.deb']
        with self.assertRaises(ValueError):
            plan.schema(body, time.time(), False)

    def test_offline_or_corrupt_last_file_precedes_all_changes(self):
        body, data = path()
        last = plan.asset_name(body['steps'][1]['files']['new-desktop.deb'])
        with tempfile.TemporaryDirectory() as temp, patch.multiple(
                device, ROOT=Path(temp), HELPER=Path(temp)), patch.object(
                device, 'command', side_effect=[b'arm64', b'']*2), patch.object(
                device, 'installed', return_value=['1', '1']), patch.object(
                device, 'active', return_value=False), patch.object(device, 'idle', return_value=True), patch.object(
                device, 'report'), patch.object(device, 'trusted'), patch.object(device, 'apply_step') as install:
            data[last] = b'changed'
            with self.assertRaises(ValueError):
                device.apply_plan({'revision': 7}, body, data.__getitem__)
            del data[last]
            self.assertEqual(device.apply_plan({'revision': 7}, body, data.__getitem__), 'offline')
            install.assert_not_called()
            self.assertEqual(list(Path(temp).iterdir()), [])

    def test_revision_floor_and_unsupported_start(self):
        body, _ = path()
        with patch.object(device, 'installed', side_effect=[['1', '1'], ['8', '8']]), patch.object(
                device, 'report'), patch.object(device, 'idle') as idle:
            prior = dict(phase='recovered', revision=8)
            self.assertEqual(device.apply_plan(prior, body, None), 'replay')
            self.assertEqual(device.apply_plan(prior, body, None), 'blocked')
            idle.assert_not_called()

    def test_step_recovery_uses_saved_metadata(self):
        step = path()[0]['steps'][0]
        raw = release.canonical(step)
        state = dict(transition=step, revision=8, step_sha256=release.digest(raw), files=step['files'])
        with patch.object(device, 'raw', return_value=raw):
            device.check_transition(state)
            altered = copy.deepcopy(state)
            altered['transition']['before']['site'][0] = '0'*64
            with self.assertRaises(ValueError):
                device.check_transition(altered)

    def test_check_result_never_reports_intermediate_or_pending_as_success(self):
        state = dict(phase='confirmed', private_delivery=True, private_digest='a'*64,
                     revision=9, plan_revision=10, completed=[['b'*64, 8, 'recovered']])
        with tempfile.TemporaryDirectory() as name, patch.object(device, 'ROOT', Path(name)), patch.object(
                device, 'trusted'), patch.object(device, 'read_state', return_value=state), patch.object(
                device, 'HOLD', Path(name)/'hold'):
            (Path(name)/'lock').touch()
            self.assertEqual(private_install.completed_install('b'*64, 8), f"CLOUDSTICK CHECK {'b'*64} 8 recovered")
            for args in ((), ('a'*64, 9), ('a'*64, 10), ('b'*64, 9)):
                with self.assertRaises(ValueError):
                    private_install.completed_install(*args)
            state['revision'] = 10
            self.assertEqual(private_install.completed_install('a'*64, 10), f"CLOUDSTICK CHECK {'a'*64} 10 confirmed")
            state['pending_report'] = 'confirmed'
            with self.assertRaises(ValueError):
                private_install.completed_install('a'*64, 10)

    def test_early_recovery_is_terminal_for_exact_file_and_survives_the_next_install(self):
        step = path(private=True)[0]['steps'][0]
        data = release.canonical(step)
        identity = 'a' * 64
        early = {
            'phase': 'recovered',
            'private_delivery': True,
            'private_digest': identity,
            'revision': 8,
            'plan_revision': 9,
            'transition': step,
            'step_sha256': release.digest(data),
            'files': step['files'],
        }
        expected = f'CLOUDSTICK CHECK {identity} 9 recovered'
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            with (
                patch.multiple(device, ROOT=root, STATE=root / 'transaction.json', HOLD=root / 'hold'),
                patch.object(device, 'trusted'),
                patch.object(device, 'raw', side_effect=lambda p, *_: p.read_bytes()),
            ):
                (root / 'lock').touch()
                (root / '8').mkdir()
                (root / '8/step.json').write_bytes(data)
                device.journal(early, 'recovered')
                saved = device.STATE.read_bytes()
                self.assertEqual(private_install.completed_install(), expected)
                self.assertEqual(private_install.completed_install(identity, 9), expected)
                for args in ((identity, 8), (identity, 10), ('b' * 64, 9)):
                    with self.assertRaises(ValueError):
                        private_install.completed_install(*args)
                self.assertEqual(device.STATE.read_bytes(), saved)
                later = {
                    'phase': 'confirmed',
                    'revision': 10,
                    'private_delivery': True,
                    'private_digest': 'b' * 64,
                }
                device.carry_history(later, device.read_state())
                self.assertEqual(later['restored_steps'], {identity: [8, release.digest(data)]})
                device.journal(later, 'confirmed')
                self.assertEqual(private_install.completed_install(identity, 9), expected)
                self.assertEqual(
                    private_install.completed_install(), f'CLOUDSTICK CHECK {"b" * 64} 10 confirmed'
                )

                # A public successor keeps the history, without claiming a private delivery.
                public = {'phase': 'confirmed', 'revision': 11}
                device.carry_history(public, device.read_state())
                device.journal(public, 'confirmed')
                self.assertEqual(private_install.completed_install(identity, 9), expected)
                with self.assertRaises(ValueError):
                    private_install.completed_install()

    def test_unfinished_or_inconsistent_rollback_does_not_issue_receipt(self):
        current = {
            'phase': 'recovered',
            'private_delivery': True,
            'private_digest': 'a' * 64,
            'revision': 8,
            'plan_revision': 9,
        }
        for extra in (
            {'phase': 'resuming'},
            {'outcome': 'recovered'},
            {'pending_report': 'recovered'},
            {'failures': 1},
            {'phase': 'confirmed'},
            {'private_delivery': False},
        ):
            self.assertEqual(device.completed_history(dict(current, **extra)), [])
        for bad in (
            {'revision': True},
            {'plan_revision': True},
            {'plan_revision': 7},
            {'plan_revision': 2**53},
            {'private_digest': 'short'},
        ):
            with self.assertRaises(ValueError):
                device.completed_history(dict(current, **bad))

    def test_recovery_step_record_expires_with_its_receipt(self):
        prior = {
            'phase': 'confirmed',
            'private_delivery': True,
            'private_digest': 'a' * 64,
            'revision': 27,
            'completed': [[f'{n:064x}', n, 'recovered'] for n in range(11, 27)],
            'restored_steps': {f'{n:064x}': [n - 1, 'c' * 64] for n in range(11, 27)},
        }
        target = {}
        device.carry_history(target, prior)
        self.assertEqual(len(target['completed']), 16)
        self.assertEqual(len(target['restored_steps']), 15)
        self.assertNotIn(f'{11:064x}', target['restored_steps'])
        with self.assertRaises(ValueError):
            device.carry_history({}, dict(prior, restored_steps={f'{12:064x}': [13, 'b' * 64]}))

    def test_destination_bounds(self):
        for package in device.PACKAGES:
            for item in ('usr/lib/cloudstick-updater/lock', 'boot/config', 'etc/other', 'home/pi/profile'):
                self.assertFalse(device.app_path(package, item, False))


class PausedPlan(unittest.TestCase):
    """Use a real journal and receipt reader. No system service or package changes."""
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.offer, self.assets = path(private=True)
        self.blob = b'synthetic two-step plan'
        self.digest = release.digest(self.blob)
        self.space = SimpleNamespace(free=233 * 1024**2)
        self.enterContext(patch.multiple(
            device, ROOT=self.root, STATE=self.root / 'transaction.json', HELPER=self.root,
            HOLD=self.root / 'hold', raw=lambda p, *_: p.read_bytes(), trusted=lambda p: None,
            active=lambda *_: False, installed=lambda: ['1', '1'], report=lambda _: None,
            command=lambda *a: b'arm64' if a[-1] == '--print-architecture' else b''))
        self.idle = self.enterContext(patch.object(device, 'idle', return_value=True))
        self.enterContext(patch.object(device.shutil, 'disk_usage', return_value=self.space))
        self.enterContext(patch.object(private_install, 'require_recovery'))
        self.enterContext(patch.multiple(bundle, publisher=lambda: None,
                                         verify=lambda *_: (self.offer, self.assets)))
        self.enterContext(patch.object(device, 'verify_packages'))
        self.enterContext(patch.object(device.site, 'templates'))
        self.activate = self.enterContext(patch.object(device, 'activate', side_effect=AssertionError))
        (self.root / 'lock').touch()

    def apply(self):
        return private_install.apply(self.blob, self.digest)

    def check(self):
        return private_install.completed_install(self.digest, 9)

    def intermediate(self):
        step = self.offer['steps'][0]
        raw = release.canonical(step)
        folder = self.root / '8'
        folder.mkdir()
        (folder / 'step.json').write_bytes(raw)
        return {'private_delivery': True, 'private_digest': self.digest, 'revision': 8, 'plan_revision': 9,
                'transition': step, 'files': step['files'], 'step_sha256': release.digest(raw), 'running': []}

    def test_low_space_and_lost_response_preserve_both_origins_and_allow_explicit_retry(self):
        for fresh in (True, False):
            if not fresh:
                device.journal({'revision': 7, 'private_delivery': True, 'private_digest': 'e'*64}, 'confirmed')
            before = device.read_state()
            self.space.free = 233 * 1024**2
            self.idle.return_value = True
            self.assertEqual(self.apply(), 'low-space')
            self.assertEqual(device.read_state(), before)
            self.assertEqual(device.STATE.exists(), not fresh)
            self.space.free = 512 * 1024**2
            self.assertEqual(self.check(), f'CLOUDSTICK CHECK {self.digest} 9 low-space')
            for args in ((self.digest, 8), ('f'*64, 9)):
                with self.assertRaises(ValueError):
                    private_install.completed_install(*args)
            device.HOLD.touch()
            with self.assertRaises(ValueError):
                self.check()
            device.HOLD.unlink()
            self.idle.return_value = False
            self.assertEqual(self.apply(), 'waiting')
            with self.assertRaises(ValueError):
                self.check()
        self.activate.assert_not_called()

    def test_no_space_for_record_does_not_invent_a_later_result(self):
        with patch.object(device, 'atomic', side_effect=OSError(errno.ENOSPC, 'full')):
            self.assertEqual(self.apply(), 'low-space')
        with self.assertRaises(ValueError):
            self.check()

    def test_second_idle_or_space_check_preserves_the_verified_step(self):
        state = self.intermediate()
        self.space.free = 512 * 1024**2
        first = device.apply_step

        def pause(previous, offer, read):
            if offer['revision'] == 8:
                device.journal(state, 'confirmed')
                self.space.free = 0
                return 'confirmed'
            with patch.object(device, 'installed', return_value=['2', '2']):
                return first(previous, offer, read)

        with patch.object(device, 'apply_step', side_effect=pause):
            self.idle.side_effect = [True, False, True, True]
            for _ in range(2):
                self.assertEqual(self.apply(), 'partial-8')
                self.assertEqual(self.check(), f'CLOUDSTICK CHECK {self.digest} 9 partial-8')
                self.assertFalse((self.root / 'low-space.json').exists())
                self.assertEqual(device.plan_start(self.offer['steps'], ['2', '2']), 1)
                device.STATE.unlink()
                self.space.free = 512 * 1024**2
        self.activate.assert_not_called()

    def test_service_recovery_carries_progress_through_another_update(self):
        pending = dict(self.intermediate(), outcome='confirmed')
        with (patch.object(device, 'release_hold'), patch.object(device, 'system', return_value='success'),
              patch.object(device, 'verify_migration'), patch.object(device, 'start_required',
                  side_effect=[OSError('late service'), True]), patch.object(device, 'install') as install):
            device.resume(pending, False)
            self.assertEqual(device.read_state()['phase'], 'resuming')
            with self.assertRaises(ValueError):
                self.check()
            device.resume(device.read_state(), False)
            install.assert_not_called()
        result = f'CLOUDSTICK CHECK {self.digest} 9 partial-8'
        self.assertEqual(self.check(), result)
        with self.assertRaises(ValueError):
            private_install.completed_install()
        before = device.read_state()
        self.assertEqual(device.completed_history(before), [])
        for field in ('failures', 'outcome', 'pending_report'):
            self.assertEqual(device.partial_history(dict(before, **{field: 1})), [])
        public = {'revision': 10}
        device.carry_history(public, before)
        device.journal(public, 'confirmed')
        self.assertEqual(self.check(), result)
        (self.root / '8/step.json').write_bytes(b'changed')
        with self.assertRaises(ValueError):
            self.check()

    def test_early_rollback_is_final_even_after_another_file_reaches_a_later_step(self):
        self.offer, self.assets = path(private=True, count=4)
        rolled_back = dict(self.intermediate(), phase='recovered', plan_revision=11)
        other = {'private_delivery': True, 'private_digest': 'e'*64, 'revision': 9}
        device.carry_history(other, rolled_back)
        device.journal(other, 'confirmed')
        before = device.STATE.read_bytes()
        marker = self.root / 'low-space.json'
        marker.write_bytes(b'other refusal')
        with patch.object(device, 'installed', return_value=['3', '3']), \
                patch.object(device, 'apply_offer', return_value='waiting') as apply_offer:
            for free in (233 * 1024**2, 3 * 1024**3):
                self.space.free = free
                self.assertEqual(self.apply(), 'replay')
                self.assertEqual(private_install.completed_install(self.digest, 11),
                                 f'CLOUDSTICK CHECK {self.digest} 11 recovered')
                self.assertEqual(marker.read_bytes(), b'other refusal')
                self.assertEqual(device.STATE.read_bytes(), before)
            apply_offer.assert_not_called()
            # A different file with the same target still gets its normal checks.
            new_blob = b'different plan'
            self.assertEqual(private_install.apply(new_blob, release.digest(new_blob)), 'waiting')
            apply_offer.assert_called_once()
        self.activate.assert_not_called()

    def test_terminal_result_supersedes_progress_and_history_is_bounded(self):
        previous = dict(self.intermediate(), phase='confirmed')
        previous['paused_plans'] = [[f'{n:064x}', 9, 7, 'a'*64] for n in range(16)]
        rows = device.partial_history(previous)
        self.assertEqual(len(rows), 16)
        self.assertEqual(rows[-1][:3], [self.digest, 9, 8])
        for phase in ('confirmed', 'recovered'):
            current = {'private_delivery': True, 'private_digest': self.digest, 'revision': 9}
            device.carry_history(current, previous)
            self.assertNotIn(self.digest, [row[0] for row in current['paused_plans']])
            device.journal(current, phase)
            self.assertEqual(self.check(), f'CLOUDSTICK CHECK {self.digest} 9 {phase}')
