#!/usr/bin/env python3
"""
AriaFlow GUI — Native desktop interface powered by aria2c.
Uses tkinter (standard library) so it runs natively on Windows, macOS, and Linux.
"""

import json
import os
import platform
import shutil
import subprocess
import sys
import threading
import time
import tkinter as tk
import urllib.request
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

BASE_DIR = Path(__file__).resolve().parent
CONFIG_PATH = Path.home() / ".ariaflow" / "config.json"
DEFAULT_DIR = Path.home() / "Downloads" / "AriaFlow"


def load_config() -> dict:
    cfg = {
        "rpc_host": "127.0.0.1",
        "rpc_port": 6800,
        "rpc_secret": "",
        "download_dir": str(DEFAULT_DIR),
        "max_connections": 16,
        "split": 16,
        "max_concurrent": 5,
    }
    if CONFIG_PATH.exists():
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                cfg.update(json.load(f))
        except Exception:
            pass
    return cfg


def save_config(cfg: dict) -> None:
    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2, ensure_ascii=False)


def find_aria2c() -> str | None:
    found = shutil.which("aria2c")
    if found:
        return found
    system = platform.system()
    candidates = []
    if system == "Windows":
        candidates = [
            BASE_DIR / "bin" / "aria2c.exe",
            Path(os.environ.get("LOCALAPPDATA", "")) / "aria2" / "aria2c.exe",
        ]
    elif system == "Darwin":
        candidates = [
            BASE_DIR / "bin" / "aria2c",
            Path("/opt/homebrew/bin/aria2c"),
            Path("/usr/local/bin/aria2c"),
        ]
    else:
        candidates = [BASE_DIR / "bin" / "aria2c", Path("/usr/bin/aria2c")]
    for p in candidates:
        if p.is_file():
            return str(p)
    return None


def format_bytes(value) -> str:
    n = float(value or 0)
    if n < 1024:
        return f"{int(n)} B"
    for unit in ("KB", "MB", "GB", "TB"):
        n /= 1024.0
        if n < 1024:
            return f"{n:.1f} {unit}"
    return f"{n:.1f} PB"


def extract_name(item: dict) -> str:
    files = item.get("files") or []
    if files:
        path = files[0].get("path") or ""
        if path:
            return Path(path).name
        uris = files[0].get("uris") or []
        if uris:
            uri = uris[0].get("uri", "")
            return uri.rstrip("/").split("/")[-1] or uri
    bt = item.get("bittorrent", {}).get("info", {}).get("name")
    return bt or f"GID {item.get('gid', '')}"


class AriaFlowGUI(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("AriaFlow — Descargador aria2c")
        self.geometry("860x540")
        self.minsize(720, 440)
        self.configure(bg="#0b1020")

        self.cfg = load_config()
        self.rpc_url = f"http://{self.cfg['rpc_host']}:{self.cfg['rpc_port']}/jsonrpc"
        self.aria_proc: subprocess.Popen | None = None
        self.items_by_gid: dict[str, dict] = {}
        self.running = True

        self._setup_style()
        self._build_ui()
        self.protocol("WM_DELETE_WINDOW", self._on_close)

        threading.Thread(target=self._ensure_aria2, daemon=True).start()
        self.after(500, self._poll_loop)

    def _setup_style(self):
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("Treeview",
                        background="#131a2e",
                        foreground="#eef2ff",
                        fieldbackground="#131a2e",
                        rowheight=28,
                        borderwidth=0)
        style.configure("Treeview.Heading",
                        background="#1b2440",
                        foreground="#cbd5e1",
                        font=("Segoe UI", 9, "bold"),
                        borderwidth=0)
        style.map("Treeview", background=[("selected", "#2563eb")])

    def _build_ui(self):
        # Header
        top = tk.Frame(self, bg="#0b1020", padx=14, pady=12)
        top.pack(fill="x")

        tk.Label(top, text="AriaFlow", font=("Segoe UI", 16, "bold"),
                 fg="#eef2ff", bg="#0b1020").pack(side="left")
        tk.Label(top, text="  •  aria2c nativo", font=("Segoe UI", 10),
                 fg="#93a1c6", bg="#0b1020").pack(side="left")

        self.status_var = tk.StringVar(value="Conectando...")
        self.speed_var = tk.StringVar(value="↓ 0 B/s  |  ↑ 0 B/s")
        tk.Label(top, textvariable=self.speed_var, font=("Segoe UI", 9, "bold"),
                 fg="#60a5fa", bg="#0b1020").pack(side="right", padx=(12, 0))
        self.status_lbl = tk.Label(top, textvariable=self.status_var, font=("Segoe UI", 9),
                                   fg="#f59e0b", bg="#0b1020")
        self.status_lbl.pack(side="right")

        # Add URL bar
        add_frame = tk.Frame(self, bg="#131a2e", padx=12, pady=10)
        add_frame.pack(fill="x", padx=14, pady=(0, 10))

        self.url_entry = tk.Entry(add_frame, bg="#0b1020", fg="#eef2ff",
                                  insertbackground="#eef2ff", relief="flat",
                                  font=("Segoe UI", 10))
        self.url_entry.pack(side="left", fill="x", expand=True, ipady=6, padx=(0, 8))
        self.url_entry.bind("<Return>", lambda _e: self._add_download())

        tk.Button(add_frame, text="+ Descargar", command=self._add_download,
                  bg="#3b82f6", fg="#ffffff", relief="flat",
                  font=("Segoe UI", 9, "bold"), padx=14, pady=6,
                  cursor="hand2").pack(side="left")

        # Table
        table_frame = tk.Frame(self, bg="#0b1020", padx=14)
        table_frame.pack(fill="both", expand=True)

        cols = ("name", "status", "progress", "size", "speed")
        self.tree = ttk.Treeview(table_frame, columns=cols, show="headings", selectmode="browse")
        self.tree.heading("name", text="Archivo")
        self.tree.heading("status", text="Estado")
        self.tree.heading("progress", text="Progreso")
        self.tree.heading("size", text="Tamaño")
        self.tree.heading("speed", text="Velocidad")

        self.tree.column("name", width=360, anchor="w")
        self.tree.column("status", width=110, anchor="center")
        self.tree.column("progress", width=90, anchor="center")
        self.tree.column("size", width=140, anchor="center")
        self.tree.column("speed", width=100, anchor="center")
        self.tree.pack(side="left", fill="both", expand=True)

        scroll = ttk.Scrollbar(table_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")

        # Controls
        ctrl = tk.Frame(self, bg="#0b1020", padx=14, pady=12)
        ctrl.pack(fill="x")

        btn_cfg = dict(bg="#1b2440", fg="#eef2ff", relief="flat", padx=12, pady=6,
                       font=("Segoe UI", 9), cursor="hand2")
        tk.Button(ctrl, text="Pausar", command=lambda: self._action_selected("pause"), **btn_cfg).pack(side="left", padx=(0, 6))
        tk.Button(ctrl, text="Reanudar", command=lambda: self._action_selected("unpause"), **btn_cfg).pack(side="left", padx=(0, 6))
        tk.Button(ctrl, text="Eliminar", command=lambda: self._action_selected("remove"),
                  bg="#7f1d1d", fg="#fecaca", relief="flat", padx=12, pady=6,
                  font=("Segoe UI", 9), cursor="hand2").pack(side="left", padx=(0, 6))
        tk.Button(ctrl, text="Limpiar finalizadas", command=self._purge, **btn_cfg).pack(side="left")

        tk.Button(ctrl, text="Carpeta de descargas", command=self._choose_dir, **btn_cfg).pack(side="right")

        # Footer
        self.dir_var = tk.StringVar(value=f"Carpeta: {self.cfg['download_dir']}  |  RPC: {self.rpc_url}")
        tk.Label(self, textvariable=self.dir_var, font=("Segoe UI", 8),
                 fg="#64748b", bg="#0b1020", anchor="w", padx=14, pady=6).pack(fill="x")

    def _rpc(self, method: str, params=None):
        p = list(params or [])
        secret = self.cfg.get("rpc_secret", "")
        if secret:
            p.insert(0, f"token:{secret}")
        payload = json.dumps({"jsonrpc": "2.0", "id": "gui", "method": method, "params": p}).encode("utf-8")
        req = urllib.request.Request(
            self.rpc_url, data=payload,
            headers={"Content-Type": "application/json"}, method="POST"
        )
        with urllib.request.urlopen(req, timeout=2.5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        if "error" in data:
            raise RuntimeError(data["error"].get("message", "RPC error"))
        return data.get("result")

    def _ensure_aria2(self):
        try:
            self._rpc("aria2.getVersion")
            return
        except Exception:
            pass

        aria2c = find_aria2c()
        if not aria2c:
            self.after(0, lambda: messagebox.showwarning(
                "aria2c no encontrado",
                "Instala aria2c primero:\n"
                "• Windows: winget install aria2.aria2\n"
                "• macOS: brew install aria2\n"
                "• Linux: sudo apt install aria2"
            ))
            return

        dl_dir = Path(self.cfg["download_dir"])
        dl_dir.mkdir(parents=True, exist_ok=True)
        session = CONFIG_PATH.parent / "aria2.session"
        session.parent.mkdir(parents=True, exist_ok=True)
        session.touch(exist_ok=True)

        cmd = [
            aria2c,
            "--enable-rpc=true",
            "--rpc-listen-all=false",
            f"--rpc-listen-port={self.cfg['rpc_port']}",
            "--rpc-allow-origin-all=true",
            f"--dir={dl_dir}",
            f"--max-connection-per-server={self.cfg['max_connections']}",
            f"--split={self.cfg['split']}",
            f"--max-concurrent-downloads={self.cfg['max_concurrent']}",
            "--continue=true",
            "--auto-file-renaming=true",
            "--file-allocation=none",
            "--summary-interval=0",
            f"--input-file={session}",
            f"--save-session={session}",
            "--save-session-interval=30",
        ]
        if self.cfg.get("rpc_secret"):
            cmd.append(f"--rpc-secret={self.cfg['rpc_secret']}")

        kwargs = {}
        if platform.system() == "Windows":
            kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
        self.aria_proc = subprocess.Popen(cmd, **kwargs)

    def _poll_loop(self):
        if not self.running:
            return
        threading.Thread(target=self._fetch_status, daemon=True).start()
        self.after(1200, self._poll_loop)

    def _fetch_status(self):
        fields = ["gid", "status", "totalLength", "completedLength", "downloadSpeed", "files", "bittorrent"]
        try:
            stat = self._rpc("aria2.getGlobalStat")
            active = self._rpc("aria2.tellActive", [fields])
            waiting = self._rpc("aria2.tellWaiting", [0, 100, fields])
            stopped = self._rpc("aria2.tellStopped", [0, 100, fields])
            items = active + waiting + stopped
            self.after(0, lambda: self._update_ui(True, stat, items))
        except Exception:
            self.after(0, lambda: self._update_ui(False, None, []))

    def _update_ui(self, online: bool, stat, items: list):
        if online and stat:
            self.status_var.set("Conectado")
            self.status_lbl.config(fg="#10b981")
            self.speed_var.set(f"↓ {format_bytes(stat.get('downloadSpeed'))}/s  |  ↑ {format_bytes(stat.get('uploadSpeed'))}/s")
        else:
            self.status_var.set("Sin conexión")
            self.status_lbl.config(fg="#ef4444")
            return

        selected = self.tree.selection()
        selected_gid = selected[0] if selected else None

        self.tree.delete(*self.tree.get_children())
        self.items_by_gid = {}
        labels = {
            "active": "Descargando", "waiting": "En espera", "paused": "Pausada",
            "complete": "Completada", "error": "Error", "removed": "Eliminada",
        }
        for item in items:
            gid = item["gid"]
            self.items_by_gid[gid] = item
            total = int(item.get("totalLength") or 0)
            done = int(item.get("completedLength") or 0)
            pct = f"{(done / total * 100):.1f}%" if total > 0 else ("100%" if item["status"] == "complete" else "0%")
            size = f"{format_bytes(done)} / {format_bytes(total) if total else '?'}"
            spd = f"{format_bytes(item.get('downloadSpeed'))}/s" if item["status"] == "active" else "-"
            self.tree.insert("", "end", iid=gid,
                             values=(extract_name(item), labels.get(item["status"], item["status"]), pct, size, spd))
        if selected_gid and self.tree.exists(selected_gid):
            self.tree.selection_set(selected_gid)

    def _add_download(self):
        url = self.url_entry.get().strip()
        if not url:
            return
        try:
            self._rpc("aria2.addUri", [[url], {"dir": self.cfg["download_dir"]}])
            self.url_entry.delete(0, "end")
        except Exception as exc:
            messagebox.showerror("Error", f"No se pudo añadir la descarga:\n{exc}")

    def _action_selected(self, action: str):
        sel = self.tree.selection()
        if not sel:
            return
        gid = sel[0]
        item = self.items_by_gid.get(gid, {})
        try:
            if action == "remove" and item.get("status") in ("complete", "error", "removed"):
                self._rpc("aria2.removeDownloadResult", [gid])
            else:
                self._rpc(f"aria2.{action}", [gid])
        except Exception as exc:
            messagebox.showerror("Error", str(exc))

    def _purge(self):
        try:
            self._rpc("aria2.purgeDownloadResult")
        except Exception as exc:
            messagebox.showerror("Error", str(exc))

    def _choose_dir(self):
        folder = filedialog.askdirectory(initialdir=self.cfg["download_dir"])
        if folder:
            self.cfg["download_dir"] = folder
            save_config(self.cfg)
            self.dir_var.set(f"Carpeta: {folder}  |  RPC: {self.rpc_url}")

    def _on_close(self):
        self.running = False
        if self.aria_proc and self.aria_proc.poll() is None:
            self.aria_proc.terminate()
            try:
                self.aria_proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                self.aria_proc.kill()
        self.destroy()


if __name__ == "__main__":
    app = AriaFlowGUI()
    app.mainloop()
