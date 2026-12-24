# Aria2DM (Aria2 Download Manager) — Descargador Multiplataforma con `aria2c` y Extensión para Chrome

Descargador de archivos rápido y ligero para **Linux**, **macOS** y **Windows**, usando **`aria2c`** como núcleo de descarga (múltiples conexiones por servidor, reanudación automática, sesión persistente y soporte para HTTP/HTTPS/magnet) junto con una **extensión de Chrome (Manifest V3)**.

## Estructura del proyecto

```text
aria2dm/
├── desktop/
│   ├── aria2dm.py        # Gestor del demonio aria2c y servidor de panel local
│   ├── aria2dm_qt.py     # Aplicación de escritorio Qt nativa
│   ├── start.sh           # Lanzador para Linux y macOS
│   ├── start.bat          # Lanzador para Windows
│   ├── install_aria2.sh   # Instalador de aria2 para Linux y macOS
│   ├── install_aria2.ps1  # Instalador de aria2 para Windows (winget/choco)
│   └── ui/                # Panel de control web (oscuro, en tiempo real)
│       ├── index.html   # UI moderna con pestañas y estado en vivo
│       ├── app.js       # JavaScript vanilla incremental, sin dependencias
│       └── style.css    # CSS compartido con sistema de diseño y tema claro/fondo
└── extension/
    ├── manifest.json      # Metadatos actualizados a Aria2DM
    ├── service-worker.js  # Interceptación y RPC (compatibilidad hacia atrás)
    ├── popup/             # Panel rápido con interruptor de interceptación, estado y acciones
    ├── options/           # Página de configuración con presets y probador de conexión
    └── icons/             # Iconos SVG inline (16, 48, 128)
```

## 1. Requisitos

- **Python 3.10+**
- **PyQt6** para la aplicación de escritorio nativa
- **`aria2c`** instalado en el sistema

### Instalar en Debian, Ubuntu y derivados

El paquete `.deb` amd64 usa Python y Qt del sistema en lugar de incluir un ejecutable compilado para una CPU concreta. Está dirigido a versiones mantenidas de Debian 12 o posterior y Ubuntu 22.04 o posterior, incluidos sus derivados compatibles con amd64.

Descarga [aria2dm_1.7.2_amd64.deb](packaging/linux/aria2dm_1.7.2_amd64.deb) y ábrelo con el instalador de software de tu escritorio; también puedes instalarlo desde una terminal:

```bash
sudo apt install ./aria2dm_1.7.2_amd64.deb
```

El gestor de paquetes instala las dependencias. Después, abre **Aria2DM** desde el menú de aplicaciones.

Al abrir, la lista muestra descargas activas, en espera y pausadas. Las descargas anteriores siguen disponibles en **Todas**, **Completadas** y **Con error**; no se borran ni sus archivos ni el historial de aria2.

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

- **Windows:** Haz doble clic en `desktop\\start.bat` o ejecútalo desde CMD/PowerShell.

Al iniciar:

- `aria2c` escucha en `http://127.0.0.1:6800/jsonrpc` (16 conexiones por servidor, reanudación automática).

- El panel web se abre en `http://127.0.0.1:6801`.

- Las descargas se guardan por defecto en `~/Downloads/Aria2DM`.

- La configuración se almacena en `~/.aria2dm/config.json`.

### Inicio directo

```
python3 desktop/aria2dm_qt.py
```

## 3. Extensión de Chrome

### Instalación rápida

1. Abre `chrome://extensions/`.
2. Activa **Modo de desarrollador** (esquina superior derecha).
3. Haz clic en **Cargar descomprimida**.
4. Selecciona la carpeta `aria2dm/extension`.

### Funciones de la extensión

- **Interceptación automática** de descargas HTTP/HTTPS hacia `aria2c` (con interruptor rápido en el popup).

- **Menú contextual**: clic derecho en cualquier enlace o imagen → *Descargar con Aria2DM (aria2c)*.

- **Popup en tiempo real**: estado de conexión, velocidad global, agregar URL/magnet, pausar, reanudar y eliminar descargas.

- **Página de configuración**: URL JSON-RPC, token secreto opcional, tamaño mínimo en MB y lista de dominios excluidos.

- **Presets de categorías**: rápido acceso a conjuntos de extensiones (video, comprimidos, programas, documentos, todas).

## 8. Actualización y pruebas

### Para usuarios con la versión instalada previamente

1. **Reinstala el paquete .deb**
   ```bash
   sudo apt install ~/Escritorio/aria2dm_1.7.2_amd64.deb
   ```

2. **Elimina copias viejas** (si las hay)
   - En Escritorio, conserva el paquete más reciente: `aria2dm_1.7.2_amd64.deb`.

3. **Actualiza la extensión en Chrome**
   - Abre `chrome://extensions/`
   - Activa Modo de desarrollador
   - Haz clic en **Actualizar** en la tarjeta de Aria2DM

### Nuevo panel de escritorio

- El panel (`/home/seba/aria2dm/desktop/ui/`) se ha mejorado con:
  - **UI moderna** con tema oscuro/claro.
  - **Pestañas limpias** (Todas, Activas, En espera, Finalizadas).
  - **Estado en tiempo real** (conectado/desconectado, velocidades globales, contador de activas).
  - **Añadir descargas** rápidamente con pestaña (URL y nombre de archivo opcional).
  - **Lista con progreso animado** y soporte de acciones (`Pausar`, `Reanudar`, `Eliminar`, `Reintentar`).

### Nueva extensión de Chrome

- **Popup mejorado** con interruptor de interceptación, botón de pegar, buscador interno y estado en tiempo real.
- **Página de opciones** con soporte de presets y probador de conexión.
- **Mismo nombre** (`Aria2DM`) y versión (`1.0.0`) para mantener la compatibilidad de configuración.

### Verificación

```bash
# 1) Revisar la nueva UI local
# Panel: http://127.0.0.1:6801
# Extensión: chrome://extensions -> Aria2DM

# 2) Probar el flujo
docker run -v $(pwd)/aria2dm:/app aria2dm/desktop/start.sh   # en un contenedor de prueba

# 3) Si hay errores, revisa las herramientas del navegador para consola/JavaScript
```

### Sistema de diseño

- **Colores consistentes** (oscuro/claro) con soporte por preferencia del sistema.
- **Tipografía optimizada** con `tabular-nums` para números (velocidades, ETAs).
- **Componentes accesibles** con estados focus y ARIA labels.
- **Modo de alto contraste** mantenido (contraste WCAG AA).

### Backend y API

- **`desktop/aria2dm_qt.py`**: interfaz Qt nativa, API JSON-RPC y configuración (`~/.aria2dm/config.json`).
- **`extension/service-worker.js`**: mismo RPC, con manejo de nuevas claves (`aria2dm-*` hacia atrás).
- **Compatibilidad**: corre sobre `aria2c` 1.37+.

### Mantenimiento

- `git diff HEAD~1 HEAD` para ver cambios recientes.
- `git log --oneline -10` para historial.
- `desktop/start.sh` para reiniciar el daemon con cambios nuevos.

## ¡Bienvenido!

Diseñado para ser **rápido**, **ligero**, y **escalable**. Siéntete libre de enviar issues, PRs o sugerencias. ¡Que disfrutes la descarga! 🚀