#!/usr/bin/env python3
"""
Aria2DM - Native Desktop Download Manager.
PyQt6-based UI with IDM-style design. Zero external runtime dependencies
beyond PyQt6 and aria2c (stdlib JSON-RPC).
"""

import sys
import os
import json
from pathlib import Path

# Add root directory to sys.path
root_dir = Path(__file__).resolve().parent.parent
if str(root_dir) not in sys.path:
    sys.path.insert(0, str(root_dir))
if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))

# Ensure desktop module is importable when running start_qt.sh
if '__main__' in sys.modules and 'aria2dm_qt' in sys.modules[__name__].__file__:
    sys.path.insert(0, __file__.rsplit('/', 1)[0] if '/' in __file__.rsplit('/', 1)[0] else '.')
import subprocess
import threading
from pathlib import Path

from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QToolBar, QLineEdit, QStyledItemDelegate, QStyle, QSizePolicy,
    QTableWidget, QTableWidgetItem, QHeaderView, QAbstractItemView,
    QTreeWidget, QTreeWidgetItem, QSplitter, QGroupBox, QDialog,
    QDialogButtonBox, QLabel, QComboBox, QCheckBox, QStatusBar,
    QSystemTrayIcon, QMenu, QMessageBox, QInputDialog, QFontDialog,
    QSizeGrip, QToolButton, QStyleOptionProgressBar
)
from PyQt6.QtGui import (
    QIcon, QFont, QColor, QPainter, QPen, QBrush, QPixmap,
    QCursor, QKeySequence, QAction, QPalette
)
from PyQt6.QtCore import (
    Qt, QSize, QRectF, QObject, QTimer, pyqtSignal,
    pyqtSlot, QThread, QAbstractItemModel, QModelIndex, QSortFilterProxyModel
)
from PyQt6.QtNetwork import QLocalServer, QLocalSocket
from PyQt6.QtSvg import QSvgRenderer

# Import our RPC client and dialogs
from rpc_client import load_config, save_config, is_aria2_running, build_aria2_command, _make_rpc_call
from dialogs import DownloadDetailDialog, BatchDialog, LimitDialog, OptionsDialog, PropertiesDialog
from ws_client import AriaWebSocketClient

# Segmented Progress Bar widget (Fase 3 - IDM style progress visualization)
import sys
if '.' not in sys.path:
    sys.path.insert(0, '.')
try:
    from desktop.media_worker import SegmentedProgressBar
except ImportError:
    pass

# --- Constants & Defaults ---
CONFIG_PATH = Path.home() / ".aria2dm" / "config.json"
DEFAULT_DOWNLOAD_DIR = Path.home() / "Downloads" / "Aria2DM"
IPC_SOCKET_NAME = "ariaflow_ipc"

CATEGORY_EXTS = {
    "Documentos": {".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx", ".txt", ".csv", ".epub", ".rtf", ".odt"},
    "Comprimidos": {".zip", ".rar", ".7z", ".tar", ".gz", ".bz2", ".xz", ".iso", ".img", ".zst"},
    "Video": {".mp4", ".mkv", ".avi", ".mov", ".wmv", ".flv", ".webm", ".m4v", ".ts"},
    "Audio": {".mp3", ".flac", ".wav", ".aac", ".ogg", ".m4a", ".wma", ".opus"},
    "Programas": {".exe", ".msi", ".dmg", ".pkg", ".deb", ".rpm", ".appimage", ".apk", ".sh", ".bat", ".flatpak"},
}

# IDM-style color scheme
IDM_BG = "#0f172a"
IDM_SURFACE = "#111827"
IDM_CARD = "#162032"
IDM_BORDER = "#263244"
IDM_TEXT = "#e2e8f0"
IDM_MUTED = "#94a3b8"
IDM_ACCENT = "#3b82f6"
IDM_ACCENT_HOVER = "#2563eb"
IDM_GREEN = "#10b981"
IDM_RED = "#ef4444"
IDM_AMBER = "#f59e0b"


# --- Helper: SVG Icons & Inline Pixmaps ---
def make_svg_pixmap(svg_code, size=24):
    """Render inline SVG code to QPixmap using QSvgRenderer."""
    renderer = QSvgRenderer(bytes(svg_code, "utf-8"))
    pixmap = QPixmap(QSize(size, size))
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    renderer.render(painter)
    painter.end()
    return pixmap


def get_toolbar_icon(name):
    """Return inline SVG icon for toolbar buttons."""
    icons = {
        "add": '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="#3b82f6" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><line x1="12" y1="8" x2="12" y2="16"/><line x1="8" y1="12" x2="16" y2="12"/></svg>',
        "resume": '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="#10b981" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polygon points="5 3 19 12 5 21 5 3"/></svg>',
        "pause": '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="#f59e0b" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="6" y="4" width="4" height="16"/><rect x="14" y="4" width="4" height="16"/></svg>',
        "stop": '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="#ef4444" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="4" y="4" width="16" height="16"/></svg>',
        "delete": '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="#ef4444" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="3 6 5 6 21 6"/><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/></svg>',
        "batch": '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="#94a3b8" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><line x1="8" y1="6" x2="21" y2="6"/><line x1="8" y1="12" x2="21" y2="12"/><line x1="8" y1="18" x2="21" y2="18"/><line x1="3" y1="6" x2="3.01" y2="6"/><line x1="3" y1="12" x2="3.01" y2="12"/><line x1="3" y1="18" x2="3.01" y2="18"/></svg>',
        "limit": '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="#94a3b8" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/></svg>',
        "options": '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="#94a3b8" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1 0 2.83 2 2 0 0 1-2.83 0l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-2 2 2 2 0 0 1-2-2v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83 0 2 2 0 0 1 0-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1-2-2 2 2 0 0 1 2-2h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 0-2.83 2 2 0 0 1 2.83 0l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 2-2 2 2 0 0 1 2 2v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 0 2 2 0 0 1 0 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 2 2 2 2 0 0 1-2 2h-.09a1.65 1.65 0 0 0-1.51 1z"/></svg>',
    }
    svg = icons.get(name, icons["add"])
    return QIcon(make_svg_pixmap(svg, 22))


def get_app_icon():
    """Return application icon (blue square with white downward arrow)."""
    svg = '<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64" viewBox="0 0 24 24" fill="#3b82f6"><rect width="24" height="24" rx="6"/><path d="M12 5v10m0 0l-4-4m4 4l4-4" stroke="#ffffff" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/></svg>'
    return QIcon(make_svg_pixmap(svg, 64))


# --- Custom Table Delegate for Progress Bars ---
class ProgressDelegate(QStyledItemDelegate):
    def paint(self, painter, option, index):
        value = index.model().data(index, role=Qt.ItemDataRole.DisplayRole) or 0
        try:
            val_float = float(str(value).replace('%', ''))
        except:
            val_float = 0.0

        painter.save()
        painter.fillRect(option.rect, QColor(IDM_CARD))
        bar_width = int(option.rect.width() * 0.9)
        bar_height = int(option.rect.height() * 0.55)
        bar_x = option.rect.x() + int((option.rect.width() - bar_width) / 2)
        bar_y = option.rect.y() + int((option.rect.height() - bar_height) / 2)
        
        track_rect = QRectF(bar_x, bar_y, bar_width, bar_height)
        painter.setPen(QColor(IDM_BORDER))
        painter.setBrush(QColor(IDM_BG))
        painter.drawRoundedRect(track_rect, 3, 3)

        if val_float > 0:
            fill_w = int(bar_width * min(val_float / 100.0, 1.0))
            fill_rect = QRectF(bar_x, bar_y, fill_w, bar_height)
            painter.setBrush(QColor(IDM_ACCENT))
            painter.drawRoundedRect(fill_rect, 3, 3)

        painter.setPen(QColor(IDM_TEXT))
        painter.setFont(QFont("Segoe UI", 8, QFont.Weight.Bold))
        pct_str = f"{val_float:.1f}%"
        painter.drawText(option.rect, Qt.AlignmentFlag.AlignCenter, pct_str)
        painter.restore()

    def sizeHint(self, option, index):
        return QSize(90, 36)


# --- Worker Thread for Polling RPC ---
class RpcWorker(QThread):
    '''Worker thread for polling aria2 RPC using persistent HTTP connections.
    Polling is adaptive: fast while downloads are active, slower with a waiting
    queue and nearly paused (30 s fallback) when the queue is empty. The
    WebSocket client and UI actions call wake() to refresh immediately.'''

    refresh_signal = pyqtSignal(dict)
    error_signal = pyqtSignal(str)

    def __init__(self, rpc_url, rpc_secret, interval=1000):
        super().__init__()
        self.rpc_url = rpc_url
        self.rpc_secret = rpc_secret
        self.interval = interval  # ms mientras hay descargas activas
        self._running = True
        self._wake_event = threading.Event()

    def wake(self):
        """Despierta al worker para refrescar sin esperar el intervalo."""
        self._wake_event.set()

    def _parse_rpc_url(self):
        """Parse rpc_url to get host and port."""
        from http.client import HTTPConnection
        url_part = self.rpc_url.replace("http://", "").replace("https://", "")
        if "/jsonrpc" in url_part:
            host_port = url_part.split("/jsonrpc")[0]
        else:
            host_port = url_part
        if ":" in host_port:
            host, port_str = host_port.split(":")
            port = int(port_str)
        else:
            host = host_port
            port = 80
        return host, port

    def _make_rpc_call(self, method: str, params: list) -> dict:
        """Make JSON-RPC call using persistent HTTP connection via http.client."""
        import json
        from http.client import HTTPConnection
        
        # Add token if secret exists
        final_params = [f"token:{self.rpc_secret}"] + params if self.rpc_secret else params
        
        payload = json.dumps({
            "jsonrpc": "2.0", "id": "aria2dm_worker", "method": method, "params": final_params
        }).encode("utf-8")
        
        host, port = self._parse_rpc_url()
        conn = HTTPConnection(host, port, timeout=5)
        conn.request("POST", "/jsonrpc", body=payload,
                     headers={"Content-Type": "application/json"})
        response = conn.getresponse()
        data = response.read().decode("utf-8")
        conn.close()
        
        result = json.loads(data)
        
        if "error" in result:
            err_code = result["error"].get("code", 0)
            err_msg = result["error"].get("message", "Error RPC")
            if err_code == 1:
                raise Exception(f"Token RPC inválido (401): {err_msg}")
            raise Exception(f"Error RPC: {err_msg}")
        
        return result.get("result", {})

    def run(self):
        active_delay = max(0.5, self.interval / 1000.0)
        while self._running:
            delay = 5.0
            try:
                # Get global stat
                stat = self._make_rpc_call("aria2.getGlobalStat", [])
                
                # Also fetch active/waiting/stopped
                fields = ["gid", "status", "totalLength", "completedLength", 
                          "downloadSpeed", "uploadSpeed", "connections", "files", "bittorrent", "errorMessage"]
                
                res_active = self._make_rpc_call("aria2.tellActive", [fields])
                res_waiting = self._make_rpc_call("aria2.tellWaiting", [0, 30, fields])
                res_stopped = self._make_rpc_call("aria2.tellStopped", [0, 30, fields])
                
                items = (res_active or []) + (res_waiting or []) + (res_stopped or [])
                
                self.refresh_signal.emit({
                    "stat": stat,
                    "items": items,
                })

                # Polling inteligente: rápido con descargas activas, lento en cola
                # y casi detenido cuando no hay nada (hasta aviso WebSocket/UI).
                num_active = int((stat or {}).get("numActive", 0) or 0)
                num_waiting = int((stat or {}).get("numWaiting", 0) or 0)
                if num_active > 0:
                    delay = active_delay
                elif num_waiting > 0:
                    delay = 2.0
                else:
                    delay = 30.0
            except Exception as e:
                self.error_signal.emit(str(e))
                delay = 5.0

            if not self._running:
                break
            self._wake_event.wait(delay)
            self._wake_event.clear()

    def stop(self):
        self._running = False
        self._wake_event.set()
        self.wait(3000)


# --- Servidor IPC local para Native Messaging (Fase 4) ---
class NativeMessagingServer(QObject):
    """Escucha en el socket local 'ariaflow_ipc' y recibe JSON por línea.

    El script desktop/bridge.py (host Native Messaging) se conecta aquí y
    envía URL, cookies, user-agent, referer y título. El servidor responde
    inmediatamente para no bloquear al navegador y procesa el mensaje justo
    después mediante el bucle de eventos de Qt.
    """

    message_received = pyqtSignal(dict)

    def __init__(self, parent=None, socket_name=IPC_SOCKET_NAME):
        super().__init__(parent)
        self.socket_name = socket_name
        self.server = QLocalServer(self)
        self.server.newConnection.connect(self._on_new_connection)
        self._buffers = {}
        self._owns_socket = False

    def start(self):
        # Si otra instancia de Aria2DM ya escucha, no robarle el socket.
        probe = QLocalSocket(self)
        probe.connectToServer(self.socket_name)
        if probe.waitForConnected(250):
            probe.disconnectFromServer()
            return False

        # Limpia un socket huérfano de una ejecución anterior.
        QLocalServer.removeServer(self.socket_name)
        try:
            self.server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
        except AttributeError:
            pass
        if self.server.listen(self.socket_name):
            self._owns_socket = True
            return True
        return False

    def stop(self):
        self.server.close()
        if self._owns_socket:
            QLocalServer.removeServer(self.socket_name)
            self._owns_socket = False
        self._buffers.clear()

    def _on_new_connection(self):
        while self.server.hasPendingConnections():
            sock = self.server.nextPendingConnection()
            self._buffers[sock] = b""
            sock.readyRead.connect(lambda s=sock: self._on_ready_read(s))
            sock.disconnected.connect(lambda s=sock: self._cleanup(s))

    def _on_ready_read(self, sock):
        try:
            data = bytes(sock.readAll())
        except RuntimeError:
            return
        buf = self._buffers.get(sock, b"") + data
        while b"\n" in buf:
            line, buf = buf.split(b"\n", 1)
            if not line.strip():
                continue
            try:
                payload = json.loads(line.decode("utf-8"))
                if not isinstance(payload, dict):
                    raise ValueError("El mensaje debe ser un objeto JSON")
            except Exception as exc:
                self._reply(sock, {"ok": False, "error": f"JSON inválido: {exc}"})
                continue

            # Confirmar primero y diferir el diálogo para que el puente
            # Native Messaging reciba respuesta sin esperar a la UI.
            self._reply(sock, {"ok": True, "accepted": True})
            QTimer.singleShot(0, lambda p=payload: self.message_received.emit(p))
        self._buffers[sock] = buf

    def _reply(self, sock, obj):
        try:
            sock.write((json.dumps(obj) + "\n").encode("utf-8"))
            sock.flush()
        except RuntimeError:
            pass

    def _cleanup(self, sock):
        self._buffers.pop(sock, None)
        try:
            sock.deleteLater()
        except RuntimeError:
            pass


# --- Main Window ---
class MainWindow(QMainWindow):
    def __init__(self, start_daemon=True):
        super().__init__()
        self.setWindowTitle("Aria2 Download Manager (Aria2DM)")
        self.resize(1300, 750)
        self.setWindowIcon(get_app_icon())

        self.cfg = load_config()
        self.rpc_url = f"http://{self.cfg['rpc_host']}:{self.cfg['rpc_port']}/jsonrpc"
        self.rpc_secret = self.cfg.get("rpc_secret", "")

        self.aria_proc = None
        if start_daemon:
            if not is_aria2_running(self.cfg['rpc_host'], self.cfg['rpc_port'], self.rpc_secret):
                cmd = build_aria2_command("aria2c", self.cfg)
                self.aria_proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                import time as _time
                _time.sleep(2)

        self.all_items = []
        self.current_filter = "Todas"
        self.search_query = ""

        self.ws_client = None
        self.ipc_server = None

        self._setup_ui()
        self._setup_tray()
        self._setup_worker()
        self._setup_websocket()
        self._setup_native_ipc()
        self._apply_theme()

    def _setup_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # 1. Toolbar estilo IDM
        self.toolbar = QToolBar()
        self.toolbar.setMovable(False)
        self.toolbar.setIconSize(QSize(24, 24))
        self.toolbar.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
        self.addToolBar(Qt.ToolBarArea.TopToolBarArea, self.toolbar)

        self.toolbar.setStyleSheet(f"""
            QToolBar {{
                background: {IDM_SURFACE};
                border-bottom: 1px solid {IDM_BORDER};
                padding: 6px;
                spacing: 4px;
            }}
            QToolButton {{
                background: transparent;
                border: 1px solid transparent;
                border-radius: 6px;
                padding: 4px 8px;
                color: {IDM_TEXT};
                font-size: 11px;
                font-weight: 500;
            }}
            QToolButton:hover {{
                background: {IDM_CARD};
                border: 1px solid {IDM_BORDER};
            }}
            QToolButton:pressed {{
                background: {IDM_BORDER};
            }}
        """)

        # Add buttons with icons over text
        self.act_add = self.toolbar.addAction(get_toolbar_icon("add"), "Añadir URL")
        self.act_add.triggered.connect(self._open_add_dialog)
        
        self.toolbar.addSeparator()

        self.act_resume = self.toolbar.addAction(get_toolbar_icon("resume"), "Reanudar")
        self.act_resume.triggered.connect(self._action_resume)

        self.act_pause = self.toolbar.addAction(get_toolbar_icon("pause"), "Pausar")
        self.act_pause.triggered.connect(self._action_pause)

        self.act_pause_all = self.toolbar.addAction(get_toolbar_icon("pause"), "Pausar todo")
        self.act_pause_all.triggered.connect(self._action_pause_all)

        self.act_stop = self.toolbar.addAction(get_toolbar_icon("stop"), "Detener")
        self.act_stop.triggered.connect(self._action_stop)

        self.act_delete = self.toolbar.addAction(get_toolbar_icon("delete"), "Eliminar")
        self.act_delete.triggered.connect(self._action_delete)

        self.toolbar.addSeparator()

        self.act_batch = self.toolbar.addAction(get_toolbar_icon("batch"), "Lote")
        self.act_batch.triggered.connect(self._open_batch_dialog)

        self.act_limit = self.toolbar.addAction(get_toolbar_icon("limit"), "Limitador")
        self.act_limit.triggered.connect(self._open_limit_dialog)

        self.act_options = self.toolbar.addAction(get_toolbar_icon("options"), "Opciones")
        self.act_options.triggered.connect(self._open_options)

        # Spacer + Search bar right aligned
        spacer = QWidget()
        spacer.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.toolbar.addWidget(spacer)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Buscar...")
        self.search_input.setClearButtonEnabled(True)
        self.search_input.setMaximumWidth(220)
        self.search_input.setStyleSheet(f"""
            QLineEdit {{
                background: {IDM_BG};
                color: {IDM_TEXT};
                border: 1px solid {IDM_BORDER};
                border-radius: 6px;
                padding: 4px 8px;
                font-size: 12px;
            }}
            QLineEdit:focus {{
                border: 1px solid {IDM_ACCENT};
            }}
        """)
        self.search_input.textChanged.connect(self._on_search)
        self.toolbar.addWidget(self.search_input)

        # 2. Main Content Splitter (Tree + Table)
        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setStyleSheet(f"QSplitter::handle {{ background: {IDM_BORDER}; width: 1px; }}")
        main_layout.addWidget(splitter)

        # Left panel: Tree Widget with Clean QSS
        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.setMinimumWidth(200)
        self.tree.setStyleSheet(f"""
            QTreeWidget {{
                background: {IDM_SURFACE};
                color: {IDM_TEXT};
                border: none;
                border-right: 1px solid {IDM_BORDER};
                font-size: 12px;
                padding-top: 4px;
            }}
            QTreeWidget::item {{
                padding: 6px 8px;
                border-radius: 4px;
                margin: 1px 4px;
            }}
            QTreeWidget::item:hover {{
                background: #263042;
                color: {IDM_TEXT};
            }}
            QTreeWidget::item:selected {{
                background: #2563eb;
                color: #ffffff;
            }}
        """)

        # Populate tree
        root_estado = QTreeWidgetItem(["Estado"])
        root_estado.setFlags(Qt.ItemFlag.ItemIsEnabled)
        self.item_all = QTreeWidgetItem(["Todas (0)"])
        self.item_active = QTreeWidgetItem(["Descargando (0)"])
        self.item_waiting = QTreeWidgetItem(["En espera (0)"])
        self.item_paused = QTreeWidgetItem(["Pausadas (0)"])
        self.item_complete = QTreeWidgetItem(["Completadas (0)"])
        self.item_error = QTreeWidgetItem(["Con error (0)"])
        
        for it in (self.item_all, self.item_active, self.item_waiting, self.item_paused, self.item_complete, self.item_error):
            root_estado.addChild(it)

        root_cats = QTreeWidgetItem(["Categorías"])
        root_cats.setFlags(Qt.ItemFlag.ItemIsEnabled)
        self.cat_items = {}
        for cat in ("Comprimidos", "Documentos", "Música", "Programas", "Vídeos", "Otros"):
            c_item = QTreeWidgetItem([f"{cat} (0)"])
            root_cats.addChild(c_item)
            self.cat_items[cat] = c_item

        self.tree.addTopLevelItem(root_estado)
        self.tree.addTopLevelItem(root_cats)
        self.tree.expandAll()
        self.tree.itemClicked.connect(self._on_tree_click)
        splitter.addWidget(self.tree)

        # Central Table Area
        table_container = QWidget()
        table_layout = QVBoxLayout(table_container)
        table_layout.setContentsMargins(0, 0, 0, 0)
        table_layout.setSpacing(0)

        self.table = QTableWidget()
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setSortingEnabled(True)
        self.table.setColumnCount(8)
        self.table.setHorizontalHeaderLabels(["Nombre", "Tamaño", "Progreso", "Velocidad", "ETA", "Conexiones", "Categoría", "Estado"])
        self.table.verticalHeader().setVisible(False)
        self.table.setItemDelegateForColumn(2, ProgressDelegate(self.table))
        
        self.table.setStyleSheet(f"""
            QTableWidget {{
                background: {IDM_BG};
                alternate-background-color: {IDM_CARD};
                color: {IDM_TEXT};
                gridline-color: {IDM_BORDER};
                border: none;
                selection-background-color: #2563eb;
                selection-color: #ffffff;
            }}
            QHeaderView::section {{
                background: {IDM_SURFACE};
                color: {IDM_MUTED};
                padding: 6px;
                border: none;
                border-bottom: 1px solid {IDM_BORDER};
                font-weight: bold;
                font-size: 11px;
            }}
            QTableWidget::item {{
                padding: 6px;
                border-bottom: 1px solid {IDM_BORDER};
            }}
        """)
        
        # Column sizing
        hh = self.table.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        hh.setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed)
        self.table.setColumnWidth(1, 90)
        hh.setSectionResizeMode(2, QHeaderView.ResizeMode.Fixed)
        self.table.setColumnWidth(2, 110)
        hh.setSectionResizeMode(3, QHeaderView.ResizeMode.Fixed)
        self.table.setColumnWidth(3, 90)
        hh.setSectionResizeMode(4, QHeaderView.ResizeMode.Fixed)
        self.table.setColumnWidth(4, 75)
        hh.setSectionResizeMode(5, QHeaderView.ResizeMode.Fixed)
        self.table.setColumnWidth(5, 75)
        hh.setSectionResizeMode(6, QHeaderView.ResizeMode.Fixed)
        self.table.setColumnWidth(6, 95)
        hh.setSectionResizeMode(7, QHeaderView.ResizeMode.Fixed)
        self.table.setColumnWidth(7, 100)

        self.table.doubleClicked.connect(self._on_table_double_click)
        self.table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self._show_context_menu)

        table_layout.addWidget(self.table)
        splitter.addWidget(table_container)
        splitter.setSizes([220, 1080])

        # 3. Status Bar
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.status_bar.setStyleSheet(f"""
            QStatusBar {{
                background: {IDM_SURFACE};
                color: {IDM_TEXT};
                border-top: 1px solid {IDM_BORDER};
                padding: 4px 8px;
                font-size: 11px;
            }}
        """)
        
        # Widget de barra segmentada de progreso general
        self.general_progress_bar = SegmentedProgressBar(total_segments=32, segment_width=6, segment_height=16)
        self.status_bar.addPermanentWidget(self.general_progress_bar)
        
        self.lbl_conn = QLabel("● Conectando...")
        self.lbl_conn.setStyleSheet(f"color: {IDM_AMBER}; font-weight: bold;")
        self.lbl_speed_global = QLabel("↓ 0 B/s   ↑ 0 B/s")
        self.lbl_active_count = QLabel("Activas: 0")
        self.lbl_dir = QLabel(f"Carpeta: {self.cfg.get('download_dir', DEFAULT_DOWNLOAD_DIR)}")
        self.lbl_dir.setStyleSheet(f"color: {IDM_MUTED};")

        self.status_bar.addWidget(self.lbl_conn)
        self.status_bar.addWidget(QLabel(" | "))
        self.status_bar.addWidget(self.lbl_speed_global)
        self.status_bar.addWidget(QLabel(" | "))
        self.status_bar.addWidget(self.lbl_active_count)
        self.status_bar.addPermanentWidget(self.lbl_dir)

    def _setup_tray(self):
        self.tray = QSystemTrayIcon(self)
        self.tray.setIcon(get_app_icon())
        self.tray.setToolTip("Aria2DM — Gestor de descargas")
        
        menu = QMenu()
        act_show = menu.addAction("Mostrar Aria2DM")
        act_show.triggered.connect(self.showNormal)
        menu.addSeparator()
        act_exit = menu.addAction("Salir")
        act_exit.triggered.connect(QApplication.quit)
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(lambda reason: self.showNormal() if reason == QSystemTrayIcon.ActivationReason.DoubleClick else None)
        self.tray.show()

    def _setup_worker(self):
        self.worker = RpcWorker(self.rpc_url, self.rpc_secret, interval=1000)
        self.worker.refresh_signal.connect(self._on_worker_data)
        self.worker.error_signal.connect(self._on_worker_error)
        self.worker.start()

    def _setup_websocket(self):
        """Conecta el cliente WebSocket para eventos push de aria2 (Fase 4)."""
        self.ws_client = AriaWebSocketClient(
            self.cfg["rpc_host"], self.cfg["rpc_port"], self.rpc_secret, self
        )
        self.ws_client.downloadStarted.connect(self._on_ws_download_started)
        self.ws_client.downloadCompleted.connect(self._on_ws_download_completed)
        self.ws_client.downloadError.connect(self._on_ws_download_error)
        self.ws_client.btDownloadComplete.connect(self._on_ws_bt_complete)
        self.ws_client.error.connect(self._on_ws_error)
        self.ws_client.start()

    def _setup_native_ipc(self):
        """Levanta QLocalServer en el socket local 'ariaflow_ipc' (Fase 4)."""
        self.ipc_server = NativeMessagingServer(self, IPC_SOCKET_NAME)
        self.ipc_server.message_received.connect(self._on_native_message)
        if not self.ipc_server.start():
            self.status_bar.showMessage(
                "No se pudo iniciar el puente IPC local (ariaflow_ipc)", 5000
            )

    # --- Eventos push del WebSocket ---
    def _gid_display_name(self, gid):
        for it in self.all_items:
            if it.get("gid") == gid:
                return self._extract_name(it)
        return f"GID {gid[:10]}..."

    def _on_ws_download_started(self, gid):
        self.worker.wake()
        self.status_bar.showMessage(
            f"Descarga iniciada: {self._gid_display_name(gid)}", 4000
        )

    def _on_ws_download_completed(self, gid):
        name = self._gid_display_name(gid)
        self.worker.wake()
        if self.tray is not None:
            self.tray.showMessage(
                "Aria2DM — Descarga completada",
                f"{name} se ha completado.",
                QSystemTrayIcon.MessageIcon.Information,
                5000,
            )
        QApplication.beep()
        self.status_bar.showMessage(f"Completada: {name}", 5000)

    def _on_ws_download_error(self, gid):
        name = self._gid_display_name(gid)
        err_msg = ""
        try:
            info = _make_rpc_call(
                self.rpc_url, self.rpc_secret, "aria2.tellStatus",
                [gid, ["errorMessage"]],
            )
            err_msg = (info or {}).get("errorMessage", "")
        except Exception:
            pass
        self.worker.wake()
        detail = f"{name}\n{err_msg}" if err_msg else name
        if self.tray is not None:
            self.tray.showMessage(
                "Aria2DM — Error de descarga",
                detail,
                QSystemTrayIcon.MessageIcon.Warning,
                6000,
            )
        QApplication.beep()
        self.status_bar.showMessage(f"Error en descarga: {name}", 6000)

    def _on_ws_bt_complete(self, gid):
        self.worker.wake()
        self.status_bar.showMessage(
            f"Torrent completado: {self._gid_display_name(gid)}", 5000
        )

    def _on_ws_error(self, msg):
        # No es fatal: el polling HTTP sigue funcionando.
        if "QtWebSockets" in msg:
            self.status_bar.showMessage(msg, 6000)

    # --- Mensajes del puente Native Messaging ---
    def _on_native_message(self, payload: dict):
        url = (payload.get("url") or "").strip()
        if not url:
            return

        # Traer la ventana al frente aunque estuviera oculta/minimizada.
        try:
            if self.isMinimized():
                self.showNormal()
            else:
                self.show()
            self.raise_()
            self.activateWindow()
        except RuntimeError:
            pass

        options = {
            "dir": self.cfg.get("download_dir", str(DEFAULT_DOWNLOAD_DIR)),
        }
        user_agent = (
            payload.get("userAgent")
            or payload.get("user_agent")
            or payload.get("user-agent")
            or ""
        )
        if user_agent:
            options["user-agent"] = user_agent

        referer = payload.get("referer") or ""
        if referer:
            options["referer"] = referer

        cookies = payload.get("cookies") or ""
        if isinstance(cookies, list):
            cookie_items = []
            for c in cookies:
                if isinstance(c, dict) and c.get("name") is not None:
                    cookie_items.append(f"{c.get('name')}={c.get('value', '')}")
                elif c:
                    cookie_items.append(str(c))
            cookies = "; ".join(cookie_items)
        if cookies:
            cookie_str = str(cookies)
            if not cookie_str.lower().startswith("cookie:"):
                cookie_str = f"Cookie: {cookie_str}"
            options["header"] = [cookie_str]

        title = payload.get("title") or ""
        filename = url.split("?")[0].rstrip("/").split("/")[-1] or url

        if payload.get("confirm", True):
            box = QMessageBox(self)
            box.setWindowTitle("Aria2DM — Confirmar descarga")
            box.setIcon(QMessageBox.Icon.Question)
            box.setText("¿Guardar esta descarga con Aria2DM?")
            info_lines = [f"Archivo: {filename}", f"URL: {url}"]
            if title:
                info_lines.append(f"Título: {title}")
            box.setInformativeText("\n".join(info_lines))
            btn_save = box.addButton("Guardar", QMessageBox.ButtonRole.AcceptRole)
            btn_cancel = box.addButton("Cancelar", QMessageBox.ButtonRole.RejectRole)
            box.setDefaultButton(btn_save)
            box.exec()
            if box.clickedButton() != btn_save:
                self.status_bar.showMessage("Descarga cancelada desde el navegador", 3000)
                return

        result = self._rpc("aria2.addUri", [[url], options])
        if result:
            self.status_bar.showMessage(f"Añadida desde el navegador: {filename}", 4000)
        else:
            self.status_bar.showMessage("No se pudo añadir la descarga desde el navegador", 5000)
    
    def _apply_theme(self):
        """Apply theme from config (Oscuro/Claro)."""
        theme = self.cfg.get("theme", "Oscuro")
        if theme == "Claro":
            self._apply_light_theme()
        else:
            self._apply_dark_theme()
    
    def _apply_dark_theme(self):
        """Apply dark theme (default)."""
        # The app already uses dark theme by default
        pass
    
    def _apply_light_theme(self):
        """Apply light theme."""
        light_palette = QPalette()
        light_palette.setColor(QPalette.ColorRole.Window, QColor("#f8fafc"))
        light_palette.setColor(QPalette.ColorRole.WindowText, QColor("#0f172a"))
        light_palette.setColor(QPalette.ColorRole.Base, QColor("#ffffff"))
        light_palette.setColor(QPalette.ColorRole.AlternateBase, QColor("#f3f4f6"))
        light_palette.setColor(QPalette.ColorRole.ToolTipBase, QColor("#0f172a"))
        light_palette.setColor(QPalette.ColorRole.ToolTipText, QColor("#1e293b"))
        light_palette.setColor(QPalette.ColorRole.Text, QColor("#0f172a"))
        light_palette.setColor(QPalette.ColorRole.Button, QColor("#e2e8f0"))
        light_palette.setColor(QPalette.ColorRole.ButtonText, QColor("#0f172a"))
        light_palette.setColor(QPalette.ColorRole.BrightText, QColor("#dc2626"))
        light_palette.setColor(QPalette.ColorRole.Highlight, QColor("#06b6d4"))
        light_palette.setColor(QPalette.ColorRole.HighlightedText, Qt.GlobalColor.white)
        QApplication.instance().setPalette(light_palette)
        
        # Light theme QSS
        QApplication.instance().setStyleSheet("""
            QLineEdit, QSpinBox, QComboBox {
                background: #ffffff;
                color: #0f172a;
                border: 1px solid #cbd5e1;
                border-radius: 5px;
                padding: 4px 6px;
                font-size: 12px;
            }
            QLineEdit::placeholder { color: #94a3b8; }
            QLineEdit:focus { border: 1px solid #06b6d4; }

            QCheckBox::indicator {
                width: 16px;
                height: 16px;
                border: 1px solid #cbd5e1;
                border-radius: 3px;
                background: #ffffff;
            }
            QCheckBox::indicator:checked {
                background: #06b6d4;
                border: 1px solid #06b6d4;
            }

            QComboBox {
                background: #ffffff;
                color: #0f172a;
                border: 1px solid #cbd5e1;
                border-radius: 5px;
                padding: 4px 6px;
                min-width: 120px;
            }
            QComboBox::drop-down {
                border: none;
            }

            QStatusBar {
                background: #f8fafc;
                color: #0f172a;
                border-top: 1px solid #cbd5e1;
                padding: 4px 8px;
            }
            QStatusBar ::label { color: #0f172a; }
            QStatusBar ::indicator { width: 12px; }
            
            QTableWidget {
                background: #f8fafc;
                alternate-background-color: #f3f4f6;
                color: #0f172a;
                gridline-color: #cbd5e1;
                border: none;
                selection-background-color: #06b6d4;
                selection-color: #ffffff;
            }
            QHeaderView::section {
                background: #e2e8f0;
                color: #64748b;
                padding: 6px;
                border: none;
                border-bottom: 1px solid #cbd5e1;
                font-weight: bold;
                font-size: 11px;
            }
            QTableWidget::item {
                padding: 6px;
                border-bottom: 1px solid #cbd5e1;
            }
            
            QTreeWidget {
                background: #f1f5f9;
                color: #0f172a;
                border: none;
                border-right: 1px solid #cbd5e1;
                font-size: 12px;
                padding-top: 4px;
            }
            QTreeWidget::item {
                padding: 6px 8px;
                border-radius: 4px;
                margin: 1px 4px;
            }
            QTreeWidget::item:hover {
                background: #e2e8f0;
                color: #0f172a;
            }
            QTreeWidget::item:selected {
                background: #06b6d4;
                color: #ffffff;
            }
            
            QToolBar {
                background: #f1f5f9;
                border-bottom: 1px solid #cbd5e1;
                padding: 6px;
                spacing: 4px;
            }
            QToolButton {
                background: transparent;
                border: 1px solid transparent;
                border-radius: 6px;
                padding: 4px 8px;
                color: #0f172a;
                font-size: 11px;
                font-weight: 500;
            }
            QToolButton:hover {
                background: #e2e8f0;
                border: 1px solid #cbd5e1;
            }
            QToolButton:pressed {
                background: #cbd5e1;
            }""")

    @pyqtSlot(dict)
    def _on_worker_data(self, data):
        self.lbl_conn.setText("● Conectado")
        self.lbl_conn.setStyleSheet(f"color: {IDM_GREEN}; font-weight: bold;")
        
        stat = data.get("stat", {})
        down = int(stat.get("downloadSpeed", 0))
        up = int(stat.get("uploadSpeed", 0))
        self.lbl_speed_global.setText(f"↓ {self._fmt_bytes(down)}/s   ↑ {self._fmt_bytes(up)}/s")
        self.lbl_active_count.setText(f"Activas: {stat.get('numActive', 0)}")

        self.all_items = data.get("items", [])
        self._update_tree_counts()
        self._populate_table()

    @pyqtSlot(str)
    def _on_worker_error(self, err):
        if "401" in err or "Token" in err:
            self.lbl_conn.setText("● Token inválido (401)")
            self.lbl_conn.setStyleSheet(f"color: {IDM_RED}; font-weight: bold;")
        else:
            self.lbl_conn.setText(f"● {err}")
            self.lbl_conn.setStyleSheet(f"color: {IDM_RED}; font-weight: bold;")

    def _fmt_bytes(self, n):
        if n < 1024:
            return f"{n} B"
        units = ["KB", "MB", "GB", "TB"]
        v = float(n) / 1024
        i = 0
        while v >= 1024 and i < len(units) - 1:
            v /= 1024
            i += 1
        return f"{v:.1f} {units[i]}"

    def _detect_category(self, filename):
        ext = Path(filename).suffix.lower()
        for cat, exts in CATEGORY_EXTS.items():
            if ext in exts:
                return cat
        return "Otros"

    def _extract_name(self, item):
        files = item.get("files") or []
        if files:
            path = files[0].get("path") or ""
            if path:
                return Path(path).name
            uris = files[0].get("uris") or []
            if uris:
                uri = uris[0].get("uri", "")
                tail = uri.split("?")[0].rstrip("/").split("/")[-1]
                if tail:
                    return tail
                return uri
        bt = item.get("bittorrent", {}).get("info", {}).get("name")
        return bt or f"GID {item.get('gid', '')}"

    def _update_tree_counts(self):
        c_all = len(self.all_items)
        c_active = sum(1 for x in self.all_items if x.get("status") == "active")
        c_waiting = sum(1 for x in self.all_items if x.get("status") == "waiting")
        c_paused = sum(1 for x in self.all_items if x.get("status") == "paused")
        c_complete = sum(1 for x in self.all_items if x.get("status") == "complete")
        c_error = sum(1 for x in self.all_items if x.get("status") == "error")

        self.item_all.setText(0, f"Todas ({c_all})")
        self.item_active.setText(0, f"Descargando ({c_active})")
        self.item_waiting.setText(0, f"En espera ({c_waiting})")
        self.item_paused.setText(0, f"Pausadas ({c_paused})")
        self.item_complete.setText(0, f"Completadas ({c_complete})")
        self.item_error.setText(0, f"Con error ({c_error})")

        cat_counts = {k: 0 for k in self.cat_items}
        for it in self.all_items:
            cat = self._detect_category(self._extract_name(it))
            if cat in cat_counts:
                cat_counts[cat] += 1
        for cat, item in self.cat_items.items():
            item.setText(0, f"{cat} ({cat_counts[cat]})")

    def _populate_table(self):
        # Filter items
        filtered = []
        for it in self.all_items:
            status = it.get("status")
            name = self._extract_name(it)
            cat = self._detect_category(name)

            # Tree filter match
            match_filter = False
            if self.current_filter == "Todas":
                match_filter = True
            elif self.current_filter == "Descargando" and status == "active":
                match_filter = True
            elif self.current_filter == "En espera" and status == "waiting":
                match_filter = True
            elif self.current_filter == "Pausadas" and status == "paused":
                match_filter = True
            elif self.current_filter == "Completadas" and status == "complete":
                match_filter = True
            elif self.current_filter == "Con error" and status == "error":
                match_filter = True
            elif self.current_filter in CATEGORY_EXTS and cat == self.current_filter:
                match_filter = True

            if not match_filter:
                continue

            # Search query match
            if self.search_query and self.search_query not in name.lower():
                continue

            filtered.append((it, name, cat))

        self.table.setRowCount(len(filtered))
        for row, (it, name, cat) in enumerate(filtered):
            total = float(it.get("totalLength", 0) or 0)
            completed = float(it.get("completedLength", 0) or 0)
            pct = (completed / total * 100) if total > 0 else (100.0 if it.get("status") == "complete" else 0.0)
            speed = float(it.get("downloadSpeed", 0) or 0)

            # Name
            self.table.setItem(row, 0, QTableWidgetItem(name))
            
            # Size
            self.table.setItem(row, 1, QTableWidgetItem(self._fmt_bytes(total) if total > 0 else "—"))
            
            # Progress (Delegate handles it)
            prog_item = QTableWidgetItem()
            prog_item.setData(Qt.ItemDataRole.DisplayRole, pct)
            self.table.setItem(row, 2, prog_item)

            # Speed
            self.table.setItem(row, 3, QTableWidgetItem(f"{self._fmt_bytes(speed)}/s" if speed > 0 else "—"))

            # ETA
            eta_str = "--"
            if speed > 0 and total > completed:
                secs = int((total - completed) / speed)
                m, s = divmod(secs, 60)
                h, m = divmod(m, 60)
                eta_str = f"{h}h {m}m" if h > 0 else f"{m}m {s}s"
            self.table.setItem(row, 4, QTableWidgetItem(eta_str))

            # Connections
            self.table.setItem(row, 5, QTableWidgetItem(str(it.get("connections", 0))))

            # Category
            self.table.setItem(row, 6, QTableWidgetItem(cat))

            # Status map
            status_map = {
                "active": "Descargando",
                "waiting": "En espera",
                "paused": "Pausada",
                "complete": "Completada",
                "error": "Con error",
                "removed": "Eliminada"
            }
            st_text = status_map.get(it.get("status"), it.get("status"))
            st_item = QTableWidgetItem(st_text)
            if it.get("status") == "complete":
                st_item.setForeground(QColor(IDM_GREEN))
            elif it.get("status") == "error":
                st_item.setForeground(QColor(IDM_RED))
            elif it.get("status") == "active":
                st_item.setForeground(QColor(IDM_ACCENT))
            else:
                st_item.setForeground(QColor(IDM_MUTED))
            self.table.setItem(row, 7, st_item)

            # Store GID on row
            self.table.item(row, 0).setData(Qt.ItemDataRole.UserRole, it.get("gid"))

    def _on_tree_click(self, item, column):
        txt = item.text(0).split(" (")[0]
        self.current_filter = txt
        self._populate_table()

    def _on_search(self, text):
        self.search_query = text.strip().lower()
        self._populate_table()

    def _get_selected_gid(self):
        row = self.table.currentRow()
        if row < 0:
            return None
        item = self.table.item(row, 0)
        return item.data(Qt.ItemDataRole.UserRole) if item else None

    # --- RPC actions ---
    def _rpc(self, method, params=None):
        """Make RPC call using persistent HTTP connection (replaces subprocess+curl)."""
        params = params or []
        try:
            # _make_rpc_call ya antepone el token rpc_secret automáticamente.
            result = _make_rpc_call(self.rpc_url, self.rpc_secret, method, params)
            if getattr(self, "worker", None) is not None:
                self.worker.wake()
            return result
        except Exception as e:
            self._on_worker_error(f"RPC error: {e}")
            return None

    def _action_resume(self):
        gid = self._get_selected_gid()
        if gid:
            self._rpc("aria2.unpause", [gid])

    def _action_pause(self):
        gid = self._get_selected_gid()
        if gid:
            self._rpc("aria2.pause", [gid])

    def _action_pause_all(self):
        self._rpc("aria2.pauseAll", [])

    def _action_stop(self):
        gid = self._get_selected_gid()
        if gid:
            self._rpc("aria2.forcePause", [gid])

    def _action_delete(self):
        gid = self._get_selected_gid()
        if gid:
            res = QMessageBox.question(self, "Eliminar", "¿Eliminar esta descarga de la lista?", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
            if res == QMessageBox.StandardButton.Yes:
                self._rpc("aria2.remove", [gid])

    def _open_add_dialog(self):
        url, ok = QInputDialog.getText(self, "Añadir URL", "Pega la URL o enlace magnet:")
        if ok and url.strip():
            self._rpc("aria2.addUri", [[url.strip()], {"dir": self.cfg.get("download_dir", str(DEFAULT_DOWNLOAD_DIR))}])

    def _open_batch_dialog(self):
        dlg = BatchDialog(self, self.cfg)
        if dlg.exec():
            urls = dlg.get_urls()
            for u in urls:
                self._rpc("aria2.addUri", [[u], {"dir": self.cfg.get("download_dir", str(DEFAULT_DOWNLOAD_DIR))}])

    def _open_limit_dialog(self):
        dlg = LimitDialog(self, self.cfg.get("speed_limit_kb", 0))
        if dlg.exec():
            val = dlg.value()
            self.cfg["speed_limit_kb"] = val
            save_config(self.cfg)
            limit_str = f"{val}K" if val > 0 else "0"
            self._rpc("aria2.changeGlobalOption", [{"max-overall-download-limit": limit_str}])

    def _open_options(self):
        dlg = OptionsDialog(self, self.cfg)
        if dlg.exec():
            self.cfg = dlg.result_cfg()
            save_config(self.cfg)
            self.rpc_url = f"http://{self.cfg['rpc_host']}:{self.cfg['rpc_port']}/jsonrpc"
            self.rpc_secret = self.cfg.get("rpc_secret", "")
            self.lbl_dir.setText(f"Carpeta: {self.cfg.get('download_dir', DEFAULT_DOWNLOAD_DIR)}")
            if getattr(self, "ws_client", None) is not None:
                self.ws_client.update_endpoint(
                    self.cfg["rpc_host"], self.cfg["rpc_port"], self.rpc_secret
                )
                self.worker.rpc_url = self.rpc_url
                self.worker.rpc_secret = self.rpc_secret
                self.worker.wake()
            self._apply_theme()

    def _on_table_double_click(self, index):
        gid = self._get_selected_gid()
        if not gid:
            return
        item_data = next((x for x in self.all_items if x.get("gid") == gid), {})
        dlg = DownloadDetailDialog(self, gid, item_data, self._rpc)
        dlg.exec()

    def _show_context_menu(self, pos):
        gid = self._get_selected_gid()
        if not gid:
            return
        item_data = next((x for x in self.all_items if x.get("gid") == gid), {})

        menu = QMenu(self)
        act_prop = menu.addAction("Propiedades...")
        act_prop.triggered.connect(lambda: PropertiesDialog(self, item_data).exec())
        
        # Refresh Download Address - change URL while preserving progress
        act_refresh = menu.addAction("Actualizar URL")
        act_refresh.triggered.connect(lambda: self._refresh_download_address(gid, item_data))
        
        menu.exec(self.table.mapToGlobal(pos))

    def _refresh_download_address(self, gid: str, item_data: dict):
        """Refresh the download address for a paused/expired download.
        Allows changing the URI while maintaining the same dir/out settings
        so aria2 can resume using the existing .aria2 file without losing progress.
        """
        from PyQt6.QtWidgets import QInputDialog, QMessageBox, QLineEdit
        
        # Get current URL if available
        current_url = item_data.get("url", "")
        
        new_url, ok = QInputDialog.getText(
            self, 
            "Actualizar URL de descarga", 
            "Ingresa la nueva URL o enlace magnet:",
            QLineEdit.EchoMode.Normal,
            current_url if current_url else ""
        )
        
        if not ok or not new_url.strip():
            return
        
        # Verify aria2 can handle this with the existing configuration
        # Use aria2.changeUri to update the URI while preserving progress
        try:
            # Try to change the URI - this preserves the download progress
            result = self._rpc("aria2.changeUri", [[new_url], {"dir": self.cfg.get("download_dir", str(DEFAULT_DOWNLOAD_DIR))}])
            
            # Also refresh the global stat to update UI
            self._on_worker_data({"stat": {}})
            
            QMessageBox.information(
                self, 
                "URL actualizada", 
                f"La URL de la descarga GID {gid[:8]}... ha sido actualizada.\n"
                "El progreso existente se mantendrá si el archivo .aria2 continúa presente."
            )
        except Exception as e:
            QMessageBox.warning(
                self, 
                "Error al actualizar", 
                f"No se pudo actualizar la URL:\n{str(e)}\n\n"
                "Verifica que la URL sea válida y que aria2c siga activo."
            )

    def closeEvent(self, event):
        """Cierra limpiamente WebSocket, servidor IPC y worker HTTP."""
        try:
            if getattr(self, "ipc_server", None) is not None:
                self.ipc_server.stop()
        except Exception:
            pass
        try:
            if getattr(self, "ws_client", None) is not None:
                self.ws_client.stop()
        except Exception:
            pass
        try:
            if getattr(self, "worker", None) is not None:
                self.worker.stop()
        except Exception:
            pass
        super().closeEvent(event)

    def keyPressEvent(self, event):
        if event.matches(QKeySequence.StandardKey.Paste):
            # Check clipboard for URL
            clipboard = QApplication.clipboard()
            text = clipboard.text().strip()
            if text and (text.startswith("http://") or text.startswith("https://") or text.startswith("magnet:?")):
                self._rpc("aria2.addUri", [[text], {"dir": self.cfg.get("download_dir", str(DEFAULT_DOWNLOAD_DIR))}])
                self.status_bar.showMessage(f"Añadido desde portapapeles: {text}", 3000)
        elif event.key() == Qt.Key.Key_Escape:
            self.hide()


def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    
    # Palette setup
    palette = QPalette()
    palette.setColor(QPalette.ColorRole.Window, QColor(IDM_BG))
    palette.setColor(QPalette.ColorRole.WindowText, QColor(IDM_TEXT))
    palette.setColor(QPalette.ColorRole.Base, QColor(IDM_SURFACE))
    palette.setColor(QPalette.ColorRole.AlternateBase, QColor(IDM_CARD))
    palette.setColor(QPalette.ColorRole.ToolTipBase, QColor(IDM_TEXT))
    palette.setColor(QPalette.ColorRole.ToolTipText, QColor(IDM_MUTED))
    palette.setColor(QPalette.ColorRole.Text, QColor(IDM_TEXT))
    palette.setColor(QPalette.ColorRole.Button, QColor(IDM_CARD))
    palette.setColor(QPalette.ColorRole.ButtonText, QColor(IDM_TEXT))
    palette.setColor(QPalette.ColorRole.BrightText, QColor(IDM_RED))
    palette.setColor(QPalette.ColorRole.Highlight, QColor(IDM_ACCENT))
    palette.setColor(QPalette.ColorRole.HighlightedText, Qt.GlobalColor.white)
    app.setPalette(palette)
# Global QSS override for QLineEdit, QSpinBox, QComboBox
    app.setStyleSheet(f'''
        QLineEdit, QSpinBox, QComboBox {{
            background: #0f172a;
            color: #e2e8f0;
            border: 1px solid #334155;
            border-radius: 5px;
            padding: 4px 6px;
            font-size: 12px;
        }}
        QLineEdit::placeholder {{ color: #94a3b8; }}
        QLineEdit:focus {{ border: 1px solid #3b82f6; }}

        QCheckBox::indicator {{
            width: 16px;
            height: 16px;
            border: 1px solid #64748b;
            border-radius: 3px;
            background: #0f172a;
        }}
        QCheckBox::indicator:checked {{
            background: #2563eb;
            border: 1px solid #3b82f6;
        }}

        QComboBox {{
            background: #0f172a;
            color: #e2e8f0;
            border: 1px solid #334155;
            border-radius: 5px;
            padding: 4px 6px;
            min-width: 120px;
        }}
        QComboBox::drop-down {{
            border: none;
        }}

        QStatusBar {{
            background: #0f172a;
            color: #e2e8f0;
            border-top: 1px solid #334155;
            padding: 4px 8px;
        }}
        QStatusBar ::label {{ color: #e2e8f0; }}
        QStatusBar ::indicator {{ width: 12px; }}
    ''')
    window = MainWindow(start_daemon=True)
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
