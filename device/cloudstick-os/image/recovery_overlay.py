"""Prepare the verified dev21 offline image overlay in a new local directory."""
import hashlib
import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DESKTOP = 'cloudstick-first-setup_0.7.0~rc42.16~dev21_arm64.deb'
UPDATER = 'cloudstick-updater_0.7.1~rc42.16~dev20.6_arm64.deb'
RECOVERY = 'cloudstick-wifi-recovery_0.7.1~rc42.16~dev21_arm64.deb'
PACKAGES = {
    DESKTOP: '5f113d44c9904d7323f00f0bf95e159d69f541ccf367c0f1149f449dbf728efb',
    UPDATER: '85cc79b9fb55ef2dc9e9dc85b3e72395877db61ba5255459ea255ee78fe06f00',
    RECOVERY: '4fe30b3105aa4c6a14d4ab66d6922c071cb74944ee5180401ff917ac94bd8ccb',
}


def bootstrap():
    """Reuse the reviewed stages and retry limits without changing old media."""
    script = (HERE / 'prepare').read_text()
    if hashlib.sha256(script.encode()).hexdigest() != 'caff97d51da1840bc7a14f13e9c0ac92e2bc40173df0fe05d1a6068d31c895a1':
        raise ValueError('Recheck the offline installation steps')
    script = script.replace('~dev19', '~dev21')
    # Only a fresh image carrying the verified recovery package gets these
    # one-time defaults. Installing a .deb or checking an updater stays passive.
    script = script.replace('updater check\n', 'updater check-timers\n')
    script = script.replace('updater configure ||', 'updater configure-timers ||')
    script = script.replace('set -- ' + UPDATER, 'set -- ' + UPDATER + ' ' + RECOVERY)
    script = script.replace("installed cloudstick-updater '0.7.1~rc42.16~dev20.6'",
                            "installed cloudstick-updater '0.7.1~rc42.16~dev20.6' &&\n"
                            "        installed cloudstick-wifi-recovery '0.7.1~rc42.16~dev21'")
    return script


def digest(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError('Expected a regular package file')
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build(assets, work):
    if os.geteuid() == 0:
        raise ValueError('Build as a regular user')
    work.mkdir(mode=0o700)
    for name, expected in PACKAGES.items():
        copy = work / name
        shutil.copyfile(assets / name, copy, follow_symlinks=False)
        if digest(copy) != expected:
            raise ValueError('Wrong package for this card')
    for name in (UPDATER, RECOVERY, DESKTOP):
        subprocess.run(['/usr/bin/dpkg-deb', '-x', work / name, work / name.split('_')[0]], check=True)

    # Install the two service packages only after the card has its final
    # helper and setup receipt. No package enables the Wi-Fi timer.
    sys.path.insert(0, str(HERE.parents[2] / 'tools'))
    import build_candidate

    tree = build_candidate.first_boot(work, work, PACKAGES, DESKTOP, UPDATER)
    share = tree / 'usr/share'
    (share / 'cloudstick-image-prepare').write_text(bootstrap())
    shutil.copyfile(work / RECOVERY, share / 'cloudstick-first-update' / RECOVERY)
    with (share / 'cloudstick-first-update.sha256').open('a') as checks:
        checks.write(f'{PACKAGES[RECOVERY]}  {RECOVERY}\n')
    # Cover both installed trees during recovery from partial stage cleanup.
    recovery = work / 'cloudstick-wifi-recovery'
    with (share / 'cloudstick-updater.sha256').open('a') as checks:
        for path in sorted(recovery.rglob('*')):
            if not path.is_dir():
                checks.write(f'{digest(path)}  {path.relative_to(recovery)}\n')
    for path in tree.rglob('*'):
        path.chmod(0o755 if path.is_dir() else 0o644)
    # Setup reads the active kit before the desktop gets installed. Supply
    # the same complete directory, including its executable bits. Replace
    # this directory as a unit when staging, never merge it into an old kit.
    kit = work / 'cloudstick-first-setup/usr/share/cloudstick-first-setup/upgrade-card'
    shutil.copytree(kit, share / 'cloudstick-card')


if __name__ == '__main__':
    build(Path(sys.argv[1]), Path(sys.argv[2]))
