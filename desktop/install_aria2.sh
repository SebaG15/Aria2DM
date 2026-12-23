#!/usr/bin/env bash
set -euo pipefail

if command -v aria2c >/dev/null 2>&1; then
  echo "aria2c ya está instalado: $(aria2c --version | head -n 1)"
  exit 0
fi

OS="$(uname -s)"
if [[ "$OS" == "Darwin" ]]; then
  if command -v brew >/dev/null 2>&1; then
    echo "Instalando aria2 con Homebrew..."
    brew install aria2
  else
    echo "Instala Homebrew (https://brew.sh) y ejecuta: brew install aria2"
    exit 1
  fi
elif [[ "$OS" == "Linux" ]]; then
  if command -v apt-get >/dev/null 2>&1; then
    sudo apt-get update && sudo apt-get install -y aria2
  elif command -v dnf >/dev/null 2>&1; then
    sudo dnf install -y aria2
  elif command -v pacman >/dev/null 2>&1; then
    sudo pacman -S --noconfirm aria2
  elif command -v zypper >/dev/null 2>&1; then
    sudo zypper install -y aria2
  else
    echo "Gestor de paquetes no reconocido. Instala 'aria2' manualmente."
    exit 1
  fi
else
  echo "Sistema operativo no soportado por este script: $OS"
  exit 1
fi

echo "Instalación completada: $(aria2c --version | head -n 1)"
