"""Build a menu launcher for Debian-family laptops without installing it."""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent


def build(out):
    if out.exists():
        raise FileExistsError(out)
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        for sub in ('DEBIAN', 'cloudstick-link', 'applications', 'icons/hicolor/scalable/apps'):
            (root / sub if sub == 'DEBIAN' else root / 'usr/share' / sub).mkdir(parents=True)
        share = root / 'usr/share'
        (root / 'DEBIAN/control').write_text("""Package: cloudstick-link
Version: 0.7.1~rc42.16~dev20.17
Architecture: all
Section: utils
Priority: optional
Maintainer: CloudStick <build@localhost>
Depends: python3 (>= 3.11), python3-tk, python3-gi, gir1.2-glib-2.0, udisks2, openssh-client, x-terminal-emulator, openssl, libsnappy1v5, pkexec, apt
Recommends: gir1.2-secret-1
Description: Check a paired CloudStick and install signed updates
""")
        app = share / 'cloudstick-link'
        shutil.copyfile(HERE.parent / 'recovery/wifi_events.py', app / 'wifi_events.py')
        for file in ('hub_client.py', 'update_center.py', 'restart_pi.py', 'link_upgrade.py', 'link_update_ui.py', 'pi_login.py', 'link_askpass.py', 'saved_session.py',
                     'start.py', 'usb_eject.py', 'usb_reconnect.py', 'usb_reconnect_pi.py',
                     'remote.py', 'appearance.py', 'delivery.py', 'install_protocol.py', 'install_session.py'):
            shutil.copyfile(HERE / file, app / file)
        for file in ('hub_protocol.py', 'update_plan.py', 'private_bundle.py', 'release.py', 'github_fetch.py', 'github_release.py',
                     'github-release-ca.pem'):
            shutil.copyfile(HERE.parent / 'automation' / file, app / file)
        control = (root / 'DEBIAN/control').read_text()
        version = next(line.split()[1] for line in control.splitlines() if line.startswith('Version:'))
        (app / 'link-version').write_text(version + '\n')
        (app / 'art').mkdir()
        for icon in (HERE / 'art').glob('*.png'):
            shutil.copyfile(icon, app / 'art' / icon.name)
        license_dir = share / 'doc/cloudstick-link'
        license_dir.mkdir(parents=True)
        shutil.copyfile(HERE / 'art/LICENSE-MIT', license_dir / 'copyright')
        connector = root / 'usr/bin/cloudstick-link-mcp'
        connector.parent.mkdir()
        shutil.copyfile(HERE / 'connector.py', connector)
        shutil.copyfile(HERE.parent / 'firstboot/cloudstick_link.py', app / 'cloudstick_link.py')
        shutil.copyfile(HERE / 'art/cloud.svg', share / 'icons/hicolor/scalable/apps/cloudstick-link.svg')
        (share / 'applications/cloudstick-link.desktop').write_text("""[Desktop Entry]
Type=Application
Name=CloudStick Link
Comment=Check your Pi and request maintenance
Exec=/usr/bin/python3 -IB /usr/share/cloudstick-link/start.py
Icon=cloudstick-link
Terminal=false
Categories=Utility;
""")
        for item in [root, *root.rglob('*')]:
            item.chmod(0o755 if item.is_dir() else 0o644)
        connector.chmod(0o755)
        (app / 'link_askpass.py').chmod(0o755)
        subprocess.run(['/usr/bin/dpkg-deb', '--root-owner-group', '--build', root, out],
                       check=True, env=dict(os.environ, SOURCE_DATE_EPOCH='1798384500'))


if __name__ == '__main__':
    build(Path(sys.argv[1]))
