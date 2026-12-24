#!/usr/bin/env bash
set -euo pipefail

SRC_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
OS="$(uname -s)"
INSTALL_DIR="$HOME/.local/share/aria2dm"
BIN_DIR="$HOME/.local/bin"

echo "=== Instalador de Aria2DM ($OS) ==="

# 1. Instalar aria2c si no está presente
"$SRC_DIR/desktop/install_aria2.sh"

# 2. Verificar Python 3
if ! command -v python3 >/dev/null 2>&1; then
  echo "ERROR: Python 3 no está instalado. Instálalo con tu gestor de paquetes."
  exit 1
fi

# 3. Copiar archivos al directorio de instalación
echo "Instalando Aria2DM en $INSTALL_DIR..."
mkdir -p "$INSTALL_DIR" "$BIN_DIR"
rm -rf "$INSTALL_DIR/desktop" "$INSTALL_DIR/extension"
cp -r "$SRC_DIR/desktop" "$INSTALL_DIR/desktop"
cp -r "$SRC_DIR/extension" "$INSTALL_DIR/extension"
chmod +x "$INSTALL_DIR/desktop/start.sh" "$INSTALL_DIR/desktop/start_qt.sh" "$INSTALL_DIR/desktop/aria2dm_qt.py" "$INSTALL_DIR/desktop/install_aria2.sh"

# 4. Crear comando global 'aria2dm'
cat > "$BIN_DIR/aria2dm" <<EOF
#!/usr/bin/env bash
exec "$INSTALL_DIR/desktop/start.sh" "\$@"
EOF
chmod +x "$BIN_DIR/aria2dm"

# 5. Crear acceso directo según el sistema operativo
if [[ "$OS" == "Linux" ]]; then
  APP_DIR="$HOME/.local/share/applications"
  mkdir -p "$APP_DIR"
  cat > "$APP_DIR/aria2dm.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Aria2DM
Comment=Descargador de archivos con aria2c
Exec=$INSTALL_DIR/desktop/start_qt.sh
Icon=$INSTALL_DIR/extension/icons/icon-128.png
Terminal=false
Categories=Network;Utility;
EOF
  echo "Acceso directo creado en $APP_DIR/aria2dm.desktop"
elif [[ "$OS" == "Darwin" ]]; then
  LAUNCHER="$HOME/Desktop/Aria2DM.command"
  cat > "$LAUNCHER" <<EOF
#!/usr/bin/env bash
exec "$INSTALL_DIR/desktop/start.sh"
EOF
  chmod +x "$LAUNCHER"
  echo "Acceso directo creado en $LAUNCHER"
fi

echo ""
echo "=== Instalación completada ==="
echo "Ejecuta 'aria2dm' (asegúrate de tener $BIN_DIR en tu PATH) o usa el acceso directo."
echo "Extensión de Chrome disponible en:"
echo "  $INSTALL_DIR/extension"
echo "Cárga esta carpeta en chrome://extensions/ con el Modo de desarrollador activo."
