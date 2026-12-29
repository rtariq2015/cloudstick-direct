"""Rebuild the reviewed Linux candidate in an empty directory. Never install it."""
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OS = ROOT / 'device/cloudstick-os'
SUMS = ROOT / 'release/SHA256SUMS'
KIT = {
    'cloudstick-installer': ('0.7.1~rc42.16~dev18', 'all'),
    'cloudstick-first-setup': ('0.7.0~rc42.16~dev18', 'arm64'),
    'cloudstick-link': ('0.7.1~rc42.16~dev18.1', 'all'),
    'cloudstick-updater': ('0.7.1~rc42.16~dev18.1', 'arm64'),
}
CORE = 'cloudstick-installer_0.6.0+candidate3.fresh14_all.deb'


def hashes():
    result = {}
    for line in SUMS.read_text(encoding='ascii').splitlines():
        digest, name = line.split('  ')
        if name in result or not re.fullmatch('[a-f0-9]{64}', digest):
            raise ValueError('Duplicate package or bad checksum')
        result[name] = digest
    return result


def build(destination):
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
    bootstrap = (OS / 'image/prepare').read_text()
    if desktop not in bootstrap or f"installed cloudstick-first-setup '{KIT['cloudstick-first-setup'][0]}'" not in bootstrap:
        raise ValueError('Desktop and first boot disagree')
    destination = destination.absolute()
    destination.mkdir(mode=0o700)
    with tempfile.TemporaryDirectory(dir=destination) as temp:
        work = Path(temp)
        assets = work / 'assets'
        assets.mkdir()
        env = dict(HOME=temp, PATH='/usr/bin:/bin', LC_ALL='C', SOURCE_DATE_EPOCH='1798408800')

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
        # Never leave partial packages in the output on a failed check.
        assets.rename(destination / 'packages')
    print('Five local packages matched. No installation, signature or card image.')


if __name__ == '__main__':
    if len(sys.argv) != 2:
        raise SystemExit('Provide one new local output directory.')
    os.umask(0o022)
    build(Path(sys.argv[1]))
