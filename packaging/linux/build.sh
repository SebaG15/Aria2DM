#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT"

pip3 install --upgrade pyinstaller PyQt6 PyQt6-WebEngine --break-system-packages -v
pyinstaller --noconfirm --onefile --windowed --name Aria2DM \
  --hidden-import PyQt6.QtWebSockets \
  desktop/ariaflow_qt.py

PKG_DIR="$ROOT/dist/aria2dm_1.7.0_amd64"
rm -rf "$PKG_DIR"
mkdir -p "$PKG_DIR/DEBIAN" "$PKG_DIR/usr/local/bin" "$PKG_DIR/usr/share/applications" "$PKG_DIR/usr/share/icons/hicolor/128x128/apps" "$PKG_DIR/usr/share/aria2dm"

cat > "$PKG_DIR/DEBIAN/control" <<EOF
Package: aria2dm
Version: 1.7.0
Section: net
Priority: optional
Architecture: amd64
Depends: aria2, python3, python3-pyqt6, python3-pyqt6.qtwebsockets, python3-pip
Maintainer: Aria2DM
Description: Descargador de archivos nativo con aria2c y extension para Chrome
 - Motor híbrido para descargar videos de yt-dlp + aria2c + ffmpeg
 - Barra de progreso segmentada estilo IDM usando el bitfield de aria2
 - Categorización automática de descargas con detección previa de metadata
 - Extension de Chrome con soporte completo de cookies y reintentos
 - Eventos en tiempo real por WebSocket y puente Native Messaging
 - Monitor de portapapeles y bandeja del sistema con actualización automática de conexiones
EOF

cp "$ROOT/dist/Aria2DM" "$PKG_DIR/usr/local/bin/aria2dm"
chmod +x "$PKG_DIR/usr/local/bin/aria2dm"
cp "$ROOT/extension/icons/icon-128.png" "$PKG_DIR/usr/share/icons/hicolor/128x128/apps/aria2dm.png"
cp -r "$ROOT/extension" "$PKG_DIR/usr/share/aria2dm/extension"
cp "$ROOT/desktop/bridge.py" "$PKG_DIR/usr/share/aria2dm/bridge.py"
cp "$ROOT/desktop/install_native_host.sh" "$PKG_DIR/usr/share/aria2dm/install_native_host.sh"
chmod +x "$PKG_DIR/usr/share/aria2dm/bridge.py" "$PKG_DIR/usr/share/aria2dm/install_native_host.sh"

cat > "$PKG_DIR/usr/share/applications/aria2dm.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Aria2DM - Aria2 Download Manager
Comment=Descargador de archivos con aria2c + yt-dlp + ffmpeg, categoría automática y barra de progreso segmentada estilo IDM
Exec=/usr/local/bin/aria2dm
Icon=aria2dm
Terminal=false
Categories=Network;Utility;
EOF

dpkg-deb --build "$PKG_DIR"
echo "Paquete .deb generado en: $ROOT/dist/aria2dm_1.7.0_amd64.deb"