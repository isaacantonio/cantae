// Cliente da API local.

export const OFFLINE_MSG = "O servidor do Cantaê! parou. Abra “Iniciar Cantae” de novo e recarregue a página.";

// Mostra (ou esconde) uma faixa de aviso no topo de qualquer página.
function setOffline(off) {
  if (typeof document === "undefined") return;
  let bar = document.getElementById("offline-bar");
  if (off && !bar) {
    bar = document.createElement("div");
    bar.id = "offline-bar";
    bar.className = "offline-bar";
    bar.textContent = OFFLINE_MSG;
    document.body.prepend(bar);
  } else if (!off && bar) {
    bar.remove();
  }
}

async function request(method, url, body, headers) {
  let res;
  try {
    res = await fetch(url, {
      method,
      headers: body instanceof ArrayBuffer || body instanceof FormData ? headers : { "Content-Type": "application/json", ...headers },
      body: body === undefined ? undefined : body instanceof ArrayBuffer || body instanceof FormData ? body : JSON.stringify(body),
    });
  } catch {
    setOffline(true);
    throw new Error(OFFLINE_MSG);
  }
  setOffline(false);
  if (!res.ok) {
    let msg = res.statusText;
    try {
      msg = (await res.json()).detail || msg;
    } catch {
      /* corpo sem JSON */
    }
    throw new Error(msg);
  }
  return res.json();
}

export const api = {
  songs: () => request("GET", "/api/songs"),
  song: (id) => request("GET", `/api/songs/${id}`),
  setSync: (id, syncOffsetMs) => request("PATCH", `/api/songs/${id}`, { syncOffsetMs }),
  setTiming: (id, starts) => request("PUT", `/api/songs/${id}/timing`, { starts }),
  discardJob: (id) => request("DELETE", `/api/prep/jobs/${id}`),
  autoTiming: (id, apply) => request("POST", `/api/songs/${id}/timing/auto?apply=${apply ? "true" : "false"}`),
  deleteSong: (id) => request("DELETE", `/api/songs/${id}`),
  reprocess: (id) => request("POST", `/api/songs/${id}/reprocess`),
  players: () => request("GET", "/api/players"),
  ranking: () => request("GET", "/api/ranking"),
  clearRanking: () => request("POST", "/api/ranking/clear"),
  jobs: () => request("GET", "/api/prep/jobs"),
  submit: (source) => request("POST", "/api/prep/jobs", { source }),
  upload: (file) => {
    const fd = new FormData();
    fd.append("file", file);
    return request("POST", "/api/prep/upload", fd);
  },
  confirmLyrics: (id, artist, title, text) => request("POST", `/api/prep/jobs/${id}/lyrics`, { artist, title, text }),
  disk: () => request("GET", "/api/system/disk"),
  setShortEnd: (id, endLine) => request("PUT", `/api/songs/${id}/short`, { endLine }),
  verifyStart: (songId, scenario, lineCount = null) => request("POST", "/api/verify", { songId, scenario, lineCount }),
  verifyLine: (sid, idx, wav) => request("POST", `/api/verify/${sid}/lines/${idx}`, wav, { "Content-Type": "audio/wav" }),
  verifyFinish: (sid) => request("POST", `/api/verify/${sid}/finish`),
  saveResult: (record) => request("POST", "/api/results", record),
};

// Placar que não conseguiu ser salvo fica guardado no navegador e é reenviado depois.
const PENDING_KEY = "cantae.pendingResults";
const PENDING_MAX = 50; // nunca guarda mais que isso (os mais antigos saem)

function readPending() {
  try {
    const v = JSON.parse(localStorage.getItem(PENDING_KEY) || "[]");
    return Array.isArray(v) ? v : [];
  } catch {
    return [];
  }
}

/** Salva o placar; devolve a resposta do servidor (posição no ranking) ou null se ficou guardado. */
export async function saveResultSafe(record, send = api.saveResult) {
  const left = [];
  // Só guarda para depois quando o servidor está fora; placar recusado não fica tentando para sempre.
  const attempt = async (r) => {
    try {
      return await send(r);
    } catch (err) {
      if (err.message === OFFLINE_MSG) left.push(r);
      return null;
    }
  };
  for (const r of readPending()) await attempt(r);
  const res = await attempt(record);
  localStorage.setItem(PENDING_KEY, JSON.stringify(left.slice(-PENDING_MAX)));
  return res;
}

export const coverUrl = (id) => `/library/${id}/capa.jpg`;
export const instrumentalUrl = (id) => `/library/${id}/instrumental.wav`;
export const vocalsUrl = (id) => `/library/${id}/voz.wav`;
