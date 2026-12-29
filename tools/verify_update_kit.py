"""Check the already hash-verified local build before exposing any packages."""
import json
import os
import subprocess
import sys
from pathlib import Path


def verify(packages, work, updater_version, link_version, helper_version, desktop_version):
    def extract(source, dest):
        subprocess.run(['/usr/bin/dpkg-deb', '--extract', source, dest], check=True, timeout=45)
        return dest

    def unpack(package, version, arch):
        return extract(packages / f'{package}_{version}_{arch}.deb', work / package)

    reader = unpack('cloudstick-updater', updater_version, 'arm64') / 'usr/lib/cloudstick-updater'
    link = unpack('cloudstick-link', link_version, 'all') / 'usr/share/cloudstick-link'
    desktop = unpack('cloudstick-first-setup', desktop_version, 'arm64')
    for name in ('private_bundle.py', 'release.py'):
        if (link / name).read_bytes() != (reader / name).read_bytes():
            raise ValueError('Link and the Pi disagree about the update format')

    # Use the two installed readers' common code in this isolated subprocess.
    sys.path.insert(0, str(reader))
    import companions
    import private_bundle
    import site_update

    import release

    # The dev18.1 tools add a gated USB handoff. The signed app format,
    # target and rollback pair are byte-for-byte dev18 compatible.
    if (updater_version != '0.7.1~rc42.16~dev18.1' or link_version != updater_version
            or release.UPDATER != '0.7.1~rc42.16~dev18' or release.PRIVATE_UPDATER != release.UPDATER
            or not (reader / 'usb_release.py').is_file()):
        raise ValueError('The update requires a different updater')
    pins = private_bundle.PACKAGES
    for role, package, version, arch in (
        ('helper', 'cloudstick-installer', helper_version, 'all'),
        ('desktop', 'cloudstick-first-setup', desktop_version, 'arm64'),
    ):
        package_file = packages / f'{package}_{version}_{arch}.deb'
        if pins[f'new-{role}.deb'] != (version, release.digest(package_file.read_bytes())):
            raise ValueError(f'Updater rejects the new {role} package')
    if (companions.OLD != pins['old-helper.deb'][0] or companions.NEW != helper_version
            or companions.OLD == companions.NEW):
        raise ValueError('Card upgrade and rollback versions disagree')
    card = desktop / companions.PAYLOAD.relative_to('/')
    # The two live programs must match the signed, embedded fresh core.
    core = card / site_update.CORE
    if (core.read_bytes() != (packages / core.name).read_bytes()
            or release.digest(core.read_bytes()) != site_update.CORE_HASH):
        raise ValueError('Unexpected site migration source')
    target = extract(core, work / 'site-core')
    payload = target / 'usr/lib/cloudstick-installer/payload'
    if tuple(release.digest((payload / path).read_bytes()) for path in site_update.FILES) != site_update.NEW:
        raise ValueError('Website or Guardian differs from the fresh installation')
    name = f'cloudstick-installer_{helper_version}_all.deb'
    manifest = json.loads((card / 'manager.manifest.json').read_bytes())
    if (manifest.get('filename') != name or manifest.get('sha256') != pins['new-helper.deb'][1]
            or release.digest((card / name).read_bytes()) != pins['new-helper.deb'][1]):
        raise ValueError('Card installer and signed updater expect different helper packages')
    if (companions.inventory(card, owner=os.getuid()) != companions.KITS[helper_version]
            or release.digest((card / companions.WATCH).read_bytes()) != companions.WATCHES[helper_version]):
        raise ValueError('Card or USB monitor does not match the updater')


if __name__ == '__main__':
    if not sys.flags.isolated or os.geteuid() == 0:
        raise SystemExit('Run through build_candidate.py as a regular user.')
    verify(Path(sys.argv[1]), Path(sys.argv[2]), *sys.argv[3:])
