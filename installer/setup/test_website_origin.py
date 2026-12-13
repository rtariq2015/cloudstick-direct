"""Disposable filesystem qualification; no root, services or network."""
import json
import os
import stat
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace

import account_setup
import filen_activate
import tailscale_activate
import website_origin as origin


class WebsiteOriginTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.directory = self.root / 'recovery'
        self.record = self.root / 'state.json'
        self.names = ('server.py', 'guardian.py')
        self.original = b"ORIGIN = 'https://cloudstick.invalid'\n"
        self.paths = []
        for name in self.names:
            parent = self.root / name.replace('.py', '')
            parent.mkdir()
            target = parent / name
            target.write_bytes(self.original)
            target.chmod(0o644)
            self.paths.append(target)
        self.data = {'origin': 'https://cloudstick.invalid', 'state': 'LOCAL_COMMISSIONED',
                     'installed_hashes': dict.fromkeys(self.names, origin.digest(self.original)),
                     'unrelated': {'checkpoint': 'preserve'}}
        self.record.write_text(json.dumps(self.data))
        self.patches = [patch.object(origin, 'DIRECTORY', self.directory),
                        patch.object(origin, 'RECORD', self.record),
                        patch.object(origin, 'FILES', self.names),
                        patch.object(account_setup, 'require_context'),
                        patch.object(filen_activate, 'check_root_directory'),
                        patch.object(tailscale_activate, 'load_installed_record', return_value=self.data),
                        patch.object(tailscale_activate, 'require_empty_routes'),
                        patch.object(tailscale_activate, 'read_status'),
                        patch.object(tailscale_activate, 'verified_origin', return_value='https://test.example.ts.net'),
                        patch.object(tailscale_activate, 'verify_protected_website'),
                        patch.object(origin.subprocess, 'run'),
                        patch.object(origin.os, 'fchown')]
        self.mocks = [p.start() for p in self.patches]
        for p in self.patches:
            self.addCleanup(p.stop)

    def open_fixture(self, name, expected):
        target = self.paths[self.names.index(name)]
        data = target.read_bytes()
        if origin.digest(data) != expected:
            raise origin.OriginChangeBlocked('Fixture no longer matches commissioning record')
        return os.open(target.parent, os.O_RDONLY | os.O_DIRECTORY), target, target.stat(), data

    def configure(self):
        with patch.object(origin, 'open_source', side_effect=self.open_fixture):
            origin.configure_origin('https://test.example.ts.net')

    def test_exact_replacements_backups_modes_and_record_survive_restrictive_umask(self):
        before = self.record.read_bytes()
        previous = os.umask(0o077)
        try:
            self.configure()
        finally:
            os.umask(previous)
        for index, target in enumerate(self.paths):
            self.assertEqual(target.read_bytes(), self.original.replace(b'cloudstick.invalid', b'test.example.ts.net'))
            self.assertEqual(stat.S_IMODE(target.stat().st_mode), 0o644)
            self.assertEqual((self.directory / f'{index}.original.py').read_bytes(), self.original)
        self.assertEqual((self.directory / 'state.original.json').read_bytes(), before)
        updated = json.loads(self.record.read_bytes())
        self.assertEqual(updated['unrelated'], self.data['unrelated'])
        self.assertEqual(updated['origin'], 'https://test.example.ts.net')
        self.assertEqual(updated['installed_hashes'], {n: origin.digest(p.read_bytes()) for n, p in zip(self.names, self.paths)})
        self.assertEqual((self.directory / 'VERIFIED').read_bytes(), b'LOCAL_AUTH_VERIFIED\n')
        self.mocks[10].assert_called_once()
        self.assertEqual(self.mocks[10].call_args.args[0], ['/usr/bin/systemctl', 'restart', 'cloudstick-direct-ui.service'])

    def test_origin_includes_recovery_labels_only_for_the_pinned_source(self):
        original = (Path(__file__).parents[1] / 'payload/home/pi/cloudstick-direct-v2/server.py').read_bytes()
        self.paths[0].write_bytes(original)
        self.data['installed_hashes'][self.names[0]] = origin.digest(original)
        self.record.write_text(json.dumps(self.data))
        self.configure()
        updated = self.paths[0].read_bytes()
        self.assertIn(b'Device recovery copies', updated)
        self.assertIn(b'Filen cloud backup', updated)
        self.assertNotIn(b'Backup & Recovery', updated)
        self.assertEqual((self.directory / '0.original.py').read_bytes(), original)
        self.assertEqual(origin.website_labels(original + b' '), original + b' ')

    def test_restart_failure_keeps_backups_without_success_marker_and_blocks_replay(self):
        self.mocks[10].side_effect = RuntimeError('synthetic restart failure')
        with self.assertRaises(RuntimeError):
            self.configure()
        self.assertTrue((self.directory / 'state.original.json').is_file())
        self.assertFalse((self.directory / 'VERIFIED').exists())
        with self.assertRaises(origin.OriginChangeBlocked):
            self.configure()
        self.assertEqual(self.mocks[10].call_count, 1)

    def test_changed_record_stops_before_replacement(self):
        self.record.write_text('{}')
        with self.assertRaises(origin.OriginChangeBlocked):
            self.configure()
        self.assertEqual(self.paths[0].read_bytes(), self.original)
        self.mocks[10].assert_not_called()

    def test_missing_template_stops_with_recovery_record(self):
        self.paths[0].write_bytes(b'UNCHANGED = True\n')
        self.data['installed_hashes'][self.names[0]] = origin.digest(self.paths[0].read_bytes())
        self.record.write_text(json.dumps(self.data))
        with self.assertRaises(origin.OriginChangeBlocked):
            self.configure()
        self.assertTrue((self.directory / 'state.original.json').exists())
        self.mocks[10].assert_not_called()

    def test_existing_nonlocal_installation_is_never_reconfigured(self):
        self.data['origin'] = 'https://other.example.ts.net'
        with self.assertRaises(origin.OriginChangeBlocked):
            self.configure()
        self.assertFalse(self.directory.exists())

    def test_changed_tailscale_identity_stops_before_claim(self):
        self.mocks[8].return_value = 'https://other.example.ts.net'
        with self.assertRaises(origin.OriginChangeBlocked):
            self.configure()
        self.assertFalse(self.directory.exists())

    def test_untrusted_opened_directory_is_rejected(self):
        # Exercise the real descriptor guard, with no production filesystem access.
        with (patch.object(origin.os, 'open', return_value=123), patch.object(origin.os, 'close') as close,
              patch.object(origin.os, 'fstat', return_value=self.root.stat()),
              patch.object(origin.Path, 'lstat', return_value=self.root.stat())):
            with self.assertRaises(origin.OriginChangeBlocked):
                origin.open_source('opt/example/file.py', '0' * 64)
        close.assert_called_once_with(123)

    def test_both_public_entry_paths_stop_on_incomplete_origin_transaction(self):
        import privileged_helper
        for via_ssh in (False, True):
            with (
                self.subTest(via_ssh=via_ssh),
                patch.object(tailscale_activate, '__file__', '/usr/lib/cloudstick-installer/setup/tailscale_activate.py'),
                patch.object(os, 'geteuid', return_value=0),
                patch('sys.flags', SimpleNamespace(isolated=1)),
                patch.object(privileged_helper, 'verify_trusted_tree'),
                patch.object(filen_activate, 'verify_local_installation'),
                patch.object(origin, 'check_prior_change', side_effect=origin.OriginChangeBlocked('incomplete')) as guard,
                patch('builtins.input') as prompt,
            ):
                with self.assertRaises(origin.OriginChangeBlocked):
                    tailscale_activate.activate_funnel(via_ssh=via_ssh)
                guard.assert_called_once()
                prompt.assert_not_called()
        self.mocks[10].assert_not_called()


if __name__ == '__main__':
    unittest.main()
