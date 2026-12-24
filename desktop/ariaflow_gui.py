#!/usr/bin/env python3
"""
Aria2 Download Manager (Aria2 Download Manager) — 100% Native Desktop App powered by aria2c.
No local web server required: communicates directly with aria2c JSON-RPC.
Supports Linux, macOS, and Windows using Python's built-in tkinter.
"""

import json
import os
import platform
import shutil
import subprocess
import sys
import threading
import tkinter as tk
import urllib.request
from collections import deque
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk

BASE_DIR = Path(__file__).resolve().parent
CONFIG_PATH = Path.home() / ".aria2dm" / "config.json"
DEFAULT_DIR = Path.home() / "Downloads" / "Aria2 Download Manager"

CATEGORY_EXTS = {
    "Documentos": {".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx", ".txt", ".csv", ".epub", ".rtf", ".odt"},
    "Comprimidos": {".zip", ".rar", ".7z", ".tar", ".gz", ".bz2", ".xz", ".iso", ".img", ".zst"},
    "Video": {".mp4", ".mkv", ".avi", ".mov", ".wmv", ".flv", ".webm", ".m4v", ".ts"},
    "Audio": {".mp3", ".flac", ".wav", ".aac", ".ogg", ".m4a", ".wma", ".opus"},
    "Programas": {".exe", ".msi", ".dmg", ".pkg", ".deb", ".rpm", ".appimage", ".apk", ".sh", ".bat", ".flatpak"},
}

COLORS = {
    "bg": "#070b14",
    "sidebar": "#0c1220",
    "surface": "#11192c",
    "surface_alt": "#0e1526",
    "surface_2": "#19243d",
    "surface_3": "#223052",
    "border": "#223052",
    "text": "#f1f5ff",
    "text_soft": "#cbd5e1",
    "muted": "#8396bd",
    "accent": "#3b82f6",
    "accent_hover": "#2563eb",
    "cyan": "#06b6d4",
    "green": "#10b981",
    "green_bg": "#0f2e25",
    "amber": "#f59e0b",
    "red": "#f43f5e",
    "red_bg": "#3b1522",
    "chrome": "#1f2d4f",
    "chrome_hover": "#293c69",
}


def ui_font(size: int = 9, bold: bool = False) -> tuple:
    system = platform.system()
    if system == "Windows":
        family = "Segoe UI"
    elif system == "Darwin":
        family = "Helvetica Neue"
    else:
        family = "DejaVu Sans"
    return (family, size, "bold") if bold else (family, size)


def load_config() -> dict:
    cfg = {
        "rpc_host": "127.0.0.1",
        "rpc_port": 6800,
        "rpc_secret": "",
        "download_dir": str(DEFAULT_DIR),
        "max_connections": 16,
        "split": 16,
        "max_concurrent": 5,
        "min_split_size": "1M",
        "speed_limit_kb": 0,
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
    for p in candidates:
        if p.is_file():
            return str(p)
    return None


def find_extension_dir() -> Path | None:
    candidates = [
        BASE_DIR.parent / "extension",
        BASE_DIR / "extension",
        Path(sys.executable).resolve().parent / "extension",
    ]
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        candidates.insert(0, Path(meipass) / "extension")

    system = platform.system()
    if system == "Windows":
        candidates.append(Path(os.environ.get("LOCALAPPDATA", "")) / "Aria2 Download Manager" / "extension")
    elif system == "Darwin":
        candidates.extend([
            Path("/Applications/Aria2 Download Manager.app/Contents/Resources/extension"),
            Path.home() / ".local/share/aria2dm/extension",
        ])
    else:
        candidates.extend([
            Path("/usr/share/aria2dm/extension"),
            Path("/usr/share/aria2dm/extension"),
            Path.home() / ".local/share/aria2dm/extension",
        ])

    for path in candidates:
        if (path / "manifest.json").is_file():
            return path.resolve()
    return None


def find_chrome_binary() -> str | None:
    system = platform.system()
    if system == "Windows":
        candidates = [
            Path(os.environ.get("PROGRAMFILES", "")) / "Google/Chrome/Application/chrome.exe",
            Path(os.environ.get("PROGRAMFILES(X86)", "")) / "Google/Chrome/Application/chrome.exe",
            Path(os.environ.get("LOCALAPPDATA", "")) / "Google/Chrome/Application/chrome.exe",
            Path(os.environ.get("PROGRAMFILES(X86)", "")) / "Microsoft/Edge/Application/msedge.exe",
        ]
        for p in candidates:
            if p.is_file():
                return str(p)
    elif system == "Darwin":
        candidates = [
            Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"),
            Path("/Applications/Brave Browser.app/Contents/MacOS/Brave Browser"),
            Path("/Applications/Chromium.app/Contents/MacOS/Chromium"),
        ]
        for p in candidates:
            if p.is_file():
                return str(p)
    else:
        for name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "brave-browser"):
            found = shutil.which(name)
            if found:
                return found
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


def format_eta(remaining: int, speed: int) -> str:
    if speed <= 0 or remaining <= 0:
        return "--"
    secs = int(remaining / speed)
    if secs < 60:
        return f"{secs}s"
    mins, secs = divmod(secs, 60)
    if mins < 60:
        return f"{mins}m {secs}s"
    hours, mins = divmod(mins, 60)
    return f"{hours}h {mins}m"


def extract_name(item: dict) -> str:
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


def extract_url(item: dict) -> str:
    files = item.get("files") or []
    if files:
        uris = files[0].get("uris") or []
        if uris:
            return uris[0].get("uri", "")
    return ""


def detect_category(filename: str) -> str:
    ext = Path(filename).suffix.lower()
    for cat, exts in CATEGORY_EXTS.items():
        if ext in exts:
            return cat
    return "Otros"


def open_folder(path_str: str) -> None:
    p = Path(path_str)
    target = str(p.parent if p.is_file() else p)
    if not Path(target).exists():
        return

    def _run():
        try:
            system = platform.system()
            if system == "Windows":
                os.startfile(target)  # type: ignore[attr-defined]
            elif system == "Darwin":
                subprocess.Popen(["open", target], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            else:
                subprocess.Popen(["xdg-open", target], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception:
            pass

    threading.Thread(target=_run, daemon=True).start()


def make_hover_button(parent, text, command, bg, hover_bg, fg="#ffffff", bold=False, padx=12, pady=6, anchor="center"):
    btn = tk.Button(
        parent, text=text, command=command,
        bg=bg, fg=fg, activebackground=hover_bg, activeforeground=fg,
        relief="flat", bd=0, highlightthickness=0,
        font=ui_font(9, bold=bold), padx=padx, pady=pady,
        cursor="hand2", anchor=anchor,
    )
    btn.bind("<Enter>", lambda _e: btn.configure(bg=hover_bg))
    btn.bind("<Leave>", lambda _e: btn.configure(bg=bg))
    return btn


class ChromeExtensionDialog(tk.Toplevel):
    """Guided installer dialog for adding the Aria2 Download Manager extension to Chrome."""

    def __init__(self, parent: "Aria2DMApp"):
        super().__init__(parent)
        self.parent = parent
        self.ext_dir = find_extension_dir()

        self.title("Agregar extensión a Chrome — Aria2 Download Manager")
        self.geometry("580x440")
        self.resizable(False, False)
        self.configure(bg=COLORS["surface"])
        self.transient(parent)
        self.grab_set()

        # Header
        hero = tk.Frame(self, bg=COLORS["sidebar"], padx=22, pady=18,
                        highlightthickness=1, highlightbackground=COLORS["border"])
        hero.pack(fill="x")

        if parent.logo_img:
            tk.Label(hero, image=parent.logo_img, bg=COLORS["sidebar"]).pack(side="left", padx=(0, 14))
        else:
            tk.Label(hero, text="↓", font=ui_font(20, True), fg="#fff", bg=COLORS["accent"],
                     width=2, pady=2).pack(side="left", padx=(0, 14))

        hero_txt = tk.Frame(hero, bg=COLORS["sidebar"])
        hero_txt.pack(side="left", fill="x", expand=True)
        tk.Label(hero_txt, text="Extensión Aria2 Download Manager para Google Chrome",
                 font=ui_font(13, True), fg=COLORS["text"], bg=COLORS["sidebar"]).pack(anchor="w")
        tk.Label(hero_txt, text="Captura descargas automáticamente y contrólalas desde el navegador.",
                 font=ui_font(9), fg=COLORS["muted"], bg=COLORS["sidebar"]).pack(anchor="w", pady=(2, 0))

        body = tk.Frame(self, bg=COLORS["surface"], padx=22, pady=16)
        body.pack(fill="both", expand=True)

        if not self.ext_dir:
            tk.Label(body, text="No se encontró la carpeta 'extension/' junto a la aplicación.",
                     fg=COLORS["red"], bg=COLORS["surface"], font=ui_font(10, True)).pack(anchor="w", pady=10)
            return

        # Path card
        path_card = tk.Frame(body, bg=COLORS["bg"], padx=12, pady=10,
                             highlightthickness=1, highlightbackground=COLORS["border"])
        path_card.pack(fill="x", pady=(0, 14))
        tk.Label(path_card, text="RUTA DE LA EXTENSIÓN", font=ui_font(7, True),
                 fg=COLORS["muted"], bg=COLORS["bg"]).pack(anchor="w")
        tk.Label(path_card, text=str(self.ext_dir), font=ui_font(9),
                 fg="#93c5fd", bg=COLORS["bg"], wraplength=510, justify="left").pack(anchor="w", pady=(3, 0))

        # 3-step instructions
        steps = [
            ("1", "Haz clic en «Abrir Chrome y carpeta» abajo (copia la ruta automáticamente)."),
            ("2", "En chrome://extensions activa el interruptor «Modo de desarrollador»."),
            ("3", "Pulsa «Cargar descomprimida» y selecciona la carpeta abierta."),
        ]
        for num, desc in steps:
            row = tk.Frame(body, bg=COLORS["surface"])
            row.pack(fill="x", pady=4)
            tk.Label(row, text=num, font=ui_font(9, True), fg="#fff", bg=COLORS["accent"],
                     width=2, pady=2).pack(side="left", padx=(0, 10))
            tk.Label(row, text=desc, font=ui_font(9), fg=COLORS["text_soft"],
                     bg=COLORS["surface"], wraplength=480, justify="left").pack(side="left")

        self.feedback_var = tk.StringVar(value="")
        tk.Label(body, textvariable=self.feedback_var, font=ui_font(9, True),
                 fg=COLORS["green"], bg=COLORS["surface"]).pack(anchor="w", pady=(12, 0))

        # Actions bar
        btns = tk.Frame(self, bg=COLORS["sidebar"], padx=22, pady=14,
                        highlightthickness=1, highlightbackground=COLORS["border"])
        btns.pack(fill="x")

        make_hover_button(
            btns, "Abrir Chrome y carpeta", self._open_chrome_and_folder,
            COLORS["accent"], COLORS["accent_hover"], bold=True, padx=16, pady=8
        ).pack(side="left")

        make_hover_button(
            btns, "Iniciar Chrome con extensión", self._launch_with_extension,
            COLORS["green_bg"], "#134235", fg="#6ee7b7", bold=True, padx=14, pady=8
        ).pack(side="left", padx=(8, 0))

        make_hover_button(
            btns, "Copiar ruta", self._copy_path,
            COLORS["surface_2"], COLORS["surface_3"], padx=12, pady=8
        ).pack(side="right")

    def _copy_path(self):
        if not self.ext_dir:
            return
        self.clipboard_clear()
        self.clipboard_append(str(self.ext_dir))
        self.update_idletasks()
        self.feedback_var.set("Ruta copiada al portapapeles.")

    def _open_chrome_and_folder(self):
        self._copy_path()
        open_folder(str(self.ext_dir))
        chrome = find_chrome_binary()
        if chrome:
            def _run():
                try:
                    subprocess.Popen([chrome, "chrome://extensions"],
                                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                except Exception:
                    pass
            threading.Thread(target=_run, daemon=True).start()
            self.feedback_var.set("Se abrió chrome://extensions y la carpeta. Pulsa «Cargar descomprimida».")
        else:
            self.feedback_var.set("Carpeta abierta y ruta copiada. Ve a chrome://extensions en tu navegador.")

    def _launch_with_extension(self):
        chrome = find_chrome_binary()
        if not chrome:
            messagebox.showwarning(
                "Chrome no encontrado",
                "No se detectó Google Chrome / Chromium en tu sistema.\nUsa «Abrir Chrome y carpeta» para cargarla manualmente.",
                parent=self,
            )
            return
        profile_dir = Path.home() / ".aria2dm" / "chrome-profile"
        profile_dir.mkdir(parents=True, exist_ok=True)
        cmd = [
            chrome,
            f"--user-data-dir={profile_dir}",
            f"--load-extension={self.ext_dir}",
            "chrome://extensions",
        ]

        def _run():
            try:
                subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            except Exception:
                pass

        threading.Thread(target=_run, daemon=True).start()
        self.feedback_var.set("Chrome iniciado con la extensión Aria2 Download Manager precargada.")


class AddDownloadDialog(tk.Toplevel):
    def __init__(self, parent: "Aria2DMApp"):
        super().__init__(parent)
        self.parent = parent
        self.title("Añadir nueva descarga — Aria2 Download Manager")
        self.geometry("560x390")
        self.resizable(False, False)
        self.configure(bg=COLORS["surface"])
        self.transient(parent)
        self.grab_set()

        header = tk.Frame(self, bg=COLORS["sidebar"], padx=20, pady=14,
                          highlightthickness=1, highlightbackground=COLORS["border"])
        header.pack(fill="x")
        tk.Label(header, text="Añadir descarga", font=ui_font(12, True),
                 fg=COLORS["text"], bg=COLORS["sidebar"]).pack(anchor="w")
        tk.Label(header, text="Soporta HTTP, HTTPS, FTP y enlaces magnet (BitTorrent).",
                 font=ui_font(8), fg=COLORS["muted"], bg=COLORS["sidebar"]).pack(anchor="w", pady=(2, 0))

        form = tk.Frame(self, bg=COLORS["surface"], padx=20, pady=14)
        form.pack(fill="both", expand=True)

        def field(label_text, widget):
            tk.Label(form, text=label_text, fg=COLORS["muted"], bg=COLORS["surface"],
                     font=ui_font(9)).pack(anchor="w", pady=(6, 2))
            widget.pack(fill="x", ipady=5)

        self.url_var = tk.StringVar()
        self.url_entry = tk.Entry(form, textvariable=self.url_var, bg=COLORS["bg"], fg=COLORS["text"],
                                  insertbackground=COLORS["text"], relief="flat",
                                  highlightthickness=1, highlightbackground=COLORS["border"],
                                  highlightcolor=COLORS["accent"], font=ui_font(10))
        field("URL o enlace magnet:", self.url_entry)
        try:
            clip = self.clipboard_get().strip()
            if clip.startswith(("http://", "https://", "ftp://", "magnet:?")):
                self.url_var.set(clip)
        except Exception:
            pass

        self.out_var = tk.StringVar()
        field("Nombre de archivo (opcional):", tk.Entry(
            form, textvariable=self.out_var, bg=COLORS["bg"], fg=COLORS["text"],
            insertbackground=COLORS["text"], relief="flat",
            highlightthickness=1, highlightbackground=COLORS["border"],
            highlightcolor=COLORS["accent"], font=ui_font(10)
        ))

        tk.Label(form, text="Carpeta de destino:", fg=COLORS["muted"], bg=COLORS["surface"],
                 font=ui_font(9)).pack(anchor="w", pady=(6, 2))
        dir_frame = tk.Frame(form, bg=COLORS["surface"])
        dir_frame.pack(fill="x")
        self.dir_var = tk.StringVar(value=parent.cfg["download_dir"])
        tk.Entry(dir_frame, textvariable=self.dir_var, bg=COLORS["bg"], fg=COLORS["text"],
                 insertbackground=COLORS["text"], relief="flat",
                 highlightthickness=1, highlightbackground=COLORS["border"],
                 font=ui_font(9)).pack(side="left", fill="x", expand=True, ipady=5, padx=(0, 8))
        make_hover_button(dir_frame, "Examinar...", self._browse,
                          COLORS["surface_2"], COLORS["surface_3"], padx=12, pady=5).pack(side="right")

        opts_row = tk.Frame(form, bg=COLORS["surface"])
        opts_row.pack(fill="x", pady=(12, 0))
        tk.Label(opts_row, text="Conexiones:", fg=COLORS["muted"], bg=COLORS["surface"],
                 font=ui_font(9)).pack(side="left")
        self.conn_var = tk.StringVar(value=str(parent.cfg["max_connections"]))
        tk.Spinbox(opts_row, from_=1, to=32, textvariable=self.conn_var, width=5,
                   bg=COLORS["bg"], fg=COLORS["text"], buttonbackground=COLORS["surface_2"],
                   relief="flat", highlightthickness=1, highlightbackground=COLORS["border"]
                   ).pack(side="left", padx=(6, 18))

        self.paused_var = tk.BooleanVar(value=False)
        tk.Checkbutton(opts_row, text="Añadir en pausa", variable=self.paused_var,
                       bg=COLORS["surface"], fg=COLORS["text_soft"], selectcolor=COLORS["bg"],
                       activebackground=COLORS["surface"], activeforeground=COLORS["text"],
                       font=ui_font(9)).pack(side="left")

        btns = tk.Frame(self, bg=COLORS["sidebar"], pady=12, padx=20,
                        highlightthickness=1, highlightbackground=COLORS["border"])
        btns.pack(fill="x")
        make_hover_button(btns, "Cancelar", self.destroy,
                          COLORS["surface_2"], COLORS["surface_3"], padx=14, pady=7).pack(side="right", padx=(8, 0))
        make_hover_button(btns, "Iniciar descarga", self._submit,
                          COLORS["accent"], COLORS["accent_hover"], bold=True, padx=16, pady=7).pack(side="right")

        self.url_entry.focus_set()
        self.bind("<Return>", lambda _e: self._submit())

    def _browse(self):
        folder = filedialog.askdirectory(initialdir=self.dir_var.get())
        if folder:
            self.dir_var.set(folder)

    def _submit(self):
        url = self.url_var.get().strip()
        if not url:
            messagebox.showwarning("URL requerida", "Ingresa una URL válida.", parent=self)
            return
        conns = str(max(1, min(32, int(self.conn_var.get() or 16))))
        options = {
            "dir": self.dir_var.get().strip() or self.parent.cfg["download_dir"],
            "max-connection-per-server": conns,
            "split": conns,
        }
        if self.out_var.get().strip():
            options["out"] = self.out_var.get().strip()
        if self.paused_var.get():
            options["pause"] = "true"
        try:
            self.parent.rpc("aria2.addUri", [[url], options])
            self.destroy()
        except Exception as exc:
            messagebox.showerror("Error RPC", str(exc), parent=self)


class BatchDialog(tk.Toplevel):
    def __init__(self, parent: "Aria2DMApp"):
        super().__init__(parent)
        self.parent = parent
        self.title("Descarga por lotes — Aria2 Download Manager")
        self.geometry("580x400")
        self.configure(bg=COLORS["surface"])
        self.transient(parent)
        self.grab_set()

        header = tk.Frame(self, bg=COLORS["sidebar"], padx=20, pady=12,
                          highlightthickness=1, highlightbackground=COLORS["border"])
        header.pack(fill="x")
        tk.Label(header, text="Descarga por lotes (Batch)", font=ui_font(12, True),
                 fg=COLORS["text"], bg=COLORS["sidebar"]).pack(anchor="w")
        tk.Label(header, text="Pega una URL por línea o importa un archivo .txt.",
                 font=ui_font(8), fg=COLORS["muted"], bg=COLORS["sidebar"]).pack(anchor="w")

        self.txt = tk.Text(self, bg=COLORS["bg"], fg=COLORS["text"], insertbackground=COLORS["text"],
                           relief="flat", highlightthickness=1, highlightbackground=COLORS["border"],
                           font=("DejaVu Sans Mono", 9), padx=8, pady=8)
        self.txt.pack(fill="both", expand=True, padx=20, pady=14)

        btns = tk.Frame(self, bg=COLORS["sidebar"], pady=12, padx=20,
                        highlightthickness=1, highlightbackground=COLORS["border"])
        btns.pack(fill="x")
        make_hover_button(btns, "Importar .txt", self._import_file,
                          COLORS["surface_2"], COLORS["surface_3"], padx=12, pady=7).pack(side="left")
        make_hover_button(btns, "Cancelar", self.destroy,
                          COLORS["surface_2"], COLORS["surface_3"], padx=12, pady=7).pack(side="right", padx=(8, 0))
        make_hover_button(btns, "Añadir todas", self._submit,
                          COLORS["accent"], COLORS["accent_hover"], bold=True, padx=16, pady=7).pack(side="right")

    def _import_file(self):
        file_path = filedialog.askopenfilename(filetypes=[("Archivos de texto", "*.txt"), ("Todos", "*.*")])
        if file_path:
            with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                self.txt.insert("end", f.read() + "\n")

    def _submit(self):
        lines = [ln.strip() for ln in self.txt.get("1.0", "end").splitlines() if ln.strip()]
        urls = [ln for ln in lines if ln.startswith(("http://", "https://", "ftp://", "magnet:?"))]
        if not urls:
            messagebox.showwarning("Sin URLs", "No se encontraron enlaces válidos.", parent=self)
            return
        added = 0
        for u in urls:
            try:
                self.parent.rpc("aria2.addUri", [[u], {"dir": self.parent.cfg["download_dir"]}])
                added += 1
            except Exception:
                pass
        messagebox.showinfo("Lote añadido", f"Se enviaron {added} de {len(urls)} descargas.", parent=self)
        self.destroy()


class SettingsDialog(tk.Toplevel):
    def __init__(self, parent: "Aria2DMApp"):
        super().__init__(parent)
        self.parent = parent
        self.title("Ajustes — Aria2 Download Manager")
        self.geometry("480x420")
        self.resizable(False, False)
        self.configure(bg=COLORS["surface"])
        self.transient(parent)
        self.grab_set()

        header = tk.Frame(self, bg=COLORS["sidebar"], padx=20, pady=12,
                          highlightthickness=1, highlightbackground=COLORS["border"])
        header.pack(fill="x")
        tk.Label(header, text="Configuración del motor aria2c", font=ui_font(12, True),
                 fg=COLORS["text"], bg=COLORS["sidebar"]).pack(anchor="w")

        form = tk.Frame(self, bg=COLORS["surface"], padx=20, pady=14)
        form.pack(fill="both", expand=True)

        self.vars = {}
        fields = [
            ("Carpeta de descargas:", "download_dir"),
            ("Puerto RPC de aria2c:", "rpc_port"),
            ("Token secreto RPC (opcional):", "rpc_secret"),
            ("Conexiones por servidor (1–32):", "max_connections"),
            ("Descargas simultáneas:", "max_concurrent"),
            ("Límite global KB/s (0 = sin límite):", "speed_limit_kb"),
        ]
        for label, key in fields:
            tk.Label(form, text=label, fg=COLORS["muted"], bg=COLORS["surface"],
                     font=ui_font(9)).pack(anchor="w", pady=(5, 2))
            v = tk.StringVar(value=str(parent.cfg.get(key, "")))
            self.vars[key] = v
            tk.Entry(form, textvariable=v, bg=COLORS["bg"], fg=COLORS["text"],
                     insertbackground=COLORS["text"], relief="flat",
                     highlightthickness=1, highlightbackground=COLORS["border"],
                     highlightcolor=COLORS["accent"],
                     show="*" if key == "rpc_secret" else "").pack(fill="x", ipady=4)

        btns = tk.Frame(self, bg=COLORS["sidebar"], pady=12, padx=20,
                        highlightthickness=1, highlightbackground=COLORS["border"])
        btns.pack(fill="x")
        make_hover_button(btns, "Cancelar", self.destroy,
                          COLORS["surface_2"], COLORS["surface_3"], padx=12, pady=7).pack(side="right", padx=(8, 0))
        make_hover_button(btns, "Guardar ajustes", self._save,
                          COLORS["accent"], COLORS["accent_hover"], bold=True, padx=16, pady=7).pack(side="right")

    def _save(self):
        cfg = self.parent.cfg
        cfg["download_dir"] = self.vars["download_dir"].get().strip() or str(DEFAULT_DIR)
        cfg["rpc_port"] = int(self.vars["rpc_port"].get() or 6800)
        cfg["rpc_secret"] = self.vars["rpc_secret"].get().strip()
        cfg["max_connections"] = max(1, min(32, int(self.vars["max_connections"].get() or 16)))
        cfg["split"] = cfg["max_connections"]
        cfg["max_concurrent"] = max(1, min(32, int(self.vars["max_concurrent"].get() or 5)))
        cfg["speed_limit_kb"] = max(0, int(self.vars["speed_limit_kb"].get() or 0))
        save_config(cfg)
        self.parent.rpc_url = f"http://{cfg['rpc_host']}:{cfg['rpc_port']}/jsonrpc"
        try:
            limit = f"{cfg['speed_limit_kb']}K" if cfg["speed_limit_kb"] > 0 else "0"
            self.parent.rpc("aria2.changeGlobalOption", [{"max-overall-download-limit": limit}])
        except Exception:
            pass
        self.parent._update_footer_dir()
        self.destroy()


class Aria2DMApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Aria2 Download Manager (Aria2 Download Manager)")
        self.geometry("1200x720")
        self.minsize(960, 560)
        self.configure(bg=COLORS["bg"])

        self.cfg = load_config()
        self.rpc_url = f"http://{self.cfg['rpc_host']}:{self.cfg['rpc_port']}/jsonrpc"
        self.aria_proc: subprocess.Popen | None = None
        self.items_by_gid: dict[str, dict] = {}
        self.all_items: list[dict] = []
        self.active_filter = "all"
        self.search_query = ""
        self.speed_history: deque[int] = deque([0] * 42, maxlen=42)
        self.running = True
        self.logo_img: tk.PhotoImage | None = None
        self.logo_small: tk.PhotoImage | None = None

        self._load_icons()
        self._setup_styles()
        self._build_ui()
        self._bind_shortcuts()
        self.protocol("WM_DELETE_WINDOW", self._on_close)

        threading.Thread(target=self._ensure_aria2, daemon=True).start()
        self.after(400, self._poll_loop)

    def _load_icons(self):
        ext_dir = find_extension_dir()
        if not ext_dir:
            return
        icon48 = ext_dir / "icons" / "icon-48.png"
        icon128 = ext_dir / "icons" / "icon-128.png"
        try:
            if icon48.is_file():
                self.logo_img = tk.PhotoImage(file=str(icon48))
                self.logo_small = self.logo_img.subsample(2, 2)
            if icon128.is_file():
                app_icon = tk.PhotoImage(file=str(icon128))
                self.iconphoto(True, app_icon)
                self._app_icon_ref = app_icon
        except Exception:
            pass

    def _setup_styles(self):
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure(
            "Treeview",
            background=COLORS["surface"],
            foreground=COLORS["text"],
            fieldbackground=COLORS["surface"],
            rowheight=34,
            borderwidth=0,
            font=ui_font(9),
        )
        style.configure(
            "Treeview.Heading",
            background=COLORS["surface_2"],
            foreground=COLORS["muted"],
            font=ui_font(8, True),
            borderwidth=0,
            padding=(8, 7),
        )
        style.map("Treeview",
                  background=[("selected", "#1d4ed8")],
                  foreground=[("selected", "#ffffff")])
        style.map("Treeview.Heading",
                  background=[("active", COLORS["surface_3"])])

        style.configure(
            "Aria.Horizontal.TProgressbar",
            troughcolor=COLORS["bg"],
            background=COLORS["accent"],
            bordercolor=COLORS["bg"],
            lightcolor=COLORS["cyan"],
            darkcolor=COLORS["accent"],
            thickness=8,
        )
        style.configure(
            "Vertical.TScrollbar",
            background=COLORS["surface_2"],
            troughcolor=COLORS["surface"],
            bordercolor=COLORS["surface"],
            arrowcolor=COLORS["muted"],
        )

    def _build_ui(self):
        # ── Top Toolbar ──────────────────────────────────────────────
        toolbar = tk.Frame(self, bg=COLORS["sidebar"], padx=16, pady=10,
                           highlightthickness=1, highlightbackground=COLORS["border"])
        toolbar.pack(fill="x")

        brand = tk.Frame(toolbar, bg=COLORS["sidebar"])
        brand.pack(side="left", padx=(0, 20))
        if self.logo_small:
            tk.Label(brand, image=self.logo_small, bg=COLORS["sidebar"]).pack(side="left", padx=(0, 8))
        else:
            tk.Label(brand, text="↓", font=ui_font(14, True), fg="#fff", bg=COLORS["accent"],
                     width=2, pady=1).pack(side="left", padx=(0, 8))
        brand_text = tk.Frame(brand, bg=COLORS["sidebar"])
        brand_text.pack(side="left")
        tk.Label(brand_text, text="Aria2 Download Manager", font=ui_font(13, True),
                 fg=COLORS["text"], bg=COLORS["sidebar"]).pack(anchor="w")
        tk.Label(brand_text, text="DOWNLOAD MANAGER", font=ui_font(6, True),
                 fg=COLORS["cyan"], bg=COLORS["sidebar"]).pack(anchor="w")

        # Main action buttons
        make_hover_button(toolbar, "+ Añadir URL", lambda: AddDownloadDialog(self),
                          COLORS["accent"], COLORS["accent_hover"], bold=True, padx=13, pady=7).pack(side="left", padx=3)
        make_hover_button(toolbar, "Lote", lambda: BatchDialog(self),
                          COLORS["surface_2"], COLORS["surface_3"], padx=11, pady=7).pack(side="left", padx=3)
        make_hover_button(toolbar, "▶ Reanudar", lambda: self._action_selected("unpause"),
                          COLORS["surface_2"], COLORS["surface_3"], padx=10, pady=7).pack(side="left", padx=3)
        make_hover_button(toolbar, "⏸ Pausar", lambda: self._action_selected("pause"),
                          COLORS["surface_2"], COLORS["surface_3"], padx=10, pady=7).pack(side="left", padx=3)
        make_hover_button(toolbar, "Eliminar", lambda: self._action_selected("remove"),
                          COLORS["red_bg"], "#571e30", fg="#fda4af", padx=10, pady=7).pack(side="left", padx=3)
        make_hover_button(toolbar, "Limpiar", self._purge,
                          COLORS["surface_2"], COLORS["surface_3"], padx=10, pady=7).pack(side="left", padx=3)
        make_hover_button(toolbar, "Límite vel.", self._quick_speed_limit,
                          COLORS["surface_2"], COLORS["surface_3"], padx=10, pady=7).pack(side="left", padx=3)
        make_hover_button(toolbar, "Ajustes", lambda: SettingsDialog(self),
                          COLORS["surface_2"], COLORS["surface_3"], padx=10, pady=7).pack(side="left", padx=3)

        # Right side: status + prominent Chrome extension button
        right_tb = tk.Frame(toolbar, bg=COLORS["sidebar"])
        right_tb.pack(side="right")

        self.status_var = tk.StringVar(value="● Conectando")
        self.status_lbl = tk.Label(right_tb, textvariable=self.status_var, bg=COLORS["bg"],
                                   fg=COLORS["amber"], font=ui_font(8, True), padx=10, pady=5,
                                   highlightthickness=1, highlightbackground=COLORS["border"])
        self.status_lbl.pack(side="right", padx=(8, 0))

        make_hover_button(
            right_tb, "🧩 Agregar a Chrome", lambda: ChromeExtensionDialog(self),
            COLORS["chrome"], COLORS["chrome_hover"], fg="#93c5fd", bold=True, padx=12, pady=7
        ).pack(side="right")

        # ── Body Split: Sidebar + Main ───────────────────────────────
        body = tk.Frame(self, bg=COLORS["bg"])
        body.pack(fill="both", expand=True)

        # Sidebar
        sidebar = tk.Frame(body, bg=COLORS["sidebar"], width=220, padx=10, pady=12,
                           highlightthickness=1, highlightbackground=COLORS["border"])
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)

        self.filter_btns: dict[str, tk.Button] = {}
        self.filter_labels = {
            "all": "Todas las descargas",
            "active": "Descargando",
            "waiting": "En espera",
            "paused": "Pausadas",
            "complete": "Finalizadas",
            "error": "Con error",
            "cat:Video": "Video",
            "cat:Audio": "Audio",
            "cat:Documentos": "Documentos",
            "cat:Comprimidos": "Comprimidos",
            "cat:Programas": "Programas",
            "cat:Otros": "Otros",
        }

        def add_section(title):
            tk.Label(sidebar, text=title, font=ui_font(7, True),
                     fg=COLORS["muted"], bg=COLORS["sidebar"], anchor="w"
                     ).pack(fill="x", padx=8, pady=(12, 4))

        def add_filter(key):
            label = self.filter_labels[key]
            b = tk.Button(
                sidebar, text=label, anchor="w", relief="flat", bd=0,
                bg=COLORS["accent"] if key == "all" else COLORS["sidebar"],
                fg="#ffffff" if key == "all" else COLORS["text_soft"],
                font=ui_font(9, bold=(key == "all")), padx=10, pady=6, cursor="hand2",
                activebackground=COLORS["surface_2"], activeforeground="#fff",
                command=lambda k=key: self._set_filter(k),
            )
            b.pack(fill="x", pady=1)
            self.filter_btns[key] = b

        add_section("ESTADO")
        for k in ("all", "active", "waiting", "paused", "complete", "error"):
            add_filter(k)

        add_section("CATEGORÍAS")
        for k in ("cat:Video", "cat:Audio", "cat:Documentos", "cat:Comprimidos", "cat:Programas", "cat:Otros"):
            add_filter(k)

        # Chrome extension card at bottom of sidebar
        ext_card = tk.Frame(sidebar, bg=COLORS["surface"], padx=10, pady=10,
                            highlightthickness=1, highlightbackground=COLORS["border"])
        ext_card.pack(side="bottom", fill="x", pady=(8, 0))
        tk.Label(ext_card, text="Extensión Chrome", font=ui_font(9, True),
                 fg=COLORS["text"], bg=COLORS["surface"]).pack(anchor="w")
        tk.Label(ext_card, text="Captura automática de descargas del navegador.",
                 font=ui_font(7), fg=COLORS["muted"], bg=COLORS["surface"],
                 wraplength=175, justify="left").pack(anchor="w", pady=(2, 8))
        make_hover_button(
            ext_card, "Agregar a Chrome", lambda: ChromeExtensionDialog(self),
            COLORS["accent"], COLORS["accent_hover"], bold=True, padx=8, pady=5
        ).pack(fill="x")

        # Main workspace
        main = tk.Frame(body, bg=COLORS["bg"], padx=14, pady=12)
        main.pack(side="left", fill="both", expand=True)

        # KPI Stats Strip + Live Sparkline Graph
        stats_row = tk.Frame(main, bg=COLORS["bg"])
        stats_row.pack(fill="x", pady=(0, 10))

        def kpi_card(title, init_val, color):
            card = tk.Frame(stats_row, bg=COLORS["surface"], padx=14, pady=10,
                            highlightthickness=1, highlightbackground=COLORS["border"])
            card.pack(side="left", fill="both", expand=True, padx=(0, 8))
            tk.Label(card, text=title, font=ui_font(7, True), fg=COLORS["muted"], bg=COLORS["surface"]).pack(anchor="w")
            var = tk.StringVar(value=init_val)
            tk.Label(card, textvariable=var, font=ui_font(14, True), fg=color, bg=COLORS["surface"]).pack(anchor="w", pady=(2, 0))
            return var

        self.kpi_down = kpi_card("VELOCIDAD DESCARGA", "0 B/s", COLORS["cyan"])
        self.kpi_up = kpi_card("VELOCIDAD SUBIDA", "0 B/s", COLORS["text_soft"])
        self.kpi_active = kpi_card("ACTIVAS / COLA", "0 / 0", COLORS["accent"])
        self.kpi_done = kpi_card("FINALIZADAS", "0", COLORS["green"])

        # Real-time speed graph card
        graph_card = tk.Frame(stats_row, bg=COLORS["surface"], padx=10, pady=6,
                              highlightthickness=1, highlightbackground=COLORS["border"])
        graph_card.pack(side="left", fill="y")
        tk.Label(graph_card, text="HISTORIAL (40s)", font=ui_font(7, True),
                 fg=COLORS["muted"], bg=COLORS["surface"]).pack(anchor="w")
        self.spark_canvas = tk.Canvas(graph_card, width=210, height=38, bg=COLORS["bg"],
                                      highlightthickness=0)
        self.spark_canvas.pack(pady=(3, 0))

        # Search + Table header bar
        filter_bar = tk.Frame(main, bg=COLORS["bg"])
        filter_bar.pack(fill="x", pady=(0, 8))

        tk.Label(filter_bar, text="Cola de descargas", font=ui_font(10, True),
                 fg=COLORS["text"], bg=COLORS["bg"]).pack(side="left")

        search_wrap = tk.Frame(filter_bar, bg=COLORS["surface"],
                               highlightthickness=1, highlightbackground=COLORS["border"])
        search_wrap.pack(side="right")
        tk.Label(search_wrap, text="⌕", fg=COLORS["muted"], bg=COLORS["surface"],
                 font=ui_font(10)).pack(side="left", padx=(8, 2))
        self.search_var = tk.StringVar()
        self.search_var.trace_add("write", lambda *_: self._on_search())
        tk.Entry(search_wrap, textvariable=self.search_var, bg=COLORS["surface"], fg=COLORS["text"],
                 insertbackground=COLORS["text"], relief="flat", width=24,
                 font=ui_font(9)).pack(side="left", ipady=4, padx=(0, 8))

        # Table
        table_wrap = tk.Frame(main, bg=COLORS["surface"], highlightthickness=1,
                              highlightbackground=COLORS["border"])
        table_wrap.pack(fill="both", expand=True)

        cols = ("name", "category", "status", "progress", "size", "speed", "eta", "conns")
        self.tree = ttk.Treeview(table_wrap, columns=cols, show="headings", selectmode="browse")
        headers = [
            ("name", "ARCHIVO", 310, "w"),
            ("category", "TIPO", 95, "center"),
            ("status", "ESTADO", 105, "center"),
            ("progress", "PROGRESO", 80, "center"),
            ("size", "TAMAÑO", 135, "center"),
            ("speed", "VELOCIDAD", 95, "center"),
            ("eta", "ETA", 75, "center"),
            ("conns", "CONEX.", 60, "center"),
        ]
        for key, label, width, anchor in headers:
            self.tree.heading(key, text=label)
            self.tree.column(key, width=width, anchor=anchor)

        self.tree.tag_configure("active", foreground="#93c5fd")
        self.tree.tag_configure("complete", foreground="#6ee7b7")
        self.tree.tag_configure("error", foreground="#fda4af")
        self.tree.tag_configure("paused", foreground="#cbd5e1")
        self.tree.tag_configure("waiting", foreground="#fcd34d")
        self.tree.tag_configure("alt", background=COLORS["surface_alt"])

        self.tree.pack(side="left", fill="both", expand=True)
        self.tree.bind("<<TreeviewSelect>>", self._update_details)
        self.tree.bind("<Double-1>", lambda _e: self._open_selected_folder())
        self.tree.bind("<Button-3>", self._show_context_menu)

        vsb = ttk.Scrollbar(table_wrap, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)
        vsb.pack(side="right", fill="y")

        # Context menu
        self.ctx_menu = tk.Menu(self, tearoff=0, bg=COLORS["surface_2"], fg=COLORS["text"],
                                activebackground=COLORS["accent"], activeforeground="#fff",
                                relief="flat", bd=1)
        self.ctx_menu.add_command(label="Reanudar", command=lambda: self._action_selected("unpause"))
        self.ctx_menu.add_command(label="Pausar", command=lambda: self._action_selected("pause"))
        self.ctx_menu.add_separator()
        self.ctx_menu.add_command(label="Abrir carpeta", command=self._open_selected_folder)
        self.ctx_menu.add_command(label="Copiar URL", command=self._copy_selected_url)
        self.ctx_menu.add_separator()
        self.ctx_menu.add_command(label="Eliminar", command=lambda: self._action_selected("remove"))

        # Details panel with progress bar
        details = tk.Frame(main, bg=COLORS["surface"], padx=14, pady=10, highlightthickness=1,
                           highlightbackground=COLORS["border"])
        details.pack(fill="x", pady=(10, 0))

        left_det = tk.Frame(details, bg=COLORS["surface"])
        left_det.pack(side="left", fill="x", expand=True, padx=(0, 12))
        self.detail_var = tk.StringVar(value="Selecciona una descarga para ver su progreso y ruta completa.")
        tk.Label(left_det, textvariable=self.detail_var, fg=COLORS["text_soft"], bg=COLORS["surface"],
                 font=ui_font(8), anchor="w").pack(fill="x")
        self.sel_progress = ttk.Progressbar(left_det, style="Aria.Horizontal.TProgressbar",
                                            mode="determinate", maximum=100, value=0)
        self.sel_progress.pack(fill="x", pady=(6, 0))

        make_hover_button(details, "Abrir carpeta", self._open_selected_folder,
                          COLORS["surface_2"], COLORS["surface_3"], padx=12, pady=6).pack(side="right")

        # Footer status bar
        footer = tk.Frame(self, bg=COLORS["sidebar"], padx=16, pady=6, highlightthickness=1,
                          highlightbackground=COLORS["border"])
        footer.pack(fill="x")

        self.dir_var = tk.StringVar(value="")
        self._update_footer_dir()
        tk.Label(footer, textvariable=self.dir_var, fg=COLORS["muted"],
                 bg=COLORS["sidebar"], font=ui_font(8)).pack(side="left")

        tk.Label(footer, text="Motor: aria2c JSON-RPC (100% nativo)  •  Ctrl+N Añadir  •  Supr Eliminar",
                 fg=COLORS["muted"], bg=COLORS["sidebar"], font=ui_font(8)).pack(side="right")

    def _update_footer_dir(self):
        lim = self.cfg.get("speed_limit_kb", 0)
        lim_txt = f"Límite: {lim} KB/s" if lim > 0 else "Sin límite"
        self.dir_var.set(f"{lim_txt}  •  Carpeta: {self.cfg['download_dir']}  •  RPC: {self.rpc_url}")

    def _bind_shortcuts(self):
        self.bind("<Control-n>", lambda _e: AddDownloadDialog(self))
        self.bind("<Delete>", lambda _e: self._action_selected("remove"))

    def _on_search(self):
        self.search_query = self.search_var.get().strip().lower()
        self._render_items()

    def _set_filter(self, key: str):
        self.active_filter = key
        for k, btn in self.filter_btns.items():
            active = k == key
            btn.configure(
                bg=COLORS["accent"] if active else COLORS["sidebar"],
                fg="#ffffff" if active else COLORS["text_soft"],
                font=ui_font(9, bold=active),
            )
        self._render_items()

    def _show_context_menu(self, event):
        row = self.tree.identify_row(event.y)
        if row:
            self.tree.selection_set(row)
            self._update_details()
            self.ctx_menu.tk_popup(event.x_root, event.y_root)

    def _copy_selected_url(self):
        sel = self.tree.selection()
        if not sel:
            return
        url = extract_url(self.items_by_gid.get(sel[0], {}))
        if url:
            self.clipboard_clear()
            self.clipboard_append(url)

    def _draw_sparkline(self):
        c = self.spark_canvas
        c.delete("all")
        w, h = 210, 38
        data = list(self.speed_history)
        peak = max(data) if max(data) > 0 else 1
        step = w / max(1, len(data) - 1)
        points = []
        for i, val in enumerate(data):
            x = i * step
            y = h - 4 - (val / peak) * (h - 8)
            points.append((x, y))
        poly = [(0, h)] + points + [(w, h)]
        c.create_polygon([coord for pt in poly for coord in pt], fill="#14294a", outline="")
        c.create_line([coord for pt in points for coord in pt], fill=COLORS["cyan"], width=2, smooth=True)

    def rpc(self, method: str, params=None):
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
            self.rpc("aria2.getVersion")
            return
        except Exception:
            pass

        aria2c = find_aria2c()
        if not aria2c:
            self.after(0, lambda: messagebox.showwarning(
                "aria2c no encontrado",
                "No se encontró aria2c en tu sistema.\n\n"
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
            f"--min-split-size={self.cfg.get('min_split_size', '1M')}",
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
        if self.cfg.get("speed_limit_kb", 0) > 0:
            cmd.append(f"--max-overall-download-limit={self.cfg['speed_limit_kb']}K")

        kwargs = {}
        if platform.system() == "Windows":
            kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
        self.aria_proc = subprocess.Popen(cmd, **kwargs)

    def _poll_loop(self):
        if not self.running:
            return
        threading.Thread(target=self._fetch_status, daemon=True).start()
        self.after(1000, self._poll_loop)

    def _fetch_status(self):
        fields = ["gid", "status", "totalLength", "completedLength", "downloadSpeed",
                  "uploadSpeed", "connections", "files", "bittorrent", "errorMessage"]
        try:
            stat = self.rpc("aria2.getGlobalStat")
            active = self.rpc("aria2.tellActive", [fields])
            waiting = self.rpc("aria2.tellWaiting", [0, 200, fields])
            stopped = self.rpc("aria2.tellStopped", [0, 200, fields])
            items = active + waiting + stopped
            self.after(0, lambda: self._on_data(True, stat, items))
        except Exception:
            self.after(0, lambda: self._on_data(False, None, []))

    def _on_data(self, online: bool, stat, items: list):
        if not online or not stat:
            self.status_var.set("● Desconectado")
            self.status_lbl.config(fg=COLORS["red"])
            return
        self.status_var.set("● Conectado")
        self.status_lbl.config(fg=COLORS["green"])

        down = int(stat.get("downloadSpeed") or 0)
        up = int(stat.get("uploadSpeed") or 0)
        self.speed_history.append(down)
        self._draw_sparkline()

        self.kpi_down.set(f"{format_bytes(down)}/s")
        self.kpi_up.set(f"{format_bytes(up)}/s")
        self.kpi_active.set(f"{stat.get('numActive', 0)} / {stat.get('numWaiting', 0)}")
        done_count = sum(1 for it in items if it.get("status") == "complete")
        self.kpi_done.set(str(done_count))

        self.all_items = items
        self.items_by_gid = {it["gid"]: it for it in items}
        self._update_sidebar_counts()
        self._render_items()
        self._update_details()

    def _update_sidebar_counts(self):
        counts = {k: 0 for k in self.filter_labels}
        counts["all"] = len(self.all_items)
        for it in self.all_items:
            st = it.get("status", "")
            if st in counts:
                counts[st] += 1
            cat_key = f"cat:{detect_category(extract_name(it))}"
            if cat_key in counts:
                counts[cat_key] += 1
        for k, btn in self.filter_btns.items():
            c = counts.get(k, 0)
            base = self.filter_labels[k]
            btn.configure(text=f"{base}  ({c})" if c > 0 or k == "all" else base)

    def _render_items(self):
        selected = self.tree.selection()
        selected_gid = selected[0] if selected else None

        self.tree.delete(*self.tree.get_children())
        labels = {
            "active": "Descargando", "waiting": "En espera", "paused": "Pausada",
            "complete": "Completada", "error": "Error", "removed": "Eliminada",
        }
        row_idx = 0
        for item in self.all_items:
            name = extract_name(item)
            cat = detect_category(name)
            st = item.get("status", "")
            if self.active_filter != "all":
                if self.active_filter.startswith("cat:"):
                    if cat != self.active_filter[4:]:
                        continue
                elif st != self.active_filter:
                    continue
            if self.search_query and self.search_query not in name.lower():
                continue

            total = int(item.get("totalLength") or 0)
            done = int(item.get("completedLength") or 0)
            speed = int(item.get("downloadSpeed") or 0)
            pct = f"{(done / total * 100):.1f}%" if total > 0 else ("100%" if st == "complete" else "0%")
            size = f"{format_bytes(done)} / {format_bytes(total) if total else '?'}"
            spd = f"{format_bytes(speed)}/s" if st == "active" else "-"
            eta = format_eta(total - done, speed) if st == "active" else "--"
            conns = item.get("connections", "0") if st == "active" else "-"
            tags = (st, "alt") if row_idx % 2 else (st,)
            self.tree.insert("", "end", iid=item["gid"], tags=tags,
                             values=(name, cat, labels.get(st, st), pct, size, spd, eta, conns))
            row_idx += 1

        if selected_gid and self.tree.exists(selected_gid):
            self.tree.selection_set(selected_gid)

    def _update_details(self, _event=None):
        sel = self.tree.selection()
        if not sel:
            self.detail_var.set("Selecciona una descarga para ver su progreso y ruta completa.")
            self.sel_progress["value"] = 0
            return
        item = self.items_by_gid.get(sel[0], {})
        file_info = (item.get("files") or [{}])[0]
        path = file_info.get("path") or self.cfg["download_dir"]
        total = int(item.get("totalLength") or 0)
        done = int(item.get("completedLength") or 0)
        pct = (done / total * 100) if total > 0 else (100 if item.get("status") == "complete" else 0)
        self.sel_progress["value"] = pct
        err = item.get("errorMessage")
        if err:
            self.detail_var.set(f"Error: {err}  •  Ruta: {path}")
        else:
            self.detail_var.set(f"{extract_name(item)}  ({pct:.1f}%)  •  {path}")

    def _open_selected_folder(self):
        sel = self.tree.selection()
        if not sel:
            open_folder(self.cfg["download_dir"])
            return
        item = self.items_by_gid.get(sel[0], {})
        path = (item.get("files") or [{}])[0].get("path") or self.cfg["download_dir"]
        open_folder(path)

    def _action_selected(self, action: str):
        sel = self.tree.selection()
        if not sel:
            return
        gid = sel[0]
        item = self.items_by_gid.get(gid, {})
        try:
            if action == "remove" and item.get("status") in ("complete", "error", "removed"):
                self.rpc("aria2.removeDownloadResult", [gid])
            else:
                self.rpc(f"aria2.{action}", [gid])
        except Exception as exc:
            messagebox.showerror("Error", str(exc))

    def _purge(self):
        try:
            self.rpc("aria2.purgeDownloadResult")
        except Exception as exc:
            messagebox.showerror("Error", str(exc))

    def _quick_speed_limit(self):
        val = simpledialog.askinteger(
            "Límite de velocidad",
            "Límite global de descarga en KB/s (0 = sin límite):",
            initialvalue=self.cfg.get("speed_limit_kb", 0),
            minvalue=0, parent=self,
        )
        if val is None:
            return
        self.cfg["speed_limit_kb"] = val
        save_config(self.cfg)
        try:
            limit = f"{val}K" if val > 0 else "0"
            self.rpc("aria2.changeGlobalOption", [{"max-overall-download-limit": limit}])
        except Exception:
            pass
        self._update_footer_dir()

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
    app = Aria2DMApp()
    app.mainloop()
