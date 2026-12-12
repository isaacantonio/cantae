// Linha de afinação: notas da música como barras e a voz de quem canta como pontos.

export const hzToMidi = (hz) => 69 + 12 * Math.log2(hz / 440);

/** Junta quadros vizinhos da melodia em notas {t0, t1, midi}. */
export function noteSegments(melody, { tolerance = 0.6, minDur = 0.08 } = {}) {
  const segs = [];
  let cur = null;
  melody.hz.forEach((hz, i) => {
    const t = i * melody.hopS;
    if (!(hz > 0)) {
      cur = null;
      return;
    }
    const m = hzToMidi(hz);
    if (cur && Math.abs(m - cur.midi) <= tolerance && t - cur.t1 <= melody.hopS * 1.5) {
      cur.sum += m;
      cur.n += 1;
      cur.midi = cur.sum / cur.n;
      cur.t1 = t + melody.hopS;
    } else {
      cur = { t0: t, t1: t + melody.hopS, midi: m, sum: m, n: 1 };
      segs.push(cur);
    }
  });
  return segs.filter((s) => s.t1 - s.t0 >= minDur).map(({ t0, t1, midi }) => ({ t0, t1, midi }));
}

/** Leva a nota cantada para a oitava mais próxima da referência (homem/mulher cantando junto). */
export function foldToNear(midi, ref) {
  return midi + 12 * Math.round((ref - midi) / 12);
}

function percentile(sorted, p) {
  return sorted[Math.min(sorted.length - 1, Math.max(0, Math.round((sorted.length - 1) * p)))];
}

export class PitchLine {
  constructor(canvas, melody, { past = 2, future = 4 } = {}) {
    this.canvas = canvas;
    this.ctx = canvas.getContext("2d");
    this.melody = melody;
    this.segs = noteSegments(melody);
    this.past = past;
    this.future = future;
    this.voice = []; // {t, midi, hit}
    const mids = this.segs.map((s) => s.midi).sort((a, b) => a - b);
    const lo = mids.length ? percentile(mids, 0.05) : 55;
    const hi = mids.length ? percentile(mids, 0.95) : 70;
    this.lo = Math.floor(lo) - 3;
    this.hi = Math.max(this.lo + 10, Math.ceil(hi) + 3);
  }

  refAt(t) {
    const hz = this.melody.hz[Math.round(t / this.melody.hopS)];
    return hz > 0 ? hzToMidi(hz) : null;
  }

  /** Registra a voz no tempo t (mesmo tempo da pontuação). */
  push(t, hz, fullSemitones = 1) {
    if (!hz) return;
    const ref = this.refAt(t);
    const near = ref ?? this.voice.at(-1)?.midi ?? (this.lo + this.hi) / 2;
    const midi = foldToNear(hzToMidi(hz), near);
    this.voice.push({ t, midi, hit: ref !== null && Math.abs(midi - ref) <= fullSemitones });
    while (this.voice.length && this.voice[0].t < t - this.past - 1) this.voice.shift();
  }

  draw(t) {
    const { canvas, ctx } = this;
    const dpr = window.devicePixelRatio || 1;
    const w = canvas.clientWidth;
    const h = canvas.clientHeight;
    if (canvas.width !== Math.round(w * dpr) || canvas.height !== Math.round(h * dpr)) {
      canvas.width = Math.round(w * dpr);
      canvas.height = Math.round(h * dpr);
    }
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, w, h);
    const span = this.past + this.future;
    const x = (tt) => ((tt - (t - this.past)) / span) * w;
    const y = (m) => h - ((Math.min(this.hi, Math.max(this.lo, m)) - this.lo) / (this.hi - this.lo)) * (h - 16) - 8;
    const barH = Math.max(6, (h - 16) / (this.hi - this.lo));

    // notas da música
    for (const s of this.segs) {
      if (s.t1 < t - this.past || s.t0 > t + this.future) continue;
      const active = s.t0 <= t && t <= s.t1;
      ctx.fillStyle = active ? "rgba(232,185,79,0.95)" : "rgba(232,185,79,0.45)";
      const x0 = x(s.t0);
      const bw = Math.max(4, x(s.t1) - x0);
      ctx.beginPath();
      ctx.roundRect(x0, y(s.midi) - barH / 2, bw, barH, barH / 2);
      ctx.fill();
    }

    // agora
    const px = x(t);
    ctx.strokeStyle = "rgba(245,235,221,0.5)";
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.moveTo(px, 0);
    ctx.lineTo(px, h);
    ctx.stroke();

    // voz
    for (const v of this.voice) {
      if (v.t < t - this.past) continue;
      ctx.fillStyle = v.hit ? "#7fd99b" : "rgba(245,235,221,0.85)";
      ctx.beginPath();
      ctx.arc(x(v.t), y(v.midi), 3.5, 0, Math.PI * 2);
      ctx.fill();
    }
  }
}
