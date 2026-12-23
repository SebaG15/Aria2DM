# Aria2DM (Aria2 Download Manager) — Descargador Multiplataforma con `aria2c` y Extensión para Chrome

Descargador de archivos rápido y ligero para **Linux**, **macOS** y **Windows**, usando **`aria2c`** como núcleo de descarga (múltiples conexiones por servidor, reanudación automática, sesión persistente y soporte para HTTP/HTTPS/magnet) junto con una **extensión de Chrome (Manifest V3)**.

## Estructura del proyecto

```text
ariaflow/
├── desktop/
│   ├── ariaflow.py        # Gestor del demonio aria2c y servidor de panel local
│   ├── start.sh           # Lanzador para Linux y macOS
│   ├── start.bat          # Lanzador para Windows
│   ├── install_aria2.sh   # Instalador de aria2 para Linux y macOS
│   ├── install_aria2.ps1  # Instalador de aria2 para Windows (winget/choco)
│   └── ui/                # Panel de control web (oscuro, en tiempo real)
└── extension/
    ├── manifest.json      # Extensión de Chrome Manifest V3
    ├── service-worker.js  # Interceptor de descargas, menú contextual y RPC
    ├── popup/             # Ventana rápida de descargas activas
    ├── options/           # Configuración de RPC, filtro de tamaño y exclusiones
    └── icons/             # Iconos PNG (16, 48, 128)
```

## 1. Requisitos

- **Python 3.8+** (sin dependencias externas)
- **`aria2c`** instalado en el sistema

### Instalar `aria2c`

- **Linux / macOS:**
  ```bash
  ./desktop/install_aria2.sh
  ```
- **Windows (PowerShell):**
  ```powershell
  powershell -ExecutionPolicy Bypass -File .\desktop\install_aria2.ps1
  ```

## 2. Iniciar el descargador

- **Linux / macOS:**
  ```bash
  ./desktop/start.sh
  ```
- **Windows:**
  Haz doble clic en `desktop\start.bat` o ejecútalo desde CMD/PowerShell.

Al iniciar:
- `aria2c` escucha en `http://127.0.0.1:6800/jsonrpc` (16 conexiones por servidor, reanudación automática).
- El panel web se abre en `http://127.0.0.1:6801`.
- Las descargas se guardan por defecto en `~/Downloads/Aria2DM`.
- La configuración se almacena en `~/.ariaflow/config.json`.

### Opciones de línea de comandos

```bash
python3 desktop/ariaflow.py --dir ~/Descargas --rpc-port 6800 --ui-port 6801 --secret MI_TOKEN
```

## 3. Instalar la extensión en Chrome

1. Abre Chrome y ve a `chrome://extensions/`.
2. Activa el **Modo de desarrollador** (esquina superior derecha).
3. Haz clic en **Cargar descomprimida**.
4. Selecciona la carpeta `ariaflow/extension`.

### Funciones de la extensión

- **Interceptación automática** de descargas HTTP/HTTPS hacia `aria2c` (con interruptor rápido en el popup).
- **Menú contextual**: clic derecho en cualquier enlace → *Descargar con Aria2DM (aria2c)*.
- **Popup en tiempo real**: estado de conexión, velocidad global, agregar URL/magnet, pausar, reanudar y eliminar descargas.
- **Página de configuración**: URL JSON-RPC, token secreto opcional, tamaño mínimo en MB y lista de dominios excluidos.
