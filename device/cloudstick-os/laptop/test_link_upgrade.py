"""Run against unpacked Link in a temporary home. Never authorize a real install."""
import fcntl
import io
import json
import os
import subprocess
import tarfile
import tempfile
import tkinter as tk
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import cloudstick_link as link
import github_release as gh
import link_upgrade as u
import start

OLD = '0.7.1~rc42.16~dev20.10'
NEW = '0.7.1~rc42.16~dev20.11'
DATA = b'example release'
DIGEST = u.release.digest(DATA)
TAG = 'cloudstick-link-20.11'
NAME = 'CloudStick-Link-dev20.11_all.deb'
OFFER = u.Offer(TAG, NEW, DIGEST, len(DATA))


class Releases(unittest.TestCase):
    def setUp(self):
        self.asset = {'name': NAME, 'size': len(DATA), 'state': 'uploaded', 'digest': 'sha256:' + DIGEST,
                          'browser_download_url': f'https://github.com/{gh.REPOSITORY}/releases/download/{TAG}/{NAME}'}
        self.entry = {'tag_name': TAG, 'assets': [self.asset], 'draft': False, 'prerelease': False,
                          'published_at': '2026-12-31T01:00:00Z', 'immutable': True, 'id': 123,
                          'url': f'https://api.github.com/repos/{gh.REPOSITORY}/releases/123'}
        self.releases = [self.entry]
        uri = f'pkg:github/{gh.REPOSITORY}@{TAG}'
        self.predicate = {'repository': gh.REPOSITORY, 'tag': TAG, 'purl': uri, 'databaseId': '123',
                              'ownerId': str(gh.OWNER_ID), 'repositoryId': str(gh.REPOSITORY_ID),
                              'packageId': str(gh.REPOSITORY_ID)}
        self.ref = {'ref': 'refs/tags/' + TAG, 'object': {'type': 'commit', 'sha': 'a'*40}}
        statement = {'predicate': self.predicate, '_type': 'https://in-toto.io/Statement/v1',
                     'predicateType': 'https://in-toto.io/attestation/release/v0.2',
                     'subject': [{'uri': uri, 'digest': {'sha1': 'a'*40}},
                                 {'name': NAME, 'digest': {'sha256': DIGEST}}]}
        self.auth = self.enterContext(patch.object(gh, 'authenticate', return_value=statement))
        self.enterContext(patch.object(u.transport, 'api', side_effect=lambda path, limit: json.dumps(
            self.releases if path.startswith('releases?') else self.ref).encode()))
        self.enterContext(patch.object(u.transport, 'proof', return_value=b'{}'))
        self.download = self.enterContext(patch.object(u.transport, 'get', return_value=DATA))
        self.package = self.enterContext(patch.object(u, 'package', return_value=NEW))

    def test_public_only_and_pi_only_releases_do_not_mask_link(self):
        later = dict(self.entry, published_at='2027-01-01T00:00:00Z')
        self.releases += [dict(later, draft=True), dict(later, prerelease=True),
                          dict(later, tag_name='cloudstick-r22', assets=[])]
        self.assertEqual(u.candidate(), (OFFER, DATA))
        self.auth.assert_called_once()

    def test_bad_metadata_never_downloaded(self):
        for changes in ({'draft': True}, {'prerelease': True}, {'immutable': False}, {'url': 'other'},
                        {'assets': [self.asset]*2}, {'assets': [dict(self.asset, digest=None)]},
                        {'assets': [dict(self.asset, size=u.release.LIMIT+1)]},
                        {'assets': [dict(self.asset, browser_download_url='other')]}):
            with self.subTest(fields=list(changes)):
                self.releases = [dict(self.entry, **changes)]
                with self.assertRaises(u.ERRORS):
                    u.candidate()
        self.download.assert_not_called()

    def test_identity_and_proof_must_agree(self):
        with patch.dict(self.predicate, repository='other'), self.assertRaises(ValueError):
            u.candidate()
        with patch.dict(self.ref['object'], sha='b'*40), self.assertRaises(ValueError):
            u.candidate()
        self.auth.side_effect = ValueError
        with self.assertRaises(ValueError):
            u.candidate()
        self.download.assert_not_called()

    def test_changed_bytes_never_opened(self):
        self.download.return_value = b'x'*len(DATA)
        with self.assertRaises(ValueError):
            u.candidate()
        self.package.assert_not_called()

    def test_mislabelled_version(self):
        self.package.return_value = OLD
        with self.assertRaises(ValueError):
            u.candidate()


class Installer(unittest.TestCase):
    def setUp(self):
        self.target = Path(self.enterContext(tempfile.TemporaryDirectory())) / 'client/profile.json'
        self.enterContext(patch.object(u, 'VERSION', OLD))
        self.enterContext(patch.object(u, 'HERE', Path('/usr/share/cloudstick-link')))
        self.enterContext(patch.object(link, 'other_link_window', return_value=False))
        self.installed = self.enterContext(patch.object(u, 'installed', return_value=OLD))
        self.probe = self.enterContext(patch.object(u, 'probe', return_value=(OFFER, DATA)))
        self.plan = self.enterContext(patch.object(u, 'preflight', return_value=({'sample': DIGEST}, DIGEST)))
        self.enterContext(patch.object(u, 'matches', return_value=True))
        self.enterContext(patch.object(u, 'database', return_value=DIGEST))
        self.apply = self.enterContext(patch.object(u, 'sealed_install', return_value=0))
        self.marker = self.enterContext(patch.object(u, 'MARKER', self.target.with_name('marker')))

    def test_debian_comparison(self):
        self.assertFalse(u.newer(OLD.replace('20.10', '20.2'), OLD))
        self.assertFalse(u.newer(OLD, OLD))
        self.assertEqual(u.check(), (OFFER, True))
        with self.assertRaises(ValueError):
            u.install(self.target, u.Offer(TAG, OLD, DIGEST, len(DATA)))
        self.apply.assert_not_called()

    def test_changed_after_consent(self):
        self.probe.return_value = (u.Offer(TAG, NEW, 'b'*64, len(DATA)), DATA)
        with self.assertRaisesRegex(u.Unavailable, 'changed'):
            u.install(self.target, OFFER)
        self.plan.assert_not_called()
        self.apply.assert_not_called()

    def test_pending_or_concurrent_update(self):
        with patch.object(u.delivery, 'install_hold', return_value='busy'), self.assertRaises(u.Unavailable):
            u.install(self.target, OFFER)
        with link.profile_lock(self.target), self.assertRaises(link.ProfileChanged):
            u.install(self.target, OFFER)
        self.installed.side_effect = [OLD, NEW]
        with self.assertRaises(ValueError):
            u.install(self.target, OFFER)
        self.apply.assert_not_called()

    def test_cancelled_or_failed(self):
        for code in (126, 127, 1, 0):
            with self.subTest(code=code), self.assertRaises(u.Unavailable):
                self.apply.return_value = code
                u.install(self.target, OFFER)

    def test_unconfigured_package_after_attempt(self):
        self.installed.side_effect = [OLD, OLD, ValueError(), ValueError()]
        with self.assertRaisesRegex(u.Unavailable, 'repair'):
            u.install(self.target, OFFER)

    def test_other_laptop_software_changed(self):
        with patch.object(u, 'database', return_value='2'*64):
            self.marker.parent.mkdir(mode=0o700)
            self.marker.write_text(OLD)
            self.apply.return_value = 1
            with self.assertRaisesRegex(u.Unavailable, 'Other laptop software'):
                u.install(self.target, OFFER)

    def test_installed_bytes_also_have_to_match(self):
        self.installed.side_effect = [OLD, OLD, NEW, NEW]
        with patch.object(u, 'matches', return_value=False), self.assertRaisesRegex(u.Unavailable, 'repair'):
            u.install(self.target, OFFER)

    def test_success_only_after_verification(self):
        def update(data, snapshot):
            self.assertEqual(data, DATA)
            self.installed.return_value = NEW
            self.marker.write_text(NEW)
            return 0
        self.apply.side_effect = update
        self.assertEqual(u.install(self.target, OFFER), NEW)
        self.apply.assert_called_once_with(DATA, DIGEST)
        self.probe.assert_called_once()
        self.plan.assert_called_once_with(DATA, OFFER)


class PackagePolicy(unittest.TestCase):
    def member(self, name, *, control=False, mode=0o644, kind=tarfile.REGTYPE, owner=0):
        stream = io.BytesIO()
        with tarfile.open(mode='w', fileobj=stream) as archive:
            member = tarfile.TarInfo('./' + name)
            member.mode, member.uid, member.type = mode, owner, kind
            archive.addfile(member)
        return u.members(stream.getvalue(), control)

    def test_only_link_content(self):
        file = u.BASE + 'start.py'
        self.assertEqual(self.member(file), {file: b''})
        for name in ('usr/bin/unrelated', 'etc/unrelated', u.BASE + '../other.py', 'postinst'):
            with self.subTest(name=name), self.assertRaises(ValueError):
                self.member(name, control=name == 'postinst')
        for mode in (0o666, 0o4755, 0o777):
            with self.subTest(mode=mode), self.assertRaises(ValueError):
                self.member(file, mode=mode)
        for kind in (tarfile.SYMTYPE, tarfile.LNKTYPE, tarfile.CHRTYPE, tarfile.FIFOTYPE):
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                self.member(file, kind=kind)
        with self.assertRaises(ValueError):
            self.member(file, owner=1000)

    def test_no_untrusted_hook_arguments(self):
        with self.assertRaises(ValueError):
            u.transaction_guard('incorrect')
        self.assertIn(DIGEST, u.transaction_guard(DIGEST))

    def test_extra_package_and_stale_database_block_install(self):
        plan = f'Inst {u.APP} [old] ({NEW} local [all])\nConf {u.APP} ({NEW} local [all])'
        with patch.object(u, 'package', return_value=NEW), patch.object(u, 'inventory', return_value={}), \
             patch.object(u, 'database', return_value=DIGEST) as status, patch.object(u, 'output') as simulate:
            simulate.return_value = plan + '\nInst other (new)'
            with self.assertRaises(u.Unavailable):
                u.preflight(DATA, OFFER)
            simulate.return_value = plan
            status.side_effect = ['before', 'after']
            with self.assertRaises(ValueError):
                u.preflight(DATA, OFFER)


class Process(unittest.TestCase):
    def test_fd_sealed_and_closed(self):
        def intercept(args, **kwargs):
            self.assertEqual(args[:-1], ['/usr/bin/pkexec', '--disable-internal-agent', '/usr/bin/dpkg',
                                         '--refuse-downgrade', '--skip-same-version', '--pre-invoke=' + u.transaction_guard(DIGEST),
                                         '--install'])
            self.path = Path(args[-1])
            self.assertEqual(self.path.read_bytes(), DATA)
            fd = int(self.path.name)
            self.assertTrue(fcntl.fcntl(fd, fcntl.F_GET_SEALS) & fcntl.F_SEAL_WRITE)
            with self.assertRaises(OSError):
                os.write(fd, b'x')
            return SimpleNamespace(returncode=126)
        with patch.object(u.subprocess, 'run', side_effect=intercept):
            self.assertEqual(u.sealed_install(DATA, DIGEST), 126)
        self.assertFalse(self.path.exists())

    def test_timeout_or_unverified_release(self):
        with patch.object(u.subprocess, 'run', side_effect=subprocess.TimeoutExpired('check', 75)), self.assertRaises(u.Unavailable):
            u.probe()
        for code in [1, 2, -9]:
            with patch.object(u.subprocess, 'run', return_value=SimpleNamespace(returncode=code)), self.assertRaises(u.Unavailable):
                u.probe()


def find_button(widget):
    for child in widget.winfo_children():
        if child.winfo_class() == 'TButton' and str(child['text']).strip() == 'Update Link':
            return child
        found = find_button(child)
        if found is not None:
            return found
    return None


class UpdateDialog(unittest.TestCase):
    def setUp(self):
        self.target = Path(self.enterContext(tempfile.TemporaryDirectory())) / 'client/profile.json'
        self.root = tk.Tk()
        self.addCleanup(self.root.destroy)
        self.enterContext(patch.object(u, 'VERSION', OLD))
        self.check = self.enterContext(patch.object(u, 'check', return_value=(OFFER, True)))
        self.install = self.enterContext(patch.object(u, 'install', return_value=NEW))
        self.background = self.enterContext(patch.object(link, 'background',
            side_effect=lambda root, work, done, fail: done(work())))
        self.enterContext(patch.object(link, 'exchange', side_effect=AssertionError))
        start.show(self.root, self.target)
        self.root.update()
        self.button = find_button(self.root)
        self.assertTrue(self.button.winfo_ismapped())
        self.button.invoke()
        self.root.update()
        self.dialog = self.root.link_update

    def test_two_separate_choices(self):
        d = self.dialog
        self.check.assert_not_called()
        d.action.invoke()
        self.assertEqual(d.action['text'], 'Install update')
        self.install.assert_not_called()
        d.action.invoke()
        d.start()
        self.install.assert_called_once_with(self.target, OFFER)
        self.assertEqual(d.title['text'], 'Link is updated')
        self.assertTrue(d.exit_required)

    def test_older_release_and_retry(self):
        self.check.side_effect = [u.Unavailable('Offline'), (OFFER, False)]
        self.dialog.action.invoke()
        self.assertEqual(self.dialog.title['text'], 'Check unavailable')
        self.dialog.action.invoke()
        self.assertEqual(self.dialog.title['text'], 'No update needed')
        self.assertIsNone(self.dialog.offer)
        self.install.assert_not_called()

    def test_closed_check_cannot_reopen(self):
        self.background.side_effect = None
        self.dialog.action.invoke()
        self.dialog.close()
        self.button.invoke()
        self.dialog.finish((OFFER, True))
        self.assertIsNone(self.root.link_update.offer)
        self.install.assert_not_called()

    def test_during_install_close_is_blocked(self):
        self.dialog.action.invoke()
        self.background.side_effect = None
        self.dialog.action.invoke()
        self.dialog.close()
        self.assertTrue(self.dialog.win.winfo_exists())
        self.dialog.finish(u.Unavailable('Cancelled'))
        self.assertTrue(self.dialog.exit_required)
        self.assertNotEqual(self.dialog.title['text'], 'Link is updated')
