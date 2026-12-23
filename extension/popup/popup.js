const statusDot = document.getElementById("statusDot");
const statusText = document.getElementById("statusText");
const globalDown = document.getElementById("globalDown");
const globalUp = document.getElementById("globalUp");
const activeBadge = document.getElementById("activeBadge");
const interceptToggle = document.getElementById("interceptToggle");
const urlInput = document.getElementById("urlInput");
const addBtn = document.getElementById("addBtn");
const listEl = document.getElementById("list");
const resumeAllBtn = document.getElementById("resumeAllBtn");
const pauseAllBtn = document.getElementById("pauseAllBtn");
const clearBtn = document.getElementById("clearBtn");
const optionsBtn = document.getElementById("optionsBtn");

let currentTab = "active";
let lastData = { active: [], waiting: [], stopped: [] };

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

function renderList() {
  const items = lastData[currentTab] || [];
  if (!items.length) {
    const labels = {
      active: "No hay descargas activas.",
      waiting: "No hay descargas en espera o pausadas.",
      stopped: "No hay descargas finalizadas.",
    };
    listEl.innerHTML = `<div class="empty">${labels[currentTab]}</div>`;
    return;
  }

  listEl.innerHTML = items
    .map((item) => {
      const total = Number(item.totalLength) || 0;
      const done = Number(item.completedLength) || 0;
      const pct = total > 0 ? Math.min(100, (done / total) * 100) : item.status === "complete" ? 100 : 0;
      const paused = item.status === "paused";
      const stopped = ["complete", "error", "removed"].includes(item.status);
      const fillCls = item.status === "complete" ? "complete" : item.status === "error" ? "error" : "";
      const meta = stopped
        ? `${formatBytes(total || done)}`
        : `${formatBytes(item.downloadSpeed)}/s · ${item.connections || 0} con.`;

      return `
        <div class="item" data-gid="${escapeHtml(item.gid)}">
          <div class="item-top">
            <div class="item-name" title="${escapeHtml(extractName(item))}">${escapeHtml(extractName(item))}</div>
            <span class="item-pct">${pct.toFixed(0)}%</span>
          </div>
          <div class="bar"><div class="fill ${fillCls}" style="width:${pct.toFixed(1)}%"></div></div>
          <div class="item-foot">
            <span>${meta}</span>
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
    globalDown.textContent = "↓ 0 B/s";
    globalUp.textContent = "↑ 0 B/s";
    activeBadge.textContent = "offline";
    listEl.innerHTML = `<div class="empty">No se detecta aria2c.<br>Abre la app nativa <b>AriaFlow</b> en tu equipo.</div>`;
    return;
  }

  statusDot.className = "dot online";
  statusText.textContent = "Conectado";
  globalDown.textContent = `↓ ${formatBytes(res.stat.downloadSpeed)}/s`;
  globalUp.textContent = `↑ ${formatBytes(res.stat.uploadSpeed)}/s`;
  activeBadge.textContent = `${res.stat.numActive || 0} activas`;

  lastData = { active: res.active || [], waiting: res.waiting || [], stopped: res.stopped || [] };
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
  setInterval(refresh, 1400);
})();
