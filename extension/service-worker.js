const DEFAULT_SETTINGS = {
  rpcUrl: "http://127.0.0.1:6800/jsonrpc",
  rpcSecret: "",
  intercept: true,
  minSizeMB: 0,
  fileTypes: "",
  excludedDomains: "",
  maxConnections: 16,  // Conexiones máximas por servidor (ajustable dinámicamente)
  retryCount: 0,       // Contador de reintentos para backoff
  nativeBridge: true,  // Fase 4: puente Native Messaging con Aria2DM Desktop
};

const NATIVE_HOST_NAME = "com.ariaflow.bridge";

// --- Fase 4: Puente Native Messaging (Chrome/Brave/Chromium -> Aria2DM Desktop) ---
function sendNativeBridge(payload) {
  return new Promise((resolve, reject) => {
    try {
      chrome.runtime.sendNativeMessage(NATIVE_HOST_NAME, payload, (response) => {
        const err = chrome.runtime.lastError;
        if (err) {
          reject(new Error(err.message || "Native Messaging no disponible"));
          return;
        }
        if (!response) {
          reject(new Error("Sin respuesta del puente nativo"));
          return;
        }
        if (response.ok === false) {
          reject(new Error(response.error || "El puente nativo rechazó la solicitud"));
          return;
        }
        resolve(response);
      });
    } catch (err) {
      reject(err);
    }
  });
}

function extractCookiesFromOptions(options) {
  const header = options?.header;
  if (!header) return "";
  const raw = Array.isArray(header) ? header.join("; ") : String(header);
  return raw.replace(/^cookie:\s*/i, "").trim();
}

function isVideoUrl(url) {
  if (!url) return false;
  try {
    const u = new URL(url);
    if (/\.(m3u8|mpd)(\?|$)/i.test(u.pathname)) return true;
  } catch {
    if (/\.(m3u8|mpd)(\?|$)/i.test(url)) return true;
  }
  return /(youtube\.com|youtu\.be|vimeo\.com|twitter\.com|x\.com|tiktok\.com|instagram\.com|twitch\.tv|facebook\.com|dailymotion\.com)/i.test(url);
}

function buildNativePayload(url, options = {}, extra = {}) {
  return {
    url,
    cookies: extractCookiesFromOptions(options),
    userAgent: options["user-agent"] || navigator.userAgent || "",
    referer: options.referer || extra.referer || "",
    title: extra.title || "",
    action: extra.action || "download",
    category: extra.category || "",
    confirm: extra.confirm !== false,
  };
}

// Intenta primero RPC directo; si aria2c/app no está disponible (o es un
// video/stream), usa el puente nativo que abre Aria2DM Desktop y muestra el
// diálogo de confirmación estilo IDM.
async function addDownloadSmart(url, options = {}, extra = {}) {
  const settings = await getSettings();
  const payload = buildNativePayload(url, options, extra);
  const useBridge = settings.nativeBridge !== false;

  // Videos/streams (o peticiones que lo prefieran): probar primero el puente
  // nativo para abrir el motor híbrido/diálogo de Aria2DM Desktop.
  if (useBridge && (extra.preferNative === true || (extra.preferNative !== false && isVideoUrl(url)))) {
    try {
      return { native: true, ...(await sendNativeBridge(payload)) };
    } catch (e) {
      console.warn("[Aria2DM] Puente nativo no disponible, usando RPC:", e.message);
    }
  }

  try {
    const gid = await rpcCall("aria2.addUri", [[url], options]);
    return { native: false, gid };
  } catch (rpcErr) {
    // Fallback inteligente: lanzar/abrir Aria2DM Desktop mediante Native Messaging.
    if (!useBridge) throw rpcErr;
    try {
      return { native: true, ...(await sendNativeBridge(payload)) };
    } catch (bridgeErr) {
      console.warn("[Aria2DM] Fallback Native Messaging falló:", bridgeErr.message);
      throw rpcErr;
    }
  }
}

// Función auxiliar para hacer llamadas RPC con manejo de errores y reintentos
async function rpcCallWithRetry(method, params = [], maxRetries = 3) {
  let { rpcUrl, rpcSecret } = await getSettings();
  let finalParams = rpcSecret ? [`token:${rpcSecret}`, ...params] : params;
  
  let attempt = 0;
  while (attempt <= maxRetries) {
    try {
      const response = await fetch(rpcUrl, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          jsonrpc: "2.0",
          id: "aria2dm-ext",
          method,
          params: finalParams,
        }),
      });
      
      // Manejo específico de códigos 429 y 503 (Too Many Requests / Service Unavailable)
      if (response.status === 429 || response.status === 503) {
        // Backoff exponencial: esperar 1s, 2s, 4s, etc.
        const waitTime = Math.pow(2, attempt) * 1000; // 1s, 2s, 4s, 8s...
        await new Promise(r => setTimeout(r, waitTime));
        
        // Reducir conexiones máximo para evitar bloqueos
        if (attempt === 0) {
          // Actualizar configuración para usar menos conexiones
          await chrome.storage.local.set({ maxConnections: 2 });
        }
        
        attempt++;
        continue;  // Reintentar
      }
      
      if (response.status === 401) throw new Error("Token RPC inválido");
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      
      const data = await response.json();
      if (data.error) throw new Error(data.error.message || "Error RPC");
      return data.result;
    } catch (err) {
      // En caso de error de red o JSON parse
      attempt++;
      if (attempt > maxRetries) {
        throw err;
      }
      // Pequeña pausa antes de reintentar
      await new Promise(r => setTimeout(r, 500 * attempt));
    }
  }
  
  // Si agotamos todos los reintentos, lanzar error
  throw new Error(`Max retries (${maxRetries}) exceeded for ${method}`);
}

// Función principal RPC (wrapper para compatibilidad)
async function rpcCall(method, params = []) {
  // Intentar con reintentos automáticos para códigos 429/503
  return await rpcCallWithRetry(method, params, 3);
}

// Configuración por defecto actualizada
async function getSettings() {
  const data = await chrome.storage.local.get(DEFAULT_SETTINGS);
  return { ...DEFAULT_SETTINGS, ...data };
}

// ... resto del service worker permanece igual hasta aquí ...

chrome.runtime.onInstalled.addListener(async () => {
  chrome.contextMenus.removeAll(() => {
    chrome.contextMenus.create({
      id: "aria2dm-download",
      title: "Descargar con Aria2DM",
      contexts: ["link", "image", "video", "audio"]
    });
    
    // Menú contextual para actualizar URL
    chrome.contextMenus.create({
      id: "aria2dm-refresh-url",
      title: "Actualizar URL de descarga",
      contexts: ["link"]
    });
    
    chrome.contextMenus.create({
      id: "aria2dm-categorize",
      title: "Clasificar y descargar",
      contexts: ["link"]
    });
  });
  chrome.alarms.create("aria2dm-badge", { periodInMinutes: 0.5 });
  updateBadge();
});

// Manejador para menús contextuales
chrome.contextMenus.onClicked.addListener(async (info, tab) => {
  const url = info.linkUrl || info.srcUrl;
  if (!url) return;
  
  try {
    // Obtener configuración actual
    const settings = await getSettings();
    
    // Construir opciones con User-Agent
    const options = { "user-agent": navigator.userAgent };
    
    // Obtener referer si está disponible
    if (info.pageUrl) options.referer = info.pageUrl;
    
    // Intentar obtener cookies del dominio
    try {
      const cookies = await chrome.cookies.getAll({ url, storeId: tab?.id });
      if (cookies.length) {
        const cookieString = cookies
          .map(c => `${c.name}=${c.value}`)
          .join('; ');
        options.header = `Cookie: ${cookieString}`;
      }
    } catch (e) {
      console.warn("[Aria2DM] No se pudieron obtener cookies:", e.message);
    }
    
    // Verificar si es menú contextual específico
    const menuId = info.menuItemId;
    
    if (menuId === "aria2dm-refresh-url") {
      // Lógica para actualizar URL - reutilizar directorio y nombre existente
      try {
        await rpcCall("aria2.changeUri", [[url], options]);
        chrome.notifications.create({
          type: "basic",
          iconUrl: "icons/icon-128.png",
          title: "Aria2DM",
          message: "URL actualizada exitosamente."
        });
      } catch (refreshErr) {
        // Fallback: abrir Aria2DM Desktop para reintentar desde la interfaz.
        const nativeRes = await addDownloadSmart(url, options, {
          action: "refresh",
          title: tab?.title || "",
          referer: info.pageUrl || "",
        });
        if (!nativeRes?.native) throw refreshErr;
      }
    } else if (menuId === "aria2dm-categorize") {
      // Lógica de categorización - detectar tipo y descargar en carpeta adecuada
      await categorizeAndDownload(url, options, settings, tab?.title || "");
    } else {
      // Descarga normal (intercept o menú estándar) con fallback Native Messaging
      const result = await addDownloadSmart(url, options, {
        action: "download",
        title: tab?.title || "",
        referer: info.pageUrl || "",
      });
      if (result.native) {
        chrome.notifications.create({
          type: "basic",
          iconUrl: "icons/icon-128.png",
          title: "Aria2DM",
          message: "Solicitud enviada a Aria2DM Desktop para confirmar la descarga."
        });
        updateBadge();
        return;
      }
    }
    
    chrome.notifications.create({
      type: "basic",
      iconUrl: "icons/icon-128.png",
      title: "Aria2DM",
      message: "Descarga procesada."
    });
    updateBadge();
  } catch (err) {
    chrome.notifications.create({
      type: "basic",
      iconUrl: "icons/icon-128.png",
      title: "Aria2DM — Error",
      message: err.message
    });
    console.error("[Aria2DM] Context menu error:", err);
  }
});

// Función de categorización automática
async function categorizeAndDownload(url, options, settings, pageTitle = "") {
  try {
    // Usar urllib o fetch para hacer petición HEAD y obtener metadata
    // Esto es desde el service worker, así que usaremos fetch
    const headResponse = await fetch(url, { method: "HEAD", headers: { "User-Agent": navigator.userAgent } });
    
    let filename = null;
    let fileSize = null;
    let detectedCategory = "Otros";
    
    // Obtener Content-Disposition si está disponible
    const contentDisposition = headResponse.headers.get("Content-Disposition");
    if (contentDisposition) {
      const filenameMatch = contentDisposition.match(/filename[^=]*=[^;"]*"([^"]+)"|filename[^=]*=[^;]*([^;]+)/i);
      if (filenameMatch) {
        filename = filenameMatch[1] || filenameMatch[2];
      }
    }
    
    // Obtener Content-Length
    const contentLength = headResponse.headers.get("Content-Length");
    if (contentLength) {
      fileSize = parseInt(contentLength, 10);
    }
    
    // Detectar categoría por extensión si no hay filename
    if (!filename && url.includes("?")) {
      // Extraer extensión de la URL
      const urlExt = url.split('?')[0].split('.').pop().toLowerCase();
      const extMap = {
        "mp4": "Videos", "mkv": "Videos", "avi": "Videos", "mov": "Videos", "webm": "Videos",
        "mp3": "Música", "wav": "Música", "flac": "Música", "ogg": "Música",
        "zip": "Comprimidos", "rar": "Comprimidos", "7z": "Comprimidos", "tar": "Comprimidos",
        "exe": "Programas", "msi": "Programas", "dmg": "Programas", "pkg": "Programas",
        "pdf": "Documentos", "doc": "Documentos", "docx": "Documentos", "xls": "Documentos",
        "ppt": "Documentos", "jpg": "Imágenes", "png": "Imágenes", "gif": "Imágenes"
      };
      detectedCategory = extMap[urlExt] || "Otros";
    }
    
    // Determinar tamaño mínimo para interceptación
    const minBytes = (Number(settings.minSizeMB) || 0) * 1024 * 1024;
    const shouldIntercept = !settings.intercept || (fileSize && fileSize >= minBytes);
    
    if (shouldIntercept && fileSize) {
      options.out = filename || url.split('/').pop();
      
      // Ajustar conexiones si es necesario
      if (fileSize > 10 * 1024 * 1024) { // > 10MB
        await chrome.storage.local.set({ maxConnections: 2 });
        options.connections = 2;
      }
      
      const result = await addDownloadSmart(url, options, {
        action: "categorize",
        category: detectedCategory,
        title: pageTitle,
        preferNative: true,
      });
      chrome.notifications.create({
        type: "basic",
        iconUrl: "icons/icon-128.png",
        title: "Aria2DM",
        message: result.native
          ? `Solicitud enviada a Aria2DM Desktop (${detectedCategory})\n${filename || url}`
          : `Descargando como: ${detectedCategory || "Otros"}\n${filename || url}`
      });
    } else {
      // Archivos muy pequeños o interceptación desactivada - descargar directamente
      chrome.notifications.create({
        type: "basic",
        iconUrl: "icons/icon-128.png",
        title: "Aria2DM",
        message: `Archivo pequeño o interceptación desactivada: ${filename || url.split('/').pop()}`
      });
    }
  } catch (err) {
    console.error("[Aria2DM] Categorización error:", err.message);
    // Fallback a descarga normal (con puente nativo si aria2c no responde)
    await addDownloadSmart(url, options, {
      action: "download",
      title: pageTitle,
    });
  }
}

// --- Fase 4: mensajes del popup (estado, añadir URL, RPC) ---
chrome.runtime.onMessage.addListener((msg, _sender, sendResponse) => {
  (async () => {
    try {
      if (!msg || typeof msg !== "object") {
        sendResponse({ ok: false, error: "Mensaje inválido" });
        return;
      }
      if (msg.type === "getStatus") {
        const [stat, active, waiting, stopped, settings] = await Promise.all([
          rpcCall("aria2.getGlobalStat"),
          rpcCall("aria2.tellActive"),
          rpcCall("aria2.tellWaiting", [0, 50]),
          rpcCall("aria2.tellStopped", [0, 50]),
          getSettings(),
        ]);
        sendResponse({ ok: true, stat, active, waiting, stopped, settings });
      } else if (msg.type === "addUri") {
        const options = { "user-agent": navigator.userAgent };
        const result = await addDownloadSmart(msg.url, options, { action: "download" });
        sendResponse({ ok: true, result });
      } else if (msg.type === "rpc") {
        const result = await rpcCall(msg.method, msg.params || []);
        sendResponse({ ok: true, result });
      } else {
        sendResponse({ ok: false, error: "Tipo de mensaje desconocido" });
      }
    } catch (err) {
      sendResponse({ ok: false, error: err?.message || String(err) });
    }
  })();
  return true; // mantener abierto el canal de respuesta asíncrona
});