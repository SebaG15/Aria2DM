#!/usr/bin/env python3
"""
AriaFlow - Cross-platform download manager powered by aria2c.
Supports Linux, macOS, and Windows.
Starts and supervises aria2c in JSON-RPC mode and serves the local web UI.
"""

import argparse
import functools
import http.server
import json
import os
import platform
import shutil
import signal
import socketserver
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import webbrowser
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
UI_DIR = BASE_DIR / "ui"
DEFAULT_DOWNLOAD_DIR = Path.home() / "Downloads" / "AriaFlow"
DEFAULT_CONFIG_PATH = Path.home() / ".ariaflow" / "config.json"


def load_config() -> dict:
    defaults = {
        "rpc_host": "127.0.0.1",
        "rpc_port": 6800,
        "rpc_secret": "",
        "ui_port": 6801,
        "download_dir": str(DEFAULT_DOWNLOAD_DIR),
        "max_connections": 16,
        "split": 16,
        "max_concurrent": 5,
        "min_split_size": "1M",
        "auto_open_browser": True,
    }
    if DEFAULT_CONFIG_PATH.exists():
        try:
            with open(DEFAULT_CONFIG_PATH, "r", encoding="utf-8") as f:
                saved = json.load(f)
                defaults.update(saved)
        except Exception as exc:
            print(f"[AriaFlow] No se pudo leer {DEFAULT_CONFIG_PATH}: {exc}")
    return defaults


def save_config(cfg: dict) -> None:
    DEFAULT_CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(DEFAULT_CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2, ensure_ascii=False)


def find_aria2c() -> str | None:
    binary = shutil.which("aria2c")
    if binary:
        return binary

    system = platform.system()
    candidates = []
    if system == "Windows":
        candidates = [
            BASE_DIR / "bin" / "aria2c.exe",
            Path(os.environ.get("LOCALAPPDATA", "")) / "aria2" / "aria2c.exe",
            Path("C:/aria2/aria2c.exe"),
        ]
    elif system == "Darwin":
        candidates = [
            BASE_DIR / "bin" / "aria2c",
            Path("/opt/homebrew/bin/aria2c"),
            Path("/usr/local/bin/aria2c"),
        ]
    else:
        candidates = [
            BASE_DIR / "bin" / "aria2c",
            Path("/usr/bin/aria2c"),
            Path("/usr/local/bin/aria2c"),
        ]

    for path in candidates:
        if path.is_file():
            return str(path)
    return None


def is_rpc_alive(host: str, port: int, secret: str = "") -> bool:
    url = f"http://{host}:{port}/jsonrpc"
    params = [f"token:{secret}"] if secret else []
    payload = json.dumps(
        {"jsonrpc": "2.0", "id": "ping", "method": "aria2.getVersion", "params": params}
    ).encode("utf-8")
    req = urllib.request.Request(
        url, data=payload, headers={"Content-Type": "application/json"}, method="POST"
    )
    try:
        with urllib.request.urlopen(req, timeout=2) as resp:
            return resp.status == 200
    except Exception:
        return False


def build_aria2_command(aria2c_path: str, cfg: dict) -> list[str]:
    download_dir = Path(cfg["download_dir"])
    download_dir.mkdir(parents=True, exist_ok=True)
    session_file = DEFAULT_CONFIG_PATH.parent / "aria2.session"
    session_file.parent.mkdir(parents=True, exist_ok=True)
    if not session_file.exists():
        session_file.touch()

    cmd = [
        aria2c_path,
        "--enable-rpc=true",
        "--rpc-listen-all=false",
        f"--rpc-listen-port={cfg['rpc_port']}",
        "--rpc-allow-origin-all=true",
        f"--dir={download_dir}",
        f"--max-connection-per-server={cfg['max_connections']}",
        f"--split={cfg['split']}",
        f"--min-split-size={cfg['min_split_size']}",
        f"--max-concurrent-downloads={cfg['max_concurrent']}",
        "--continue=true",
        "--auto-file-renaming=true",
        "--file-allocation=none",
        "--summary-interval=0",
        "--console-log-level=warn",
        f"--input-file={session_file}",
        f"--save-session={session_file}",
        "--save-session-interval=30",
    ]
    if cfg.get("rpc_secret"):
        cmd.append(f"--rpc-secret={cfg['rpc_secret']}")
    return cmd


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format, *args):  # noqa: A002
        pass


class ThreadedHTTPServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def start_ui_server(port: int, cfg: dict) -> ThreadedHTTPServer:
    class AriaFlowHandler(QuietHandler):
        def do_GET(self):
            if self.path == "/api/config":
                self.send_response(200)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                safe = {
                    "rpc_url": f"http://{cfg['rpc_host']}:{cfg['rpc_port']}/jsonrpc",
                    "rpc_port": cfg["rpc_port"],
                    "rpc_secret": cfg.get("rpc_secret", ""),
                    "download_dir": cfg["download_dir"],
                    "platform": platform.system(),
                }
                self.wfile.write(json.dumps(safe).encode("utf-8"))
                return
            super().do_GET()

    handler = functools.partial(AriaFlowHandler, directory=str(UI_DIR))
    server = ThreadedHTTPServer(("127.0.0.1", port), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server


def main() -> int:
    parser = argparse.ArgumentParser(description="AriaFlow - Descargador con aria2c")
    parser.add_argument("--no-browser", action="store_true", help="No abrir el navegador al iniciar")
    parser.add_argument("--rpc-port", type=int, help="Puerto RPC de aria2c (default: 6800)")
    parser.add_argument("--ui-port", type=int, help="Puerto de la interfaz web (default: 6801)")
    parser.add_argument("--secret", type=str, help="Token secreto RPC")
    parser.add_argument("--dir", type=str, dest="download_dir", help="Carpeta de descargas")
    args = parser.parse_args()

    cfg = load_config()
    if args.rpc_port:
        cfg["rpc_port"] = args.rpc_port
    if args.ui_port:
        cfg["ui_port"] = args.ui_port
    if args.secret is not None:
        cfg["rpc_secret"] = args.secret
    if args.download_dir:
        cfg["download_dir"] = args.download_dir
    save_config(cfg)

    aria2c_path = find_aria2c()
    if not aria2c_path:
        print("=" * 60)
        print("ERROR: No se encontró 'aria2c' en el sistema.")
        print("Instálalo ejecutando:")
        print("  Linux (Debian/Ubuntu): sudo apt install aria2")
        print("  Linux (Fedora):        sudo dnf install aria2")
        print("  macOS (Homebrew):      brew install aria2")
        print("  Windows (winget):      winget install aria2.aria2")
        print("=" * 60)
        return 1

    proc: subprocess.Popen | None = None
    if is_rpc_alive(cfg["rpc_host"], cfg["rpc_port"], cfg.get("rpc_secret", "")):
        print(f"[AriaFlow] aria2c ya está activo en {cfg['rpc_host']}:{cfg['rpc_port']}")
    else:
        cmd = build_aria2_command(aria2c_path, cfg)
        print(f"[AriaFlow] Iniciando aria2c ({aria2c_path})...")
        kwargs = {}
        if platform.system() == "Windows":
            kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
        proc = subprocess.Popen(cmd, **kwargs)

        for _ in range(25):
            if is_rpc_alive(cfg["rpc_host"], cfg["rpc_port"], cfg.get("rpc_secret", "")):
                break
            time.sleep(0.2)
        else:
            print("[AriaFlow] Advertencia: aria2c tardó demasiado en responder al RPC.")

    server = start_ui_server(cfg["ui_port"], cfg)
    ui_url = f"http://127.0.0.1:{cfg['ui_port']}"
    print("=" * 60)
    print(f"AriaFlow está listo en: {ui_url}")
    print(f"RPC de aria2c:          http://{cfg['rpc_host']}:{cfg['rpc_port']}/jsonrpc")
    print(f"Carpeta de descargas:   {cfg['download_dir']}")
    print("Presiona Ctrl+C para detener.")
    print("=" * 60)

    if not args.no_browser and cfg.get("auto_open_browser", True):
        threading.Timer(0.6, lambda: webbrowser.open(ui_url)).start()

    stop_event = threading.Event()

    def handle_stop(signum, frame):
        stop_event.set()

    signal.signal(signal.SIGINT, handle_stop)
    signal.signal(signal.SIGTERM, handle_stop)

    try:
        while not stop_event.is_set():
            if proc is not None and proc.poll() is not None:
                print(f"[AriaFlow] aria2c se detuvo (código {proc.returncode}). Saliendo...")
                break
            time.sleep(0.5)
    finally:
        print("\n[AriaFlow] Cerrando servicios...")
        server.shutdown()
        if proc is not None and proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
        print("[AriaFlow] Detenido correctamente.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
