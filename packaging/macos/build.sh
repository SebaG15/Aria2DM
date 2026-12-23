#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT"

pip3 install --upgrade pyinstaller
pyinstaller --noconfirm --windowed --name AriaFlow desktop/ariaflow_gui.py

DMG_STAGE="$ROOT/dist/dmg_stage"
rm -rf "$DMG_STAGE" "$ROOT/dist/AriaFlow.dmg"
mkdir -p "$DMG_STAGE"
cp -r "$ROOT/dist/AriaFlow.app" "$DMG_STAGE/"
cp -r "$ROOT/extension" "$DMG_STAGE/extension"
ln -s /Applications "$DMG_STAGE/Applications"

hdiutil create -volname "AriaFlow" -srcfolder "$DMG_STAGE" -ov -format UDZO "$ROOT/dist/AriaFlow.dmg"
echo "Instalador .dmg generado en: $ROOT/dist/AriaFlow.dmg"
