#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT"

pip3 install --upgrade pyinstaller PyQt6
pyinstaller --noconfirm --windowed --name Aria2DM \
  --hidden-import PyQt6.QtWebSockets \
  desktop/ariaflow_qt.py

DMG_STAGE="$ROOT/dist/dmg_stage"
rm -rf "$DMG_STAGE" "$ROOT/dist/Aria2DM.dmg"
mkdir -p "$DMG_STAGE"
cp -r "$ROOT/dist/Aria2DM.app" "$DMG_STAGE/"
cp -r "$ROOT/extension" "$DMG_STAGE/extension"
ln -s /Applications "$DMG_STAGE/Applications"

hdiutil create -volname "Aria2DM" -srcfolder "$DMG_STAGE" -ov -format UDZO "$ROOT/dist/Aria2DM.dmg"
echo "Instalador .dmg generado en: $ROOT/dist/Aria2DM.dmg"
