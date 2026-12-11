// Pré-pontuação ao vivo: tempo (entrada e presença por palavra) + afinação.
import { semitoneDistance } from "./pitch.js";

export function pitchCredit(distance, cfg) {
  if (distance <= cfg.pitchFullSemitones) return 1;
  if (distance <= cfg.pitchHalfSemitones) return 0.5;
  return 0;
}

export class LiveScorer {
  /**
   * @param {{lines: Array<{start:number,end:number,words:Array<{start:number,end:number}>}>, melody?: {hopS:number, hz:number[]}}} song
   * @param {object} cfg parâmetros de config/scoring.json
   */
  constructor(song, cfg) {
    this.cfg = cfg;
    this.frameS = cfg.frameMs / 1000;
    this.melody = song.melody && song.melody.hz && song.melody.hz.length ? song.melody : null;
    this.lines = song.lines
      .filter((l) => l.words && l.words.length > 0)
      .map((l) => ({
        start: l.start,
        end: l.end,
        words: l.words,
        voiced: new Array(l.words.length).fill(0),
        entered: false,
        done: false,
      }));
    this.totalWords = this.lines.reduce((n, l) => n + l.words.length, 0);
    this.pitchFrames = 0;
    this.pitchCreditSum = 0;
    this.lastT = 0;
  }

  addFrame(t, { voiced, hz }) {
    const { wordToleranceS: tol, lineEntryWindowS: win } = this.cfg;
    this.lastT = t;
    for (const line of this.lines) {
      if (line.done) continue;
      if (t > line.end + tol) {
        line.done = true;
        continue;
      }
      if (t < line.start - Math.max(tol, win)) continue;
      if (!voiced) continue;
      if (!line.entered && t >= line.start - win && t <= line.start + win) line.entered = true;
      line.words.forEach((w, i) => {
        if (t >= w.start - tol && t <= w.end + tol) line.voiced[i] += 1;
      });
    }

    if (voiced && hz && this.melody) {
      const idx = Math.round(t / this.melody.hopS);
      const ref = this.melody.hz[idx];
      if (ref && ref > 0) {
        this.pitchFrames += 1;
        this.pitchCreditSum += pitchCredit(semitoneDistance(hz, ref), this.cfg);
      }
    }
  }

  _lineScore(line) {
    let ok = 0;
    line.words.forEach((w, i) => {
      const expected = Math.max(1, (w.end - w.start) / this.frameS);
      if (Math.min(1, line.voiced[i] / expected) >= this.cfg.wordVoicedFraction) ok += 1;
    });
    return 0.8 * (ok / line.words.length) + 0.2 * (line.entered ? 1 : 0);
  }

  snapshot() {
    let timingSum = 0;
    let doneWords = 0;
    for (const line of this.lines) {
      if (!line.done) continue;
      timingSum += this._lineScore(line) * line.words.length;
      doneWords += line.words.length;
    }
    const timing = this.totalWords ? (this.cfg.timingPoints * timingSum) / this.totalWords : 0;
    const avgCredit = this.pitchFrames ? this.pitchCreditSum / this.pitchFrames : 0;
    const progress = this.totalWords ? doneWords / this.totalWords : 0;
    const pitch = this.cfg.pitchPoints * avgCredit * progress;

    let lastLineEntered = null;
    for (const line of this.lines) {
      if (line.start - this.cfg.lineEntryWindowS <= this.lastT) lastLineEntered = line.entered;
    }
    return { timing, pitch, total: timing + pitch, lastLineEntered };
  }
}
