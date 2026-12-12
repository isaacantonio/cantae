// Calibração da pontuação: roda o MESMO detector e placar do navegador sobre a voz
// original de uma música (voz.wav) em cenários simulados de cantor.
//
// Uso: node tools/calibrate.mjs <id-da-musica> [config.json] [limiar-de-voz]
import { readFileSync } from "node:fs";
import { detectPitch, rms } from "../web/js/pitch.js";
import { LiveScorer } from "../web/js/scoring.js";

const [songId, cfgPath = "config/scoring.json", thresholdArg = "0.02"] = process.argv.slice(2);
if (!songId) {
  console.error("Uso: node tools/calibrate.mjs <id-da-musica> [config.json] [limiar]");
  process.exit(1);
}
const cfg = JSON.parse(readFileSync(cfgPath, "utf8"));
const song = JSON.parse(readFileSync(`data/library/${songId}/song.json`, "utf8"));
const threshold = Number(thresholdArg);

function readWav(path) {
  const buf = readFileSync(path);
  let pos = 12;
  let fmt = null;
  while (pos < buf.length) {
    const id = buf.toString("ascii", pos, pos + 4);
    const size = buf.readUInt32LE(pos + 4);
    if (id === "fmt ") fmt = { channels: buf.readUInt16LE(pos + 10), rate: buf.readUInt32LE(pos + 12), bits: buf.readUInt16LE(pos + 22) };
    if (id === "data") {
      if (!fmt || fmt.bits !== 16) throw new Error("Esperava WAV PCM 16 bits");
      const n = size / 2 / fmt.channels;
      const out = new Float32Array(n);
      for (let i = 0; i < n; i++) {
        let s = 0;
        for (let c = 0; c < fmt.channels; c++) s += buf.readInt16LE(pos + 8 + (i * fmt.channels + c) * 2);
        out[i] = s / fmt.channels / 32768;
      }
      return { samples: out, rate: fmt.rate };
    }
    pos += 8 + size + (size % 2);
  }
  throw new Error("WAV sem dados");
}

console.log(`Analisando ${songId}…`);
const { samples, rate } = readWav(`data/library/${songId}/voz.wav`);
const WIN = 2048;
const frameS = cfg.frameMs / 1000;
const frames = [];
for (let t = WIN / rate; t < samples.length / rate; t += frameS) {
  const end = Math.round(t * rate);
  const win = samples.subarray(end - WIN, end);
  const level = rms(win);
  const voiced = level >= threshold;
  frames.push({ t, voiced, hz: voiced ? detectPitch(win, rate) : null });
}

const lineOf = (t) => song.lines.findIndex((l) => t >= l.start - 0.5 && t <= l.end + 0.5);
const scenarios = {
  "perfeito (voz original)": (f) => f,
  "atrasado 250 ms": (f) => ({ ...f, t: f.t + 0.25 }),
  "atrasado 500 ms": (f) => ({ ...f, t: f.t + 0.5 }),
  "adiantado 300 ms": (f) => ({ ...f, t: f.t - 0.3 }),
  "1 oitava abaixo": (f) => ({ ...f, hz: f.hz && f.hz / 2 }),
  "desafinado 1 semitom": (f) => ({ ...f, hz: f.hz && f.hz * 2 ** (1 / 12) }),
  "desafinado 2 semitons": (f) => ({ ...f, hz: f.hz && f.hz * 2 ** (2 / 12) }),
  "desafinado 3 semitons": (f) => ({ ...f, hz: f.hz && f.hz * 2 ** (3 / 12) }),
  "canta só metade das linhas": (f) => (lineOf(f.t) % 2 === 1 ? { ...f, voiced: false, hz: null } : f),
  "no ritmo, nota aleatória (fala)": (f) => ({ ...f, hz: f.voiced ? 100 + Math.random() * 250 : null }),
  "zumbido constante 220 Hz": (f) => ({ ...f, voiced: true, hz: 220 }),
  "silêncio": (f) => ({ ...f, voiced: false, hz: null }),
};

const rows = [];
for (const [name, fx] of Object.entries(scenarios)) {
  const sc = new LiveScorer(song, cfg);
  for (const f of frames) {
    const g = fx(f);
    sc.addFrame(g.t, { voiced: g.voiced, hz: g.hz });
  }
  sc.addFrame(1e9, { voiced: false, hz: null });
  const s = sc.snapshot();
  rows.push({ cenário: name, tempo: Math.round(s.timing), afinação: Math.round(s.pitch), total: Math.round(s.total) });
}
console.table(rows);
console.log(`(máximo ao vivo: ${cfg.timingPoints + cfg.pitchPoints}; o bônus de palavras é somado depois)`);
