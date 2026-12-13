"""Offline release and recovery contracts for the two package architectures."""
import copy
import hashlib
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import desktop_update as update
from github_release import GitHubRejected
from product_release import CORE, DESKTOP_RUNTIME, ProductReleases, github_asset_name, validate_product
from release_auth import canonical, validate_manifest, validate_desktop_manifest, ReleaseRejected
from sd_install import helper_artifact, SDRejected


def fixture():
    helper = dict(CORE, version='0.7.0~rc8', filename='cloudstick-installer_0.7.0~rc8_all.deb',
                  source_commit='a' * 40, sha256='b' * 64)
    desktop = dict(helper, architecture='amd64', sha256='c' * 64,
                   filename='cloudstick-installer_0.7.0~rc8_amd64.deb')
    return dict(schema=2, product='CloudStick Direct', version='0.7.0-preview.8', channel='preview',
                desktop_runtime=DESKTOP_RUNTIME, pi_core=dict(release_id=123, manifest=CORE),
                manager=helper, desktop=desktop, account_runtime=dict(
                    component='manager', install_after='pi_core_commissioned',
                    version=helper['version'], sha256=helper['sha256']))


class DesktopPairTests(unittest.TestCase):
    def test_exact_pair_and_no_cross_architecture_admission(self):
        pair = fixture()
        self.assertEqual(validate_product(canonical(pair)), pair)
        with self.assertRaises(ReleaseRejected):
            validate_manifest(canonical(pair['desktop']))
        with self.assertRaises(ReleaseRejected):
            validate_desktop_manifest(canonical(pair['manager']))
        with self.assertRaises(SDRejected):
            helper_artifact('/never-opened', pair['desktop'], None)
        for key, value in [('source_commit', 'd'*40), ('architecture', 'all'),
                           ('filename', pair['manager']['filename']), ('sha256', 'b'*64),
                           ('size', 32*1024**2+1), ('version', '0.7.0~rc9')]:
            changed = copy.deepcopy(pair)
            changed['desktop'][key] = value
            with self.subTest(key=key), self.assertRaises((ValueError, ReleaseRejected)):
                validate_product(canonical(changed))

    def test_companion_required_unique_and_bound_to_consent(self):
        pair = fixture()
        public = dict(pair, schema=1)
        desktop = public.pop('desktop')
        blobs = {1: canonical(public), 2: canonical(desktop)}
        items = [dict(name=name, id=i, size=size, state='uploaded') for i, (name, size) in enumerate([
            ('product.manifest.json', len(blobs[1])), ('desktop.manifest.json', len(blobs[2])),
            (github_asset_name(desktop['filename']), desktop['size']),
            (github_asset_name(public['manager']['filename']), public['manager']['size'])], 1)]
        client = ProductReleases()
        with (patch.object(client, 'identity', return_value=dict(id=17, tag='v'+pair['version'], prerelease=True)),
              patch.object(client, 'metadata', return_value={'assets': items}),
              patch.object(client, 'resolve', return_value={'release': CORE}),
              patch.object(client, 'fetch', side_effect=lambda url, *a, **kw: blobs[int(url.split('/')[-1])])):
            found = client.resolve_product(17)
            self.assertEqual(found['product'], pair)
            self.assertEqual(found['desktop_asset_id'], 3)
            blobs[2] = canonical(dict(desktop, sha256='d'*64))
            self.assertNotEqual(found['manifest_sha256'], client.resolve_product(17)['manifest_sha256'])
            with self.assertRaises(GitHubRejected):
                client.stage_desktop(found, '/unused')
            items.append(dict(items[2], name=desktop['filename'], id=5))
            with self.assertRaises(GitHubRejected):
                client.resolve_product(17)
            items.pop()
            del items[1]
            with self.assertRaises(GitHubRejected):
                client.resolve_product(17)

    def test_dependency_contract_and_version_ordering(self):
        self.assertTrue(update.newer('0.7.0~rc8', '0.7.0~rc7+local.5db0393'))
        self.assertFalse(update.public_version('0.7.0~rc7+local.5db0393'))
        for arch, deps in [('amd64', update.DESKTOP_DEPS), ('all', 'python3, openssh-client')]:
            with patch.object(update.subprocess, 'run') as run:
                run.return_value.stdout = arch + '\t' + deps
                self.assertEqual(update.installed_control(), arch)
                run.return_value.stdout += ', unapproved'
                with self.assertRaises(RuntimeError):
                    update.installed_control()

    @unittest.skipUnless(os.environ.get('CLOUDSTICK_TEST_PAIR'), 'Explicit clean paired build required')
    def test_built_archives_control_tampering_and_interruption(self):
        assets = Path(os.environ['CLOUDSTICK_TEST_PAIR'])
        product = json.loads((assets / 'product.manifest.json').read_bytes())
        product.update(schema=2, desktop=json.loads((assets / 'desktop.manifest.json').read_bytes()))
        validate_product(canonical(product))
        bundle = dict(product=product)
        for key in ('manager', 'desktop'):
            release = product[key]
            path = assets / github_asset_name(release['filename'])
            bundle[key] = dict(release=release, artifact=dict(path=str(path)))
        with (patch.object(update, 'installed_control', return_value='amd64'),
              patch.object(update, 'verify_installed') as check):
            self.assertTrue(update.compatible_components(bundle))
            self.assertEqual(check.call_args.args[0].package_architecture, 'amd64')
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            # Exclusive test inputs are the current local build, never network data.
            tree = directory / 'copy'
            subprocess.run(['/usr/bin/dpkg-deb', '-R', path, tree], check=True)
            control = tree / 'DEBIAN/control'
            original = control.read_text()
            for altered in (original.replace('Architecture: amd64', 'Architecture: all'),
                            original.replace('Depends: ', 'Depends: extra, '), original):
                control.write_text(altered)
                if altered == original:
                    (control.parent / 'postinst').write_text('forbidden')
                    (control.parent / 'postinst').chmod(0o755)
                changed = directory / 'changed.deb'
                subprocess.run(['/usr/bin/dpkg-deb', '--root-owner-group', '-Zxz', '-b', tree, changed],
                               check=True, capture_output=True)
                changed.chmod(0o400)
                forged = dict(release, size=changed.stat().st_size, sha256=hashlib.sha256(changed.read_bytes()).hexdigest())
                with self.assertRaises(SDRejected):
                    update.verify_download(changed, forged)
                changed.unlink()
            prior = dict(product['desktop'], version='0.7.0~rc7',
                         filename='cloudstick-installer_0.7.0~rc7_amd64.deb')
            preserved, backup = update.backup_preferences(directory, release['sha256'])
            claim = dict(schema=1, previous={'release': prior}, selected=bundle, preserved=preserved,
                         backup=backup, phase='native-installer-handoff', automatic_retry=False)
            record = directory / 'desktop-update-claim.json'
            record.write_bytes(canonical(claim))
            record.chmod(0o600)
            with patch.object(update, 'verify_installed') as check:
                self.assertEqual(update.pending_update(directory, lambda: release['version'])[0], 'new-verified')
                self.assertEqual(check.call_args.args[0].package_architecture, 'amd64')
                with self.assertRaises(RuntimeError):
                    update.pending_update(directory, lambda: 'unknown')
                self.assertTrue(record.exists())

    def test_prior_and_candidate_use_desktop_bytes_for_native_handoff(self):
        from types import SimpleNamespace
        from unittest.mock import Mock
        from PySide6.QtGui import QGuiApplication
        from qt_updates import UpdateController
        app = QGuiApplication.instance() or QGuiApplication([])
        self.assertIsNotNone(app)
        previous = fixture()
        selected = copy.deepcopy(previous)
        selected['version'] = '0.7.0-preview.9'
        for key, value in [('manager', 'd'), ('desktop', 'e')]:
            release = selected[key]
            release.update(filename=release['filename'].replace('rc8', 'rc9'),
                           version='0.7.0~rc9', sha256=value * 64)
        selected['account_runtime'].update(version='0.7.0~rc9', sha256='d' * 64)
        descriptor = dict(product=selected, manifest_sha256=hashlib.sha256(canonical(selected)).hexdigest())
        client = Mock()
        client.list_products.return_value = [{'id': 8}]
        client.resolve_product.return_value = {'product': previous}
        client.stage_desktop.return_value = dict(release=previous['desktop'], artifact=dict(path='prior'))
        with tempfile.TemporaryDirectory() as tmp:
            manager = SimpleNamespace(registry=SimpleNamespace(directory=Path(tmp)), busy=False)
            c = UpdateController(manager, client_factory=lambda: client, version_reader=lambda: '0.7.0~rc8',
                                 compare=lambda a, b: True)
            self.addCleanup(c.close)
            c.installed = '0.7.0~rc8'
            c.descriptor, c.update_available = descriptor, True
            c.staged = dict(product=selected, desktop=dict(artifact=dict(path='desktop')),
                            manager=dict(artifact=dict(path='helper')))
            def sync(kind, work):
                c.results.put((kind, work(), None))
                c.poll()
            with (patch.object(c, 'start', side_effect=sync),
                  patch.object(update, 'installed_control', return_value='amd64'),
                  patch.object(update, 'verify_download') as verify,
                  patch.object(update, 'verify_installed') as check,
                  patch.object(update, 'open_native_installer') as native):
                c.requestInstall(c.state['approvalIdentity'])
                native.assert_called_once_with('desktop')
                check.assert_called_once()
                client.stage_manager.assert_not_called()
                self.assertEqual([call.args[0] for call in verify.call_args_list], ['desktop', 'prior'])
                claim = json.loads(c.claim.read_bytes())
                self.assertTrue(claim['backup'].startswith('update-recovery-' + 'e' * 64))
                self.assertEqual(claim['previous']['release'], previous['desktop'])
                self.assertEqual(update.pending_update(Path(tmp), lambda: '0.7.0~rc8')[0], 'previous-intact')
