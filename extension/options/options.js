const DEFAULTS = {
  rpcUrl: "http://127.0.0.1:6800/jsonrpc",
  rpcSecret: "",
  intercept: true,
  minSizeMB: 0,
  fileTypes: "",
  excludedDomains: "",
};

const rpcUrlEl = document.getElementById("rpcUrl");
const rpcSecretEl = document.getElementById("rpcSecret");
const interceptEl = document.getElementById("intercept");
const minSizeEl = document.getElementById("minSizeMB");
const fileTypesEl = document.getElementById("fileTypes");
const excludedEl = document.getElementById("excludedDomains");
const saveBtn = document.getElementById("saveBtn");
const testBtn = document.getElementById("testBtn");
const statusEl = document.getElementById("status");

function setStatus(msg, isError = false) {
  statusEl.textContent = msg;
  statusEl.className = isError ? "status err" : "status";
}

async function load() {
  const data = await chrome.storage.local.get(DEFAULTS);
  rpcUrlEl.value = data.rpcUrl;
  rpcSecretEl.value = data.rpcSecret;
  interceptEl.checked = Boolean(data.intercept);
  minSizeEl.value = data.minSizeMB;
  fileTypesEl.value = data.fileTypes;
  excludedEl.value = data.excludedDomains;
}

saveBtn.addEventListener("click", async () => {
  await chrome.storage.local.set({
    rpcUrl: rpcUrlEl.value.trim() || DEFAULTS.rpcUrl,
    rpcSecret: rpcSecretEl.value.trim(),
    intercept: interceptEl.checked,
    minSizeMB: Number(minSizeEl.value) || 0,
    fileTypes: fileTypesEl.value.trim(),
    excludedDomains: excludedEl.value.trim(),
  });
  setStatus("Guardado correctamente.");
});

testBtn.addEventListener("click", async () => {
  setStatus("Probando conexión...");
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
    setStatus(`Conectado (aria2 ${data.result?.version || ""})`);
  } catch (err) {
    setStatus(`Error: ${err.message}`, true);
  }
});

load();
