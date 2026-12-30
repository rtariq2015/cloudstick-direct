"""Offline maintainer-script tests. Only a temporary unit tree is writable."""
import fcntl
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import updater_hooks as hooks


class Removal(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.journal = self.root / 'transaction.json'
        self.fence = self.root / hooks.REMOVAL
        self.enterContext(patch.object(hooks, 'ROOT', self.root))
        self.enterContext(patch.object(hooks, 'SYSTEM', self.root))
        self.enterContext(patch.object(hooks, 'check_root'))  # Unprivileged fixture.
        self.enterContext(patch.object(hooks.subprocess, 'run', side_effect=AssertionError('service call')))

    def refused(self):
        before = {p.name: p.read_bytes() for p in self.root.iterdir() if p.name != 'lock'}
        with self.assertRaises(SystemExit):
            hooks.main('prerm', 'remove')
        # dpkg attempts to restore the installed package even on prerm failure.
        hooks.main('postinst', 'abort-remove')
        self.assertEqual(before, {p.name: p.read_bytes() for p in self.root.iterdir() if p.name != 'lock'})

    def test_busy_refusal_keeps_package_configured(self):
        with (self.root / 'lock').open('a') as peer:
            fcntl.flock(peer, fcntl.LOCK_EX)
            self.refused()

    def test_interrupted_and_unknown_states(self):
        for phase in ('preparing', 'trial', 'restoring', 'resuming', 'attention', 'unknown'):
            with self.subTest(phase=phase):
                self.journal.write_text(json.dumps({'phase': phase}))
                self.refused()
        for phase in hooks.IDLE:
            with self.subTest(pending=phase):
                self.journal.write_text(json.dumps({'phase': phase, 'pending_report': 'waiting'}))
                self.refused()
        self.journal.write_bytes(b'{"phase":"confirmed"}\n')
        for name in ('hold', hooks.SNAPSHOT):
            with self.subTest(name=name):
                marker = self.root / name
                marker.write_bytes(b'keep')
                self.refused()
                marker.unlink()

    def test_migration_cannot_be_removed_or_purged(self):
        hooks.main('preinst', 'install')
        saved = self.journal.read_bytes()
        self.refused()
        for action in ('remove', 'purge'):
            with self.assertRaises(SystemExit):
                hooks.main('postrm', action)
        self.assertEqual(self.journal.read_bytes(), saved)

    def test_idle_remove_abort_retry_and_purge_preserve_exact_journal(self):
        for phase in (None, *hooks.IDLE):
            with self.subTest(phase=phase):
                if phase:
                    self.journal.write_text(json.dumps({'phase': phase, 'revision': 9}) + '\n')
                before = self.journal.read_bytes() if phase else None
                for callback in (('postinst', 'abort-remove'), ('postrm', 'remove')):
                    hooks.main('prerm', 'remove')
                    self.assertTrue(self.fence.is_file())
                    # Resume a removal interrupted just after prerm.
                    hooks.main('prerm', 'remove')
                    hooks.main(*callback)
                    self.assertFalse(self.fence.exists())
                    self.assertEqual(self.journal.read_bytes() if self.journal.exists() else None, before)
                hooks.main('postrm', 'purge')
                self.assertEqual(self.journal.read_bytes() if self.journal.exists() else None, before)

    def test_failed_configure_retains_fence_until_success(self):
        hooks.main('prerm', 'remove')
        hooks.main('preinst', 'install')
        with patch.object(hooks, 'register', side_effect=SystemExit(1)), self.assertRaises(SystemExit):
            hooks.main('postinst', 'configure')
        self.assertTrue(self.fence.exists())
        self.assertEqual(json.loads(self.journal.read_bytes())['phase'], hooks.MIGRATION)
        with patch.object(hooks, 'register'):
            hooks.main('postinst', 'configure')
        self.assertFalse(self.fence.exists())
        self.assertFalse(self.journal.exists())

    def test_only_incoming_preinst_begins_upgrade(self):
        self.journal.write_bytes(b'{"phase":"recovered"}\n')
        before = self.journal.read_bytes()
        hooks.main('prerm', 'upgrade', 'future-version')
        self.assertEqual(self.journal.read_bytes(), before)
        with patch.object(hooks, 'installed_tree', return_value={}):
            hooks.main('preinst', 'upgrade', hooks.VERSIONS[-1])
            saved = self.journal.read_bytes()
            self.assertEqual(json.loads(saved)['phase'], hooks.MIGRATION)
            self.refused()
            hooks.main('postrm', 'upgrade', 'future-version')
            self.assertEqual(self.journal.read_bytes(), saved)
            hooks.main('postrm', 'abort-upgrade', hooks.VERSIONS[-1])
        self.assertEqual(self.journal.read_bytes(), before)
        self.assertFalse((self.root / hooks.SNAPSHOT).exists())

    def test_fence_blocks_entry_points_after_prerm_releases_lock(self):
        import device_update as device
        import private_install

        hooks.main('prerm', 'remove')
        with (patch.object(device, 'ROOT', self.root), patch.object(device, 'STATE', self.journal),
              patch.object(device, 'PUBLIC', self.root), patch.object(device, 'trusted'),
              patch.object(device.os, 'umask'), patch.object(device, 'cycle') as cycle,
              patch.object(device, 'resume') as resume, patch.object(device, 'publish_pending') as publish,
              patch.object(private_install.bundle, 'verify') as verify):
            for args in ([], ['--recover'], ['--resume']):
                with patch.object(device.sys, 'argv', ['test', *args]), self.assertRaises(SystemExit) as error:
                    device.main(bool(args))
                self.assertEqual(error.exception.code, 75)
            self.assertEqual(private_install.apply(b'lab', device.release.digest(b'lab')), 'recovery-required')
            for operation in (cycle, resume, publish, verify):
                operation.assert_not_called()
        self.assertTrue(self.fence.is_file())
        self.assertFalse(self.journal.exists())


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

    def abort_fixture(self, previous=b'{"phase":"confirmed","revision":12}\n'):
        app = self.root / 'usr/lib/cloudstick-updater'
        app.mkdir(parents=True)
        (app / 'old.py').write_text('old payload')
        (app / 'old.py').chmod(0o644)
        journal = self.state / 'transaction.json'
        if previous is not None:
            journal.write_bytes(previous)
        hooks.transition('upgrade', hooks.VERSIONS[2])
        return app, journal

    def test_abort_exact_restoration_without_service_calls(self):
        for previous in (None, b'{"phase":"confirmed","revision":12}\n'):
            with self.subTest(previous=previous):
                app, journal = self.abort_fixture(previous)
                with patch.object(hooks.subprocess, 'run', side_effect=AssertionError('service call')):
                    hooks.transition('abort-upgrade', hooks.VERSIONS[2])
                self.assertEqual(journal.read_bytes() if journal.exists() else None, previous)
                self.assertFalse((self.state / hooks.SNAPSHOT).exists())
                shutil.rmtree(app)

    def test_abort_retry_after_interruption_on_either_side_of_migration(self):
        version = hooks.VERSIONS[2]
        snapshot = self.state / hooks.SNAPSHOT
        journal = self.state / 'transaction.json'
        replace = hooks.replace_journal

        def stop_after_restore(text):
            replace(text)
            raise OSError('interrupted after restore')

        for previous in (None, b'{"phase":"confirmed","revision":12}\r\n'):
            for point in ('before-migration', 'after-restore'):
                with self.subTest(previous=previous, point=point):
                    journal.unlink(missing_ok=True)
                    if point == 'before-migration':
                        with patch.object(hooks, 'replace_journal', side_effect=OSError), self.assertRaises(OSError):
                            self.abort_fixture(previous)
                    else:
                        self.abort_fixture(previous)
                        with (patch.object(hooks, 'replace_journal', side_effect=stop_after_restore),
                              self.assertRaises(OSError)):
                            hooks.transition('abort-upgrade', version)
                    self.assertTrue(snapshot.exists())
                    with self.assertRaises(SystemExit):
                        hooks.check_idle(removing=True)
                    with patch.object(hooks, 'replace_journal', side_effect=AssertionError):
                        hooks.transition('abort-upgrade', version)
                        hooks.transition('abort-upgrade', version)
                    self.assertEqual(journal.read_bytes() if journal.exists() else None, previous)
                    self.assertFalse(snapshot.exists())
                    hooks.transition('remove')
                    hooks.transition('abort-remove')
                    shutil.rmtree(self.root / 'usr/lib/cloudstick-updater')

    def test_orphan_snapshot_requires_exact_history_version_and_payload(self):
        app, journal = self.abort_fixture()
        version = hooks.VERSIONS[2]
        snapshot = self.state / hooks.SNAPSHOT
        saved = snapshot.read_bytes()
        original = json.loads(saved)['previous'].encode()
        for changed in (None, original.replace(b'12', b'13'), original.replace(b'\n', b'\r\n')):
            hooks.replace_journal(changed.decode() if changed else None)
            with self.assertRaises(SystemExit):
                hooks.transition('abort-upgrade', version)
            self.assertEqual(journal.read_bytes() if journal.exists() else None, changed)
            self.assertEqual(snapshot.read_bytes(), saved)
        journal.write_bytes(original)
        with self.assertRaises(SystemExit):
            hooks.transition('abort-upgrade', hooks.VERSIONS[-1])
        (app / 'old.py').write_text('different')
        with self.assertRaises(SystemExit):
            hooks.transition('abort-upgrade', version)
        self.assertEqual(snapshot.read_bytes(), saved)

    def test_retry_after_interruption_reuses_only_the_exact_snapshot(self):
        version = hooks.VERSIONS[2]
        snapshot = self.state / hooks.SNAPSHOT
        journal = self.state / 'transaction.json'
        for previous in (None, b'{"phase":"confirmed","revision":12}\r\n'):
            for point in ('before-migration', 'after-restore'):
                with self.subTest(previous=previous, point=point):
                    journal.unlink(missing_ok=True)
                    if point == 'before-migration':
                        with patch.object(hooks, 'replace_journal', side_effect=OSError), self.assertRaises(OSError):
                            self.abort_fixture(previous)
                    else:
                        self.abort_fixture(previous)
                        hooks.replace_journal(hooks.check_idle())
                    app = self.root / 'usr/lib/cloudstick-updater'
                    original = snapshot.stat().st_ino, snapshot.read_bytes()
                    payload = app / 'old.py'
                    for fault in ('mode', 'history', 'version', 'missing-version', 'install'):
                        with self.subTest(fault=fault):
                            payload.chmod(0o600 if fault == 'mode' else 0o644)
                            if fault == 'history':
                                hooks.replace_journal('{"phase":"confirmed","revision":13}\n')
                            else:
                                hooks.replace_journal(previous.decode() if previous else None)
                            current = journal.read_bytes() if journal.exists() else None
                            supplied = {'version': hooks.VERSIONS[-1], 'missing-version': None}.get(fault, version)
                            with patch.object(hooks, 'replace_journal', side_effect=AssertionError):
                                if fault != 'install':
                                    with self.assertRaises(SystemExit):
                                        hooks.transition('abort-upgrade', supplied)
                                with self.assertRaises(SystemExit):
                                    hooks.transition('install' if fault == 'install' else 'upgrade', supplied)
                            self.assertEqual((snapshot.stat().st_ino, snapshot.read_bytes()), original)
                            self.assertEqual(journal.read_bytes() if journal.exists() else None, current)
                    hooks.transition('upgrade', version)
                    self.assertEqual((snapshot.stat().st_ino, snapshot.read_bytes()), original)
                    self.assertEqual(json.loads(journal.read_bytes())['phase'], hooks.MIGRATION)
                    hooks.transition('abort-upgrade', version)
                    self.assertEqual(journal.read_bytes() if journal.exists() else None, previous)
                    self.assertFalse(snapshot.exists())
                    shutil.rmtree(app)

    def test_retry_refuses_unsafe_snapshot(self):
        _, journal = self.abort_fixture()
        hooks.replace_journal(hooks.check_idle())
        original = journal.read_bytes()
        snapshot = self.state / hooks.SNAPSHOT
        saved = snapshot.read_bytes()
        other = self.state / 'copy'
        other.write_bytes(saved)
        other.chmod(0o600)
        for fault in ('permissions', 'hardlink', 'symlink', 'dangling', 'malformed'):
            with self.subTest(fault=fault):
                snapshot.unlink()
                if fault == 'permissions':
                    snapshot.write_bytes(saved)
                    snapshot.chmod(0o644)
                elif fault == 'hardlink':
                    snapshot.hardlink_to(other)
                elif fault == 'malformed':
                    snapshot.write_bytes(b'{')
                    snapshot.chmod(0o600)
                else:
                    snapshot.symlink_to(other if fault == 'symlink' else self.state / 'missing')
                before = snapshot.lstat()
                with self.assertRaises((SystemExit, ValueError)):
                    hooks.transition('upgrade', hooks.VERSIONS[2])
                self.assertEqual(snapshot.lstat(), before)
                self.assertEqual(journal.read_bytes(), original)
                self.assertEqual(other.read_bytes(), saved)

    def test_abort_uncertain_payload_and_hold_preserve_marker(self):
        app, journal = self.abort_fixture()
        saved = journal.read_bytes()
        payload = app / 'old.py'
        for fault in ('changed', 'extra', 'missing', 'mode', 'hold', 'version'):
            with self.subTest(fault=fault):
                payload.write_text('old payload')
                payload.chmod(0o644)
                if fault == 'changed':
                    payload.write_text('wrong payload')
                if fault == 'extra':
                    (app / 'extra.py').touch()
                if fault == 'missing':
                    payload.unlink()
                if fault == 'mode':
                    payload.chmod(0o600)
                if fault == 'hold':
                    (self.state / 'hold').touch()
                with self.assertRaises(SystemExit):
                    hooks.transition('abort-upgrade', 'unknown' if fault == 'version' else hooks.VERSIONS[2])
                self.assertEqual(journal.read_bytes(), saved)
                (app / 'extra.py').unlink(missing_ok=True)
                (self.state / 'hold').unlink(missing_ok=True)

    def test_snapshot_not_overwritten_by_retry_and_removed_on_configure(self):
        app, journal = self.abort_fixture()
        snapshot = self.state / hooks.SNAPSHOT
        saved = snapshot.read_bytes()
        (app / 'old.py').write_text('new payload')
        hooks.transition('upgrade', hooks.VERSIONS[2])
        self.assertEqual(snapshot.read_bytes(), saved)
        hooks.transition('configure')
        self.assertFalse(snapshot.exists())
        hooks.transition('upgrade', hooks.VERSIONS[-1])
        hooks.transition('abort-upgrade', hooks.VERSIONS[-1])
        self.assertEqual(json.loads(journal.read_bytes())['phase'], 'confirmed')

    def test_unknown_version_fails_before_marker(self):
        app = self.root / 'usr/lib/cloudstick-updater'
        app.mkdir(parents=True)
        with self.assertRaises(SystemExit):
            hooks.transition('upgrade', 'unknown')
        self.assertFalse((self.state / 'transaction.json').exists())

    def test_no_prior_journal(self):
        hooks.transition('install')
        hooks.transition('configure')
        self.assertFalse((self.state / 'transaction.json').exists())
