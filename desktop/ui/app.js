/* ===========================
   Aria2DM — Desktop UI (Vanilla JS)
   Zero dependencies, incremental DOM, keyboard friendly.
   =========================== */

const state = {
  rpcUrl: "http://127.0.0.1:6800/jsonrpc",
  rpcSecret: "",
  filter: "all",
  items: [],         // {gid, status, totalLength, completedLength, downloadSpeed, uploadSpeed, connections, errorMessage, bittorrent}
  downloadDir: "",
};

const els = {
  statusDot: document.getElementById("statusDot"),
  statusText: document.getElementById("statusText"),
  globalDown: document.getElementById("globalDown"),
  globalUp: document.getElementById("globalUp"),
  activeCount: document.getElementById("activeCount"),
  downloadDir: document.getElementById("downloadDir"),
  rpcUrl: document.getElementById("rpcUrl"),

  urlInput: document.getElementById("urlInput"),
  filenameInput: document.getElementById("filenameInput"),
  addBtn: document.getElementById("addBtn"),

  resumeAllBtn: document.getElementById("resumeAllBtn"),
  pauseAllBtn: document.getElementById("pauseAllBtn"),
  clearDoneBtn: document.getElementById("clearDoneBtn"),

  downloadList: document.getElementById("downloadList"),
  tabButtons: document.querySelectorAll(".tab"),
};

let animId = null;       // para requestAnimationFrame del sparkline
let sparkCtx = null;     // canvas ref (opcional, si quieres añadir después)
let rpcInFlight = 0;     // contador para evitar races en refresh

/* --- Helpers --- */

function formatBytes(n) {
  const bytes = Number(n) || 0;
  if (bytes < 1024) return `${bytes} B`;
  const units = ["KB", "MB", "GB", "TB"];
  let v = bytes / 1024, i = 0;
  while (v >= 1024 && i < units.length - 1) { v /= 1024; i++; }
  return `${v.toFixed(v >= 100 ? 0 : 1)} ${units[i]}`;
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

// Escapar HTML y usarlo solo con textContent
function e(str) {
  return String(str)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

// Estado visual de un item
function statusClass(status) {
  return status === "complete" ? "complete"
    : status === "error" ? "error"
    : status === "paused" ? "paused"
    : status === "waiting" ? "waiting"
    : "";
}

// Construye un nodo <article> por GID (inmutable / incremental)
function buildItemNode(item) {
  const total = Number(item.totalLength) || 0;
  const done = Number(item.completedLength) || 0;
  const speed = Number(item.downloadSpeed) || 0;
  const pct = total > 0 ? Math.min(100, (done / total) * 100) : item.status === "complete" ? 100 : 0;
  const eta = item.status === "active" ? formatEta(total - done, speed) : "--";
  const cls = statusClass(item.status);
  const canPause = item.status === "active" || item.status === "waiting";
  const canResume = item.status === "paused";
  const isStopped = ["complete", "error", "removed"].includes(item.status);

  const gid = item.gid || "unknown";

  // Nombre del archivo (extractor robusto)
  let name = "archivo desconocido";
  const file = item.files?.[0];
  if (file && file.path) {
    name = Path(file.path).name;
  } else if (item.bittorrent && item.bittorrent.info && item.bittorrent.info.name) {
    name = item.bittorrent.info.name;
  } else {
    const uri = item.uris?.[0]?.uri || "";
    if (uri) try { name = new URL(uri).pathname.split("/").pop() || uri; } catch { name = uri.slice(0, 40); }
  }

  // Badge
  const badgeMap = {
    active: "Descargando", waiting: "En espera", paused: "Pausada",
    complete: "Completada", error: "Error", removed: "Eliminada",
  };
  const badgeText = badgeMap[item.status] || item.status;

  // Botones visibles
  const pauseBtn = canPause ? `<button class="btn ghost small" data-action="pause">Pausar</button>` : "";
  const resumeBtn = canResume ? `<button class="btn primary small" data-action="resume">Reanudar</button>` : "";
  const removeBtn = isStopped ? `<button class="btn danger small" data-action="remove">Eliminar</button>` : "";
  const retryBtn = item.errorMessage ? `<button class="btn ghost small" data-action="retry">Reintentar</button>` : "";

  return `
<article class="item" data-gid="${e(gid)}" aria-label="Descarga ${e(gid)} - ${e(badgeText)}">
  <div class="item-head">
    <div class="item-name" title="${e(name)}">${e(name)}</div>
    <span class="badge ${cls}">${e(badgeText)}</span>
  </div>

  <div class="progress-track">
    <div class="progress-fill ${cls}" style="width:${pct.toFixed(1)}%"></div>
  </div>

  <div class="item-foot">
    <div class="item-meta">
      <span>${pct.toFixed(1)}%</span>
      <span>${formatBytes(done)} / ${total > 0 ? formatBytes(total) : "?"}</span>
      ${item.status === "active"
        ? `<span>↓ ${formatBytes(speed)}/s</span><span>ETA: ${eta}</span><span>Conex.: ${item.connections || 0}</span>`
        : ""}
      ${item.errorMessage ? `<span style="color:#fca5a5">${e(item.errorMessage)}</span>` : ""}
    </div>

    <div class="item-actions">
      ${pauseBtn}
      ${resumeBtn}
      ${retryBtn}
      ${removeBtn}
    </div>
  </div>
</article>`;
}

// Reemplaza/inserta un item en la lista por su GID (sin reflow completo)
function upsertItem(gid, item) {
  const exists = document.querySelector(`[data-gid="${gid}"]`);
  if (exists) {
    // Actualiza solo el contenido (reflow mínimo)
    exists.innerHTML = buildItemNode(item).trim();
    return; // no re-renderizar toda la lista
  }
  // Nuevo item: inserción al final
  const article = document.createElement("article");
  article.className = "item";
  article.dataset.gid = gid;
  article.innerHTML = buildItemNode(item);
  els.downloadList.appendChild(article);
}

// Elimina un item por GID
function removeItem(gid) {
  const el = document.querySelector(`[data-gid="${gid}"]`);
  if (el) el.remove();
}

// Renderiza la lista filtrada (solo cambia lo necesario)
function renderList() {
  const filtered = state.items.filter(it => {
    if (state.filter === "all") return true;
    if (state.filter === "active") return it.status === "active";
    if (state.filter === "waiting") return it.status === "waiting" || it.status === "paused";
    if (state.filter === "stopped") return ["complete", "error", "removed"].includes(it.status);
    return true;
  });

  // Limpiar y volver a insertar solo lo necesario
  // Strategy: recolocar todos los nodos filtrados al final para evitar DOM thrashing excesivo
  els.downloadList.innerHTML = "";

  if (!filtered.length) {
    els.downloadList.innerHTML = `<div class="empty-state">No hay descargas en esta vista.</div>`;
    return;
  }

  filtered.forEach(it => upsertItem(it.gid, it));
}

// --- RPC calls ---

async function rpcCall(method, params = []) {
  const finalParams = state.rpcSecret
    ? [`token:${state.rpcSecret}`, ...params]
    : params;
  const res = await fetch(state.rpcUrl, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      jsonrpc: "2.0", id: "aria2dm", method, params: finalParams,
    }),
  });
  const data = await res.json();
  if (data.error) throw new Error(data.error.message || "Error RPC de aria2c");
  return data.result;
}

// --- UI updates ---

async function refreshStats() {
  try {
    const [stat, active, waiting, stopped] = await Promise.all([
      rpcCall("aria2.getGlobalStat"),
      rpcCall("aria2.tellActive", ["gid", "status", "totalLength", "completedLength", "downloadSpeed", "uploadSpeed", "connections", "files", "bittorrent", "errorMessage"]),
      rpcCall("aria2.tellWaiting", [0, 200, ["gid", "status", "totalLength", "completedLength", "downloadSpeed", "uploadSpeed", "connections", "files", "bittorrent", "errorMessage"]]),
      rpcCall("aria2.tellStopped", [0, 200, ["gid", "status", "totalLength", "completedLength", "downloadSpeed", "uploadSpeed", "connections", "files", "bittorrent", "errorMessage"]]),
    ]);

    // Estado de conexión
    els.statusDot.className = "dot online";
    els.statusText.textContent = "Conectado";

    // KPI globales (tabular-nums en CSS ya los formatea)
    els.globalDown.textContent = formatBytes(stat.downloadSpeed) + "/s";
    els.globalUp.textContent = formatBytes(stat.uploadSpeed) + "/s";
    els.activeCount.textContent = stat.numActive;

    // Mezclar activos + esperando + detenidos en un array plano
    state.items = [...active, ...waiting, ...stopped];

    // Filtrar y renderizar
    renderList();
  } catch {
    els.statusDot.className = "dot offline";
    els.statusText.textContent = "Desconectado";
    els.globalDown.textContent = "0 B/s";
    els.globalUp.textContent = "0 B/s";
    els.activeCount.textContent = "0";
    state.items = [];
    els.downloadList.innerHTML = `<div class="empty-state">No hay descargas aún. Usa "+ Descargar" o la extensión de Chrome.</div>`;
  }
}

// --- Event handlers ---

function handleAdd() {
  const url = els.urlInput.value.trim();
  if (!url) return;
  // Añadir una sola URL por vez (multificheros por línea se pueden hacer después)
  rpcCall("aria2.addUri", [[url], { "dir": state.downloadDir || undefined }])
    .then(() => {
      els.urlInput.value = "";
      refreshStats();
      // Toast sutil (solo consola / notificación del SO si quieres)
      console.log("Descarga añadida:", url);
    })
    .catch(err => {
      console.error("Error al añadir:", err.message);
      // TODO: mostrar toast en la UI
    });
}

function handleFilter(e) {
  const btn = e.target.closest(".tab");
  if (!btn) return;
  els.tabButtons.forEach(b => b.classList.remove("active"));
  btn.classList.add("active");
  state.filter = btn.dataset.filter;
  renderList();
}

function handleAction(e) {
  const btn = e.target.closest("[data-action]");
  if (!btn) return;
  const action = btn.dataset.action;
  const gid = btn.closest(".item")?.dataset.gid;
  if (!gid) return;

  const methodMap = {
    pause: "aria2.pause",
    resume: "aria2.unpause",
    remove: "aria2.remove",
    retry: "aria2.removeDownloadResult", // o aria2.remove si prefieres
  };

  rpcCall(methodMap[action], [gid])
    .then(() => refreshStats())
    .catch(err => console.error("Acción fallida:", err.message));
}

// Teclado: / foco en input, N = nueva descarga, Esc = cierra modales/alerts
document.addEventListener("keydown", e => {
  if (e.key === "/") {
    e.preventDefault();
    els.urlInput.focus();
  }
  if (e.key === "Escape") {
    // Cerrar cualquier modal/panel abierto (no hay modales ahora, pero mantener por consistencia)
    const openModals = document.querySelector(".modal:focus");
    if (openModals) openModals.blur();
  }
  if (e.key === "n" && (e.ctrlKey || e.metaKey)) {
    e.preventDefault();
    els.urlInput.focus();
    handleAdd();
  }
});

// Bindings UI
els.addBtn.addEventListener("click", handleAdd);
els.tabButtons.forEach(b => b.addEventListener("click", handleFilter));
els.downloadList.addEventListener("click", handleAction);

// Inicializar
loadConfig();
refreshStats(); // primera carga
setInterval(refreshStats, 2000); // polling cada 2s

/* --- Config loading from the /api/config endpoint --- */

async function loadConfig() {
  try {
    const res = await fetch("/api/config", { cache: "no-store" });
    if (res.ok) {
      const cfg = await res.json();
      state.rpcUrl = cfg.rpc_url || state.rpcUrl;
      state.rpcSecret = cfg.rpc_secret || "";
      els.downloadDir.textContent = cfg.download_dir || "-";
      els.rpcUrl.textContent = state.rpcUrl;
    }
  } catch {
    els.rpcUrl.textContent = state.rpcUrl;
  }
}