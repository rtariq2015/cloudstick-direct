"""Offline tests for real and absent dev18 migration history."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import companions
import device_update as d
import private_bundle as bundle
import site_update

import release


def metadata(pins):
    return {name: {'version': v, 'sha256': h, 'size': 1} for name, (v, h) in pins.items()}


class Origin(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        for key, path in [('ROOT', root), ('STATE', root / 'transaction.json'), ('RECEIPT', root / 'live')]:
            self.enterContext(patch.object(d, key, path))
        self.enterContext(patch.object(d, 'trusted'))
        self.enterContext(patch.object(d, 'raw', lambda path, *a: path.read_bytes()))
        self.enterContext(patch.object(d, 'atomic', lambda path, data: path.write_bytes(data)))
        self.inventory = self.enterContext(patch.object(companions, 'inventory', return_value=companions.DEV16_KIT))
        self.site = self.enterContext(patch.object(site_update, 'saved'))
        self.dev16 = {'core_sha256': companions.CORE, 'account_runtime_version': bundle.PREVIOUS['old-helper.deb'][0]}
        receipt = release.canonical(self.dev16)
        self.prior = {
            'phase': 'confirmed', 'revision': 7,
            'kit': {'before': companions.DEV16_KIT, 'after': companions.KITS[companions.OLD]},
            'original': release.digest(receipt),
        }
        old = root / '7'
        old.mkdir()
        (old / 'receipt').write_bytes(receipt)
        for name in release.NAMES:
            (old / name).write_bytes(name.encode())
        # Real size and digest checks over disposable files.
        pins = {n: (v, release.digest(n.encode())) for n, (v, _) in bundle.PREVIOUS.items()}
        self.enterContext(patch.object(bundle, 'PREVIOUS', pins))
        self.prior['files'] = metadata(pins)
        for name, item in self.prior['files'].items():
            item['size'] = len(name)
        self.start(9, companions.CORE)

    def start(self, revision, core):
        self.receipt = release.canonical({'core_sha256': core, 'account_runtime_version': companions.OLD})
        d.RECEIPT.write_bytes(self.receipt)
        folder = d.ROOT / str(revision)
        folder.mkdir()
        (folder / 'receipt').write_bytes(self.receipt)
        self.state = {'original': release.digest(self.receipt), 'revision': revision,
                      'files': metadata(bundle.PACKAGES)}

    def test_clean_card_never_invents_a_migration(self):
        self.start(10, site_update.CORE_HASH)
        d.save_origin(self.state, site_update.CORE_HASH)
        self.assertIsNone(self.state['source_update'])
        self.assertFalse(d.STATE.exists())
        self.inventory.assert_not_called()
        d.verify_receipt(self.state, upgraded=False)
        d.journal(self.state, 'recovered')
        self.start(11, site_update.CORE_HASH)
        d.save_origin(self.state, site_update.CORE_HASH)
        self.assertIsNone(self.state['source_update'])

    def test_prior_receipt_and_files_retained_after_recovery(self):
        d.journal(self.prior, 'confirmed')
        prior = d.STATE.read_bytes()
        d.save_origin(self.state, companions.CORE)
        self.assertEqual(d.STATE.read_bytes(), prior)
        d.journal(self.state, 'recovered')
        self.start(10, companions.CORE)
        d.save_origin(self.state, companions.CORE)
        self.assertEqual(d.check_origin(self.state), prior)
        for number in ('9', '10'):
            self.assertEqual((d.ROOT / number / 'source-update.json').read_bytes(), prior)
        d.verify_receipt(self.state, upgraded=False)
        record = json.loads(self.receipt)
        record['account_runtime_version'] = companions.NEW
        d.RECEIPT.write_bytes(release.canonical(record))
        d.verify_receipt(self.state, upgraded=True)
        record['core_sha256'] = site_update.CORE_HASH
        d.RECEIPT.write_bytes(release.canonical(record))
        with self.assertRaises(ValueError):
            d.verify_receipt(self.state, upgraded=True)

    def test_wrong_or_absent_history_stops_before_activation(self):
        with self.assertRaises(ValueError):
            d.save_origin(self.state, companions.CORE)
        for changes in ({'revision': 9}, {'kit': None}, {'phase': 'preparing'}, {'files': {}},
                        {'original': '0' * 64}, {'pending_report': 'confirmed'}):
            d.STATE.write_bytes(release.canonical(dict(self.prior, **changes)))
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                d.save_origin(self.state, companions.CORE)
        d.journal(self.prior, 'confirmed')
        self.start(10, site_update.CORE_HASH)
        with self.assertRaises(ValueError):
            d.save_origin(self.state, site_update.CORE_HASH)
        self.assertFalse((d.ROOT / 'hold').exists())

    def test_damaged_older_kit_or_package_stops(self):
        d.journal(self.prior, 'confirmed')
        self.inventory.return_value = 'x'
        with self.assertRaises(ValueError):
            d.save_origin(self.state, companions.CORE)
        self.inventory.return_value = companions.DEV16_KIT
        old = d.ROOT / '7' / 'old-helper.deb'
        old.write_bytes(b'other')
        with self.assertRaises(ValueError):
            d.save_origin(self.state, companions.CORE)
        old.unlink()
        with self.assertRaises(FileNotFoundError):
            d.save_origin(self.state, companions.CORE)
        self.assertEqual(d.read_state(), self.prior)

    def test_changed_archive_blocks_after_rollback(self):
        d.journal(self.prior, 'confirmed')
        d.save_origin(self.state, companions.CORE)
        d.journal(self.state, 'recovered')
        (d.ROOT / '9/source-update.json').write_bytes(b'{}')
        self.start(10, companions.CORE)
        with self.assertRaises(ValueError):
            d.save_origin(self.state, companions.CORE)

    def test_earlier_offer_cannot_be_used_as_a_new_update(self):
        with self.assertRaises(ValueError):
            bundle.check_packages(self.prior['files'])
