"""Build the independent updater without installing it or including publisher keys."""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent


def build(output):
    if output.exists():
        raise FileExistsError
    with tempfile.TemporaryDirectory() as t:
        root = Path(t)
        app = root / 'usr/lib/cloudstick-updater'
        units = root / 'usr/lib/systemd/system'
        for folder in (root / 'DEBIAN', app, units):
            folder.mkdir(parents=True)
        (root / 'DEBIAN/control').write_text("""Package: cloudstick-updater
Version: 0.7.1~rc42.16~dev20.4
Architecture: arm64
Section: utils
Priority: optional
Maintainer: CloudStick <build@localhost>
Depends: python3 (>= 3.11), openssh-client, ca-certificates, systemd, python3-tk, pkexec
Description: Independent signed application update and recovery service
""")
        for item in ('release.py', 'device_update.py', 'companions.py', 'site_update.py', 'usb_release.py', 'update_plan.py', 'private_bundle.py',
                     'private_install.py', 'private_review.py', 'updater_hooks.py'):
            shutil.copyfile(HERE / item, app / item)
        for name in ('cloudstick-update.service', 'cloudstick-update.timer', 'cloudstick-update-recovery.service',
                     'cloudstick-update-resume.service'):
            shutil.copyfile(HERE / name, units / name)
        desktop = root / 'usr/share/applications'
        desktop.mkdir(parents=True)
        (desktop / 'cloudstick-review-update.desktop').write_text("""[Desktop Entry]
Type=Application
Name=CloudStick – Review update
Comment=Check a private update and install it on this Pi
Exec=/usr/bin/python3 -IB /usr/lib/cloudstick-updater/private_review.py
Terminal=false
Categories=System;
""")
        for path in [root, *root.rglob('*')]:
            path.chmod(0o755 if path.is_dir() else 0o644)
        (app / 'private_install.py').chmod(0o755)
        for name in ('preinst', 'postinst', 'prerm', 'postrm'):
            hook = root / 'DEBIAN' / name
            shutil.copyfile(HERE / 'updater_hooks.py', hook)
            hook.chmod(0o755)
        subprocess.run(['/usr/bin/dpkg-deb', '--root-owner-group', '--build', root, output],
                       env=dict(os.environ, SOURCE_DATE_EPOCH='1798299180'), check=True)


if __name__ == '__main__':
    build(Path(sys.argv[1]))
