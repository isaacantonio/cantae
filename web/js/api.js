// Cliente da API local.

async function request(method, url, body, headers) {
  const res = await fetch(url, {
    method,
    headers: body instanceof ArrayBuffer || body instanceof FormData ? headers : { "Content-Type": "application/json", ...headers },
    body: body === undefined ? undefined : body instanceof ArrayBuffer || body instanceof FormData ? body : JSON.stringify(body),
  });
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
  jobs: () => request("GET", "/api/prep/jobs"),
  submit: (source) => request("POST", "/api/prep/jobs", { source }),
  upload: (file) => {
    const fd = new FormData();
    fd.append("file", file);
    return request("POST", "/api/prep/upload", fd);
  },
  confirmLyrics: (id, artist, title, text) => request("POST", `/api/prep/jobs/${id}/lyrics`, { artist, title, text }),
  disk: () => request("GET", "/api/system/disk"),
  verifyStart: (songId, scenario) => request("POST", "/api/verify", { songId, scenario }),
  verifyLine: (sid, idx, wav) => request("POST", `/api/verify/${sid}/lines/${idx}`, wav, { "Content-Type": "audio/wav" }),
  verifyFinish: (sid) => request("POST", `/api/verify/${sid}/finish`),
  saveResult: (record) => request("POST", "/api/results", record),
};

export const coverUrl = (id) => `/library/${id}/capa.jpg`;
export const instrumentalUrl = (id) => `/library/${id}/instrumental.wav`;
