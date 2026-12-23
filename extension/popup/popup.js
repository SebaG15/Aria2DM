const statusDot = document.getElementById("statusDot");
const globalSpeed = document.getElementById("globalSpeed");
const interceptToggle = document.getElementById("interceptToggle");
const urlInput = document.getElementById("urlInput");
const addBtn = document.getElementById("addBtn");
const listEl = document.getElementById("list");
const optionsBtn = document.getElementById("optionsBtn");
const dashboardBtn = document.getElementById("dashboardBtn");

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

async function sendMessage(payload) {
  return await chrome.runtime.sendMessage(payload);
}

async function refresh() {
  const res = await sendMessage({ type: "getStatus" });
  if (!res?.ok) {
    statusDot.className = "dot offline";
    globalSpeed.textContent = "Sin conexión";
    listEl.innerHTML = `<div class="empty">No se detecta aria2c.<br>Inicia AriaFlow en tu equipo.</div>`;
    return;
  }
  statusDot.className = "dot online";
  globalSpeed.textContent = `↓ ${formatBytes(res.stat.downloadSpeed)}/s`;

  if (!res.items.length) {
    listEl.innerHTML = `<div class="empty">No hay descargas activas.</div>`;
    return;
  }

  listEl.innerHTML = res.items
    .map((item) => {
      const total = Number(item.totalLength) || 0;
      const done = Number(item.completedLength) || 0;
      const pct = total > 0 ? Math.min(100, (done / total) * 100) : 0;
      const paused = item.status === "paused";
      return `
        <div class="item" data-gid="${escapeHtml(item.gid)}">
          <div class="item-name" title="${escapeHtml(extractName(item))}">${escapeHtml(extractName(item))}</div>
          <div class="bar"><div class="fill" style="width:${pct.toFixed(1)}%"></div></div>
          <div class="item-foot">
            <span>${pct.toFixed(0)}% · ${formatBytes(item.downloadSpeed)}/s</span>
            <div class="item-btns">
              <button class="mini-btn" data-action="${paused ? "resume" : "pause"}">${paused ? "▶" : "⏸"}</button>
              <button class="mini-btn" data-action="remove">✕</button>
            </div>
          </div>
        </div>`;
    })
    .join("");
}

async function addUrl() {
  const url = urlInput.value.trim();
  if (!url) return;
  const res = await sendMessage({ type: "addUri", url });
  if (res?.ok) {
    urlInput.value = "";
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

optionsBtn.addEventListener("click", () => {
  chrome.runtime.openOptionsPage();
});

dashboardBtn.addEventListener("click", async () => {
  await chrome.tabs.create({ url: "http://127.0.0.1:6801" });
});

listEl.addEventListener("click", async (e) => {
  const btn = e.target.closest("button[data-action]");
  if (!btn) return;
  const gid = btn.closest(".item")?.dataset.gid;
  if (!gid) return;
  const map = {
    pause: "aria2.pause",
    resume: "aria2.unpause",
    remove: "aria2.remove",
  };
  await sendMessage({ type: "rpc", method: map[btn.dataset.action], params: [gid] });
  await refresh();
});

(async () => {
  const { intercept = true } = await chrome.storage.local.get({ intercept: true });
  interceptToggle.checked = intercept;
  await refresh();
  setInterval(refresh, 1500);
})();
