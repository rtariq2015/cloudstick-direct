"""Offline site migration checks with synthetic sources and an in-memory installation."""
import hashlib
import json
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import site_update as site


def hashes(files):
    return tuple(hashlib.sha256(data).hexdigest() for data in files)


DEFAULT = 'https://cloudstick.invalid'
ORIGIN = 'https://fixture.example.ts.net'
OLD = (b'URL = "https://cloudstick.invalid"\n', b'PUBLIC = "https://cloudstick.invalid"\n')
NEW = tuple(data + b'UPDATED = True\n' for data in OLD)


def render(files, origin):
    return tuple(data.replace(DEFAULT.encode(), origin.encode()) for data in files)


def receipt(files, origin=ORIGIN):
    installed = dict(zip(site.FILES, hashes(files), strict=True))
    installed['opt/unrelated.py'] = '3' * 64
    return {'state': 'LOCAL_COMMISSIONED', 'origin': origin, 'shared_folder': 'Trial',
            'installed_hashes': installed, 'volume_identity': {'synthetic': True}, 'activation_enabled': True}


def encode(record):
    return (json.dumps(record, indent=2, sort_keys=True) + '\n').encode()


class Plan(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(site, 'OLD', hashes(OLD)))
        self.enterContext(patch.object(site, 'NEW', hashes(NEW)))

    def test_preserves_origin_folder_and_unrelated_fields(self):
        for origin in (DEFAULT, ORIGIN):
            with self.subTest(origin=origin):
                current = render(OLD, origin)
                server, guardian, updated = site.plan(encode(receipt(current, origin)), current, NEW)
                expected = render(NEW, origin)
                self.assertEqual((server, guardian), expected)
                self.assertEqual(json.loads(updated), receipt(expected, origin))

    def test_stale_installed_hash(self):
        current = render(OLD, ORIGIN)
        for path in site.FILES:
            record = receipt(current)
            record['installed_hashes'][path] = '0' * 64
            with self.subTest(path=path), self.assertRaises(ValueError):
                site.plan(encode(record), current, NEW)

    def test_origin_must_be_valid_even_if_files_and_record_agree(self):
        for origin in ('http://fixture.example.ts.net', ORIGIN + '/extra', 'https://other.invalid'):
            current = render(OLD, origin)
            with self.subTest(origin=origin), self.assertRaises(ValueError):
                site.plan(encode(receipt(current, origin)), current, NEW)

    def test_rejects_unknown_sources_even_with_matching_local_record(self):
        current = render(OLD, ORIGIN)
        for index in range(2):
            for source in (current, NEW):
                changed = list(source)
                changed[index] += b'# local edit\n'
                original, template = (tuple(changed), NEW) if source is current else (current, tuple(changed))
                with self.subTest(index=index, original=source is current), self.assertRaises(ValueError):
                    site.plan(encode(receipt(original)), original, template)


class Switch(unittest.TestCase):
    def setUp(self):
        self.api = SimpleNamespace(excluded=Mock())
        self.state = {'revision': 7}
        old, new = render(OLD, ORIGIN), render(NEW, ORIGIN)
        self.old = (*old, encode(receipt(old)))
        self.new = (*new, encode(receipt(new)))
        self.live = list(self.old)
        self.enterContext(patch.object(site, 'saved', return_value=(self.old, self.new)))
        self.enterContext(patch.object(site, 'read_live', side_effect=lambda api: tuple(self.live)))
        self.write = self.enterContext(patch.object(site, 'replace', side_effect=self.replace))

    def replace(self, api, index, expected, data):
        self.assertIs(api, self.api)
        self.assertEqual(self.live[index], expected)
        self.live[index] = data

    def test_unknown_edit_anywhere_prevents_all_writes(self):
        for restore in (False, True):
            for index in range(3):
                self.live[:] = self.new if restore else self.old
                self.live[index] += b'# unknown\n'
                before = self.live.copy()
                with self.subTest(restore=restore, index=index), self.assertRaises(ValueError):
                    site.switch(self.api, self.state, restore=restore)
                self.write.assert_not_called()
                self.assertEqual(self.live, before)

    def test_full_transition_and_repeat_restore(self):
        site.switch(self.api, self.state, restore=False)
        self.assertEqual(tuple(self.live), self.new)
        self.api.excluded.assert_called()
        site.switch(self.api, self.state, restore=True)
        self.assertEqual(tuple(self.live), self.old)
        self.write.reset_mock()
        site.switch(self.api, self.state, restore=True)
        self.write.assert_not_called()

    def test_restore_after_interruption_during_update_or_rollback(self):
        for restore in (False, True):
            for stop in (1, 2, 3):
                with self.subTest(restore=restore, stop=stop):
                    self.live[:] = self.new if restore else self.old
                    self.write.reset_mock()

                    def interrupt(*args, stop=stop):
                        self.replace(*args)
                        if self.write.call_count == stop:
                            raise InterruptedError

                    self.write.side_effect = interrupt
                    with self.assertRaises(InterruptedError):
                        site.switch(self.api, self.state, restore=restore)
                    self.write.side_effect = self.replace
                    site.switch(self.api, self.state, restore=True)
                    self.assertEqual(tuple(self.live), self.old)
