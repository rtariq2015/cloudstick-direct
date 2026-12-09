#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/../.."

VERSION="0.4.0~dev1"
OUTPUT="${HOME}/CloudStick-Builds"

WORK="$(mktemp -d)"
trap 'rm -rf -- "$WORK"' EXIT

PKG="$WORK/package"
APP="$PKG/usr/lib/cloudstick-installer"

mkdir -p \
    "$PKG/DEBIAN" \
    "$APP" \
    "$PKG/usr/bin" \
    "$PKG/usr/share/applications" \
    "$OUTPUT"

echo "===== VERIFY SOURCE PAYLOAD ====="
python3 -B installer/install.py verify

echo "===== COPY INSTALLER FILES ====="

cp installer/install.py "$APP/"
cp installer/provision.py "$APP/"
cp installer/manifest.json "$APP/"
cp -a installer/payload "$APP/"

mkdir -p "$APP/setup"

cp installer/setup/*.py "$APP/setup/"
cp installer/setup/PROGRESS.md "$APP/setup/"

echo "===== PACKAGE METADATA ====="

cat > "$PKG/DEBIAN/control" <<EOF
Package: cloudstick-installer
Version: $VERSION
Section: utils
Priority: optional
Architecture: all
Depends: python3, python3-tk
Maintainer: CloudStick Direct Project
Description: CloudStick Direct graphical setup development preview
 Graphical configuration and compatibility inspection.
 Local-console installation candidate; production use unqualified.
EOF

cat > "$PKG/usr/bin/cloudstick-setup" <<'EOF'
#!/bin/sh
exec /usr/bin/python3 -I -B \
    /usr/lib/cloudstick-installer/setup/launcher.py "$@"
EOF

cat > "$APP/setup/launcher.py" <<'PY'
import sys
from pathlib import Path

sys.path.insert(
    0, str(Path(__file__).resolve().parent)
)

from wizard import main

if __name__ == "__main__":
    main()
PY

cat > "$PKG/usr/share/applications/cloudstick-setup.desktop" <<'EOF'
[Desktop Entry]
Name=CloudStick Direct Setup
Comment=CloudStick configuration development preview
Exec=/usr/bin/cloudstick-setup
Icon=drive-removable-media
Terminal=false
Type=Application
Categories=System;Settings;
StartupNotify=true
EOF

chmod 0755 "$PKG/usr/bin/cloudstick-setup"
chmod 0644 "$PKG/DEBIAN/control"

chmod -R go-w "$PKG"

echo "===== BUILD DEBIAN PACKAGE ====="

DEST="$OUTPUT/cloudstick-installer_${VERSION}_all.deb"

dpkg-deb --root-owner-group --build "$PKG" "$DEST"

echo "===== PACKAGE INFORMATION ====="

dpkg-deb --info "$DEST"

echo "===== PACKAGE SHA256 ====="

sha256sum "$DEST"

echo "SUCCESS: Debian development package built"
echo "Package: $DEST"
echo "No package installed"
