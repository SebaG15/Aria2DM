#!/usr/bin/env python3
"""
Cliente WebSocket JSON-RPC de aria2 para eventos en tiempo real (Fase 4).

aria2c expone el mismo JSON-RPC sobre WebSocket en ws://host:port/jsonrpc y
empuja notificaciones nativas (aria2.onDownloadStart, aria2.onDownloadComplete,
aria2.onDownloadError, aria2.onBtDownloadComplete). Este cliente las convierte
en señales Qt para que la interfaz reaccione al instante sin esperar al polling.

Usa PyQt6.QtWebSockets (paquete del sistema python3-pyqt6.qtwebsockets).
Si el módulo no está instalado, la aplicación sigue funcionando con el polling
HTTP y muestra un aviso de error por la señal `error`.
"""

import json

from PyQt6.QtCore import QObject, QTimer, QUrl, pyqtSignal

try:
    from PyQt6.QtWebSockets import QWebSocket
except ImportError:  # pragma: no cover - depende del paquete del sistema
    QWebSocket = None


class AriaWebSocketClient(QObject):
    """Cliente ligero de WebSocket para las notificaciones push de aria2."""

    connected = pyqtSignal()
    disconnected = pyqtSignal()
    error = pyqtSignal(str)

    downloadStarted = pyqtSignal(str)
    downloadCompleted = pyqtSignal(str)
    downloadError = pyqtSignal(str)
    btDownloadComplete = pyqtSignal(str)

    # Señal genérica: (método, params) por si la UI quiere inspeccionar todo.
    notification = pyqtSignal(str, dict)

    def __init__(self, host="127.0.0.1", port=6800, secret="", parent=None):
        super().__init__(parent)
        self.host = host or "127.0.0.1"
        self.port = int(port or 6800)
        self.secret = secret or ""

        self._running = False
        self._socket = None
        self._reconnect_delay = 1000  # ms
        self._reconnect_timer = QTimer(self)
        self._reconnect_timer.setSingleShot(True)
        self._reconnect_timer.timeout.connect(self._connect)

    @property
    def url(self) -> str:
        return f"ws://{self.host}:{self.port}/jsonrpc"

    def start(self):
        """Inicia la conexión y la reconexión automática."""
        if QWebSocket is None:
            self.error.emit(
                "PyQt6.QtWebSockets no está instalado "
                "(instala python3-pyqt6.qtwebsockets)"
            )
            return
        if self._running:
            return
        self._running = True
        self._connect()

    def stop(self):
        """Detiene la conexión y libera el socket."""
        self._running = False
        self._reconnect_timer.stop()
        if self._socket is not None:
            try:
                self._socket.connected.disconnect(self._on_connected)
                self._socket.disconnected.disconnect(self._on_disconnected)
                self._socket.textMessageReceived.disconnect(self._on_message)
                self._socket.error.disconnect(self._on_error)
            except (TypeError, RuntimeError):
                pass
            try:
                self._socket.close()
                self._socket.deleteLater()
            except RuntimeError:
                pass
            self._socket = None

    def update_endpoint(self, host, port, secret):
        """Actualiza host/puerto/token y reconecta si estaba activo."""
        changed = (
            host != self.host
            or int(port) != self.port
            or (secret or "") != self.secret
        )
        self.host = host or "127.0.0.1"
        self.port = int(port or 6800)
        self.secret = secret or ""
        if changed and self._running:
            self.stop()
            self.start()

    def _connect(self):
        if not self._running or QWebSocket is None:
            return
        if self._socket is None:
            self._socket = QWebSocket()
            self._socket.connected.connect(self._on_connected)
            self._socket.disconnected.connect(self._on_disconnected)
            self._socket.textMessageReceived.connect(self._on_message)
            self._socket.error.connect(self._on_error)
        self._socket.open(QUrl(self.url))

    def _send(self, payload: dict):
        if self._socket is None:
            return
        try:
            self._socket.sendTextMessage(json.dumps(payload))
        except RuntimeError:
            pass

    def _on_connected(self):
        self._reconnect_delay = 1000
        # Validar el token con una petición mínima; las notificaciones llegan
        # automáticamente por el canal WebSocket una vez autenticado.
        params = [f"token:{self.secret}"] if self.secret else []
        self._send({
            "jsonrpc": "2.0",
            "id": "aria2dm-ws-auth",
            "method": "aria2.getVersion",
            "params": params,
        })
        self.connected.emit()

    def _on_disconnected(self):
        self.disconnected.emit()
        if self._running:
            self._reconnect_timer.start(self._reconnect_delay)
            self._reconnect_delay = min(self._reconnect_delay * 2, 30000)

    def _on_error(self, *_args):
        msg = ""
        if self._socket is not None:
            try:
                msg = self._socket.errorString()
            except RuntimeError:
                msg = ""
        if msg:
            self.error.emit(msg)

    def _on_message(self, message: str):
        try:
            data = json.loads(message)
        except (ValueError, TypeError):
            return

        if not isinstance(data, dict):
            return

        # Respuestas a nuestras peticiones (p. ej. error de token)
        if "error" in data:
            err = data.get("error") or {}
            self.error.emit(err.get("message", "Error RPC WebSocket"))
            return

        method = data.get("method")
        if not method:
            return

        params = data.get("params") or {}
        if isinstance(params, list):
            payload = params[0] if params and isinstance(params[0], dict) else {}
        elif isinstance(params, dict):
            payload = params
        else:
            payload = {}
        gid = payload.get("gid", "")

        if method == "aria2.onDownloadStart":
            self.downloadStarted.emit(gid)
        elif method == "aria2.onDownloadComplete":
            self.downloadCompleted.emit(gid)
        elif method == "aria2.onDownloadError":
            self.downloadError.emit(gid)
        elif method == "aria2.onBtDownloadComplete":
            self.btDownloadComplete.emit(gid)
        else:
            return

        self.notification.emit(method, payload)
