#!/usr/bin/env bash
# Instala el manifiesto Native Messaging de Aria2DM para Chrome, Brave y Chromium.
#
# Uso:
#   ./desktop/install_native_host.sh <ID_DE_LA_EXTENSION>
#   ./desktop/install_native_host.sh            (pide el ID de forma interactiva)
#   ./desktop/install_native_host.sh --uninstall
#
# El ID de la extensión se ve en chrome://extensions/ (o brave://extensions/)
# con el "Modo desarrollador" activado. Son 32 letras minúsculas de la 'a' a la 'p'.

set -euo pipefail

HOST_NAME="com.ariaflow.bridge"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BRIDGE_PATH="$SCRIPT_DIR/bridge.py"

BROWSER_DIRS=(
  "$HOME/.config/google-chrome/NativeMessagingHosts"
  "$HOME/.config/BraveSoftware/Brave-Browser/NativeMessagingHosts"
  "$HOME/.config/chromium/NativeMessagingHosts"
)

if [[ "${1:-}" == "--uninstall" ]]; then
  for dir in "${BROWSER_DIRS[@]}"; do
    rm -f "$dir/$HOST_NAME.json"
  done
  echo "✓ Manifiesto Native Messaging eliminado de Chrome, Brave y Chromium."
  exit 0
fi

if [[ ! -f "$BRIDGE_PATH" ]]; then
  echo "ERROR: No se encuentra $BRIDGE_PATH" >&2
  exit 1
fi

EXT_ID="${1:-}"
if [[ -z "$EXT_ID" ]]; then
  echo "ID de la extensión (32 letras a-p, visible en chrome://extensions/):"
  read -r -p "> " EXT_ID
fi

EXT_ID="$(printf '%s' "$EXT_ID" | tr -d '[:space:]')"
if [[ ! "$EXT_ID" =~ ^[a-p]{32}$ ]]; then
  echo "ERROR: ID inválido: '$EXT_ID'" >&2
  echo "Debe tener exactamente 32 letras minúsculas de la 'a' a la 'p'." >&2
  echo "Cópialo desde chrome://extensions/ -> Aria2DM -> Detalles -> ID." >&2
  exit 1
fi

chmod +x "$BRIDGE_PATH" 2>/dev/null || true

for dir in "${BROWSER_DIRS[@]}"; do
  mkdir -p "$dir"
  cat > "$dir/$HOST_NAME.json" <<EOF
{
  "name": "$HOST_NAME",
  "description": "Aria2DM Native Messaging Bridge",
  "path": "$BRIDGE_PATH",
  "type": "stdio",
  "allowed_origins": [
    "chrome-extension://$EXT_ID/"
  ]
}
EOF
  chmod 644 "$dir/$HOST_NAME.json"
  echo "✓ Instalado: $dir/$HOST_NAME.json"
done

echo ""
echo "Puente nativo registrado correctamente:"
echo "  Host:        $HOST_NAME"
echo "  Bridge:      $BRIDGE_PATH"
echo "  Extensión:   $EXT_ID"
echo "  Navegadores: Chrome, Brave, Chromium"
echo ""
echo "Reinicia el navegador (o recarga la extensión) para usar Native Messaging."
