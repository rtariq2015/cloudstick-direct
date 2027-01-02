"""Build the local add-on for a configured Pi. No activation, signing or network."""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
VERSION = '0.7.1~rc42.16~dev21'
CONTROL = f"""Package: cloudstick-wifi-recovery
Version: {VERSION}
Architecture: arm64
Section: utils
Priority: optional
Maintainer: CloudStick <build@localhost>
Depends: python3 (>= 3.11), network-manager, cloudstick-installer (>= {VERSION}), cloudstick-first-setup (>= 0.7.0~rc42.16~dev21)
Description: Offline Wi-Fi recovery and supervised Pi restart for CloudStick
"""


def build(destination):
    if os.path.lexists(destination):
        raise FileExistsError(destination)
    with tempfile.TemporaryDirectory(dir=destination.parent) as tmp:
        root = Path(tmp) / 'root'
        app = root / 'usr/lib/cloudstick-recovery'
        units = root / 'usr/lib/systemd/system'
        presets = units.parent / 'system-preset'
        for folder in (app, units, presets, root / 'DEBIAN'):
            folder.mkdir(parents=True)
        (root / 'DEBIAN/control').write_text(CONTROL)
        # A fresh OS may apply its default service policy on first boot.
        (presets / '50-cloudstick-wifi-recovery.preset').write_text('disable cloudstick-wifi-recovery.timer\n')
        for name in ('wifi_recovery.py', 'wifi_events.py', 'restart_guard.py', 'radio_recovery.py'):
            shutil.copyfile(HERE / name, app / name)
        shutil.copyfile(HERE.parent / 'laptop/usb_reconnect_pi.py', app / 'usb_reconnect_pi.py')
        for name in ('cloudstick-wifi-recovery.service', 'cloudstick-wifi-recovery.timer',
                     'cloudstick-restart-pi.service'):
            shutil.copyfile(HERE / name, units / name)
        for path in (root, *root.rglob('*')):
            path.chmod(0o755 if path.is_dir() else 0o644)
        artifact = Path(tmp) / 'recovery.deb'
        subprocess.run(['/usr/bin/dpkg-deb', '--root-owner-group', '--build', root, artifact],
                       check=True, env={'PATH': '/usr/bin:/bin', 'SOURCE_DATE_EPOCH': '1700000000'})
        os.link(artifact, destination)


if __name__ == '__main__':
    build(Path(sys.argv[1]))
