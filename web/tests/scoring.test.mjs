import { test } from "node:test";
import assert from "node:assert/strict";
import { LiveScorer, pitchCredit } from "../js/scoring.js";

const cfg = {
  frameMs: 20,
  wordToleranceS: 0.2,
  lineEntryWindowS: 0.4,
  wordVoicedFraction: 0.5,
  pitchFullSemitones: 1,
  pitchHalfSemitones: 2,
  timingPoints: 700,
  pitchPoints: 300,
  wordsBonusPoints: 300,
};

// Duas linhas de 2 palavras; referência constante em 220 Hz durante as palavras.
function makeSong({ emptyLine = false } = {}) {
  const lines = [
    { start: 1, end: 2, text: "a b", words: [{ text: "a", start: 1, end: 1.5 }, { text: "b", start: 1.5, end: 2 }] },
    { start: 3, end: 4, text: "c d", words: [{ text: "c", start: 3, end: 3.5 }, { text: "d", start: 3.5, end: 4 }] },
  ];
  if (emptyLine) lines.splice(1, 0, { start: 2.2, end: 2.8, text: "", words: [] });
  const hopS = 0.01;
  const hz = Array.from({ length: 600 }, (_, i) => {
    const t = i * hopS;
    return (t >= 1 && t < 2) || (t >= 3 && t < 4) ? 220 : 0;
  });
  return { lines, melody: { hopS, hz } };
}

function run(song, { delay = 0, hz = 220, silent = false } = {}) {
  const s = new LiveScorer(song, cfg);
  for (let t = 0; t <= 6; t += cfg.frameMs / 1000) {
    const singing =
      !silent && song.lines.some((l) => l.words.length && t >= l.start + delay && t < l.end + delay);
    s.addFrame(t, { voiced: singing, hz: singing ? hz : null });
  }
  return s.snapshot();
}

test("pitchCredit: total, meio e zero", () => {
  assert.equal(pitchCredit(0.8, cfg), 1);
  assert.equal(pitchCredit(1.5, cfg), 0.5);
  assert.equal(pitchCredit(3, cfg), 0);
});

test("cantar tudo no tempo e afinado ≈ 1000", () => {
  const r = run(makeSong());
  assert.ok(r.total > 980, `total ${r.total}`);
});

test("silêncio total = 0 sem erro", () => {
  const r = run(makeSong(), { silent: true });
  assert.equal(r.total, 0);
  assert.equal(r.timing, 0);
  assert.equal(r.pitch, 0);
});

test("entrar 1 s atrasado derruba o tempo", () => {
  const r = run(makeSong(), { delay: 1 });
  assert.ok(r.timing < 0.3 * 700, `timing ${r.timing}`);
});

test("desafinado no tempo vence afinado atrasado (CA-04)", () => {
  const offKey = run(makeSong(), { hz: 220 * Math.pow(2, 3 / 12) });
  const late = run(makeSong(), { delay: 1 });
  assert.ok(offKey.total > late.total, `${offKey.total} <= ${late.total}`);
});

test("oitava abaixo conta como afinado", () => {
  const r = run(makeSong(), { hz: 110 });
  assert.ok(r.pitch > 290, `pitch ${r.pitch}`);
});

test("cantar só metade da música não dá afinação cheia", () => {
  const song = makeSong();
  const s = new LiveScorer(song, cfg);
  for (let t = 0; t <= 6; t += 0.02) {
    const singing = t >= 1 && t < 2; // só a 1ª linha
    s.addFrame(t, { voiced: singing, hz: singing ? 220 : null });
  }
  const r = s.snapshot();
  assert.ok(Math.abs(r.pitch - 0.5 * 300) < 1, `pitch ${r.pitch}`);
});

test("peso da entrada da linha vem da configuração", () => {
  const heavy = { ...cfg, lineEntryWeight: 0.5 };
  const s = new LiveScorer(makeSong(), heavy);
  // canta as palavras, mas entra 0,5 s atrasado em todas as linhas (fora da janela de 0,4 s)
  for (let t = 0; t <= 6; t += 0.02) {
    const singing = (t >= 1.5 && t < 2) || (t >= 3.5 && t < 4);
    s.addFrame(t, { voiced: singing, hz: singing ? 220 : null });
  }
  assert.ok(s.snapshot().timing <= 0.5 * 700 + 1e-6);
});

test("linha vazia não altera o resultado", () => {
  const a = run(makeSong());
  const b = run(makeSong({ emptyLine: true }));
  assert.ok(Math.abs(a.total - b.total) < 1e-6);
});

test("pontuação acumula conforme as linhas terminam", () => {
  const song = makeSong();
  const s = new LiveScorer(song, cfg);
  for (let t = 0; t <= 2.5; t += 0.02) {
    const singing = t >= 1 && t < 2;
    s.addFrame(t, { voiced: singing, hz: singing ? 220 : null });
  }
  const mid = s.snapshot();
  assert.ok(mid.total > 400 && mid.total < 600, `meio ${mid.total}`);
  assert.equal(mid.lastLineEntered, true);
});
