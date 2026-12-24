#!/usr/bin/env python3
"""
Módulo de trabajo híbrido para Aria2DM.
Gestiona descargas y streams usando yt-dlp + aria2c + FFmpeg bajo demanda.
Diseñado para no bloquear la interfaz usando QRunnable/QThreadPool.

También contiene el widget SegmentedProgressBar para visualización
estilo IDM del campo bitfield de aria2.tellStatus.
"""

from PyQt6.QtWidgets import QWidget
from PyQt6.QtCore import QRunnable, pyqtSignal, QObject
from PyQt6.QtGui import QPainter, QColor, QPen, QBrush, QFont
from PyQt6.QtCore import Qt, QRectF


class MediaWorkerSignals(QObject):
    """Señales para comunicar resultados al hilo principal."""
    finished = pyqtSignal(dict)
    error = pyqtSignal(str)
    progress = pyqtSignal(dict)


class MediaWorker(QRunnable):
    """Worker para descargas híbridas bajo demanda."""

    def __init__(self, url, output_dir=None, on_progress=None):
        super().__init__()
        self.url = url
        self.output_dir = output_dir or str(__import__("pathlib").Path.home() / "Downloads" / "Aria2DM")
        self.signals = MediaWorkerSignals()
        self.setAutoDelete(True)

    def run(self):
        import json, os

        result = {"status": "failed", "error": None, "info": None}

        # Lazy Import yt_dlp
        try:
            import yt_dlp
        except ImportError:
            result["error"] = "yt-dlp no está instalado."
            self.signals.finished.emit(result)
            return

        # Detectar streaming/playlist
        streaming_formats = ['.m3u8', '.mpd', '.m3u', '.asx', '.pls']
        is_streaming = any(self.url.endswith(f) for f in streaming_formats)

        video_platforms = [
            'youtube.com', 'youtu.be', 'vimeo.com',
            'twitter.com', 'x.com', 'tiktok.com',
            'instagram.com', 'facebook.com'
        ]
        is_video_platform = any(p in self.url.lower() for p in video_platforms)

        if is_streaming or is_video_platform:
            # RUTA HÍBRIDA
            try:
                result.update(self._download_hybrid())
            except Exception as e:
                result["error"] = f"Error híbrido: {str(e)}"
        else:
            # RUTA ARIA2 SOLO
            try:
                result.update(self._download_aria2_only())
            except Exception as e:
                result["error"] = f"Error aria2: {str(e)}"

        self.signals.finished.emit(result)

    def _download_hybrid(self):
        import yt_dlp, subprocess, os

        ydl_opts = {
            'outtmpl': '%(title)s.%(ext)s',
            'noplaylist': True,
            'external_downloader': 'aria2c',
            'external_downloader_args': ['-x', '16', '-s', '16', '-k', '1M'],
            'merge_output_format': 'mp4',
        }

        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(self.url, download=False)
            filename = ydl.prepare_filename(info)
            if not filename.endswith('.mp4'):
                base, ext = os.path.splitext(filename)
                filename = base + '.mp4'
            ydl.download([self.url])

            if os.path.exists(filename) or os.path.exists(filename.replace('.mp4', '')):
                return {"status": "completed",
                        "info": {"filename": os.path.basename(filename),
                                 "filepath": os.path.abspath(filename),
                                 "title": info.get('title', 'Desconocido'),
                                 'ext': info.get('ext', 'unknown'),
                                 'file_size': info.get('filesize', 0)}}
            else:
                return {"error": "Archivo descargado pero no encontrado."}
        return {"status": "completed"}

    def _download_aria2_only(self):
        from desktop.rpc_client import _make_rpc_call, load_config

        cfg = load_config()
        rpc_url = f"http://{cfg['rpc_host']}:{cfg['rpc_port']}/jsonrpc"
        secret = cfg.get('rpc_secret', '')

        params = [f"token:{secret}"]
        payload = json.dumps({
            "jsonrpc": "2.0", "id": "media_worker",
            "method": "aria2.addUri",
            "params": [params, {"dir": self.output_dir}]
        }).encode("utf-8")

        from http.client import HTTPConnection
        url_part = rpc_url.replace("http://", "").replace("https://", "")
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

        conn = HTTPConnection(host, port, timeout=10)
        conn.request("POST", "/jsonrpc", body=payload,
                     headers={"Content-Type": "application/json"})
        response = conn.getresponse()
        data = response.read().decode("utf-8")
        conn.close()

        result = json.loads(data)
        if "error" in result:
            raise Exception(result["error"].get("message", "Error aria2"))

        gid = result.get("result", "")
        import time
        time.sleep(1)

        stat = self._make_rpc_call("aria2.getGlobalStat", [])
        tell_status = self._make_rpc_call("aria2.tellStatus", [gid])

        return {
            "status": "completed" if tell_status.get("status") == "complete" else "downloading",
            "gid": gid,
            "progress": tell_status.get("progress", 0),
            "speed": tell_status.get("downloadSpeed", 0),
            "eta": tell_status.get("eta", 0),
        }

    def _make_rpc_call(self, method, params=None):
        params = params or []
        from rpc_client import _make_rpc_call as _rpc
        return _rpc(f"http://127.0.0.1:6800/jsonrpc", "", method, params)


# ---------- SegmentedProgressBar ----------
class SegmentedProgressBar(QWidget):
    """Barra de progreso segmentada estilo IDM que lee el bitfield de aria2."""

    def __init__(self, total_segments=16, segment_width=8, segment_height=20, parent=None):
        super().__init__(parent)
        self.total_segments = total_segments
        self.segment_width = segment_width
        self.segment_height = segment_height
        self.downloaded_segments = 0
        self.setMinimumSize(total_segments * segment_width + 2, segment_height + 4)
        self.setMaximumSize(total_segments * segment_width + 2, segment_height + 4)

    def set_bitfield(self, bitfield_hex):
        try:
            bitfield_hex = bitfield_hex.lstrip('0x').lstrip('0X')
            bit_string = bin(int(bitfield_hex, 16))[2:].zfill(self.total_segments)
            self.downloaded_segments = bit_string.count('1')
            self.downloaded_segments = min(self.downloaded_segments, self.total_segments)
            self.downloaded_segments = max(self.downloaded_segments, 0)
            self.update()
        except (ValueError, TypeError) as e:
            print(f"Error parsing bitfield: {e}")

    def paintEvent(self, event):
        from PyQt6.QtGui import QPainter, QColor, QPen, QBrush, QFont
        from PyQt6.QtCore import Qt, QRectF

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        bg_color = QColor('#162032')
        fg_color = QColor('#10b981')
        border_color = QColor('#263244')

        painter.fillRect(self.rect(), bg_color)
        painter.setPen(QPen(border_color, 0.5))

        segment_w = self.segment_width
        segment_h = self.segment_height
        margin_x = 1
        margin_y = 1

        for i in range(self.total_segments):
            x = i * segment_w + margin_x
            y = margin_y
            is_downloaded = i < self.downloaded_segments
            seg_rect = QRectF(x, y, segment_w, segment_h)

            painter.setPen(QPen(border_color, 0.5))
            painter.setBrush(QColor('#0f172a'))
            painter.drawRoundedRect(seg_rect, 2, 2)

            if is_downloaded:
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(fg_color)
                inner_rect = QRectF(x + 1, y + 1, segment_w - 2, segment_h - 2)
                painter.drawRoundedRect(inner_rect, 2, 2)

        painter.setPen(QColor('#94a3b8'))
        painter.setFont(QFont('Segoe UI', 7))
        percent_text = f"{int((self.downloaded_segments / self.total_segments) * 100)}%"
        text_rect = painter.fontMetrics().boundingRect(percent_text)
        painter.drawText(
            (self.width() - text_rect.width()) // 2,
            self.height() - 4,
            percent_text)


# ---------- Función factory ----------
def start_media_download(url, output_dir=None, thread_pool=None):
    """Iniciar descarga híbrida desde el hilo principal de la UI."""
    from PyQt6.QtCore import QThreadPool
    if thread_pool is None:
        thread_pool = QThreadPool.globalInstance()

    worker = MediaWorker(url, output_dir)
    thread_pool.start(worker)
    return worker