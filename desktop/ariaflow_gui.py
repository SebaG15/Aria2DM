#!/usr/bin/env python3
"""
AriaFlow — 100% Native Desktop Download Manager powered by aria2c.
No local web server required: communicates directly with aria2c JSON-RPC.
Supports Linux, macOS, and Windows using Python's built-in tkinter.
"""

import json
import os
import platform
import shutil
import subprocess
import threading
import tkinter as tk
import urllib.request
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk

BASE_DIR = Path(__file__).resolve().parent
CONFIG_PATH = Path.home() / ".ariaflow" / "config.json"
DEFAULT_DIR = Path.home() / "Downloads" / "AriaFlow"

CATEGORY_EXTS = {
    "Documentos": {".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx", ".txt", ".csv", ".epub", ".rtf"},
    "Comprimidos": {".zip", ".rar", ".7z", ".tar", ".gz", ".bz2", ".xz", ".iso", ".img"},
    "Video": {".mp4", ".mkv", ".avi", ".mov", ".wmv", ".flv", ".webm", ".m4v"},
    "Audio": {".mp3", ".flac", ".wav", ".aac", ".ogg", ".m4a", ".wma"},
    "Programas": {".exe", ".msi", ".dmg", ".pkg", ".deb", ".rpm", ".appimage", ".apk", ".sh", ".bat"},
}

COLORS = {
    "bg": "#0b0f19",
    "sidebar": "#101626",
    "surface": "#151d32",
    "surface_2": "#1c2642",
    "border": "#263252",
    "text": "#eef2ff",
    "muted": "#8fa0c7",
    "accent": "#3b82f6",
    "accent_hover": "#2563eb",
    "green": "#10b981",
    "amber": "#f59e0b",
    "red": "#ef4444",
    "red_bg": "#451a1a",
}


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
    system = platform.system()
    if system == "Windows":
        os.startfile(target)  # type: ignore[attr-defined]
    elif system == "Darwin":
        subprocess.Popen(["open", target])
    else:
        subprocess.Popen(["xdg-open", target])


class AddDownloadDialog(tk.Toplevel):
    def __init__(self, parent: "AriaFlowApp"):
        super().__init__(parent)
        self.parent = parent
        self.title("Añadir nueva descarga")
        self.geometry("540x360")
        self.resizable(False, False)
        self.configure(bg=COLORS["surface"])
        self.transient(parent)
        self.grab_set()

        pad = {"padx": 16, "pady": 6}

        tk.Label(self, text="Añadir descarga (HTTP, HTTPS, FTP o Magnet)",
                 font=("Segoe UI", 12, "bold"), fg=COLORS["text"], bg=COLORS["surface"]
                 ).pack(anchor="w", padx=16, pady=(14, 6))

        form = tk.Frame(self, bg=COLORS["surface"])
        form.pack(fill="both", expand=True, **pad)

        def row(label_text, widget):
            tk.Label(form, text=label_text, fg=COLORS["muted"], bg=COLORS["surface"],
                     font=("Segoe UI", 9)).pack(anchor="w", pady=(4, 2))
            widget.pack(fill="x", ipady=4)

        self.url_var = tk.StringVar()
        self.url_entry = tk.Entry(form, textvariable=self.url_var, bg=COLORS["bg"], fg=COLORS["text"],
                                  insertbackground=COLORS["text"], relief="flat", font=("Segoe UI", 10))
        row("URL o enlace magnet:", self.url_entry)
        try:
            clip = self.clipboard_get().strip()
            if clip.startswith(("http://", "https://", "ftp://", "magnet:?")):
                self.url_var.set(clip)
        except Exception:
            pass

        self.out_var = tk.StringVar()
        row("Nombre de archivo (opcional):", tk.Entry(
            form, textvariable=self.out_var, bg=COLORS["bg"], fg=COLORS["text"],
            insertbackground=COLORS["text"], relief="flat", font=("Segoe UI", 10)
        ))

        dir_frame = tk.Frame(form, bg=COLORS["surface"])
        self.dir_var = tk.StringVar(value=parent.cfg["download_dir"])
        tk.Label(form, text="Carpeta de destino:", fg=COLORS["muted"], bg=COLORS["surface"],
                 font=("Segoe UI", 9)).pack(anchor="w", pady=(4, 2))
        dir_frame.pack(fill="x")
        tk.Entry(dir_frame, textvariable=self.dir_var, bg=COLORS["bg"], fg=COLORS["text"],
                 insertbackground=COLORS["text"], relief="flat", font=("Segoe UI", 9)
                 ).pack(side="left", fill="x", expand=True, ipady=4, padx=(0, 6))
        tk.Button(dir_frame, text="Examinar...", command=self._browse,
                  bg=COLORS["surface_2"], fg=COLORS["text"], relief="flat", padx=10, pady=4
                  ).pack(side="right")

        opts_row = tk.Frame(form, bg=COLORS["surface"])
        opts_row.pack(fill="x", pady=(8, 0))
        tk.Label(opts_row, text="Conexiones:", fg=COLORS["muted"], bg=COLORS["surface"]).pack(side="left")
        self.conn_var = tk.StringVar(value=str(parent.cfg["max_connections"]))
        tk.Spinbox(opts_row, from_=1, to=32, textvariable=self.conn_var, width=5,
                   bg=COLORS["bg"], fg=COLORS["text"], buttonbackground=COLORS["surface_2"],
                   relief="flat").pack(side="left", padx=(6, 18))

        self.paused_var = tk.BooleanVar(value=False)
        tk.Checkbutton(opts_row, text="Añadir en pausa", variable=self.paused_var,
                       bg=COLORS["surface"], fg=COLORS["text"], selectcolor=COLORS["bg"],
                       activebackground=COLORS["surface"], activeforeground=COLORS["text"]
                       ).pack(side="left")

        btns = tk.Frame(self, bg=COLORS["sidebar"], pady=10, padx=16)
        btns.pack(fill="x")
        tk.Button(btns, text="Cancelar", command=self.destroy,
                  bg=COLORS["surface_2"], fg=COLORS["text"], relief="flat", padx=14, pady=6
                  ).pack(side="right", padx=(8, 0))
        tk.Button(btns, text="Iniciar descarga", command=self._submit,
                  bg=COLORS["accent"], fg="#ffffff", relief="flat",
                  font=("Segoe UI", 9, "bold"), padx=16, pady=6).pack(side="right")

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
        options = {
            "dir": self.dir_var.get().strip() or self.parent.cfg["download_dir"],
            "max-connection-per-server": str(max(1, min(32, int(self.conn_var.get() or 16)))),
            "split": str(max(1, min(32, int(self.conn_var.get() or 16)))),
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
    def __init__(self, parent: "AriaFlowApp"):
        super().__init__(parent)
        self.parent = parent
        self.title("Descarga por lotes (IDM Batch)")
        self.geometry("560x380")
        self.configure(bg=COLORS["surface"])
        self.transient(parent)
        self.grab_set()

        tk.Label(self, text="Pega una URL por línea:", font=("Segoe UI", 11, "bold"),
                 fg=COLORS["text"], bg=COLORS["surface"]).pack(anchor="w", padx=16, pady=(14, 6))

        self.txt = tk.Text(self, bg=COLORS["bg"], fg=COLORS["text"], insertbackground=COLORS["text"],
                           relief="flat", font=("Consolas", 9))
        self.txt.pack(fill="both", expand=True, padx=16, pady=6)

        btns = tk.Frame(self, bg=COLORS["sidebar"], pady=10, padx=16)
        btns.pack(fill="x")
        tk.Button(btns, text="Importar .txt", command=self._import_file,
                  bg=COLORS["surface_2"], fg=COLORS["text"], relief="flat", padx=12, pady=6
                  ).pack(side="left")
        tk.Button(btns, text="Cancelar", command=self.destroy,
                  bg=COLORS["surface_2"], fg=COLORS["text"], relief="flat", padx=12, pady=6
                  ).pack(side="right", padx=(8, 0))
        tk.Button(btns, text="Añadir todas", command=self._submit,
                  bg=COLORS["accent"], fg="#fff", relief="flat", font=("Segoe UI", 9, "bold"),
                  padx=14, pady=6).pack(side="right")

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
    def __init__(self, parent: "AriaFlowApp"):
        super().__init__(parent)
        self.parent = parent
        self.title("Ajustes de AriaFlow")
        self.geometry("460x360")
        self.resizable(False, False)
        self.configure(bg=COLORS["surface"])
        self.transient(parent)
        self.grab_set()

        form = tk.Frame(self, bg=COLORS["surface"], padx=18, pady=14)
        form.pack(fill="both", expand=True)

        self.vars = {}
        fields = [
            ("Carpeta de descargas:", "download_dir"),
            ("Puerto RPC de aria2c:", "rpc_port"),
            ("Token secreto RPC (opcional):", "rpc_secret"),
            ("Conexiones por servidor (1-32):", "max_connections"),
            ("Descargas simultáneas:", "max_concurrent"),
            ("Límite global KB/s (0 = sin límite):", "speed_limit_kb"),
        ]
        for label, key in fields:
            tk.Label(form, text=label, fg=COLORS["muted"], bg=COLORS["surface"],
                     font=("Segoe UI", 9)).pack(anchor="w", pady=(5, 2))
            v = tk.StringVar(value=str(parent.cfg.get(key, "")))
            self.vars[key] = v
            tk.Entry(form, textvariable=v, bg=COLORS["bg"], fg=COLORS["text"],
                     insertbackground=COLORS["text"], relief="flat",
                     show="*" if key == "rpc_secret" else "").pack(fill="x", ipady=4)

        btns = tk.Frame(self, bg=COLORS["sidebar"], pady=10, padx=18)
        btns.pack(fill="x")
        tk.Button(btns, text="Cancelar", command=self.destroy,
                  bg=COLORS["surface_2"], fg=COLORS["text"], relief="flat", padx=12, pady=6
                  ).pack(side="right", padx=(8, 0))
        tk.Button(btns, text="Guardar", command=self._save,
                  bg=COLORS["accent"], fg="#fff", relief="flat", font=("Segoe UI", 9, "bold"),
                  padx=14, pady=6).pack(side="right")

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


class AriaFlowApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("AriaFlow Pro — Descargador Nativo aria2c")
        self.geometry("1120x660")
        self.minsize(900, 520)
        self.configure(bg=COLORS["bg"])

        self.cfg = load_config()
        self.rpc_url = f"http://{self.cfg['rpc_host']}:{self.cfg['rpc_port']}/jsonrpc"
        self.aria_proc: subprocess.Popen | None = None
        self.items_by_gid: dict[str, dict] = {}
        self.all_items: list[dict] = []
        self.active_filter = "all"
        self.running = True

        self._setup_styles()
        self._build_ui()
        self._bind_shortcuts()
        self.protocol("WM_DELETE_WINDOW", self._on_close)

        threading.Thread(target=self._ensure_aria2, daemon=True).start()
        self.after(400, self._poll_loop)

    def _setup_styles(self):
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("Treeview",
                        background=COLORS["surface"],
                        foreground=COLORS["text"],
                        fieldbackground=COLORS["surface"],
                        rowheight=30,
                        borderwidth=0,
                        font=("Segoe UI", 9))
        style.configure("Treeview.Heading",
                        background=COLORS["surface_2"],
                        foreground=COLORS["muted"],
                        font=("Segoe UI", 9, "bold"),
                        borderwidth=0,
                        padding=6)
        style.map("Treeview",
                  background=[("selected", "#2563eb")],
                  foreground=[("selected", "#ffffff")])

    def _build_ui(self):
        # Top toolbar
        toolbar = tk.Frame(self, bg=COLORS["sidebar"], padx=14, pady=10, highlightthickness=1,
                           highlightbackground=COLORS["border"])
        toolbar.pack(fill="x")

        brand = tk.Frame(toolbar, bg=COLORS["sidebar"])
        brand.pack(side="left", padx=(0, 18))
        tk.Label(brand, text="↓", font=("Segoe UI", 16, "bold"),
                 fg="#ffffff", bg=COLORS["accent"], width=2, pady=2).pack(side="left", padx=(0, 8))
        tk.Label(brand, text="AriaFlow", font=("Segoe UI", 13, "bold"),
                 fg=COLORS["text"], bg=COLORS["sidebar"]).pack(side="left")

        def tbtn(text, cmd, primary=False, danger=False):
            bg = COLORS["accent"] if primary else (COLORS["red_bg"] if danger else COLORS["surface_2"])
            fg = "#ffffff" if primary else ("#fca5a5" if danger else COLORS["text"])
            b = tk.Button(toolbar, text=text, command=cmd, bg=bg, fg=fg, relief="flat",
                          font=("Segoe UI", 9, "bold" if primary else "normal"),
                          padx=11, pady=6, cursor="hand2", activebackground=COLORS["accent_hover"])
            b.pack(side="left", padx=3)
            return b

        tbtn("+ Añadir URL", lambda: AddDownloadDialog(self), primary=True)
        tbtn("Lote", lambda: BatchDialog(self))
        tbtn("Reanudar", lambda: self._action_selected("unpause"))
        tbtn("Pausar", lambda: self._action_selected("pause"))
        tbtn("Eliminar", lambda: self._action_selected("remove"), danger=True)
        tbtn("Limpiar", self._purge)
        tbtn("Límite vel.", self._quick_speed_limit)
        tbtn("Ajustes", lambda: SettingsDialog(self))

        # Status badge on right
        self.status_var = tk.StringVar(value="● Conectando")
        self.status_lbl = tk.Label(toolbar, textvariable=self.status_var, bg=COLORS["sidebar"],
                                   fg=COLORS["amber"], font=("Segoe UI", 9, "bold"))
        self.status_lbl.pack(side="right", padx=(10, 0))

        # Body split: Sidebar + Main
        body = tk.Frame(self, bg=COLORS["bg"])
        body.pack(fill="both", expand=True)

        # Sidebar
        sidebar = tk.Frame(body, bg=COLORS["sidebar"], width=200, padx=10, pady=12,
                           highlightthickness=1, highlightbackground=COLORS["border"])
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)

        self.filter_btns: dict[str, tk.Button] = {}

        def add_section(title):
            tk.Label(sidebar, text=title, font=("Segoe UI", 8, "bold"),
                     fg=COLORS["muted"], bg=COLORS["sidebar"], anchor="w"
                     ).pack(fill="x", padx=6, pady=(10, 4))

        def add_filter(key, label):
            b = tk.Button(sidebar, text=label, anchor="w", relief="flat",
                          bg=COLORS["accent"] if key == "all" else COLORS["sidebar"],
                          fg="#ffffff" if key == "all" else COLORS["text"],
                          font=("Segoe UI", 9), padx=10, pady=6, cursor="hand2",
                          command=lambda k=key: self._set_filter(k))
            b.pack(fill="x", pady=1)
            self.filter_btns[key] = b

        add_section("ESTADO")
        add_filter("all", "Todas las descargas")
        add_filter("active", "Descargando")
        add_filter("waiting", "En espera")
        add_filter("paused", "Pausadas")
        add_filter("complete", "Finalizadas")
        add_filter("error", "Con error")

        add_section("CATEGORÍAS")
        for cat in ("Video", "Audio", "Documentos", "Comprimidos", "Programas", "Otros"):
            add_filter(f"cat:{cat}", cat)

        # Main area
        main = tk.Frame(body, bg=COLORS["bg"], padx=12, pady=10)
        main.pack(side="left", fill="both", expand=True)

        # Table
        table_wrap = tk.Frame(main, bg=COLORS["surface"], highlightthickness=1,
                              highlightbackground=COLORS["border"])
        table_wrap.pack(fill="both", expand=True)

        cols = ("name", "category", "status", "progress", "size", "speed", "eta", "conns")
        self.tree = ttk.Treeview(table_wrap, columns=cols, show="headings", selectmode="browse")
        headers = [
            ("name", "Nombre del archivo", 290, "w"),
            ("category", "Tipo", 90, "center"),
            ("status", "Estado", 100, "center"),
            ("progress", "Progreso", 75, "center"),
            ("size", "Tamaño", 130, "center"),
            ("speed", "Velocidad", 95, "center"),
            ("eta", "ETA", 75, "center"),
            ("conns", "Conex.", 55, "center"),
        ]
        for key, label, width, anchor in headers:
            self.tree.heading(key, text=label)
            self.tree.column(key, width=width, anchor=anchor)

        self.tree.pack(side="left", fill="both", expand=True)
        self.tree.bind("<<TreeviewSelect>>", self._update_details)

        vsb = ttk.Scrollbar(table_wrap, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)
        vsb.pack(side="right", fill="y")

        # Details panel
        details = tk.Frame(main, bg=COLORS["surface"], padx=12, pady=8, highlightthickness=1,
                           highlightbackground=COLORS["border"])
        details.pack(fill="x", pady=(10, 0))

        self.detail_var = tk.StringVar(value="Selecciona una descarga para ver sus detalles.")
        tk.Label(details, textvariable=self.detail_var, fg=COLORS["muted"], bg=COLORS["surface"],
                 font=("Segoe UI", 8), anchor="w").pack(side="left", fill="x", expand=True)
        tk.Button(details, text="Abrir carpeta", command=self._open_selected_folder,
                  bg=COLORS["surface_2"], fg=COLORS["text"], relief="flat",
                  font=("Segoe UI", 8), padx=10, pady=4, cursor="hand2").pack(side="right")

        # Footer stats bar
        footer = tk.Frame(self, bg=COLORS["sidebar"], padx=14, pady=6, highlightthickness=1,
                          highlightbackground=COLORS["border"])
        footer.pack(fill="x")

        self.speed_var = tk.StringVar(value="↓ 0 B/s  |  ↑ 0 B/s  |  Activas: 0  |  En espera: 0")
        tk.Label(footer, textvariable=self.speed_var, fg=COLORS["accent"],
                 bg=COLORS["sidebar"], font=("Segoe UI", 9, "bold")).pack(side="left")

        self.dir_var = tk.StringVar(value="")
        self._update_footer_dir()
        tk.Label(footer, textvariable=self.dir_var, fg=COLORS["muted"],
                 bg=COLORS["sidebar"], font=("Segoe UI", 8)).pack(side="right")

    def _update_footer_dir(self):
        lim = self.cfg.get("speed_limit_kb", 0)
        lim_txt = f"Límite: {lim} KB/s" if lim > 0 else "Sin límite"
        self.dir_var.set(f"{lim_txt}  •  Carpeta: {self.cfg['download_dir']}")

    def _bind_shortcuts(self):
        self.bind("<Control-n>", lambda _e: AddDownloadDialog(self))
        self.bind("<Delete>", lambda _e: self._action_selected("remove"))

    def _set_filter(self, key: str):
        self.active_filter = key
        for k, btn in self.filter_btns.items():
            if k == key:
                btn.configure(bg=COLORS["accent"], fg="#ffffff")
            else:
                btn.configure(bg=COLORS["sidebar"], fg=COLORS["text"])
        self._render_items()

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
        self.speed_var.set(
            f"↓ {format_bytes(stat.get('downloadSpeed'))}/s  |  "
            f"↑ {format_bytes(stat.get('uploadSpeed'))}/s  |  "
            f"Activas: {stat.get('numActive', 0)}  |  "
            f"En espera: {stat.get('numWaiting', 0)}"
        )
        self.all_items = items
        self.items_by_gid = {it["gid"]: it for it in items}
        self._render_items()

    def _render_items(self):
        selected = self.tree.selection()
        selected_gid = selected[0] if selected else None

        self.tree.delete(*self.tree.get_children())
        labels = {
            "active": "Descargando", "waiting": "En espera", "paused": "Pausada",
            "complete": "Completada", "error": "Error", "removed": "Eliminada",
        }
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

            total = int(item.get("totalLength") or 0)
            done = int(item.get("completedLength") or 0)
            speed = int(item.get("downloadSpeed") or 0)
            pct = f"{(done / total * 100):.1f}%" if total > 0 else ("100%" if st == "complete" else "0%")
            size = f"{format_bytes(done)} / {format_bytes(total) if total else '?'}"
            spd = f"{format_bytes(speed)}/s" if st == "active" else "-"
            eta = format_eta(total - done, speed) if st == "active" else "--"
            conns = item.get("connections", "0") if st == "active" else "-"
            self.tree.insert("", "end", iid=item["gid"],
                             values=(name, cat, labels.get(st, st), pct, size, spd, eta, conns))

        if selected_gid and self.tree.exists(selected_gid):
            self.tree.selection_set(selected_gid)

    def _update_details(self, _event=None):
        sel = self.tree.selection()
        if not sel:
            self.detail_var.set("Selecciona una descarga para ver sus detalles.")
            return
        item = self.items_by_gid.get(sel[0], {})
        file_info = (item.get("files") or [{}])[0]
        path = file_info.get("path") or self.cfg["download_dir"]
        err = item.get("errorMessage")
        if err:
            self.detail_var.set(f"Error: {err}  |  Ruta: {path}")
        else:
            self.detail_var.set(f"Archivo: {extract_name(item)}  |  Ruta: {path}")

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
    app = AriaFlowApp()
    app.mainloop()
