"""Coherent release identity over existing independently verified components.

GitHub/TLS checksums prove byte integrity, not independent publisher identity.
No package installation or privileged operation is performed by this module.
"""
import hashlib
import json
import re
import tempfile
from pathlib import Path

from github_release import API, REPOSITORY, GitHubReleases, GitHubRejected, positive
from release_auth import canonical, unique_fields, validate_manifest, validate_desktop_manifest
from release_checksum import verify_checksum_release, verify_desktop_checksum
from package_staging import PackageStaging

CORE = {'schema': 1, 'product': 'cloudstick-installer', 'version': '0.6.0+candidate3',
        'architecture': 'all', 'source_commit': '2db303a2be9d0921957c6d18ecc0018151c66830',
        'sha256': 'cc2dd652efc6b19125027bbf8ffcb8e83d1b188ddcf0d3359d419988c228e791',
        'size': 348340, 'filename': 'cloudstick-installer_0.6.0+candidate3_all.deb'}
DESKTOP_RUNTIME = {'python': '3.12', 'pyside6': '6.12.1', 'qt': '6.12.1', 'platform': 'linux-x86_64'}


def validate_product(raw):
    if not isinstance(raw, bytes) or len(raw) > 16384:
        raise ValueError('Invalid product manifest size')
    data = json.loads(raw, object_pairs_hook=unique_fields)
    fields = {'schema', 'product', 'version', 'channel', 'manager', 'pi_core', 'account_runtime', 'desktop_runtime'}
    if type(data) is dict and data.get('schema') == 2:
        fields.add('desktop')
    if (type(data) is not dict or set(data) != fields
            or type(data['schema']) is not int or data['schema'] not in (1, 2) or data['product'] != 'CloudStick Direct'
            or data['channel'] not in ('stable', 'preview') or type(data['version']) is not str
            or not re.fullmatch(r'[0-9]+\.[0-9]+\.[0-9]+(?:-preview\.[1-9][0-9]*)?', data['version'])
            or ('-preview.' in data['version']) != (data['channel'] == 'preview')
            or data['desktop_runtime'] != DESKTOP_RUNTIME):
        raise ValueError('Invalid coherent release identity')
    manager = validate_manifest(canonical(data['manager']))
    if manager['size'] > 32 * 1024**2:
        raise ValueError('Unsupported component size')
    if data['schema'] == 2:
        desktop = validate_desktop_manifest(canonical(data['desktop']))
        if (desktop['version'] != manager['version'] or desktop['source_commit'] != manager['source_commit']
                or desktop['sha256'] == manager['sha256'] or desktop['size'] > 32 * 1024**2):
            raise ValueError('Unpaired desktop component')
    core = data['pi_core']
    if (type(core) is not dict or set(core) != {'release_id', 'manifest'}
            or core['manifest'] != CORE or positive(core['release_id']) != core['release_id']
            or data['account_runtime'] != {'component': 'manager', 'install_after': 'pi_core_commissioned',
                                          'version': manager['version'], 'sha256': manager['sha256']}):
        raise ValueError('Incompatible component selection')
    # Explicit mapping; a Debian prerelease sorts below the future stable version.
    expected = data['version'].replace('-preview.', '~rc')
    if manager['version'] != expected:
        raise ValueError('Product and component versions disagree')
    return data


def github_asset_name(filename):
    # GitHub normalizes tilde to dot when naming uploaded release assets.
    # The manifest and staged Debian filename retain their exact version.
    return filename.replace('~', '.')


def assets(data):
    values = data.get('assets')
    if type(values) is not list or not 1 <= len(values) < 100:
        raise GitHubRejected()
    names, identifiers = {}, set()
    for value in values:
        if (type(value) is not dict or type(value.get('name')) is not str
                or value['name'] in names or positive(value.get('id')) in identifiers
                or value.get('state') != 'uploaded' or type(value.get('size')) is not int
                or value['size'] <= 0):
            raise GitHubRejected()
        names[value['name']] = value
        identifiers.add(value['id'])
    return names


def component_asset(names, release):
    filename = release['filename']
    candidates = [names[n] for n in {filename, github_asset_name(filename)} if n in names]
    if len(candidates) != 1 or candidates[0]['size'] != release['size']:
        raise GitHubRejected('COMPONENT_MISSING')
    return candidates[0]['id']


class ProductReleases(GitHubReleases):
    def list_products(self, channel):
        if channel not in ('stable', 'preview'):
            raise ValueError('Unknown channel')
        releases = self.list_releases()['releases']
        eligible = [r for r in releases if re.fullmatch(r'v[0-9]+\.[0-9]+\.[0-9]+(?:-preview\.[1-9][0-9]*)?', r['tag'])
                    and tuple(int(n) for n in r['tag'].split('-')[0][1:].split('.')) >= (0,7,0)
                    and r['prerelease'] == (channel == 'preview')]
        return eligible[:20]

    def resolve_product(self, release_id):
        data = self.metadata('/releases/' + str(positive(release_id)))
        identity = self.identity(data)
        if identity['id'] != release_id:
            raise GitHubRejected()
        names = assets(data)
        manifest = names.get('product.manifest.json')
        if manifest is None or manifest['size'] > 16384:
            raise GitHubRejected('PRODUCT_MANIFEST_MISSING')
        raw = self.fetch(API + '/releases/assets/' + str(manifest['id']), 16384,
                         assets=True, exact=manifest['size'])
        product = validate_product(raw)
        if identity['tag'] != 'v' + product['version'] or identity['prerelease'] != (product['channel'] == 'preview'):
            raise GitHubRejected('INCOMPATIBLE_RELEASE')
        # Keep the original manifest readable by Preview 7. New clients
        # require the desktop companion for every release after Preview 7.
        if product['schema'] != 1:
            raise GitHubRejected('INCOMPATIBLE_RELEASE')
        extra = {}
        if not re.fullmatch(r'0\.7\.0-preview\.[1-7]', product['version']):
            companion = names.get('desktop.manifest.json')
            if companion is None or companion['size'] > 8192:
                raise GitHubRejected('DESKTOP_MANIFEST_MISSING')
            desktop = validate_desktop_manifest(self.fetch(
                API + '/releases/assets/' + str(companion['id']), 8192,
                assets=True, exact=companion['size']))
            # Consent covers both byte identities. A changed component also
            # invalidates the descriptor on re-resolution before download.
            raw = canonical(dict(product, schema=2, desktop=desktop))
            product = validate_product(raw)
            extra = dict(desktop_asset_id=component_asset(names, desktop),
                         desktop_manifest_id=companion['id'])
        manager_id = component_asset(names, product['manager'])
        core = self.resolve(product['pi_core']['release_id'])
        if core['release'] != CORE:
            raise GitHubRejected('INCOMPATIBLE_RELEASE')
        return {'repository': REPOSITORY, 'release_id': release_id, 'tag': identity['tag'],
                'manifest_sha256': hashlib.sha256(raw).hexdigest(), 'manifest_asset_id': manifest['id'],
                **extra, 'manager_asset_id': manager_id, 'product': product, 'core_descriptor': core}

    def stage_manager(self, descriptor, directory):
        return self._stage(descriptor, directory, 'manager', verify_checksum_release)

    def stage_desktop(self, descriptor, directory):
        return self._stage(descriptor, directory, 'desktop', verify_desktop_checksum)

    def _stage(self, descriptor, directory, component, verify):
        if type(descriptor) is not dict or type(descriptor.get('release_id')) is not int:
            raise GitHubRejected('INVALID_DESCRIPTOR')
        current = self.resolve_product(descriptor['release_id'])
        if canonical(current) != canonical(descriptor):
            raise GitHubRejected('RELEASE_CHANGED')
        release = current['product'][component]
        with tempfile.TemporaryDirectory(prefix='cloudstick-product-') as temporary:
            package = Path(temporary) / release['filename']
            with package.open('xb') as output:
                package.chmod(0o600)
                self.fetch(API + '/releases/assets/' + str(current[component + '_asset_id']), release['size'],
                           assets=True, output=output, exact=release['size'])
            verify(package, canonical(release))
            return verify(package, canonical(release), PackageStaging(directory), 'github-release')

    def stage_components(self, descriptor, directory):
        manager = self.stage_manager(descriptor, directory)
        # Existing legacy descriptor, pin and download revalidation stay intact.
        core = self.fetch_stage(descriptor['core_descriptor'], directory)
        bundle = {'product': descriptor['product'], 'manager': manager, 'pi_core': core}
        if 'desktop' in descriptor['product']:
            bundle['desktop'] = self.stage_desktop(descriptor, directory)
        return bundle
