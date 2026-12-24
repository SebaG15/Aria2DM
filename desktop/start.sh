#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

if ! command -v python3 >/dev/null 2>&1; then
  echo "ERROR: Python 3 no está instalado."
  exit 1
fi

if ! command -v aria2c >/dev/null 2>&1; then
  echo "AVISO: aria2c no está en el PATH. Ejecuta ./install_aria2.sh para instalarlo."
fi

exec python3 "$SCRIPT_DIR/aria2dm_qt.py" "$@"
