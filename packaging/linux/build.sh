#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
VERSION="1.7.1"
PACKAGE="aria2dm_${VERSION}_amd64"
PKG_DIR="$ROOT/dist/$PACKAGE"

rm -rf "$PKG_DIR"
mkdir -p \
  "$PKG_DIR/DEBIAN" \
  "$PKG_DIR/usr/bin" \
  "$PKG_DIR/usr/share/applications" \
  "$PKG_DIR/usr/share/icons/hicolor/128x128/apps" \
  "$PKG_DIR/usr/share/aria2dm"

cat > "$PKG_DIR/DEBIAN/control" <<EOF
Package: aria2dm
Version: $VERSION
Section: net
Priority: optional
Architecture: amd64
Depends: aria2, python3 (>= 3.10), python3-pyqt6, python3-pyqt6.qtsvg, python3-pyqt6.qtwebsockets
Maintainer: Aria2DM
Description: Descargador de archivos nativo con aria2c y extension para Chrome
 - Aplicación de escritorio Qt para Debian y Ubuntu de 64 bits
EOF

cp -r "$ROOT/desktop" "$PKG_DIR/usr/share/aria2dm/desktop"
cp -r "$ROOT/extension" "$PKG_DIR/usr/share/aria2dm/extension"
find "$PKG_DIR/usr/share/aria2dm" -type d -name __pycache__ -prune -exec rm -rf -- {} +
cp "$ROOT/extension/icons/icon-128.png" "$PKG_DIR/usr/share/icons/hicolor/128x128/apps/aria2dm.png"

cat > "$PKG_DIR/usr/bin/aria2dm" <<'EOF'
#!/bin/sh
exec /usr/bin/python3 /usr/share/aria2dm/desktop/aria2dm_qt.py "$@"
EOF
chmod 755 "$PKG_DIR/usr/bin/aria2dm"

cat > "$PKG_DIR/usr/share/applications/aria2dm.desktop" <<'EOF'
[Desktop Entry]
Type=Application
Name=Aria2DM - Aria2 Download Manager
Comment=Descargador de archivos con aria2c
Exec=aria2dm
Icon=aria2dm
Terminal=false
Categories=Network;Utility;
EOF

dpkg-deb --root-owner-group --build "$PKG_DIR" "$ROOT/dist/${PACKAGE}.deb"
echo "Paquete .deb generado en: $ROOT/dist/${PACKAGE}.deb"
