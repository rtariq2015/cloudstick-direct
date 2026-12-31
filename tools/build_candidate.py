"""Rebuild the reviewed Linux candidate in an empty directory. Never install it."""
import hashlib
import json
import os
import re
import runpy
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OS = ROOT / 'device/cloudstick-os'
SUMS = ROOT / 'release/SHA256SUMS'
KIT = {
    'cloudstick-installer': ('0.7.1~rc42.16~dev19', 'all'),
    'cloudstick-first-setup': ('0.7.0~rc42.16~dev19', 'arm64'),
    'cloudstick-link': ('0.7.1~rc42.16~dev20.10', 'all'),
    'cloudstick-updater': ('0.7.1~rc42.16~dev20.6', 'arm64'),
}
CORE = 'cloudstick-installer_0.6.0+candidate3.fresh14_all.deb'


# Offline dependencies already present in the reviewed Pi OS base image.
IMAGE_BASE = {
    'fonts-dejavu_2.37-8_all.deb': '8ded26da5970ece659294d56d37ef17256b57092f1d65581c5d533aa43879844',
    'netsurf-common_3.11-2_all.deb': '2617254f2de8fe7be55ac7c8cf7599081b29f9c948fcd2eef9bf239cc145b6fc',
    'netsurf-gtk_3.11-2+b1_arm64.deb': '44ebf6255d50708dc1e5a5cb2b5121874bc871d72886ed990b884a6dc552e72f',
}


def first_boot(work, assets, expected, desktop, updater):
    """Build a separate overlay for uncommissioned media. Keep signed packages intact."""
    image = OS / 'image'
    tree = work / 'first-boot'
    stage = tree / 'opt/cloudstick-image'
    share = tree / 'usr/share'
    stage.mkdir(parents=True)
    share.mkdir(parents=True)
    authority = work / 'cloudstick-updater/usr/lib/cloudstick-updater/github-release-ca.pem'
    pin = runpy.run_path(str(image / 'firstboot_updater.py'))['CA_SHA256']
    if (authority.is_symlink() or not authority.is_file()
            or hashlib.sha256(authority.read_bytes()).hexdigest() != pin):
        raise ValueError('Fresh card GitHub verification authority does not match')
    pending = share / 'cloudstick-first-update'
    pending.mkdir()
    units = tree / 'usr/lib/systemd/system'
    units.mkdir(parents=True)
    for name in ('pi-updater-setup.path', 'pi-updater-setup.service'):
        shutil.copyfile(image / name, units / name)
    shutil.copyfile(image / 'prepare', share / 'cloudstick-image-prepare')
    shutil.copyfile(image / 'firstboot_updater.py', share / 'cloudstick-image-updater.py')
    shutil.copyfile(assets / desktop, stage / desktop)
    shutil.copyfile(assets / updater, pending / updater)
    (share / 'cloudstick-first-update.sha256').write_text(
        f'{expected[updater]}  {updater}\n', encoding='ascii')
    files = {**IMAGE_BASE, desktop: expected[desktop]}
    (share / 'cloudstick-image.sha256').write_text(
        ''.join(f'{digest}  {name}\n' for name, digest in files.items()), encoding='ascii')
    # verify_update_kit extracted the exact package above. Cover its reader,
    # recovery units and desktop entry even when resuming a partial cleanup.
    root = work / 'cloudstick-updater'
    installed = sorted(p for p in root.rglob('*') if p.is_file())
    if not installed or any(p.is_symlink() for p in installed):
        raise ValueError('Missing or invalid updater inventory')
    (share / 'cloudstick-updater.sha256').write_text(''.join(
        f'{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(root)}\n' for p in installed),
        encoding='ascii')
    return tree


def hashes():
    result = {}
    for line in SUMS.read_text(encoding='ascii').splitlines():
        digest, name = line.split('  ')
        if name in result or not re.fullmatch('[a-f0-9]{64}', digest):
            raise ValueError('Duplicate package or bad checksum')
        result[name] = digest
    return result


def build(destination, *, packages_only=False):
    if os.geteuid() == 0:
        raise SystemExit('Use a regular account.')
    names = {key: f'{key}_{version}_{arch}.deb' for key, (version, arch) in KIT.items()}
    info = json.loads((ROOT / 'installer/product.json').read_bytes())
    version = KIT['cloudstick-installer'][0]
    label = version.replace('~rc', '-preview.').replace('~dev', '-dev')
    if (info.get('channel'), info.get('version'), info.get('debian_version')) != ('local', label, version):
        raise ValueError('This recipe requires a matching local build identity')
    expected = hashes()
    if set(expected) != {CORE, *names.values()}:
        raise ValueError('Package set differs from the release recipe')
    desktop = names['cloudstick-first-setup']
    updater = names['cloudstick-updater']
    bootstrap = (OS / 'image/prepare').read_text()
    if updater not in bootstrap or f"installed cloudstick-updater '{KIT['cloudstick-updater'][0]}'" not in bootstrap:
        raise ValueError('Updater and first boot disagree')
    if desktop not in bootstrap or f"installed cloudstick-first-setup '{KIT['cloudstick-first-setup'][0]}'" not in bootstrap:
        raise ValueError('Desktop and first boot disagree')
    destination = destination.absolute()
    destination.mkdir(mode=0o700)
    with tempfile.TemporaryDirectory(dir=destination) as temp:
        work = Path(temp)
        assets = work / 'assets'
        assets.mkdir()
        env = {'HOME': temp, 'PATH': '/usr/bin:/bin', 'LC_ALL': 'C', 'SOURCE_DATE_EPOCH': '1798408800'}

        def run(script, *args, stdout=None):
            subprocess.run(['/usr/bin/python3', '-IB', script, *args], check=True,
                           cwd=work, env=env, stdout=stdout, timeout=240)

        run(ROOT / 'installer/packaging/build_fresh_core.py', assets)
        helper = assets / names['cloudstick-installer']
        subprocess.run(['/bin/bash', ROOT / 'installer/packaging/build_deb.sh', '--output', helper],
                       check=True, cwd=work, env=env, timeout=240)
        run(ROOT / 'installer/packaging/verify_deb.py', helper)
        run(OS / 'image/bundle.py', stdout=subprocess.DEVNULL)
        run(OS / 'firstboot/build_desktop.py', assets / desktop, '--image-with-card')
        run(OS / 'laptop/build.py', assets / names['cloudstick-link'])
        run(OS / 'automation/build.py', assets / names['cloudstick-updater'])
        if {p.name for p in assets.iterdir()} != expected.keys():
            raise ValueError('Unexpected files')
        for name, digest in expected.items():
            path = assets / name
            if path.is_symlink() or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
                raise ValueError(f'Unexpected package contents in {name}')
        run(ROOT / 'tools/verify_update_kit.py', assets, work,
            KIT['cloudstick-updater'][0], KIT['cloudstick-link'][0],
            version, KIT['cloudstick-first-setup'][0])
        if not packages_only:
            tree = first_boot(work, assets, expected, desktop, updater)
            tree.rename(destination / 'first-boot')
        # Never leave partial packages in the output on a failed check.
        assets.rename(destination / 'packages')
    print('Five local packages matched.', 'No card overlay requested.' if packages_only
          else 'Fresh card overlay prepared.', 'No installation, signature or card image.')


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('destination', type=Path)
    parser.add_argument('--packages-only', action='store_true', help='Check packages without creating a public card')
    args = parser.parse_args()
    build(args.destination, packages_only=args.packages_only)
