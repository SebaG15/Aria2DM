const statusDot = document.getElementById("statusDot");
const statusText = document.getElementById("statusText");
const globalDown = document.getElementById("globalDown");
const globalUp = document.getElementById("globalUp");
const activeBadge = document.getElementById("activeBadge");
const interceptToggle = document.getElementById("interceptToggle");
const urlInput = document.getElementById("urlInput");
const pasteBtn = document.getElementById("pasteBtn");
const addBtn = document.getElementById("addBtn");
const searchWrap = document.getElementById("searchWrap");
const searchInput = document.getElementById("searchInput");
const listEl = document.getElementById("list");
const cntActive = document.getElementById("cntActive");
const cntWaiting = document.getElementById("cntWaiting");
const cntStopped = document.getElementById("cntStopped");
const sparkLine = document.getElementById("sparkLine");
const sparkArea = document.getElementById("sparkArea");
const resumeAllBtn = document.getElementById("resumeAllBtn");
const pauseAllBtn = document.getElementById("pauseAllBtn");
const clearBtn = document.getElementById("clearBtn");
const optionsBtn = document.getElementById("optionsBtn");

let currentTab = "active";
let lastData = { active: [], waiting: [], stopped: [] };
let searchQuery = "";
const speedHistory = new Array(24).fill(0);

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
  return `${val.toFixed(1)} ${units[i]}`;
}

function formatEta(remaining, speed) {
  if (!speed || speed <= 0 || remaining <= 0) return "--";
  const s = Math.ceil(remaining / speed);
  if (s < 60) return `${s}s`;
  const m = Math.floor(s / 60);
  if (m < 60) return `${m}m ${s % 60}s`;
  return `${Math.floor(m / 60)}h ${m % 60}m`;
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
      return decodeURIComponent(new URL(uri).pathname.split("/").pop() || uri);
    } catch {
      return uri;
    }
  }
  return item.bittorrent?.info?.name || `GID ${item.gid}`;
}

function escapeHtml(str) {
  return String(str)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function updateSparkline(speed) {
  speedHistory.push(Number(speed) || 0);
  if (speedHistory.length > 24) speedHistory.shift();
  const w = 110;
  const h = 28;
  const peak = Math.max(...speedHistory, 1);
  const step = w / (speedHistory.length - 1);
  const pts = speedHistory.map((v, i) => [
    (i * step).toFixed(1),
    (h - 2 - (v / peak) * (h - 5)).toFixed(1),
  ]);
  const lineD = pts.map(([x, y], i) => `${i === 0 ? "M" : "L"}${x},${y}`).join(" ");
  const areaD = `${lineD} L${w},${h} L0,${h} Z`;
  if (sparkLine) sparkLine.setAttribute("d", lineD);
  if (sparkArea) sparkArea.setAttribute("d", areaD);
}

function renderList() {
  const raw = lastData[currentTab] || [];
  const totalInAll = lastData.active.length + lastData.waiting.length + lastData.stopped.length;
  searchWrap.classList.toggle("show", totalInAll > 2 || searchQuery.length > 0);

  const items = searchQuery
    ? raw.filter((it) => extractName(it).toLowerCase().includes(searchQuery))
    : raw;

  if (!items.length) {
    const labels = {
      active: "No hay descargas activas en este momento.",
      waiting: "No hay descargas en cola o pausadas.",
      stopped: "No hay descargas finalizadas todavía.",
    };
    listEl.innerHTML = `<div class="empty">${searchQuery ? "Sin coincidencias para tu búsqueda." : labels[currentTab]}</div>`;
    return;
  }

  listEl.innerHTML = items
    .map((item) => {
      const total = Number(item.totalLength) || 0;
      const done = Number(item.completedLength) || 0;
      const speed = Number(item.downloadSpeed) || 0;
      const pct = total > 0 ? Math.min(100, (done / total) * 100) : item.status === "complete" ? 100 : 0;
      const paused = item.status === "paused";
      const stopped = ["complete", "error", "removed"].includes(item.status);
      const fillCls = item.status === "complete" ? "complete" : item.status === "error" ? "error" : item.status === "active" ? "active" : "";
      const meta = stopped
        ? `${formatBytes(total || done)}`
        : `${formatBytes(speed)}/s · ${formatEta(total - done, speed)} · ${item.connections || 0} con.`;

      return `
        <div class="item" data-gid="${escapeHtml(item.gid)}">
          <div class="item-top">
            <div class="item-name" title="${escapeHtml(extractName(item))}">${escapeHtml(extractName(item))}</div>
            <span class="item-pct">${pct.toFixed(0)}%</span>
          </div>
          <div class="bar"><div class="fill ${fillCls}" style="width:${pct.toFixed(1)}%"></div></div>
          <div class="item-foot">
            <span class="item-meta">${meta}</span>
            <div class="item-btns">
              ${!stopped ? `<button class="mini-btn" data-action="${paused ? "resume" : "pause"}">${paused ? "▶" : "⏸"}</button>` : ""}
              <button class="mini-btn del" data-action="${stopped ? "purge" : "remove"}">✕</button>
            </div>
          </div>
        </div>`;
    })
    .join("");
}

async function refresh() {
  const res = await chrome.runtime.sendMessage({ type: "getStatus" });
  if (!res?.ok) {
    statusDot.className = "dot offline";
    statusText.textContent = "Desconectado";
    globalDown.textContent = "0 B/s";
    globalUp.textContent = "0 B/s";
    activeBadge.textContent = "offline";
    updateSparkline(0);
    listEl.innerHTML = `<div class="empty">No se detecta <b>aria2c</b>.<br>Abre la app nativa <b>Aria2DM</b> en tu equipo.</div>`;
    return;
  }

  statusDot.className = "dot online";
  statusText.textContent = "Conectado";
  const down = Number(res.stat.downloadSpeed) || 0;
  const up = Number(res.stat.uploadSpeed) || 0;
  globalDown.textContent = `${formatBytes(down)}/s`;
  globalUp.textContent = `${formatBytes(up)}/s`;
  activeBadge.textContent = `${res.stat.numActive || 0} / ${res.stat.numWaiting || 0}`;
  updateSparkline(down);

  lastData = { active: res.active || [], waiting: res.waiting || [], stopped: res.stopped || [] };
  cntActive.textContent = String(lastData.active.length);
  cntWaiting.textContent = String(lastData.waiting.length);
  cntStopped.textContent = String(lastData.stopped.length);
  renderList();
}

async function addUrl() {
  const url = urlInput.value.trim();
  if (!url) return;
  const res = await chrome.runtime.sendMessage({ type: "addUri", url });
  if (res?.ok) {
    urlInput.value = "";
    currentTab = "active";
    document.querySelectorAll(".tab").forEach((t) => t.classList.toggle("active", t.dataset.tab === "active"));
    await refresh();
  }
}

addBtn.addEventListener("click", addUrl);
urlInput.addEventListener("keydown", (e) => {
  if (e.key === "Enter") addUrl();
});

pasteBtn.addEventListener("click", async () => {
  try {
    const text = await navigator.clipboard.readText();
    if (text) urlInput.value = text.trim();
    urlInput.focus();
  } catch {
    urlInput.focus();
  }
});

searchInput.addEventListener("input", () => {
  searchQuery = searchInput.value.trim().toLowerCase();
  renderList();
});

interceptToggle.addEventListener("change", async () => {
  await chrome.storage.local.set({ intercept: interceptToggle.checked });
});

document.querySelectorAll(".tab").forEach((tab) => {
  tab.addEventListener("click", () => {
    document.querySelectorAll(".tab").forEach((t) => t.classList.remove("active"));
    tab.classList.add("active");
    currentTab = tab.dataset.tab;
    renderList();
  });
});

resumeAllBtn.addEventListener("click", async () => {
  await chrome.runtime.sendMessage({ type: "rpc", method: "aria2.unpauseAll" });
  await refresh();
});
pauseAllBtn.addEventListener("click", async () => {
  await chrome.runtime.sendMessage({ type: "rpc", method: "aria2.pauseAll" });
  await refresh();
});
clearBtn.addEventListener("click", async () => {
  await chrome.runtime.sendMessage({ type: "rpc", method: "aria2.purgeDownloadResult" });
  await refresh();
});
optionsBtn.addEventListener("click", () => chrome.runtime.openOptionsPage());

listEl.addEventListener("click", async (e) => {
  const btn = e.target.closest("button[data-action]");
  if (!btn) return;
  const gid = btn.closest(".item")?.dataset.gid;
  if (!gid) return;
  const map = {
    pause: "aria2.pause",
    resume: "aria2.unpause",
    remove: "aria2.remove",
    purge: "aria2.removeDownloadResult",
  };
  await chrome.runtime.sendMessage({ type: "rpc", method: map[btn.dataset.action], params: [gid] });
  await refresh();
});

(async () => {
  const { intercept = true } = await chrome.storage.local.get({ intercept: true });
  interceptToggle.checked = intercept;
  await refresh();
  setInterval(refresh, 1300);
})();
