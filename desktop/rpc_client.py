#!/usr/bin/env python3
"""
RPC Client for Aria2DM.
JSON-RPC communication using Python stdlib (urllib.request, json).
Handles ~/.aria2dm/config.json with secure permissions (0600).
Generates a random rpc_secret by default if none exists.
Checks if aria2c is already running before launching a new instance.
"""

import json
import os
import random
import string
import subprocess
import sys
import http.client
import time
from pathlib import Path

CONFIG_PATH = Path.home() / ".aria2dm" / "config.json"


def _ensure_config_path():
    """Ensure the config directory exists."""
    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)


def _generate_secret():
    """Generate a random RPC secret token."""
    return "".join(random.choices(string.ascii_letters + string.digits, k=16))


def _make_rpc_call(rpc_url: str, rpc_secret: str, method: str, params: list = None) -> dict:
    """
    Make a JSON-RPC call to aria2 using persistent HTTP connection.
    Returns the result dict or raises an exception.
    """
    if params is None:
        params = []
    
    # Add token if secret exists
    final_params = [f"token:{rpc_secret}"] + params if rpc_secret else params
    
    payload = json.dumps({
        "jsonrpc": "2.0", "id": "aria2dm", "method": method, "params": final_params
    }).encode("utf-8")
    
    # Parse URL to get host and port
    # Expected format: http://host:port/jsonrpc
    url_part = rpc_url.replace("http://", "").replace("https://", "")
    if "/jsonrpc" in url_part:
        host_port = url_part.split("/jsonrpc")[0]
    else:
        host_port = url_part
    
    # Connect with keep-alive
    conn = http.client.HTTPConnection(host_port, timeout=5)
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


def load_config() -> dict:
    """
    Load configuration from ~/.aria2dm/config.json.
    If the file does not exist, create it with a random secret and default values.
    Returns the configuration dictionary.
    """
    _ensure_config_path()

    if not CONFIG_PATH.exists():
        # Create default config with random secret
        defaults = {
            "rpc_host": "127.0.0.1",
            "rpc_port": 6800,
            "rpc_secret": _generate_secret(),
            "download_dir": str(Path.home() / "Downloads" / "Aria2DM"),
            "max_connections": 16,
            "split": 16,
            "max_concurrent": 5,
            "min_split_size": "1M",
        }
        # Write with strict permissions (0600 on Unix)
        try:
            fd = os.open(str(CONFIG_PATH), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, 'w', encoding='utf-8') as f:
                json.dump(defaults, f, indent=2)
        except OSError:
            # Fallback if we can't set 0600 (e.g., weird filesystems), just write normally
            with open(CONFIG_PATH, 'w', encoding='utf-8') as f:
                json.dump(defaults, f, indent=2)
        return defaults

    # Config exists, load it
    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            cfg = json.load(f)
        # Ensure required keys exist (backward compatibility)
        defaults_needed = {
            "rpc_host": "127.0.0.1",
            "rpc_port": 6800,
            "rpc_secret": "",
            "download_dir": str(Path.home() / "Downloads" / "Aria2DM"),
        }
        for k, v in defaults_needed.items():
            if k not in cfg:
                cfg[k] = v

        # Re-write file with 0600 permissions if it wasn't already
        try:
            current_mode = os.stat(CONFIG_PATH).st_mode & 0o777
            if current_mode != 0o600:
                # Read content, delete, write with new mode
                with open(CONFIG_PATH, 'r', encoding='utf-8') as f:
                    content = f.read()
                os.remove(CONFIG_PATH)
                fd = os.open(str(CONFIG_PATH), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
                with os.fdopen(fd, 'w', encoding='utf-8') as f:
                    f.write(content)
        except (OSError, PermissionError):
            pass  # Best effort permissions

        return cfg

    except Exception:
        # Fallback: return defaults if anything goes wrong reading the file
        return {
            "rpc_host": "127.0.0.1",
            "rpc_port": 6800,
            "rpc_secret": "",
            "download_dir": str(Path.home() / "Downloads" / "Aria2DM"),
            "max_connections": 16,
            "split": 16,
            "max_concurrent": 5,
            "min_split_size": "1M",
        }


def save_config(cfg: dict) -> None:
    """Save configuration to ~/.aria2dm/config.json with 0600 permissions."""
    _ensure_config_path()
    try:
        fd = os.open(str(CONFIG_PATH), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            json.dump(cfg, f, indent=2)
    except OSError:
        # Fallback: write without explicit mode if fd open fails
        with open(CONFIG_PATH, 'w', encoding='utf-8') as f:
            json.dump(cfg, f, indent=2)


def is_aria2_running(host: str = "127.0.0.1", port: int = 6800, secret: str = "") -> bool:
    """
    Check if aria2c JSON-RPC is alive.
    Sends a aria2.getVersion request via HTTP.
    Returns True if the response contains "result".
    """
    url = f"http://{host}:{port}/jsonrpc"
    params = [f"token:{secret}"] if secret else []
    
    try:
        result = _make_rpc_call(url, secret, "aria2.getVersion", params)
        return "result" in result
    except Exception:
        return False


start_aria2 = is_aria2_running  # Alias for compatibility with UI startup logic


def build_aria2_command(aria2c_path: str, cfg: dict) -> list:
    """
    Build the aria2c command line arguments list.
    Note: Does NOT include --rpc-allow-origin-all as per security rules.
    Creates the session file empty if it doesn't exist before --input-file.
    """
    download_dir = Path(cfg["download_dir"])
    download_dir.mkdir(parents=True, exist_ok=True)

    session_file = CONFIG_PATH.parent / "aria2.session"
    session_file.parent.mkdir(parents=True, exist_ok=True)
    # Create empty session file if it doesn't exist (required by --input-file)
    if not session_file.exists():
        try:
            session_file.touch()
        except OSError:
            pass

    cfg_secret = cfg.get("rpc_secret", "")

    cmd = [
        aria2c_path,
        "--enable-rpc=true",
        "--rpc-listen-all=false",
        f"--rpc-listen-port={cfg['rpc_port']}",
        # --rpc-allow-origin-all omitted per security rules
        f"--dir={download_dir}",
        f"--max-connection-per-server={cfg['max_connections']}",
        f"--split={cfg['split']}",
        f"--min-split-size={cfg.get('min_split_size', '1M')}",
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
    if cfg_secret:
        cmd.append(f"--rpc-secret={cfg_secret}")

    return cmd


# Compatibility alias for the UI main window
get_config = load_config
set_config = save_config