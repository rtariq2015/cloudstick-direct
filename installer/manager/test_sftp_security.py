"""SECURITY-REVIEW1 regressions; disposable data, no sockets or live context."""
import os
import stat
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import test_sftp_session
import test_sftp_transfer
from sftp_policy import (
    Refused,
    local_destination,
    local_directory_authority,
    local_stat,
    local_write_parent,
    manifest,
    metadata,
    safe_content,
)
from sftp_session import local_listing
from sftp_transfer import download
from test_sftp_transfer import private_local_data


class DestinationRules(unittest.TestCase):
    def test_actual_source_roots_refused_without_write_or_config_read(self):
        checkout = Path(__file__).resolve().parents[2]
        for relative in ('installer/manager/sftp_policy.py', 'installer/new-file', 'tools/new-file'):
            path = str(checkout / relative)
            with self.subTest(relative=relative), self.assertRaises(Refused):
                local_destination(path)
            with self.assertRaises(Refused):
                download(None, None, path, None, check=lambda: None, progress=lambda *args: None)
        # Source readability and metadata browsing remain separate policies.
        source = checkout / 'installer/manager/sftp_policy.py'
        self.assertEqual(safe_content(str(source)), str(source))
        self.assertEqual(local_stat(str(source)).st_size, source.stat().st_size)
        self.assertTrue(local_listing(str(source.parent))['entries'])
        items, _ = manifest([str(source)], local_stat, os.listdir)
        self.assertEqual(items[0].source, str(source))
        self.assertEqual(local_destination(str(checkout / 'disposable-data/file')),
                         str(checkout / 'disposable-data/file'))

    def test_shell_registry_trust_and_old_sensitive_denials_retained(self):
        for relative in ('.bashrc', '.profile', '.zshenv', '.cloudstick-manager/registry',
                         '.ssh/config', '.config/config', '.local/config', '.git/hooks/file',
                         'credentials/file', 'key.pem', 'disk.img'):
            with self.subTest(relative=relative), self.assertRaises(Refused):
                local_destination('/home/example/' + relative)
        with self.assertRaises(Refused):
            local_destination('/tmp/cloudstick-trust-synthetic/known_hosts')

    def test_directory_metadata_foreign_owner_and_unsafe_modes(self):
        def info(uid, mode):
            return SimpleNamespace(st_uid=uid, st_mode=stat.S_IFDIR | mode)
        with patch('sftp_policy.os.getuid', return_value=1000):
            for uid, mode, parent in ((1001, 0o700, False), (1001, 0o700, True),
                                      (1000, 0o777, True), (1000, 0o775, False),
                                      (0, 0o777, False), (0, 0o1777, True),
                                      (0, 0o755, True)):
                with self.subTest(uid=uid, mode=mode, parent=parent), self.assertRaises(Refused):
                    local_directory_authority(info(uid, mode), parent=parent)
            self.assertFalse(local_directory_authority(info(0, 0o755)))
            self.assertFalse(local_directory_authority(info(1000, 0o700), parent=True))
            self.assertTrue(local_directory_authority(info(0, 0o1777)))
            self.assertFalse(local_directory_authority(info(1000, 0o700), private_child=True))
            for uid, mode in ((0, 0o755), (1000, 0o755), (1001, 0o700)):
                with self.subTest(child=(uid, mode)), self.assertRaises(Refused):
                    local_directory_authority(info(uid, mode), private_child=True)

    def test_actual_sticky_shared_commit_parent_is_refused(self):
        with self.assertRaises(Refused):
            fd = local_write_parent('/tmp/synthetic-never-created')
            os.close(fd)

    def test_owned_private_child_under_sticky_ancestor(self):
        root = private_local_data(self)
        fd = local_write_parent(str(root / 'new'))
        os.close(fd)
        self.assertFalse((root / 'new').exists())


class ProtectedPlans(unittest.TestCase):
    setUp = test_sftp_session.Sessions.setUp
    plan = test_sftp_session.Sessions.plan
    confirm = test_sftp_session.Sessions.confirm

    def test_synthetic_roots_and_active_registry_refused_before_effects(self):
        # Only disposable source and sentinels. No actual code/config write attempt.
        (self.home / 'sentinel').write_bytes(b'remote replacement')
        with tempfile.TemporaryDirectory(prefix='.protected-') as directory:
            root = Path(directory)
            protected = root / 'app'
            protected.mkdir(mode=0o700)
            sentinel = protected / 'sentinel'
            sentinel.write_bytes(b'protected original')
            for destination in (protected, self.routes.registry.directory):
                with (patch('sftp_policy._APPLICATION_ROOTS', (protected,)),
                      self.assertRaises(Refused)):
                    self.plan('download', sources=['/home/pi/sentinel'], destination=str(destination),
                              conflict='replace')
            self.assertEqual(sentinel.read_bytes(), b'protected original')
            self.assertFalse(list(root.rglob('.cloudstick-part-*')))

    def test_every_recursive_resolved_target_denied_in_plan(self):
        root = private_local_data(self)
        tree = self.home / 'tree'
        tree.mkdir()
        (tree / 'blocked').write_bytes(b'remote')
        with (patch('sftp_policy._APPLICATION_ROOTS', (root / 'tree/blocked',)),
              self.assertRaises(Refused)):
            self.plan('download', sources=['/home/pi/tree'], destination=str(root))
        self.assertFalse((root / 'tree').exists())

    def test_destination_rule_rechecked_before_directory_creation(self):
        root = private_local_data(self)
        (self.home / 'tree').mkdir()
        plan = self.plan('download', sources=['/home/pi/tree'], destination=str(root))
        with (patch('sftp_policy._APPLICATION_ROOTS', (root / 'tree',)), self.assertRaises(Refused)):
            self.confirm(plan)
        self.assertFalse((root / 'tree').exists())
        jobs = [event for event in self.owner.events() if event['event'] == 'job']
        self.assertFalse(any(job['state'] == 'complete' for job in jobs))

    def test_substituted_part_never_reports_verified_completion(self):
        root = private_local_data(self)
        (self.home / 'file').write_bytes(b'remote bytes')
        destination = root / 'file'
        destination.write_bytes(b'old')
        plan = self.plan('download', sources=['/home/pi/file'], destination=str(root), conflict='replace')
        emit = self.owner._emit
        foreign = []

        def substitute(event, **fields):
            emit(event, **fields)
            if event == 'job' and fields['role'] == 'entry' and fields['state'] == 'committing':
                part = next(root.glob('.cloudstick-part-*'))
                part.rename(root / 'held-original')
                fd = os.open(part, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
                with os.fdopen(fd, 'wb') as stream:
                    stream.write(b'x' * len(b'remote bytes'))
                foreign.append(part)

        with patch.object(self.owner, '_emit', side_effect=substitute), self.assertRaises(Refused):
            self.confirm(plan, overwrite=True)
        self.assertEqual(destination.read_bytes(), b'old')
        self.assertEqual(foreign[0].read_bytes(), b'x' * len(b'remote bytes'))
        jobs = [event for event in self.owner.events() if event['event'] == 'job']
        self.assertFalse(any(job['state'] == 'complete' for job in jobs))
        self.assertTrue(all(job['verification'] == 'unverified' for job in jobs))

    def test_revoke_close_cancel_after_final_target_cannot_publish_grant(self):
        for action in ('revoke', 'cancel', 'close'):
            with self.subTest(action=action):
                plan = self.plan('authorize')
                target = self.owner._policy.target

                def final_validation(path, action=action, target=target, **kwargs):
                    result = target(path, **kwargs)
                    if kwargs.get('workspace_required', True):
                        if action == 'revoke':
                            self.owner.revoke_writes()
                        elif action == 'close':
                            self.owner.close()
                        else:
                            self.assertTrue(self.owner.cancel('c'))
                    return result

                with patch.object(self.owner._policy, 'target', side_effect=final_validation), self.assertRaises(Refused):
                    self.confirm(plan)
                self.assertFalse(self.owner.status()['writable'])
                self.assertTrue((self.home / 'CloudStick-Transfers').is_dir())
                self.owner._cancelled.clear()  # Emulate ordinary owner-loop cleanup only.
                with self.assertRaises(Refused):
                    self.plan('mkdir', destination='/home/pi/CloudStick-Transfers', name='revoked')
                if action == 'close':
                    # Close is terminal; use a fresh synthetic owner for the next case.
                    break


class DownloadSecurity(unittest.TestCase):
    setUp = test_sftp_transfer.Transfers.setUp
    up = test_sftp_transfer.Transfers.up

    def remote_item(self):
        self.up()
        return manifest([self.target], self.client.lstat, lambda _: [])[0][0]

    def test_owned_0777_nonsticky_destination_refused_before_staging(self):
        item = self.remote_item()
        with tempfile.TemporaryDirectory(prefix='.unsafe-') as directory:
            root = Path(directory)
            root.chmod(0o777)  # This newly-created disposable test directory only.
            sentinel = root / 'out'
            sentinel.write_bytes(b'old')
            requests = len(self.wire.requests)
            with self.assertRaises(Refused):
                download(self.client, item, str(sentinel), metadata(sentinel.stat()),
                         check=lambda: None, progress=lambda *args: None)
            self.assertEqual(sentinel.read_bytes(), b'old')
            self.assertEqual(len(self.wire.requests), requests)
            self.assertFalse(list(root.glob('.cloudstick-part-*')))

    def test_unsafe_ancestor_and_nofollow_rejected_before_staging(self):
        with tempfile.TemporaryDirectory(prefix='.unsafe-') as directory:
            root = Path(directory)
            child = root / 'child'
            child.mkdir(mode=0o700)
            root.chmod(0o777)
            with self.assertRaises(Refused):
                local_write_parent(str(child / 'out'))
            self.assertFalse((child / 'out').exists())

    def test_substituted_part_preserves_new_and_overwrite_destinations(self):
        root = private_local_data(self)
        item = self.remote_item()
        for overwrite in (False, True):
            with self.subTest(overwrite=overwrite):
                destination = root / ('overwrite' if overwrite else 'new')
                if overwrite:
                    destination.write_bytes(b'old destination')
                original = metadata(destination.stat()) if overwrite else None
                foreign = []

                def substitute(state, count, destination=destination, foreign=foreign):
                    if state == 'committing':
                        part = next(root.glob('.cloudstick-part-*'))
                        part.rename(root / ('held-old-' + destination.name))
                        fd = os.open(part, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
                        with os.fdopen(fd, 'wb') as stream:
                            stream.write(b'x' * item.metadata[3])
                        foreign.append(part)

                with self.assertRaises(Refused):
                    download(self.client, item, str(destination), original,
                             check=lambda: None, progress=substitute)
                self.assertEqual(foreign[0].read_bytes(), b'x' * item.metadata[3])
                if overwrite:
                    self.assertEqual(destination.read_bytes(), b'old destination')
                else:
                    self.assertFalse(destination.exists())
                foreign[0].unlink()  # Disposable foreign test artifact after assertion.

    def test_write_authority_rechecked_before_staging(self):
        root = private_local_data(self)
        item = self.remote_item()
        destination = root / 'out'

        def unsafe():
            root.chmod(0o777)

        requests = len(self.wire.requests)
        with self.assertRaises(Refused):
            download(self.client, item, str(destination), None,
                     check=unsafe, progress=lambda *args: None)
        self.assertEqual(len(self.wire.requests), requests)
        self.assertFalse(destination.exists())
        self.assertFalse(list(root.glob('.cloudstick-part-*')))

    def test_write_authority_rechecked_before_commit(self):
        root = private_local_data(self)
        item = self.remote_item()
        destination = root / 'out'
        destination.write_bytes(b'old')

        def unsafe(state, count):
            if state == 'committing':
                root.chmod(0o777)

        with self.assertRaises(Refused):
            download(self.client, item, str(destination), metadata(destination.stat()),
                     check=lambda: None, progress=unsafe)
        self.assertEqual(destination.read_bytes(), b'old')
        self.assertFalse(list(root.glob('.cloudstick-part-*')))


if __name__ == '__main__':
    unittest.main()
