// Medalhas engraçadas e frase do resultado.

const MEDALS = [
  { id: "show", icon: "🏆", title: "Show de bola!", text: "Nota de artista profissional.", when: (s) => s.total >= 0.85 * s.max },
  { id: "tempo", icon: "⏱️", title: "Relógio suíço", text: "Entrou no tempo em quase tudo.", when: (s) => s.timing >= 0.9 * s.cfg.timingPoints },
  { id: "afinado", icon: "🎯", title: "Afinadíssimo(a)", text: "Acertou as notas como poucos.", when: (s) => s.pitch >= 0.75 * s.cfg.pitchPoints },
  { id: "decor", icon: "📜", title: "Sabe de cor", text: "Cantou a letra quase toda certinha.", when: (s) => s.ratio >= 0.85 },
  {
    id: "chuveiro",
    icon: "🚿",
    title: "Cantor(a) de chuveiro",
    text: "O ritmo tá aí, a afinação a gente treina!",
    when: (s) => s.pitch < 0.3 * s.cfg.pitchPoints && s.timing >= 0.6 * s.cfg.timingPoints,
  },
  {
    id: "lala",
    icon: "🎵",
    title: "Lá-lá-lá",
    text: "Inventou uma letra nova, mas no ritmo!",
    when: (s) => s.verified && s.ratio < 0.3 && s.timing >= 0.5 * s.cfg.timingPoints,
  },
  { id: "sempressa", icon: "🐢", title: "Sem pressa", text: "Na próxima, entra junto com a música!", when: (s) => s.timing < 0.3 * s.cfg.timingPoints },
];

const BRAVE = { id: "coragem", icon: "💪", title: "Coragem é tudo!", text: "Subiu no palco, já ganhou." };

export const maxScore = (cfg) => cfg.timingPoints + cfg.pitchPoints + cfg.wordsBonusPoints;

/**
 * @param {{timing:number, pitch:number, ratio:number, total:number, verified?:boolean}} r
 * @param {{timingPoints:number, pitchPoints:number, wordsBonusPoints:number}} cfg
 * @returns {{id:string, icon:string, title:string, text:string}[]} até 3 medalhas
 */
export function medalsFor(r, cfg) {
  const s = { ...r, verified: r.verified ?? true, cfg, max: maxScore(cfg) };
  const won = MEDALS.filter((m) => m.when(s)).map(({ when, ...m }) => m);
  return (won.length ? won : [BRAVE]).slice(0, 3);
}

export function cheerFor(total, cfg) {
  const k = total / maxScore(cfg);
  if (k >= 0.85) return "Que voz! 🔥";
  if (k >= 0.65) return "Mandou muito bem!";
  if (k >= 0.45) return "Boa! Dá pra subir mais.";
  return "O importante é se divertir!";
}
