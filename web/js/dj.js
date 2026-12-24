// Página do Modo DJ: toca a biblioteca inteira, em ordem ou aleatoriamente.
import { api, coverUrl, instrumentalUrl, vocalsUrl } from "./api.js";
import { DjPlayer } from "./dj-player.js";
import { DjQueue } from "./dj-queue.js";

const PRELOAD_BEFORE_END_S = 25;
const RESTART_AFTER_S = 3; // "voltar" depois disso recomeça a música, como em qualquer player
const REFRESH_MS = 30000;
const MAX_FAILURES = 3;
const PREFS_KEY = "cantae.dj";

const $ = (id) => document.getElementById(id);
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
const norm = (s) =>
  String(s ?? "")
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase();
const clock = (s) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`;

function loadPrefs() {
  const base = { shuffle: false, voice: true, volume: 100 };
  try {
    return { ...base, ...JSON.parse(localStorage.getItem(PREFS_KEY) || "{}") };
  } catch {
    return base;
  }
}
const prefs = loadPrefs();
const savePrefs = () => localStorage.setItem(PREFS_KEY, JSON.stringify(prefs));

let songs = new Map();
let failures = 0;
let dragging = false;

const ctx = new AudioContext({ latencyHint: "playback" });
const queue = new DjQueue({ shuffle: prefs.shuffle });
const player = new DjPlayer({ ctx, load: loadTracks, onEnd: () => goNext(), onChange: render });

async function loadTracks(id, signal) {
  const get = async (url) => {
    const res = await fetch(url, { signal });
    if (!res.ok) throw new Error(`Falha ao carregar áudio: ${res.status}`);
    return ctx.decodeAudioData(await res.arrayBuffer());
  };
  const [music, voice] = await Promise.all([get(instrumentalUrl(id)), get(vocalsUrl(id))]);
  return { music, voice };
}

async function play(id) {
  if (!id) return;
  $("msg").textContent = "";
  try {
    if (await player.open(id)) failures = 0;
  } catch {
    const title = songs.get(id)?.title ?? "a música";
    failures += 1;
    if (failures >= Math.min(MAX_FAILURES, queue.songs.length)) {
      failures = 0;
      $("msg").textContent = "Não consegui abrir as músicas. Confira se o Cantaê! está aberto e aperte tocar.";
      return;
    }
    await play(queue.next());
    if (!$("msg").textContent) $("msg").textContent = `Pulei “${title}”: não consegui abrir o áudio.`;
  }
}

function togglePlay() {
  if (player.active) return player.pause();
  if ((player.tracks || player.loading) && player.id === queue.current) return player.resume();
  play(queue.current);
}

function goNext() {
  play(queue.next());
  showCurrentTrack();
}

function goBack() {
  if (player.position() > RESTART_AFTER_S) return player.seek(0);
  play(queue.prev());
}

// ---------------- Tela ----------------
function render() {
  const song = songs.get(queue.current);
  const active = player.active;
  $("title").textContent = song?.title ?? "Modo DJ";
  $("artist").textContent = song ? song.artist || "" : "Nenhuma música na biblioteca ainda. Adicione em Músicas.";
  const cover = song?.hasCover ? coverUrl(song.id) : "";
  if ($("cover").dataset.src !== cover) {
    $("cover").dataset.src = cover;
    $("cover").innerHTML = cover ? `<img src="${cover}" alt="">` : "<span>♫</span>";
  }
  $("btn-play").classList.toggle("playing", active);
  $("btn-play").title = active ? "Pausar" : "Tocar";
  $("btn-play").setAttribute("aria-label", $("btn-play").title);
  for (const b of ["btn-prev", "btn-play", "btn-next"]) $(b).disabled = !song;
  $("seek").disabled = !player.tracks;
  document.querySelectorAll(".dj-track").forEach((el) => {
    const on = el.dataset.id === queue.current;
    el.classList.toggle("current", on);
    el.classList.toggle("playing", on && active);
    if (on) el.setAttribute("aria-current", "true");
    else el.removeAttribute("aria-current");
  });
  const next = songs.get(queue.peekNext());
  $("upnext").innerHTML = next && songs.size > 1 ? `<span class="muted">A seguir</span> <b>${esc(next.title)}</b>` : "";
  renderTime();
}

function renderTime() {
  const total = player.duration || songs.get(queue.current)?.durationS || 0;
  $("total").textContent = clock(total);
  $("seek").max = total;
  if (dragging) return;
  $("seek").value = player.position();
  $("now").textContent = clock(player.position());
}

function renderTracks() {
  const words = norm($("search").value).split(/\s+/).filter(Boolean);
  const list = [...songs.values()].filter((s) => words.every((w) => norm(`${s.title} ${s.artist || ""}`).includes(w)));
  $("tracks").innerHTML =
    list
      .map(
        (s) => `<button type="button" class="dj-track" data-id="${s.id}">
        ${s.hasCover ? `<img src="${coverUrl(s.id)}" alt="" loading="lazy">` : `<span class="cover">♫</span>`}
        <span class="dj-track-name"><b>${esc(s.title)}</b><span class="muted">${esc(s.artist || "")}</span></span>
        <span class="muted dj-track-time">${clock(s.durationS)}</span>
      </button>`,
      )
      .join("") || `<p class="muted">Nenhuma faixa encontrada.</p>`;
  $("count").textContent = songs.size === 1 ? "1 música" : `${songs.size} músicas`;
  render();
}

function showCurrentTrack() {
  document.querySelector(".dj-track.current")?.scrollIntoView({ block: "nearest" });
}

let lastList = null;
async function refreshSongs() {
  const list = await api.songs();
  const key = JSON.stringify(list);
  if (key === lastList) return;
  lastList = key;
  songs = new Map(list.map((s) => [s.id, s]));
  queue.setSongs(list.map((s) => s.id));
  renderTracks();
}

// ---------------- Controles ----------------
$("btn-play").onclick = togglePlay;
$("btn-next").onclick = goNext;
$("btn-prev").onclick = () => {
  goBack();
  showCurrentTrack();
};
$("tracks").addEventListener("click", (e) => {
  const el = e.target.closest(".dj-track");
  if (!el) return;
  if (el.dataset.id === queue.current) return togglePlay();
  play(queue.jump(el.dataset.id));
});
$("search").addEventListener("input", renderTracks);
$("seek").addEventListener("input", () => {
  dragging = true;
  $("now").textContent = clock(Number($("seek").value));
});
$("seek").addEventListener("change", () => {
  dragging = false;
  player.seek(Number($("seek").value));
});
$("volume").addEventListener("input", () => {
  prefs.volume = Number($("volume").value);
  player.setVolume(prefs.volume / 100);
  savePrefs();
});
document.querySelectorAll('input[name="order"]').forEach((r) =>
  r.addEventListener("change", () => {
    prefs.shuffle = r.value === "shuffle";
    queue.setShuffle(prefs.shuffle);
    savePrefs();
    render();
  }),
);
document.querySelectorAll('input[name="voice"]').forEach((r) =>
  r.addEventListener("change", () => {
    prefs.voice = r.value === "on";
    player.setVoice(prefs.voice);
    savePrefs();
  }),
);
document.addEventListener("keydown", (e) => {
  // Barra de espaço pausa e continua, menos quando o foco já usa essa tecla.
  if (e.code !== "Space" || e.target.closest("button, input, a")) return;
  e.preventDefault();
  togglePlay();
});

// ---------------- Início ----------------
$("volume").value = prefs.volume;
player.setVolume(prefs.volume / 100);
player.setVoice(prefs.voice);
document.querySelector(`input[name="order"][value="${prefs.shuffle ? "shuffle" : "order"}"]`).checked = true;
document.querySelector(`input[name="voice"][value="${prefs.voice ? "on" : "off"}"]`).checked = true;

setInterval(() => {
  renderTime();
  if (player.playing && player.duration - player.position() < PRELOAD_BEFORE_END_S) {
    const next = queue.peekNext();
    if (next) player.preload(next);
  }
}, 250);
setInterval(() => refreshSongs().catch(() => {}), REFRESH_MS);
refreshSongs().catch((err) => ($("msg").textContent = err.message));
