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
    if (link / 'link-version').read_text() != link_version + '\n':
        raise ValueError('Link does not report its package version')
    for name in ('private_bundle.py', 'release.py', 'update_plan.py', 'github_release.py', 'github_fetch.py',
                 'github-release-ca.pem'):
        if (link / name).read_bytes() != (reader / name).read_bytes():
            raise ValueError('Link and the Pi disagree about the update format')

    # Use the two installed readers' common code in this isolated subprocess.
    sys.path.insert(0, str(reader))
    import companions
    import site_update
    import update_plan

    import release

    # The candidate manifest pins each archive independently. The tools
    # implement a format, not one particular app build.
    if update_plan.CAPABILITY != 'pi-app-arm64-v1' or not (reader / 'usb_release.py').is_file():
        raise ValueError('Missing update capability')
    for package, version, arch in (
        ('cloudstick-updater', updater_version, 'arm64'),
        ('cloudstick-link', link_version, 'all'),
        ('cloudstick-installer', helper_version, 'all'),
        ('cloudstick-first-setup', desktop_version, 'arm64'),
    ):
        package_file = packages / f'{package}_{version}_{arch}.deb'
        for field, expected in (('Package', package), ('Architecture', arch), ('Version', version)):
            value = subprocess.check_output(['/usr/bin/dpkg-deb', '-f', package_file, field],
                                            timeout=20, text=True).strip()
            if value != expected:
                raise ValueError(f'Unexpected {field} in {package}')
    card = desktop / companions.PAYLOAD.relative_to('/')
    # The two live programs must match the signed, embedded fresh core.
    core, = card.glob('cloudstick-installer_0.6.*_all.deb')
    if core.read_bytes() != (packages / core.name).read_bytes():
        raise ValueError('Unexpected site migration source')
    target = extract(core, work / 'site-core')
    payload = target / 'usr/lib/cloudstick-installer/payload'
    for name in site_update.FILES:
        compile((payload / name).read_bytes(), name, 'exec')
    name = f'cloudstick-installer_{helper_version}_all.deb'
    manifest = json.loads((card / 'manager.manifest.json').read_bytes())
    helper = (packages / name).read_bytes()
    if (manifest.get('filename') != name or manifest.get('sha256') != release.digest(helper)
            or (card / name).read_bytes() != helper):
        raise ValueError('Card installer and signed updater expect different helper packages')
    companions.inventory(card, owner=os.getuid())
    tree = extract(packages / name, work / 'candidate-helper')
    watch = tree / 'usr/lib/cloudstick-installer/usb-recovery/usb_watch.py'
    if (card / companions.WATCH).read_bytes() != watch.read_bytes():
        raise ValueError('USB monitor differs between app and installer')


if __name__ == '__main__':
    if not sys.flags.isolated or os.geteuid() == 0:
        raise SystemExit('Run through build_candidate.py as a regular user.')
    verify(Path(sys.argv[1]), Path(sys.argv[2]), *sys.argv[3:])
