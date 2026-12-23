const DEFAULT_SETTINGS = {
  rpcUrl: "http://127.0.0.1:6800/jsonrpc",
  rpcSecret: "",
  intercept: true,
  minSizeMB: 0,
  excludedDomains: "",
};

const MENU_ID = "ariaflow-download-link";

async function getSettings() {
  const data = await chrome.storage.local.get(DEFAULT_SETTINGS);
  return { ...DEFAULT_SETTINGS, ...data };
}

async function rpcCall(method, params = []) {
  const { rpcUrl, rpcSecret } = await getSettings();
  const finalParams = rpcSecret ? [`token:${rpcSecret}`, ...params] : params;
  const response = await fetch(rpcUrl, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      jsonrpc: "2.0",
      id: "ariaflow-ext",
      method,
      params: finalParams,
    }),
  });
  if (!response.ok) {
    throw new Error(`HTTP ${response.status}`);
  }
  const data = await response.json();
  if (data.error) {
    throw new Error(data.error.message || "Error RPC de aria2c");
  }
  return data.result;
}

async function notify(title, message) {
  try {
    await chrome.notifications.create({
      type: "basic",
      iconUrl: "icons/icon-128.png",
      title,
      message,
    });
  } catch (err) {
    console.warn("[AriaFlow] Notification failed:", err);
  }
}

async function sendToAria2(url, options = {}) {
  const gid = await rpcCall("aria2.addUri", [[url], options]);
  await updateBadge();
  return gid;
}

async function updateBadge() {
  try {
    const stat = await rpcCall("aria2.getGlobalStat");
    const count = Number(stat.numActive) || 0;
    await chrome.action.setBadgeText({ text: count > 0 ? String(count) : "" });
    await chrome.action.setBadgeBackgroundColor({ color: "#3b82f6" });
  } catch {
    await chrome.action.setBadgeText({ text: "!" });
    await chrome.action.setBadgeBackgroundColor({ color: "#ef4444" });
  }
}

function isExcludedDomain(url, excludedRaw) {
  if (!excludedRaw || !excludedRaw.trim()) return false;
  try {
    const host = new URL(url).hostname.toLowerCase();
    return excludedRaw
      .split(/[\n,]+/)
      .map((d) => d.trim().toLowerCase())
      .filter(Boolean)
      .some((domain) => host === domain || host.endsWith(`.${domain}`));
  } catch {
    return false;
  }
}

chrome.runtime.onInstalled.addListener(async () => {
  await chrome.storage.local.set(await getSettings());
  chrome.contextMenus.removeAll(() => {
    chrome.contextMenus.create({
      id: MENU_ID,
      title: "Descargar con AriaFlow (aria2c)",
      contexts: ["link"],
    });
  });
  chrome.alarms.create("ariaflow-badge", { periodInMinutes: 0.5 });
  await updateBadge();
});

chrome.alarms.onAlarm.addListener(async (alarm) => {
  if (alarm.name === "ariaflow-badge") {
    await updateBadge();
  }
});

chrome.contextMenus.onClicked.addListener(async (info) => {
  if (info.menuItemId !== MENU_ID || !info.linkUrl) return;
  try {
    const opts = {};
    if (info.pageUrl) opts.referer = info.pageUrl;
    await sendToAria2(info.linkUrl, opts);
    await notify("AriaFlow", "Descarga enviada a aria2c.");
  } catch (err) {
    await notify("AriaFlow — Error", `No se pudo conectar con aria2c: ${err.message}`);
  }
});

chrome.downloads.onCreated.addListener(async (item) => {
  const settings = await getSettings();
  if (!settings.intercept) return;

  const url = item.finalUrl || item.url;
  if (!url || !/^https?:\/\//i.test(url)) return;
  if (isExcludedDomain(url, settings.excludedDomains)) return;

  const minBytes = (Number(settings.minSizeMB) || 0) * 1024 * 1024;
  if (minBytes > 0 && item.totalBytes > 0 && item.totalBytes < minBytes) return;

  try {
    const opts = {};
    if (item.filename) {
      const base = item.filename.split(/[\\/]/).pop();
      if (base) opts.out = base;
    }
    if (item.referrer) opts.referer = item.referrer;

    await sendToAria2(url, opts);
    await chrome.downloads.cancel(item.id);
    await chrome.downloads.erase({ id: item.id });
    await notify("AriaFlow", `Enviado a aria2c: ${opts.out || url}`);
  } catch (err) {
    console.warn("[AriaFlow] aria2c no disponible, se mantiene en Chrome:", err.message);
  }
});

chrome.runtime.onMessage.addListener((message, _sender, sendResponse) => {
  (async () => {
    try {
      if (message.type === "addUri") {
        const gid = await sendToAria2(message.url, message.options || {});
        sendResponse({ ok: true, gid });
        return;
      }
      if (message.type === "rpc") {
        const result = await rpcCall(message.method, message.params || []);
        await updateBadge();
        sendResponse({ ok: true, result });
        return;
      }
      if (message.type === "getStatus") {
        const fields = [
          "gid", "status", "totalLength", "completedLength",
          "downloadSpeed", "files", "bittorrent",
        ];
        const [stat, active, waiting] = await Promise.all([
          rpcCall("aria2.getGlobalStat"),
          rpcCall("aria2.tellActive", [fields]),
          rpcCall("aria2.tellWaiting", [0, 20, fields]),
        ]);
        sendResponse({ ok: true, stat, items: [...active, ...waiting] });
        return;
      }
      sendResponse({ ok: false, error: "Tipo de mensaje desconocido" });
    } catch (err) {
      sendResponse({ ok: false, error: err.message });
    }
  })();
  return true;
});
