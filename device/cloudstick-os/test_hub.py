import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import hub


class HubTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name)
        self.enterContext(patch.object(hub, 'BASE', self.base))
        self.enterContext(patch.object(hub, 'REGISTRY', self.base / 'devices.json'))

    def act(self, action, slot='south', name='Workshop Pi'):
        hub.act({'action':action, 'slot':slot, 'name':name})

    def test_retired_device_isolated_from_online_neighbor(self):
        self.act('add', slot='south', name='Library')
        self.act('rename', slot='north', name='Workshop')
        live = {'state': 'online', 'at': 100, 'metrics': {'ram': 234}}
        (self.base / 'north.json').write_text(json.dumps(live))
        disk = self.base / 'south.qcow2'
        disk.write_bytes(b'synthetic history')
        with patch.object(hub.time, 'time', return_value=101):
            self.assertEqual(hub.snapshot('north'), live)
            self.assertEqual(hub.snapshot('south'), {'state': 'off', 'metrics': None})
            self.act('remove', slot='south')
            self.assertEqual(hub.nodes(), {'north': 'Workshop'})
            self.assertEqual(hub.snapshot('north'), live)
            self.assertEqual(disk.read_bytes(), b'synthetic history')

    def test_identity_is_separate_from_label(self):
        self.act('add')
        self.act('rename', name='Second Pi')
        self.assertEqual(hub.nodes(), {'north': 'Studio Pi', 'south': 'Second Pi'})

    def test_bad_names(self):
        for label in ('', '  ', 'studio pi', '<markup>', 'A' * 31):
            with self.subTest(label=label), self.assertRaises(ValueError):
                self.act('add', name=label)

    def test_no_arbitrary_slots_or_actions(self):
        for action, slot in (('add', '../other'), ('stop', 'south'), ('open', 'north'),
                             ('remove', 'north'), ('add', 'north')):
            with self.subTest(action=action), self.assertRaises(ValueError):
                self.act(action, slot)

    def test_cannot_remove_running_guest(self):
        self.act('add')
        with patch.object(hub, 'snapshot', return_value={'state': 'online'}):
            with self.assertRaises(ValueError):
                self.act('remove')
            self.act('stop')
        self.assertTrue((self.base / 'south.stop').exists())
        self.assertFalse((self.base / 'north.stop').exists())

    def test_offline_removal_preserves_disk(self):
        self.act('add')
        disk = self.base / 'south.qcow2'
        disk.write_bytes(b'synthetic')
        self.act('remove')
        self.assertEqual(disk.read_bytes(), b'synthetic')
        self.assertNotIn('south', hub.nodes())

    def test_expired_measurements_are_hidden(self):
        (self.base / 'north.json').write_text(json.dumps({
            'state': 'online', 'at': 1, 'metrics': {'ram': 234}
        }))
        with patch.object(hub.subprocess, 'run') as run:
            run.return_value.returncode = 0
            self.assertEqual(hub.snapshot('north'), {'state': 'stale', 'metrics': None})
            run.return_value.returncode = 3
            self.assertEqual(hub.snapshot('north'), {'state': 'interrupted', 'metrics': None})

    def test_service_states_are_per_unit(self):
        import station
        with patch.object(station.subprocess, 'run') as run:
            run.return_value.returncode = 0
            run.return_value.stdout = "\n\n".join(
                f"Id={unit}\nLoadState={load}\nActiveState={state}" for unit, load, state in (
                    ("cloudstick-guardian.timer", "loaded", "failed"),
                    ("cloudstick-direct-ui.service", "loaded", "active"),
                    ("cloudstick-usb-watch.service", "loaded", "inactive"),
                    ("tailscaled.service", "loaded", "other"),
                    ("cloudstick-filen-usb.service", "not-found", "inactive")))
            states = station.service_status()
            self.assertEqual(states['cloudstick-direct-ui.service'], 'active')
            self.assertEqual(states['cloudstick-guardian.timer'], 'failed')
            self.assertEqual(states['cloudstick-usb-watch.service'], 'inactive')
            self.assertEqual(states['tailscaled.service'], 'unknown')
            self.assertEqual(states['cloudstick-filen-usb.service'], 'not-installed')
            run.return_value.stdout += "\n\n" + run.return_value.stdout
            self.assertEqual(station.service_status(), {})
            run.return_value.stdout = 'active\n'
            self.assertEqual(station.service_status(), {})
            run.side_effect = OSError
            self.assertEqual(station.service_status(), {})


class SharedStationTests(unittest.TestCase):
    def test_mount_identity_and_ambiguity(self):
        import station
        line = b'41 22 7:0 / /mnt/cloudstick_ro ro,nodev - vfat /dev/loop0 rw\n'
        with patch.object(station.Path, 'read_bytes') as read:
            for data, expected in ((line, True), (line.replace(b'ro,', b'rw,'), False),
                                   (line.replace(b'vfat', b'ext4'), False), (line * 2, None),
                                   (line.replace(b'_ro ', b'_ro2 '), None), (b'', None)):
                read.return_value = data
                self.assertIs(station.readonly_mount(), expected)

    def test_no_old_event_or_fabricated_http(self):
        import station
        with patch.object(station, 'service_status', return_value={'cloudstick-usb-watch.service': 'inactive'}), \
                patch.object(station.status_report, 'last_event') as event:
            data = station.sample('synthetic')
            event.assert_not_called()
            fields = data['shared_status']['fields']
            self.assertIsNone(fields['usb_last_event']['value'])
            self.assertEqual(fields['health_http']['reason'], 'not-checked')
            with patch.object(station.status_report, 'boot_id', side_effect=['one', 'two']):
                mixed = station.sample('synthetic')
            self.assertEqual(mixed['services'], {})
            self.assertTrue(all(v['value'] is None for v in mixed['shared_status']['fields'].values()))
