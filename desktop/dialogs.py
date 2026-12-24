#!/usr/bin/env python3
"""
Dialogs for Aria2DM - Phase B additions.
Individual download detail dialog, Batch dialog, Limit dialog, Options dialog, Properties dialog.
All uses PyQt6 widgets only.
"""

import json
import subprocess
from pathlib import Path
import sys
import urllib.request
import urllib.error

from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QLineEdit,
    QComboBox, QTextEdit, QTableWidget, QTableWidgetItem, QHeaderView,
    QDialogButtonBox, QMessageBox, QInputDialog, QFileDialog, QCheckBox,
    QSpinBox, QDialog
)
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QColor, QFont

# Widget personalizado de barra de progreso segmentada estilo IDM
# Usar import absoluto cuando se ejecuta desde el directorio correcto
try:
    from rpc_client import load_config, save_config
    import sys
    if '.' not in sys.path:
        sys.path.insert(0, '.')
    from desktop.media_worker import SegmentedProgressBar
except ImportError:
    from desktop.rpc_client import load_config, save_config


DEFAULT_DOWNLOAD_DIR = Path.home() / "Downloads" / "Aria2DM"

CATEGORY_EXTS = {
    "Documentos": {".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx", ".txt", ".csv", ".epub", ".rtf", ".odt"},
    "Comprimidos": {".zip", ".rar", ".7z", ".tar", ".gz", ".bz2", ".xz", ".iso", ".img", ".zst"},
    "Video": {".mp4", ".mkv", ".avi", ".mov", ".wmv", ".flv", ".webm", ".m4v", ".ts"},
    "Audio": {".mp3", ".flac", ".wav", ".aac", ".ogg", ".m4a", ".wma", ".opus"},
    "Programas": {".exe", ".msi", ".dmg", ".pkg", ".deb", ".rpm", ".appimage", ".apk", ".sh", ".bat", ".flatpak"},
}


class DownloadDetailDialog(QDialog):
    """Individual download detail window (IDM style)."""

    def __init__(self, parent=None, gid="", item=None, rpc_call=None):
        super().__init__(parent)
        self.gid = gid
        self.item = item or {}
        self.rpc_call = rpc_call
        self.setWindowTitle(f"Descarga: {gid[:10]}...")
        self.resize(560, 400)

        layout = QVBoxLayout(self)

        self.lbl_name = QLabel(self.item.get("name", gid[:10]))
        self.lbl_name.setStyleSheet("font-weight: bold; font-size: 13px;")
        self.lbl_url = QLabel(self.item.get("url", "—"))
        self.lbl_status = QLabel(self.item.get("status", "Desconocido"))
        self.lbl_progress = QLabel("0%")
        self.lbl_speed = QLabel("0 B/s")
        self.lbl_eta = QLabel("--")
        self.lbl_done_total = QLabel("0 B / 0 B")

        # Widget de barra de progreso segmentada estilo IDM
        self.segmented_bar = SegmentedProgressBar(total_segments=16, segment_width=8, segment_height=20)
        layout.addWidget(self.segmented_bar)

        for lbl in (self.lbl_name, self.lbl_url, self.lbl_status,
                    self.lbl_progress, self.lbl_speed, self.lbl_eta,
                    self.lbl_done_total):
            layout.addWidget(lbl)

        self.chk_close_complete = QCheckBox("Cerrar al completar")
        self.chk_close_complete.setChecked(False)
        layout.addWidget(self.chk_close_complete)

        btns = QHBoxLayout()
        self.btn_toggle = QPushButton("Pausar")
        self.btn_toggle.clicked.connect(self._toggle)
        self.btn_cancel = QPushButton("Cancelar")
        self.btn_cancel.clicked.connect(self._cancel)
        self.btn_open_folder = QPushButton("Abrir carpeta")
        self.btn_open_folder.clicked.connect(self._open_folder)
        btns.addWidget(self.btn_toggle)
        btns.addWidget(self.btn_cancel)
        btns.addWidget(self.btn_open_folder)
        layout.addLayout(btns)

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._refresh)
        self.timer.start(1000)

    def _refresh(self):
        if not self.rpc_call:
            return
        try:
            # Obtener estadísticas globales
            stat = self.rpc_call("aria2.getGlobalStat", [])
            
            # Obtener estado detallado de la descarga específica usando tellStatus
            # para leer el bitfield y actualizar la barra segmentada
            gid = self.gid if self.gid else self.item.get("gid", "")
            if gid:
                try:
                    tell_status = self.rpc_call("aria2.tellStatus", [gid])
                    # bitfield viene en formato hexadecimal (ej. "0xFFFF", "0x1F", etc.)
                    bitfield = tell_status.get("bitfield", "")
                    if bitfield:
                        # Actualizar la barra segmentada
                        self.segmented_bar.set_bitfield(bitfield)
                    
                    # Actualizar etiquetas de progreso complementarias
                    progress = tell_status.get("progress", 0)
                    speed = tell_status.get("downloadSpeed", 0)
                    eta = tell_status.get("eta", 0)
                    total = tell_status.get("totalLength", 0)
                    completed = tell_status.get("completedLength", 0)
                    
                    if total > 0:
                        pct = int(progress)
                    else:
                        pct = 0
                    self.lbl_progress.setText(f"{pct}%")
                    self.lbl_done_total.setText(f"{self._fmt_bytes(completed)} / {self._fmt_bytes(total)}")
                    
                    if speed > 0:
                        self.lbl_speed.setText(f"{self._fmt_bytes(speed)}/s")
                    else:
                        self.lbl_speed.setText("—")
                    
                    if eta > 0:
                        m, s = divmod(eta, 60)
                        h, m = divmod(m, 60)
                        if h > 0:
                            self.lbl_eta.setText(f"{h}h {m}m {s}s")
                        else:
                            self.lbl_eta.setText(f"{m}m {s}s")
                    else:
                        self.lbl_eta.setText("--")
                        
                except Exception as e:
                    # tellStatus puede fallar si la descarga terminó o GID inválido
                    pass
        except Exception:
            pass

    def _toggle(self):
        if not self.rpc_call or not self.gid:
            return
        status = self.item.get("status", "")
        if status in ("active", "waiting"):
            self.rpc_call("aria2.pause", [self.gid])
            self.btn_toggle.setText("Reanudar")
        else:
            self.rpc_call("aria2.unpause", [self.gid])
            self.btn_toggle.setText("Pausar")

    def _cancel(self):
        if not self.rpc_call or not self.gid:
            return
        self.rpc_call("aria2.remove", [self.gid])
        self.reject()

    def _open_folder(self):
        import subprocess
        path = self.item.get("dir") or str(DEFAULT_DOWNLOAD_DIR)
        subprocess.Popen(["xdg-open", path])

    @staticmethod
    def _fmt_bytes(n):
        """Formatear bytes a formato legible (B, KB, MB, GB)."""
        if n < 1024:
            return f"{n} B"
        units = ["KB", "MB", "GB", "TB"]
        v = float(n) / 1024
        i = 0
        while v >= 1024 and i < len(units) - 1:
            v /= 1024
            i += 1
        return f"{v:.1f} {units[i]}"


class BatchDialog(QDialog):
    """Batch dialog for adding multiple URLs at once."""

    def __init__(self, parent=None, cfg=None):
        super().__init__(parent)
        self.cfg = cfg or load_config()
        self.setWindowTitle("Descarga por lotes — Aria2DM")
        self.resize(600, 450)

        layout = QVBoxLayout(self)

        self.label = QLabel("Pega una URL por línea o escribe un patrón simple [01-10]:")
        layout.addWidget(self.label)

        self.text_edit = QTextEdit()
        self.text_edit.setPlaceholderText("http://example.com/file1.zip\nhttp://example.com/file2.zip")
        layout.addWidget(self.text_edit)

        self.chk_pause = QCheckBox("Añadir en pausa")
        self.chk_pause.setChecked(False)
        layout.addWidget(self.chk_pause)

        self.btn_box = QDialogButtonBox()
        self.btn_save = QPushButton("Guardar")
        self.btn_cancel = QPushButton("Cancelar")
        self.btn_box.addButton(self.btn_save, QDialogButtonBox.ButtonRole.AcceptRole)
        self.btn_box.addButton(self.btn_cancel, QDialogButtonBox.ButtonRole.RejectRole)
        self.btn_box.accepted.connect(self.accept)
        self.btn_box.rejected.connect(self.reject)
        layout.addWidget(self.btn_box)

    def get_urls(self):
        text = self.text_edit.toPlainText().strip()
        if not text:
            return []
        lines = [l.strip() for l in text.splitlines() if l.strip()]
        # Expand simple pattern [01-10]
        expanded = []
        for l in lines:
            import re
            m = re.search(r"\[(\d+)-(\d+)\]", l)
            if m:
                start, end = int(m.group(1)), int(m.group(2))
                for i in range(start, end + 1):
                    expanded.append(l.replace(m.group(0), str(i)))
            else:
                expanded.append(l)
        return expanded


class LimitDialog(QDialog):
    """Global download speed limit dialog."""

    def __init__(self, parent=None, current_kbps=0):
        super().__init__(parent)
        self.setWindowTitle("Limitador de velocidad — Aria2DM")
        self.resize(320, 180)

        layout = QVBoxLayout(self)

        self.label = QLabel("Selecciona el límite máximo de descarga (KB/s):")
        layout.addWidget(self.label)

        self.combo = QComboBox()
        self.combo.addItems([
            "Sin límite",
            "250 KB/s",
            "500 KB/s",
            "1 MB/s",
            "2 MB/s",
            "Personalizado",
        ])
        self.combo.currentTextChanged.connect(self._on_change)
        layout.addWidget(self.combo)

        self.spin = QSpinBox()
        self.spin.setRange(0, 1024 * 1024)
        self.spin.setValue(current_kbps)
        self.spin.setEnabled(False)
        layout.addWidget(self.spin)

        self.btn_box = QDialogButtonBox()
        self.btn_save = QPushButton("Guardar")
        self.btn_cancel = QPushButton("Cancelar")
        self.btn_box.addButton(self.btn_save, QDialogButtonBox.ButtonRole.AcceptRole)
        self.btn_box.addButton(self.btn_cancel, QDialogButtonBox.ButtonRole.RejectRole)
        self.btn_box.accepted.connect(self.accept)
        self.btn_box.rejected.connect(self.reject)
        layout.addWidget(self.btn_box)

    def _on_change(self, text):
        self.spin.setEnabled(text == "Personalizado")

    def value(self):
        text = self.combo.currentText()
        if text == "Sin límite":
            return 0
        if text == "Personalizado":
            return self.spin.value()
        num = int(text.split()[0])
        return num


class OptionsDialog(QDialog):
    """Complete Options dialog (Phase B)."""

    def __init__(self, parent=None, cfg=None):
        super().__init__(parent)
        self.cfg = cfg or load_config()
        self.setWindowTitle("Opciones — Aria2DM")
        self.resize(520, 450)

        layout = QVBoxLayout(self)

        # Download dir
        ddir_row = QHBoxLayout()
        ddir_row.addWidget(QLabel("Carpeta de descargas:"))
        self.dir_input = QLineEdit(self.cfg.get("download_dir", str(DEFAULT_DOWNLOAD_DIR)))
        ddir_row.addWidget(self.dir_input)
        self.btn_browse = QPushButton("Examinar...")
        self.btn_browse.clicked.connect(self._browse_dir)
        ddir_row.addWidget(self.btn_browse)
        layout.addLayout(ddir_row)

        # RPC port
        port_row = QHBoxLayout()
        port_row.addWidget(QLabel("Puerto RPC de aria2c:"))
        self.port_spin = QSpinBox()
        self.port_spin.setRange(1024, 65535)
        self.port_spin.setValue(self.cfg.get("rpc_port", 6800))
        port_row.addWidget(self.port_spin)
        layout.addLayout(port_row)

        # RPC secret
        sec_row = QHBoxLayout()
        sec_row.addWidget(QLabel("Token secreto RPC:"))
        self.secret_input = QLineEdit(self.cfg.get("rpc_secret", ""))
        self.secret_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.btn_show_secret = QPushButton("Mostrar")
        self.btn_show_secret.clicked.connect(self._toggle_secret_visibility)
        sec_row.addWidget(self.secret_input)
        self.btn_copy_token = QPushButton("Copiar token RPC")
        self.btn_copy_token.clicked.connect(self._copy_token)
        sec_row.addWidget(self.btn_copy_token)
        layout.addLayout(sec_row)

        # Max connections
        conn_row = QHBoxLayout()
        conn_row.addWidget(QLabel("Conexiones por servidor (1–32):"))
        self.conn_spin = QSpinBox()
        self.conn_spin.setRange(1, 32)
        self.conn_spin.setValue(self.cfg.get("max_connections", 16))
        conn_row.addWidget(self.conn_spin)
        layout.addLayout(conn_row)

        # Max concurrent
        conc_row = QHBoxLayout()
        conc_row.addWidget(QLabel("Descargas simultáneas:"))
        self.conc_spin = QSpinBox()
        self.conc_spin.setRange(1, 32)
        self.conc_spin.setValue(self.cfg.get("max_concurrent", 5))
        conc_row.addWidget(self.conc_spin)
        layout.addLayout(conc_row)

        # Speed limit
        limit_row = QHBoxLayout()
        limit_row.addWidget(QLabel("Límite global KB/s (0 = sin límite):"))
        self.limit_spin = QSpinBox()
        self.limit_spin.setRange(0, 1024 * 1024)
        self.limit_spin.setValue(self.cfg.get("speed_limit_kb", 0))
        limit_row.addWidget(self.limit_spin)
        layout.addLayout(limit_row)

        # Theme
        theme_row = QHBoxLayout()
        theme_row.addWidget(QLabel("Tema:"))
        self.theme_combo = QComboBox()
        self.theme_combo.addItems(["Oscuro", "Claro"])
        self.theme_combo.setCurrentText(self.cfg.get("theme", "Oscuro"))
        theme_row.addWidget(self.theme_combo)
        layout.addLayout(theme_row)

        # Keep daemon on exit
        self.chk_keep = QCheckBox("Mantener aria2c activo al cerrar")
        self.chk_keep.setChecked(self.cfg.get("keep_daemon_on_exit", True))
        layout.addWidget(self.chk_keep)

        # Auto categorize folders
        self.chk_auto_cat = QCheckBox("Organizar descargas por categoría")
        self.chk_auto_cat.setChecked(self.cfg.get("auto_categorize_folders", False))
        layout.addWidget(self.chk_auto_cat)

        self.btn_box = QDialogButtonBox()
        self.btn_save = QPushButton("Guardar")
        self.btn_cancel = QPushButton("Cancelar")
        self.btn_box.addButton(self.btn_save, QDialogButtonBox.ButtonRole.AcceptRole)
        self.btn_box.addButton(self.btn_cancel, QDialogButtonBox.ButtonRole.RejectRole)
        self.btn_box.accepted.connect(self.accept)
        self.btn_box.rejected.connect(self.reject)
        layout.addWidget(self.btn_box)

    def _browse_dir(self):
        d = QFileDialog.getExistingDirectory(self, "Seleccionar carpeta de descargas")
        if d:
            self.dir_input.setText(d)

    def _copy_token(self):
        from PyQt6.QtWidgets import QApplication
        token = self.secret_input.text()
        if token:
            QApplication.clipboard().setText(token)
            QMessageBox.information(self, "Copiado", "Token RPC copiado al portapapeles.")

    def result_cfg(self):
        cfg = dict(self.cfg)
        cfg["download_dir"] = self.dir_input.text().strip() or str(DEFAULT_DOWNLOAD_DIR)
        cfg["rpc_port"] = self.port_spin.value()
        cfg["rpc_secret"] = self.secret_input.text().strip()
        cfg["max_connections"] = self.conn_spin.value()
        cfg["max_concurrent"] = self.conc_spin.value()
        cfg["speed_limit_kb"] = self.limit_spin.value()
        cfg["keep_daemon_on_exit"] = self.chk_keep.isChecked()
        cfg["auto_categorize_folders"] = self.chk_auto_cat.isChecked()
        cfg["theme"] = self.theme_combo.currentText()
        return cfg

    def _toggle_secret_visibility(self):
        if self.secret_input.echoMode() == QLineEdit.EchoMode.Password:
            self.secret_input.setEchoMode(QLineEdit.Normal)
            self.btn_show_secret.setText("Ocultar")
        else:
            self.secret_input.setEchoMode(QLineEdit.Password)
            self.btn_show_secret.setText("Mostrar")


def detect_file_metadata(url: str, timeout: int = 3) -> dict:
    """
    Realiza una petición HEAD lightweight para obtener metadatos antes de descargar.
    Retorna un dict con 'filename', 'file_size', 'content_type' o None en caso de error.
    Este es un método estático/función auxiliar para usar antes de añadir una URI.
    """
    metadata = {"filename": None, "file_size": None, "content_type": None, "error": None}
    
    try:
        request = urllib.request.Request(
            url,
            method="HEAD",
            headers={"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36"}
        )
        with urllib.request.urlopen(request, timeout=timeout) as response:
            metadata["content_type"] = response.headers.get("Content-Type")
            
            # Obtener Content-Length
            content_length = response.headers.get("Content-Length")
            if content_length:
                metadata["file_size"] = int(content_length)
            
            # Obtener Content-Disposition para nombre de archivo
            content_disposition = response.headers.get("Content-Disposition")
            if content_disposition:
                import re
                fname_match = re.search(
                    r'filename[^=]*=[^;"]*"([^"]+)"|filename[^=]*=[^;]*([^;]+)',
                    content_disposition, re.IGNORECASE
                )
                if fname_match:
                    metadata["filename"] = fname_match.group(1) or fname_match.group(2)
    except urllib.error.HTTPError as e:
        metadata["error"] = f"HTTP {e.code}: {e.reason}"
    except urllib.error.URLError as e:
        metadata["error"] = f"URL Error: {e.reason}"
    except Exception as e:
        metadata["error"] = f"Error inesperado: {str(e)}"
    
    return metadata


def categorize_extension(extension: str) -> str:
    """
    Clasifica una extensión de archivo en categorías estilo IDM.
    Retorna el nombre de categoría en español.
    """
    ext_lower = extension.lower().strip()
    
    categories = {
        # Videos
        "mp4": "Videos", "mkv": "Videos", "avi": "Videos", "mov": "Videos",
        "webm": "Videos", "flv": "Videos", "wmv": "Videos", "mpg": "Videos",
        "mpeg": "Videos", "3gp": "Videos", "rm": "Videos", "rmvb": "Videos",
        
        # Música
        "mp3": "Música", "wav": "Música", "flac": "Música", "ogg": "Música",
        "wma": "Música", "aac": "Música", "m4a": "Música", "opus": "Música",
        
        # Comprimidos
        "zip": "Comprimidos", "rar": "Comprimidos", "7z": "Comprimidos", "tar": "Comprimidos",
        "gz": "Comprimidos", "bz2": "Comprimidos", "xz": "Comprimidos", "iso": "Comprimidos",
        "img": "Comprimidos", "dmg": "Comprimidos", "appimage": "Comprimidos",
        
        # Programas
        "exe": "Programas", "msi": "Programas", "dmg": "Programas", "pkg": "Programas",
        "deb": "Programas", "rpm": "Programas", "appimage": "Programas", "sh": "Programas",
        "bat": "Programas", "flatpak": "Programas",
        
        # Documentos
        "pdf": "Documentos", "doc": "Documentos", "docx": "Documentos", "xls": "Documentos",
        "xlsx": "Documentos", "ppt": "Documentos", "pptx": "Documentos", "odt": "Documentos",
        "epub": "Documentos", "txt": "Documentos", "csv": "Documentos", "rtf": "Documentos",
        
        # Imágenes
        "jpg": "Imágenes", "jpeg": "Imágenes", "png": "Imágenes", "gif": "Imágenes",
        "bmp": "Imágenes", "tiff": "Imágenes", "svg": "Imágenes", "webp": "Imágenes",
    }
    
    return categories.get(ext_lower, "Otros")


class PropertiesDialog(QDialog):
    """Properties dialog for a download (right-click context menu)."""

    def __init__(self, parent=None, item=None):
        super().__init__(parent)
        self.item = item or {}
        self.setWindowTitle("Propiedades — Aria2DM")
        self.resize(520, 320)

        layout = QVBoxLayout(self)

        self.lbl_gid = QLabel(f"GID: {self.item.get('gid', '—')}")
        self.lbl_name = QLabel(f"Nombre: {self.item.get('name', '—')}")
        self.lbl_url = QLabel(f"URL: {self.item.get('url', '—')}")
        self.lbl_path = QLabel(f"Ruta local: {self.item.get('dir', '—')}")
        self.lbl_status = QLabel(f"Estado: {self.item.get('status', '—')}")
        self.lbl_conns = QLabel(f"Conexiones: {self.item.get('connections', 0)}")
        self.lbl_error = QLabel(f"Error: {self.item.get('errorMessage', 'Ninguno')}")
        self.lbl_speed = QLabel(f"Velocidad: {self.item.get('downloadSpeed', 0)} B/s")
        self.lbl_progress = QLabel(f"Progreso: {self.item.get('progress', 0):.1f}%")

        for lbl in (self.lbl_gid, self.lbl_name, self.lbl_url, self.lbl_path,
                    self.lbl_status, self.lbl_conns, self.lbl_error,
                    self.lbl_speed, self.lbl_progress):
            lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            layout.addWidget(lbl)

        self.btn_close = QPushButton("Cerrar")
        self.btn_close.clicked.connect(self.accept)
        layout.addWidget(self.btn_close)
