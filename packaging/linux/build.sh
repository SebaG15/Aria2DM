#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT"

pip3 install --upgrade pyinstaller
pyinstaller --noconfirm --onefile --windowed --name AriaFlow desktop/ariaflow_gui.py

PKG_DIR="$ROOT/dist/ariaflow_1.0.0_amd64"
rm -rf "$PKG_DIR"
mkdir -p "$PKG_DIR/DEBIAN" "$PKG_DIR/usr/local/bin" "$PKG_DIR/usr/share/applications" "$PKG_DIR/usr/share/icons/hicolor/128x128/apps" "$PKG_DIR/usr/share/ariaflow"

cat > "$PKG_DIR/DEBIAN/control" <<EOF
Package: ariaflow
Version: 1.0.0
Section: net
Priority: optional
Architecture: amd64
Depends: aria2
Maintainer: AriaFlow
Description: Descargador de archivos nativo con aria2c y extension para Chrome
EOF

cp "$ROOT/dist/AriaFlow" "$PKG_DIR/usr/local/bin/ariaflow-gui"
chmod +x "$PKG_DIR/usr/local/bin/ariaflow-gui"
cp "$ROOT/extension/icons/icon-128.png" "$PKG_DIR/usr/share/icons/hicolor/128x128/apps/ariaflow.png"
cp -r "$ROOT/extension" "$PKG_DIR/usr/share/ariaflow/extension"

cat > "$PKG_DIR/usr/share/applications/ariaflow.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=AriaFlow
Comment=Descargador de archivos con aria2c
Exec=/usr/local/bin/ariaflow-gui
Icon=ariaflow
Terminal=false
Categories=Network;Utility;
EOF

dpkg-deb --build "$PKG_DIR"
echo "Paquete .deb generado en: $ROOT/dist/ariaflow_1.0.0_amd64.deb"
