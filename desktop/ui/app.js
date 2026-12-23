const state = {
  rpcUrl: "http://127.0.0.1:6800/jsonrpc",
  rpcSecret: "",
  filter: "all",
  items: [],
};

const els = {
  statusDot: document.getElementById("statusDot"),
  statusText: document.getElementById("statusText"),
  globalDown: document.getElementById("globalDown"),
  globalUp: document.getElementById("globalUp"),
  activeCount: document.getElementById("activeCount"),
  urlInput: document.getElementById("urlInput"),
  filenameInput: document.getElementById("filenameInput"),
  addBtn: document.getElementById("addBtn"),
  resumeAllBtn: document.getElementById("resumeAllBtn"),
  pauseAllBtn: document.getElementById("pauseAllBtn"),
  clearDoneBtn: document.getElementById("clearDoneBtn"),
  downloadList: document.getElementById("downloadList"),
  downloadDir: document.getElementById("downloadDir"),
  rpcUrl: document.getElementById("rpcUrl"),
};

function formatBytes(bytes) {
  const n = Number(bytes) || 0;
  if (n < 1024) return `${n} B`;
  const units = ["KB", "MB", "GB", "TB"];
  let val = n / 1024;
  let i = 0;
  while (val >= 1024 && i < units.length - 1) {
    val /= 1024;
    i++;
  }
  return `${val.toFixed(val >= 100 ? 0 : 1)} ${units[i]}`;
}

function formatEta(remaining, speed) {
  if (!speed || speed <= 0 || remaining <= 0) return "--";
  const s = Math.ceil(remaining / speed);
  if (s < 60) return `${s}s`;
  const m = Math.floor(s / 60);
  if (m < 60) return `${m}m ${s % 60}s`;
  const h = Math.floor(m / 60);
  return `${h}h ${m % 60}m`;
}

function extractName(item) {
  const file = item.files?.[0];
  if (file?.path) {
    const parts = file.path.split(/[\\/]/);
    if (parts[parts.length - 1]) return parts[parts.length - 1];
  }
  const uri = file?.uris?.[0]?.uri || "";
  if (uri) {
    try {
      const last = new URL(uri).pathname.split("/").pop();
      if (last) return decodeURIComponent(last);
    } catch {
      return uri.slice(0, 64);
    }
  }
  return item.bittorrent?.info?.name || `GID ${item.gid}`;
}

async function rpcCall(method, params = []) {
  const finalParams = state.rpcSecret ? [`token:${state.rpcSecret}`, ...params] : params;
  const res = await fetch(state.rpcUrl, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      jsonrpc: "2.0",
      id: "ariaflow",
      method,
      params: finalParams,
    }),
  });
  const data = await res.json();
  if (data.error) throw new Error(data.error.message || "Error RPC");
  return data.result;
}

async function loadConfig() {
  try {
    const res = await fetch("/api/config", { cache: "no-store" });
    if (res.ok) {
      const cfg = await res.json();
      state.rpcUrl = cfg.rpc_url;
      state.rpcSecret = cfg.rpc_secret || "";
      els.downloadDir.textContent = cfg.download_dir || "-";
      els.rpcUrl.textContent = state.rpcUrl;
    }
  } catch {
    els.rpcUrl.textContent = state.rpcUrl;
  }
}

async function refresh() {
  try {
    const fields = [
      "gid", "status", "totalLength", "completedLength",
      "downloadSpeed", "uploadSpeed", "connections", "files", "errorMessage", "bittorrent",
    ];
    const [stat, active, waiting, stopped] = await Promise.all([
      rpcCall("aria2.getGlobalStat"),
      rpcCall("aria2.tellActive", [fields]),
      rpcCall("aria2.tellWaiting", [0, 100, fields]),
      rpcCall("aria2.tellStopped", [0, 100, fields]),
    ]);

    els.statusDot.className = "dot online";
    els.statusText.textContent = "Conectado";
    els.globalDown.textContent = `${formatBytes(stat.downloadSpeed)}/s`;
    els.globalUp.textContent = `${formatBytes(stat.uploadSpeed)}/s`;
    els.activeCount.textContent = stat.numActive;

    state.items = [...active, ...waiting, ...stopped];
    renderList();
  } catch {
    els.statusDot.className = "dot offline";
    els.statusText.textContent = "Desconectado";
  }
}

function escapeHtml(str) {
  return String(str)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function statusLabel(s) {
  const map = {
    active: "Descargando",
    waiting: "En espera",
    paused: "Pausada",
    complete: "Completada",
    error: "Error",
    removed: "Eliminada",
  };
  return map[s] || s;
}

function renderList() {
  const filtered = state.items.filter((item) => {
    if (state.filter === "all") return true;
    if (state.filter === "active") return item.status === "active";
    if (state.filter === "waiting") return item.status === "waiting" || item.status === "paused";
    if (state.filter === "stopped") return ["complete", "error", "removed"].includes(item.status);
    return true;
  });

  if (!filtered.length) {
    els.downloadList.innerHTML = `<div class="empty-state">No hay descargas en esta vista.</div>`;
    return;
  }

  els.downloadList.innerHTML = filtered
    .map((item) => {
      const total = Number(item.totalLength) || 0;
      const done = Number(item.completedLength) || 0;
      const speed = Number(item.downloadSpeed) || 0;
      const pct = total > 0 ? Math.min(100, (done / total) * 100) : item.status === "complete" ? 100 : 0;
      const eta = item.status === "active" ? formatEta(total - done, speed) : "--";
      const fillClass = item.status === "complete" ? "complete" : item.status === "error" ? "error" : "";

      const canPause = item.status === "active" || item.status === "waiting";
      const canResume = item.status === "paused";
      const isStopped = ["complete", "error", "removed"].includes(item.status);

      return `
        <article class="item" data-gid="${escapeHtml(item.gid)}">
          <div class="item-head">
            <div class="item-name">${escapeHtml(extractName(item))}</div>
            <span class="badge ${escapeHtml(item.status)}">${escapeHtml(statusLabel(item.status))}</span>
          </div>
          <div class="progress-track">
            <div class="progress-fill ${fillClass}" style="width:${pct.toFixed(1)}%"></div>
          </div>
          <div class="item-foot">
            <div class="item-meta">
              <span>${pct.toFixed(1)}%</span>
              <span>${formatBytes(done)} / ${total > 0 ? formatBytes(total) : "?"}</span>
              ${item.status === "active" ? `<span>↓ ${formatBytes(speed)}/s</span><span>ETA: ${eta}</span><span>Conex.: ${item.connections || 0}</span>` : ""}
              ${item.errorMessage ? `<span style="color:#fca5a5">${escapeHtml(item.errorMessage)}</span>` : ""}
            </div>
            <div class="item-actions">
              ${canPause ? `<button class="btn ghost small" data-action="pause">Pausar</button>` : ""}
              ${canResume ? `<button class="btn primary small" data-action="resume">Reanudar</button>` : ""}
              <button class="btn danger small" data-action="${isStopped ? "purge" : "remove"}">Eliminar</button>
            </div>
          </div>
        </article>`;
    })
    .join("");
}

async function addDownload() {
  const url = els.urlInput.value.trim();
  if (!url) return;
  const options = {};
  const name = els.filenameInput.value.trim();
  if (name) options.out = name;
  try {
    await rpcCall("aria2.addUri", [[url], options]);
    els.urlInput.value = "";
    els.filenameInput.value = "";
    await refresh();
  } catch (err) {
    alert(`Error al añadir descarga: ${err.message}`);
  }
}

els.addBtn.addEventListener("click", addDownload);
els.urlInput.addEventListener("keydown", (e) => {
  if (e.key === "Enter") addDownload();
});
els.resumeAllBtn.addEventListener("click", async () => {
  await rpcCall("aria2.unpauseAll");
  await refresh();
});
els.pauseAllBtn.addEventListener("click", async () => {
  await rpcCall("aria2.pauseAll");
  await refresh();
});
els.clearDoneBtn.addEventListener("click", async () => {
  await rpcCall("aria2.purgeDownloadResult");
  await refresh();
});

document.querySelectorAll(".tab").forEach((tab) => {
  tab.addEventListener("click", () => {
    document.querySelectorAll(".tab").forEach((t) => t.classList.remove("active"));
    tab.classList.add("active");
    state.filter = tab.dataset.filter;
    renderList();
  });
});

els.downloadList.addEventListener("click", async (e) => {
  const btn = e.target.closest("button[data-action]");
  if (!btn) return;
  const card = btn.closest(".item");
  const gid = card?.dataset.gid;
  if (!gid) return;
  const action = btn.dataset.action;
  try {
    if (action === "pause") await rpcCall("aria2.pause", [gid]);
    if (action === "resume") await rpcCall("aria2.unpause", [gid]);
    if (action === "remove") await rpcCall("aria2.remove", [gid]);
    if (action === "purge") await rpcCall("aria2.removeDownloadResult", [gid]);
    await refresh();
  } catch (err) {
    alert(`Error: ${err.message}`);
  }
});

(async () => {
  await loadConfig();
  await refresh();
  setInterval(refresh, 1200);
})();
