#!/usr/bin/env python3
"""
Puente Native Messaging de Chrome/Brave/Chromium -> Aria2DM Desktop (Fase 4).

Solo usa la biblioteca estándar (sys, struct, json, socket, subprocess, ...).
Protocolo Native Messaging: mensaje de entrada = 4 bytes (uint32) con la
longitud + JSON UTF-8. La respuesta se escribe igual en stdout.

Flujo:
  1. Lee el mensaje del navegador (URL, cookies, user-agent, referer, título).
  2. Intenta conectar al socket local "ariaflow_ipc" que escucha la app Qt.
  3. Si la app no está abierta, la lanza en segundo plano con ./desktop/start_qt.sh
     (o el binario instalado como fallback) y espera brevemente al socket.
  4. Envía el payload como una línea JSON y devuelve la respuesta al navegador.
"""

import json
import os
import socket
import struct
import subprocess
import sys
import tempfile
import time
from pathlib import Path

SOCKET_NAME = "ariaflow_ipc"
MAX_MESSAGE_SIZE = 1024 * 1024  # 1 MiB, límite razonable


def _socket_paths():
    paths = []
    for base in (tempfile.gettempdir(), "/tmp"):
        path = os.path.join(base, SOCKET_NAME)
        if path not in paths:
            paths.append(path)
    return paths


def read_native_message():
    """Lee un mensaje Native Messaging desde stdin."""
    raw_len = sys.stdin.buffer.read(4)
    if len(raw_len) < 4:
        return None
    (length,) = struct.unpack("=I", raw_len)
    if length <= 0 or length > MAX_MESSAGE_SIZE:
        raise ValueError(f"Longitud de mensaje inválida: {length}")
    data = b""
    while len(data) < length:
        chunk = sys.stdin.buffer.read(length - len(data))
        if not chunk:
            break
        data += chunk
    if len(data) != length:
        raise ValueError("Mensaje Native Messaging incompleto")
    return json.loads(data.decode("utf-8"))


def send_native_message(obj):
    """Escribe un mensaje Native Messaging en stdout."""
    data = json.dumps(obj, ensure_ascii=False).encode("utf-8")
    sys.stdout.buffer.write(struct.pack("=I", len(data)))
    sys.stdout.buffer.write(data)
    sys.stdout.buffer.flush()


def normalize_payload(msg):
    """Normaliza los campos esperados por Aria2DM Desktop."""
    if not isinstance(msg, dict):
        raise ValueError("El mensaje debe ser un objeto JSON")
    url = (
        msg.get("url")
        or msg.get("linkUrl")
        or msg.get("srcUrl")
        or ""
    )
    if not isinstance(url, str):
        url = str(url)
    url = url.strip()
    if not url:
        raise ValueError("Falta la URL de descarga")

    return {
        "url": url,
        "cookies": msg.get("cookies", "") or "",
        "userAgent": msg.get("userAgent") or msg.get("user_agent") or msg.get("user-agent") or "",
        "referer": msg.get("referer") or msg.get("pageUrl") or "",
        "title": msg.get("title") or msg.get("pageTitle") or "",
        "action": msg.get("action") or "download",
        "category": msg.get("category") or "",
        "confirm": msg.get("confirm", True),
        "source": "native-messaging",
    }


def project_root():
    return Path(__file__).resolve().parent.parent


def find_launcher():
    """Devuelve (comando, cwd) para abrir Aria2DM Desktop."""
    env_launcher = os.environ.get("ARIA2DM_LAUNCHER")
    if env_launcher:
        return [env_launcher], str(project_root())

    root = project_root()
    script = root / "desktop" / "start_qt.sh"
    if script.is_file():
        return ["bash", str(script)], str(root)

    # Fallback para instalación empaquetada (.deb)
    for candidate in ("/usr/local/bin/aria2dm", "/usr/bin/aria2dm"):
        if os.path.isfile(candidate) and os.access(candidate, os.X_OK):
            cwd = str(root) if root.is_dir() else str(Path.home())
            if not (root / "desktop").is_dir():
                # El lanzador .desktop usa Path=/home/seba/Aria2DM cuando existe
                home_project = Path.home() / "Aria2DM"
                if home_project.is_dir():
                    cwd = str(home_project)
            return [candidate], cwd
    return None, None


def launch_desktop():
    cmd, cwd = find_launcher()
    if not cmd:
        raise RuntimeError("No se encontró el lanzador de Aria2DM Desktop")
    env = os.environ.copy()
    # Evita heredar el entorno limitado del host de Native Messaging.
    subprocess.Popen(
        cmd,
        cwd=cwd,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
        close_fds=True,
        env=env,
    )


def _try_send(payload, connect_timeout=0.5, response_timeout=1.0):
    """Intenta enviar el payload al socket local. Devuelve (enviado, respuesta)."""
    line = (json.dumps(payload, ensure_ascii=False) + "\n").encode("utf-8")

    for path in _socket_paths():
        if not os.path.exists(path):
            continue
        sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        try:
            sock.settimeout(connect_timeout)
            sock.connect(path)
            sock.settimeout(response_timeout)
            sock.sendall(line)

            buf = b""
            deadline = time.time() + response_timeout
            while b"\n" not in buf:
                remaining = deadline - time.time()
                if remaining <= 0:
                    break
                sock.settimeout(remaining)
                chunk = sock.recv(4096)
                if not chunk:
                    break
                buf += chunk

            if buf:
                first = buf.split(b"\n", 1)[0].decode("utf-8", errors="replace")
                try:
                    response = json.loads(first)
                except ValueError:
                    response = None
                if isinstance(response, dict) and response.get("ok") is False:
                    return False, response
                return True, response
            # El envío se completó aunque la app no haya contestado a tiempo.
            return True, None
        except (ConnectionRefusedError, FileNotFoundError, socket.timeout, OSError):
            pass
        finally:
            try:
                sock.close()
            except OSError:
                pass
    return False, None


def wait_and_send(payload, timeout=10.0):
    """Espera a que aparezca el socket y envía el payload."""
    sent, response = _try_send(payload)
    if sent:
        return True, response

    launch_desktop()

    deadline = time.time() + timeout
    while time.time() < deadline:
        time.sleep(0.2)
        sent, response = _try_send(payload, connect_timeout=0.4, response_timeout=0.8)
        if sent:
            return True, response
    return False, None


def main():
    try:
        msg = read_native_message()
        if msg is None:
            return 0
        payload = normalize_payload(msg)
    except Exception as exc:
        send_native_message({"ok": False, "error": f"Mensaje inválido: {exc}"})
        return 0

    try:
        timeout = float(os.environ.get("ARIA2DM_IPC_TIMEOUT", "10"))
        sent, response = wait_and_send(payload, timeout=timeout)
        if not sent:
            send_native_message({
                "ok": False,
                "error": "No se pudo conectar con Aria2DM Desktop (socket ariaflow_ipc)",
            })
            return 0
        send_native_message({
            "ok": True,
            "accepted": True,
            "gid": (response or {}).get("gid") if isinstance(response, dict) else None,
            "message": "Solicitud enviada a Aria2DM Desktop",
        })
    except Exception as exc:
        send_native_message({"ok": False, "error": str(exc)})
    return 0


if __name__ == "__main__":
    sys.exit(main())
