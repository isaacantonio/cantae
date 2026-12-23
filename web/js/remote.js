// Página do celular: escolhe cantor e música, pausa/encerra e vê o ranking.
const $ = (id) => document.getElementById(id);
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
const norm = (s) =>
  String(s ?? "")
    .normalize("NFD")
    .replace(/[̀-ͯ]/g, "")
    .toLowerCase();

// O token vem no link do QR code (#t=...) e fica guardado no celular (vale mesmo fechando a aba).
const fromHash = new URLSearchParams(location.hash.slice(1)).get("t");
if (fromHash) {
  localStorage.setItem("cantae.remoteToken", fromHash);
  history.replaceState(null, "", location.pathname);
}
const token = localStorage.getItem("cantae.remoteToken") || "";

let songs = [];
let selected = null;
let lost = false;

function setLost() {
  lost = true;
  // Sem token: a página foi aberta pelo endereço digitado, não pelo QR code.
  $("lost-title").textContent = token ? "Este celular não controla mais o Cantaê!" : "Escaneie o QR code para controlar";
  $("lost-text").textContent = token
    ? "Alguém clicou em Trocar celular no computador. Para voltar a controlar, escaneie de novo o QR code que aparece lá."
    : "No computador, na tela Jogar, clique no botão do celular e aponte a câmera para o QR code. Digitar o endereço não basta: o QR code leva a chave que libera o controle.";
  $("lost").classList.remove("hidden");
  $("app").classList.add("hidden");
}

async function command(cmd) {
  const res = await fetch("/api/remote/command", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ token, ...cmd }),
  });
  if (res.status === 403) setLost();
  return res.ok;
}

function renderSongs() {
  const q = norm($("search").value);
  $("songs").innerHTML = songs
    .filter((s) => !q || norm(`${s.title} ${s.artist || ""}`).includes(q))
    .map(
      (s) => `<button type="button" class="remote-song${s.id === selected ? " selected" : ""}" data-id="${s.id}">
        ${s.hasCover ? `<img src="/library/${s.id}/capa.jpg" alt="">` : `<span class="cover">♫</span>`}
        <span><b>${esc(s.title)}</b><br><span class="muted">${esc(s.artist || "")}</span></span>
      </button>`,
    )
    .join("");
}

function updateSing() {
  const practice = document.querySelector('input[name="mode"]:checked').value === "practice";
  $("btn-sing").disabled = !(selected && $("singer").value.trim());
  $("btn-sing").textContent = practice ? "Treinar!" : "Cantar!";
}

$("songs").addEventListener("click", (e) => {
  const b = e.target.closest(".remote-song");
  if (!b) return;
  selected = b.dataset.id;
  renderSongs();
  updateSing();
});
$("search").addEventListener("input", renderSongs);
$("singer").addEventListener("input", updateSing);
document.querySelectorAll('input[name="mode"]').forEach((r) => r.addEventListener("change", updateSing));

$("btn-sing").onclick = async () => {
  const practice = document.querySelector('input[name="mode"]:checked').value === "practice";
  const short = document.querySelector('input[name="length"]:checked').value === "short";
  if (await command({ type: "start", singer: $("singer").value.trim(), songId: selected, practice, short })) {
    $("msg").textContent = "Enviado! Olhe para a tela. 🎤";
  }
};
$("btn-pause").onclick = () => command({ type: "pause" });
$("btn-end").onclick = () => {
  if (confirm("Encerrar a música agora?")) command({ type: "end" });
};
$("btn-next").onclick = () => command({ type: "next" });

function showStatus(st) {
  const screen = st.screen || "library";
  $("choose").classList.toggle("hidden", screen !== "library");
  $("playing").classList.toggle("hidden", screen !== "stage");
  $("after").classList.toggle("hidden", screen !== "result");
  $("btn-pause").textContent = st.paused ? "▶ Continuar" : "⏸ Pausar";
  if (screen === "stage") {
    $("status").innerHTML = `<div class="muted">Cantando agora${st.practice ? " (treino)" : ""}</div>
      <div class="big">${esc(st.singer)}</div><div>${esc(st.title)}</div><div class="score-now">${st.score ?? 0} pts</div>`;
  } else if (screen === "result") {
    $("status").innerHTML = `<div class="muted">Resultado</div><div class="big">${esc(st.singer)}</div>
      <div>${esc(st.title)}</div><div class="score-now">${st.total ?? "…"} pts</div>`;
  } else {
    $("status").innerHTML = `<div class="big">Palco livre! 🎤</div><div class="muted">Escolha quem canta e a música.</div>`;
    $("msg").textContent = "";
  }
}

async function poll() {
  if (lost) return;
  try {
    const res = await fetch(`/api/remote/status?token=${encodeURIComponent(token)}`);
    if (res.status === 403) return setLost();
    showStatus(await res.json());
  } catch {
    $("status").textContent = "Sem conexão com o Cantaê!… tentando de novo.";
  }
}

async function loadLists() {
  try {
    const [s, p, r] = await Promise.all(["/api/songs", "/api/players", "/api/ranking"].map((u) => fetch(u).then((x) => x.json())));
    songs = s;
    renderSongs();
    $("players").innerHTML = p.map((x) => `<option value="${esc(x.name)}">`).join("");
    $("rank").innerHTML = r.players.length
      ? r.players
          .slice(0, 10)
          .map((x) => `<li><b>${esc(x.name)}</b> <span class="muted">${x.total} pts</span></li>`)
          .join("")
      : `<li class="muted">Ninguém cantou ainda.</li>`;
  } catch {
    /* tenta de novo no próximo ciclo */
  }
}

if (!token) setLost();
else {
  poll();
  loadLists();
  setInterval(poll, 1500);
  setInterval(loadLists, 10000);
}
