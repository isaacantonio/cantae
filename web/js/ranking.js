import { api } from "./api.js";

const $ = (id) => document.getElementById(id);
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
const MEDAL = ["🥇", "🥈", "🥉"];

function podium(players) {
  // ordem visual: 2º, 1º, 3º
  const slot = (i) => {
    const p = players[i];
    return p
      ? `<div class="place p${i + 1}"><div class="pos">${MEDAL[i]}</div><div class="name">${esc(p.name)}</div><div class="pts">${p.total} pts</div></div>`
      : `<div class="place p${i + 1} empty"><div class="pos">${MEDAL[i]}</div><div class="name">—</div></div>`;
  };
  $("podium").innerHTML = slot(1) + slot(0) + slot(2);
}

async function refresh() {
  let data;
  try {
    data = await api.ranking();
  } catch {
    return;
  }
  podium(data.players);
  $("players").innerHTML = data.players.length
    ? data.players
        .map(
          (p, i) => `<tr><td>${MEDAL[i] || i + 1}</td><td><b>${esc(p.name)}</b></td><td class="num">${p.total}</td>
            <td class="num">${p.songs}</td><td class="muted">${esc(p.best.title)} (${p.best.total})</td></tr>`,
        )
        .join("")
    : `<tr><td colspan="5" class="muted">Ninguém cantou ainda. Bora abrir o microfone!</td></tr>`;
  $("songs").innerHTML = data.songs.length
    ? data.songs
        .map((s) => `<tr><td>${esc(s.title)} <span class="muted">${esc(s.artist || "")}</span></td><td>${esc(s.best.name)}</td><td class="num">${s.best.total}</td></tr>`)
        .join("")
    : `<tr><td colspan="3" class="muted">—</td></tr>`;
}

$("clear").onclick = async () => {
  if (!confirm("Limpar o ranking?\nO placar atual vai para o arquivo morto e começa um ranking novo.")) return;
  const { archived } = await api.clearRanking();
  $("clear-msg").textContent = archived ? `Ranking guardado em data/archive/${archived}.` : "O ranking já estava vazio.";
  refresh();
};

refresh();
setInterval(refresh, 5000); // atualiza sozinho (bom para deixar numa TV)
