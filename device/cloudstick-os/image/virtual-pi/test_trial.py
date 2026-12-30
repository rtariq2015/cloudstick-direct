"""Host-only checks. No virtual image, credentials, package installation or network."""
import hashlib
import inspect
import json
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import verify_profile as profile
import verify_trial as trial


class TrialChecks(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.offers = self.folder / 'offers'
        self.offers.mkdir()
        self.staged = self.folder / 'updater19.deb'
        self.staged.write_bytes(b'current')
        self.inventory = {'cloudstick-updater_test.deb': trial.checked_hash(self.staged)}
        self.packages = {}
        for role in ('old-helper', 'old-desktop', 'new-helper', 'new-desktop'):
            data = role.encode()
            name = role + '.deb'
            (self.offers / name).write_bytes(data)
            digest = hashlib.sha256(data).hexdigest()
            self.packages[name] = ('test', digest)
            if role.startswith('new-'):
                self.inventory[name] = digest

    def check(self):
        trial.check_payloads(self.folder, self.packages, self.inventory)

    def test_reused_reader_verifies_every_stage(self):
        data = self.folder / 'data'
        data.mkdir()
        first, second, final = {}, {}, {}
        for name, (version, digest) in self.packages.items():
            blob = (self.offers / name).read_bytes()
            (data / (digest+'.deb')).write_bytes(blob)
            first[name] = {'version': version, 'sha256': digest, 'size': len(blob)}
            if name.startswith('new-'):
                second[name.replace('new-', 'old-')] = first[name]
                blob += b' second'
                digest = hashlib.sha256(blob).hexdigest()
                final[name] = ('next', digest)
                second[name] = {'version': 'next', 'sha256': digest, 'size': len(blob)}
                (data / (digest+'.deb')).write_bytes(blob)
        steps = [{'files': first}, {'files': second}]
        path = data / 'plan.json'
        path.write_text(json.dumps({'steps': steps}))
        with patch.object(trial, 'LAB_NEXT', final):
            trial.check_plan(self.folder, self.packages, self.inventory)
            path.write_text(json.dumps({'steps': steps[:1]}))
            with self.assertRaises(ValueError):
                trial.check_plan(self.folder, self.packages, self.inventory)
            path.write_text(json.dumps({'steps': steps}))
            (data / (final['new-desktop.deb'][1]+'.deb')).write_bytes(b'wrong')
            with self.assertRaisesRegex(ValueError, 'Wrong trial asset'):
                trial.check_plan(self.folder, self.packages, self.inventory)

    def test_rejects_old_updater_even_if_it_has_the_right_name(self):
        self.check()
        self.staged.write_bytes(b'previous')
        with self.assertRaisesRegex(ValueError, 'current build'):
            self.check()

    def test_rejects_ambiguous_updater_and_wrong_recovery(self):
        extra = self.folder / 'updater-other.deb'
        extra.write_bytes(b'current')
        with self.assertRaisesRegex(ValueError, 'single updater'):
            self.check()
        extra.unlink()
        (self.offers / 'old-helper.deb').write_bytes(b'new-helper')
        with self.assertRaisesRegex(ValueError, 'old-helper'):
            self.check()

    def test_rejects_missing_inventory_entry_and_extra_package(self):
        extra = self.offers / 'extra.deb'
        extra.write_bytes(b'wrong')
        with self.assertRaisesRegex(ValueError, 'exactly'):
            self.check()
        extra.unlink()
        self.inventory.pop('new-desktop.deb')
        with self.assertRaisesRegex(ValueError, 'new-desktop'):
            self.check()

    def test_reader_checks_later_ranges_never_runs_guest_code(self):
        source = inspect.getsource(trial.sparse)
        trial.check_reader('raise RuntimeError\n' + source)
        with self.assertRaisesRegex(ValueError, 'reader'):
            trial.check_reader(source.replace('pos = end', 'pass'))

    def test_preallocated_drive_checks_written_ranges_and_last_block(self):
        image = self.folder / 'preallocated.raw'
        size = 8 * 1024**2
        with image.open('wb') as stream:
            os.posix_fallocate(stream.fileno(), 0, size)
            stream.write(b'a' * 4096)
            stream.seek(size - 4096)
            stream.write(b'b' * 4096)
            stream.flush()
            os.fsync(stream.fileno())
        with patch.object(os, 'posix_fadvise', wraps=os.posix_fadvise) as advise:
            before = trial.sparse(image)
        self.assertEqual(advise.call_args.args[1:], (0, 0, os.POSIX_FADV_RANDOM))
        self.assertEqual(before[0][0], 0)
        self.assertEqual(before[-1][1], size)
        with image.open('r+b') as stream:
            stream.seek(size - 1)
            stream.write(b'c')
        self.assertNotEqual(before, trial.sparse(image))

    def test_profile_selects_only_upgrade_fixture_and_bounds_the_check(self):
        folder = self.folder / 'p41'
        folder.mkdir()
        with patch.object(profile.subprocess, 'run') as run:
            profile.check_trial(self.folder)
            run.assert_not_called()
            (folder / 'path-id').write_text('fresh')
            profile.check_trial(self.folder)
            run.assert_called_once()
            self.assertEqual(run.call_args.kwargs, {'check': True, 'timeout': 15})


if __name__ == '__main__':
    unittest.main()
