"""Offline maintainer-script tests. Only a temporary unit tree is writable."""
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import updater_hooks as hooks


class Migration(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.units = self.root / 'usr/lib/systemd/system'
        self.units.mkdir(parents=True)
        self.local = self.root / 'etc/systemd/system'
        self.local.mkdir(parents=True)
        for unit in [hooks.TIMER, *hooks.RECOVERY, 'cloudstick-update.service']:
            shutil.copyfile(Path(__file__).with_name(unit), self.units / unit)
        self.state = self.root / 'state'
        self.state.mkdir()
        self.enterContext(patch.object(hooks, 'ROOT', self.state))
        self.enterContext(patch.object(hooks, 'SYSTEM', self.root))
        run = subprocess.run

        def isolated(cmd, **kwargs):
            self.assertEqual(cmd[:2], ['/usr/bin/systemctl', '--root=/'])
            self.assertIn(cmd[2], ['enable', 'is-enabled'])
            return run([cmd[0], '--root=' + str(self.root), *cmd[2:]], **kwargs)

        self.enterContext(patch.object(hooks.subprocess, 'run', side_effect=isolated))
        is_dir = Path.is_dir
        self.enterContext(patch.object(Path, 'is_dir',
                                       lambda path: path != Path('/run/systemd/system') and is_dir(path)))

    def legacy(self):
        for target, name in [('timers', hooks.TIMER), ('multi-user', hooks.RECOVERY[0])]:
            folder = self.local / (target + '.target.wants')
            folder.mkdir()
            (folder / name).symlink_to('/usr/lib/systemd/system/' + name)

    def test_worker_mask_before_upgrade(self):
        self.legacy()
        mask = self.local / hooks.WORKER
        mask.symlink_to('/dev/null')
        with self.assertRaises(SystemExit):
            hooks.transition('upgrade')
        self.assertEqual(str(mask.readlink()), '/dev/null')
        self.assertFalse((self.state / 'transaction.json').exists())

    def test_local_start_rules_keep_guard_until_resolved(self):
        self.legacy()
        path = self.state / 'transaction.json'
        original = b'{"phase":"confirmed","revision":10}\n'
        path.write_bytes(original)
        hooks.transition('upgrade')
        saved = path.read_bytes()
        for name in (hooks.RECOVERY[1], 'cloudstick-.service', 'service', hooks.TIMER):
            with self.subTest(name=name):
                rule = self.local / (name + '.d') / 'custom.conf'
                rule.parent.mkdir()
                content = '[Unit]\nConditionPathExists=/run/example\n'
                rule.write_text(content)
                with self.assertRaises(SystemExit):
                    hooks.transition('configure')
                self.assertEqual(path.read_bytes(), saved)
                self.assertEqual(rule.read_text(), content)
                rule.unlink()
        hooks.transition('configure')
        self.assertEqual(path.read_bytes(), original)

    def test_loaded_worker_must_be_the_expected_service(self):
        fields = {'LoadState': 'loaded', 'NeedDaemonReload': 'no', 'DropInPaths': '',
                  'FragmentPath': str(self.units / hooks.WORKER)}
        with patch.object(hooks.subprocess, 'run') as run:
            for change in ({}, {'LoadState': 'masked'}, {'DropInPaths': '/example.conf'},
                           {'NeedDaemonReload': 'yes'}, {'FragmentPath': str(self.units / hooks.RECOVERY[0])}):
                with self.subTest(change=change):
                    run.return_value.stdout = '\n'.join(f'{k}={v}' for k, v in (fields | change).items())
                    if change:
                        with self.assertRaises(SystemExit):
                            hooks.check_loaded(hooks.WORKER)
                    else:
                        hooks.check_loaded(hooks.WORKER)

    def test_upgrade_twice(self):
        self.legacy()
        self.assertFalse(hooks.enabled(hooks.RECOVERY[1]))
        for _ in range(2):
            hooks.register()
            self.assertTrue(all(hooks.enabled(unit) for unit in hooks.RECOVERY))

    def test_disabled_stays_disabled(self):
        hooks.register()
        self.assertFalse(any(hooks.enabled(u) for u in [hooks.TIMER, *hooks.RECOVERY]))

    def test_masked_timer_stays_masked(self):
        (self.local / hooks.TIMER).symlink_to('/dev/null')
        hooks.register()
        self.assertFalse(hooks.enabled(hooks.RECOVERY[1]))

    def test_no_override_of_masked_resume(self):
        self.legacy()
        (self.local / hooks.RECOVERY[1]).symlink_to('/dev/null')
        with self.assertRaises(SystemExit):
            hooks.register()

    def test_verify_after_enable(self):
        with (patch.object(hooks, 'enabled', side_effect=[True, True, False, True, False]),
              patch.object(hooks.subprocess, 'run'), self.assertRaises(SystemExit)):
            hooks.register()

    def test_incomplete_update_blocks_replacement(self):
        for phase in ('preparing', 'trial', 'restoring', 'resuming', 'attention', 'unknown'):
            (self.state / 'transaction.json').write_text(json.dumps({'phase': phase}))
            with self.assertRaises(SystemExit):
                hooks.check_idle()

    def test_hold_blocks_even_after_commit(self):
        (self.state / 'transaction.json').write_text('{"phase":"confirmed"}')
        hooks.check_idle()
        (self.state / 'hold').touch()
        with self.assertRaises(SystemExit):
            hooks.check_idle()

    def test_rescue_only_is_not_normal_boot(self):
        self.legacy()
        wrong = self.local / 'rescue.target.wants'
        wrong.mkdir()
        unit = hooks.RECOVERY[0]
        (self.local / 'multi-user.target.wants' / unit).rename(wrong / unit)
        with self.assertRaises(SystemExit):
            hooks.register()
        self.assertTrue((wrong / unit).is_symlink())

    def test_wrong_destination(self):
        self.legacy()
        link = self.local / 'multi-user.target.wants' / hooks.RECOVERY[0]
        link.unlink()
        link.symlink_to('/usr/lib/systemd/system/' + hooks.RECOVERY[1])
        with self.assertRaises(SystemExit):
            hooks.check_link(hooks.RECOVERY[0])

    def test_interrupted_registration_and_retry(self):
        path = self.state / 'transaction.json'
        original = b'{"revision": 45, "phase": "recovered"}\n'
        path.write_bytes(original)
        hooks.transition('upgrade')
        saved = path.read_bytes()
        self.assertEqual(json.loads(saved)['phase'], hooks.MIGRATION)
        with patch.object(hooks, 'register', side_effect=SystemExit(1)), self.assertRaises(SystemExit):
            hooks.transition('configure')
        self.assertEqual(path.read_bytes(), saved)
        hooks.transition('upgrade')
        hooks.transition('configure')
        self.assertEqual(path.read_bytes(), original)

    def test_corrupt_saved_state(self):
        path = self.state / 'transaction.json'
        hooks.transition('install')
        saved = json.loads(path.read_bytes())
        saved['previous'] = '{"phase":"ready","revision":0}'
        path.write_text(json.dumps(saved))
        with self.assertRaises(SystemExit):
            hooks.transition('configure')
        self.assertEqual(json.loads(path.read_bytes()), saved)

    def test_no_prior_journal(self):
        hooks.transition('install')
        hooks.transition('configure')
        self.assertFalse((self.state / 'transaction.json').exists())
