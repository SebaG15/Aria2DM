const DEFAULTS = {
  rpcUrl: "http://127.0.0.1:6800/jsonrpc",
  rpcSecret: "",
  intercept: true,
  minSizeMB: 0,
  fileTypes: "",
  excludedDomains: "",
  nativeBridge: true,
};

const PRESETS = {
  video: "mp4, mkv, avi, mov, webm, m4v, flv",
  archives: "zip, rar, 7z, tar, gz, xz, iso, img",
  programs: "exe, msi, dmg, pkg, deb, rpm, appimage, apk",
  docs: "pdf, doc, docx, xls, xlsx, ppt, pptx, epub",
  "": "",
};

const rpcUrlEl = document.getElementById("rpcUrl");
const rpcSecretEl = document.getElementById("rpcSecret");
const interceptEl = document.getElementById("intercept");
const nativeBridgeEl = document.getElementById("nativeBridge");
const minSizeEl = document.getElementById("minSizeMB");
const fileTypesEl = document.getElementById("fileTypes");
const excludedEl = document.getElementById("excludedDomains");
const saveBtn = document.getElementById("saveBtn");
const testBtn = document.getElementById("testBtn");
const testStatusEl = document.getElementById("testStatus");
const statusEl = document.getElementById("status");

function setMsg(el, msg, isError = false) {
  el.textContent = msg;
  el.className = isError ? "status err" : "status";
}

async function load() {
  const data = await chrome.storage.local.get(DEFAULTS);
  rpcUrlEl.value = data.rpcUrl;
  rpcSecretEl.value = data.rpcSecret;
  interceptEl.checked = Boolean(data.intercept);
  nativeBridgeEl.checked = data.nativeBridge !== false;
  minSizeEl.value = data.minSizeMB;
  fileTypesEl.value = data.fileTypes;
  excludedEl.value = data.excludedDomains;
}

document.querySelectorAll(".chip[data-preset]").forEach((btn) => {
  btn.addEventListener("click", () => {
    fileTypesEl.value = PRESETS[btn.dataset.preset] ?? "";
  });
});

saveBtn.addEventListener("click", async () => {
  await chrome.storage.local.set({
    rpcUrl: rpcUrlEl.value.trim() || DEFAULTS.rpcUrl,
    rpcSecret: rpcSecretEl.value.trim(),
    intercept: interceptEl.checked,
    nativeBridge: nativeBridgeEl.checked,
    minSizeMB: Number(minSizeEl.value) || 0,
    fileTypes: fileTypesEl.value.trim(),
    excludedDomains: excludedEl.value.trim(),
  });
  setMsg(statusEl, "Cambios guardados correctamente.");
  setTimeout(() => setMsg(statusEl, ""), 3000);
});

testBtn.addEventListener("click", async () => {
  setMsg(testStatusEl, "Probando conexión...");
  try {
    const url = rpcUrlEl.value.trim() || DEFAULTS.rpcUrl;
    const secret = rpcSecretEl.value.trim();
    const res = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        jsonrpc: "2.0",
        id: "test",
        method: "aria2.getVersion",
        params: secret ? [`token:${secret}`] : [],
      }),
    });
    const data = await res.json();
    if (data.error) throw new Error(data.error.message);
    setMsg(testStatusEl, `Conectado (aria2 v${data.result?.version || ""})`);
  } catch (err) {
    setMsg(testStatusEl, `Error: ${err.message}`, true);
  }
});

load();
window.addEventListener("error", (e) => console.warn("[Aria2DM Options] error:", e.error));