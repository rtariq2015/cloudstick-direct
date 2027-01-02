"""Reproduce CloudStick kits from dev22 through dev24 offline. No installation."""
import argparse
import hashlib
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RECIPE = ROOT / 'release/dev22'
PATCH = '0acf91e5fba9a8246247dbd734d710ec5261da7ddd3d8875a05b9c94d662753e'
PROGRESS_PATCH = '72fdc9167ba82559cbab1ab027c4c97b5b7d42f46fd2d81320dd80165ed429b5'
SUMS = '23eb644f940eecb82786789ca83ad58337ab20301f18357e8578f96fde92ee17'
PROGRESS_RECIPE = ROOT / 'release/dev22.1'
WEBSITE_RESTORE = PROGRESS_RECIPE / 'restore-website.patch'
WEBSITE_PATCH = 'ebedaa497e87522a7b2a153b60e5cc8193979f16d66472295ca79108d0975e5e'
DESKTOP_PATCH = 'bd245273b9546350aca8e630788497bbae667648fc1eaa16aa2a176cb9c13cc1'
PROGRESS_SUMS = '4e3081faca612d2bfc7f085cc8ea3780973d7f05238e127b420054cc6fba1e5a'
SITE = 'd0946589b4daca3ad2e7ec820bbab3773e356a06b2979ec11eec183c1636bec5'
NAME_RECIPE = ROOT / 'release/dev23'
REPORTING_RESTORE = 'e0d649b45deccb078593aa9c8ebba95e9492aa28a8e1c39a46e39296cb6c0cd8'
CENTER_RESTORE = '9663517510852f5491343e6538bc933b9cc31f63cd1c0294c6354488022e7bbf'
NAME_PATCH = '2128205a2fc7c2e1f242e8e84c731b6a7287559cc5c46b712899687287f0ad9b'
NAME_SUMS = '7632717be20c91933e3ea110cfc6de702b220ea425c5049e46a3c905106d4179'
HEALTH_RECIPE = ROOT / 'release/dev24'
HEALTH_PATCH = 'b650dea3b497abff0708c40aba979006971ef4e428163f4be371ec9e17ebe800'
HEALTH_SUMS = '4b0b3adb3fb64e6d8c945775ab7d31c95968b9d69cf24728b802260dd62b9b36'
HEALTH_SERVER = '9408721a8fcd424a27063c75b35cead37d679147b5bb33db4bf8704c909b839a'
HEALTH_GUARDIAN = '6596a478252000cee2a6e2a67554026cc75194238e7276fea456ef432c36dcd4'
ENV = {'PATH': '/usr/bin:/bin', 'LC_ALL': 'C.UTF-8', 'SOURCE_DATE_EPOCH': '1700000000'}


def checked(path, expected):
    if path.is_symlink() or not path.is_file():
        raise ValueError(f'Expected a regular file for {path.name}')
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError(f'Unexpected contents for {path.name}')
    return data


def desktop_recipe(version):
    # Each released desktop must keep its exact bytes, including the legacy progress screen.
    if version == 'dev22':
        return (checked(RECIPE / 'restore-progress.patch', PROGRESS_PATCH),
                checked(RECIPE / 'SHA256SUMS', SUMS))
    if version == 'dev22.1':
        return (checked(PROGRESS_RECIPE / 'desktop.patch', DESKTOP_PATCH),
                checked(PROGRESS_RECIPE / 'SHA256SUMS', PROGRESS_SUMS))
    if version == 'dev23':
        return (checked(NAME_RECIPE / 'website.patch', NAME_PATCH),
                checked(NAME_RECIPE / 'SHA256SUMS', NAME_SUMS))
    if version == 'dev24':
        return (checked(HEALTH_RECIPE / 'reporting.patch', HEALTH_PATCH),
                checked(HEALTH_RECIPE / 'SHA256SUMS', HEALTH_SUMS))
    raise ValueError('Unknown desktop version')


def build(dest, version='dev22'):
    if os.geteuid() == 0 or not os.path.isabs(dest) or dest.resolve().is_relative_to(ROOT):
        raise ValueError('Use an absolute new path outside the checkout as an ordinary user')
    legacy = version != 'dev24'
    patch = checked(RECIPE / 'kit.patch', PATCH) if legacy else None
    desktop_patch, sums = desktop_recipe(version)
    restore = checked(WEBSITE_RESTORE, WEBSITE_PATCH) if version in ('dev22', 'dev22.1') else None
    helper_version = '0.7.1~rc42.16~' + ('dev22' if version == 'dev22.1' else version)
    link_version = {'dev24': 'dev20.17', 'dev23': 'dev20.14'}.get(version, 'dev20.13')
    updater_version = 'dev20.7.1' if legacy else 'dev20.9'
    dest.mkdir(mode=0o700)
    with tempfile.TemporaryDirectory(dir=dest) as tmp:
        work = Path(tmp)
        src = work / 'source'
        assets = work / 'assets'
        assets.mkdir()
        for folder in ('installer', 'device', 'tests/fixtures'):
            base = ROOT / folder
            if base.resolve() != base or any(p.is_symlink() for p in base.rglob('*')):
                raise ValueError('Refusing linked inputs')
            shutil.copytree(base, src / folder, ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
        (src / 'tools').mkdir()
        for name in ('build_candidate.py', 'launch_manager.py', 'ssh_context.py'):
            source = ROOT / 'tools' / name
            if source.resolve() != source or not source.is_file():
                raise ValueError('Check the build utilities')
            shutil.copyfile(source, src / 'tools' / name)

        def run(*args, cwd=src, data=b''):
            subprocess.run(args, check=True, cwd=cwd, input=data, env=ENV, timeout=240)

        def python(script, *args, cwd=src):
            run('/usr/bin/python3', '-IB', src / script, *args, cwd=cwd)

        if patch is not None:
            # Restore the earlier health reader and login window only inside the scratch copy.
            run('/usr/bin/patch', '--batch', '--forward', '--fuzz=0', '-p1',
                data=checked(NAME_RECIPE / 'restore-before-reporting.patch', REPORTING_RESTORE))
            # Reproduce the exact pre-Updates sources in this private build tree.
            # The original manifest still verifies all six outputs byte for byte.
            run('/usr/bin/patch', '--batch', '--forward', '--fuzz=0', '-p1',
                data=checked(NAME_RECIPE / 'restore-before-center.patch', CENTER_RESTORE))
            # Both historical kits predate the website name control. Restore only
            # the temporary tree and require the original six package digests.
            if restore is not None:
                (src / 'installer/setup/website_name.py').unlink(missing_ok=True)
                run('/usr/bin/patch', '--batch', '--forward', '--fuzz=0', '-p1', data=restore)
            server = src / 'installer/payload/home/pi/cloudstick-direct-v2/server.py'
            python('device/website/build.py', work / 'website.py')
            server.write_bytes(checked(work / 'website.py', SITE))
            run('/usr/bin/patch', '--batch', '--forward', '--fuzz=0', '-p1', data=patch)
        else:
            # The two Guardian copies and the website must agree with the packaged manifests.
            templates = work / 'templates'
            python('device/cloudstick-os/health/build.py', templates)
            server = src / 'installer/payload/home/pi/cloudstick-direct-v2/server.py'
            server.write_bytes(checked(templates / 'server.py', HEALTH_SERVER))
            guardian = checked(templates / 'guardian.py', HEALTH_GUARDIAN)
            for root in (src / 'installer', src / 'installer/guardian-r3'):
                (root / 'payload/opt/cloudstick-guardian/guardian.py').write_bytes(guardian)
        run('/usr/bin/patch', '--batch', '--forward', '--fuzz=0', '-p1', data=desktop_patch)
        osdir = Path('device/cloudstick-os')
        packaging = Path('installer/packaging')
        python(packaging / 'build_fresh_core.py', assets)
        helper = assets / f'cloudstick-installer_{helper_version}_all.deb'
        run('/bin/bash', packaging / 'build_deb.sh', '--version', helper_version, '--output', helper)
        python(packaging / 'verify_deb.py', '--version', helper_version, helper)
        python(osdir / 'image/bundle.py', '--recovery', cwd=work)
        python(osdir / 'firstboot/build_desktop.py', assets / f'cloudstick-first-setup_0.7.0~rc42.16~{version}_arm64.deb',
               '--image-with-card', cwd=work)
        python(osdir / 'recovery/build_wifi.py', assets / 'cloudstick-wifi-recovery_0.7.1~rc42.16~dev21_arm64.deb')
        python(osdir / 'automation/build.py', assets / f'cloudstick-updater_0.7.1~rc42.16~{updater_version}_arm64.deb')
        python(osdir / 'laptop/build.py', assets / f'CloudStick-Link-{link_version}_all.deb')
        expected = {name: sha for sha, name in (line.split('  ') for line in sums.decode('ascii').splitlines())}
        if set(expected) != {p.name for p in assets.iterdir()}:
            raise ValueError('Unexpected package list')
        for name, sha in expected.items():
            checked(assets / name, sha)
        python(osdir / 'image/recovery_overlay.py', assets, work / 'build')
        (assets / 'SHA256SUMS').write_bytes(sums)
        (work / 'build/first-boot').rename(dest / 'overlay')
        assets.rename(dest / 'packages')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination', type=Path)
    parser.add_argument('--version', choices=('dev22', 'dev22.1', 'dev23', 'dev24'), default='dev22',
                        help='Use dev24 for shared reporting and Link dev20.17. The default reproduces dev22.')
    args = parser.parse_args()
    old = os.umask(0o022)
    try:
        build(args.destination, args.version)
    finally:
        os.umask(old)
