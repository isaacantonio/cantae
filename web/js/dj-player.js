// Reprodutor do Modo DJ: toca instrumental + voz juntos, com pausa, avanço e volume.
// Recebe o AudioContext e a função que carrega a música, para poder ser testado sem navegador.

const START_DELAY_S = 0.05;

export class DjPlayer {
  /** load(id, signal) devolve { music, voice } (AudioBuffers; voice pode ser null). */
  constructor({ ctx, load, onEnd = () => {}, onChange = () => {} }) {
    this.ctx = ctx;
    this.load = load;
    this.onEnd = onEnd;
    this.onChange = onChange;
    this.master = ctx.createGain();
    this.master.connect(ctx.destination);
    this.voiceGain = ctx.createGain();
    this.voiceGain.connect(this.master);
    this.id = null;
    this.tracks = null;
    this.playing = false;
    this.loading = false;
    this.offset = 0;
    this.startedAt = 0;
    this._nodes = [];
    this._wantPlay = false;
    this._job = null; // carregamento da música atual
    this._ahead = null; // carregamento adiantado da próxima
  }

  get duration() {
    return this.tracks?.music.duration ?? 0;
  }

  /** Tocando, ou carregando para tocar. */
  get active() {
    return this.playing || (this.loading && this._wantPlay);
  }

  /** Abre e toca. Devolve false se outra faixa foi escolhida enquanto esta carregava. */
  async open(id) {
    this._stopNodes();
    this._job?.ctl.abort();
    if (this._ahead?.id === id) {
      this._job = this._ahead;
    } else {
      this._ahead?.ctl.abort();
      this._job = this._fetch(id);
    }
    this._ahead = null;
    const job = this._job;
    this.id = id;
    this.tracks = null;
    this.offset = 0;
    this.loading = true;
    this._wantPlay = true;
    this.onChange();
    try {
      const tracks = await job.promise;
      if (job !== this._job) return false;
      this.tracks = tracks;
    } catch (err) {
      if (job !== this._job) return false;
      this._job = null;
      this.loading = false;
      this.onChange();
      throw err;
    }
    this._job = null;
    this.loading = false;
    if (this._wantPlay) this._start();
    this.onChange();
    return true;
  }

  /** Carrega a próxima antes da hora, para não ficar silêncio entre as músicas. */
  preload(id) {
    if (this._ahead?.id === id) return;
    this._ahead?.ctl.abort();
    const job = (this._ahead = this._fetch(id));
    job.promise.catch(() => {
      if (this._ahead === job) this._ahead = null; // tenta de novo quando chegar a vez
    });
  }

  pause() {
    this._wantPlay = false;
    if (this.playing) {
      this.offset = this.position();
      this._stopNodes();
    }
    this.onChange();
  }

  resume() {
    this._wantPlay = true;
    if (this.tracks && !this.playing) this._start();
    this.onChange();
  }

  seek(t) {
    if (!this.tracks) return;
    const wasPlaying = this.playing;
    this._stopNodes();
    this.offset = Math.min(Math.max(0, t), Math.max(0, this.duration - 0.2));
    if (wasPlaying) this._start();
    this.onChange();
  }

  position() {
    if (!this.playing) return this.offset;
    return Math.min(this.duration, this.offset + Math.max(0, this.ctx.currentTime - this.startedAt));
  }

  setVolume(v) {
    this.master.gain.value = v;
  }

  setVoice(on) {
    this.voiceGain.gain.value = on ? 1 : 0;
  }

  _fetch(id) {
    const ctl = new AbortController();
    return { id, ctl, promise: this.load(id, ctl.signal) };
  }

  _start() {
    this.ctx.resume();
    const at = this.ctx.currentTime + START_DELAY_S;
    const add = (buffer, out) => {
      const node = this.ctx.createBufferSource();
      node.buffer = buffer;
      node.connect(out);
      node.start(at, this.offset);
      this._nodes.push(node);
      return node;
    };
    const music = add(this.tracks.music, this.master);
    if (this.tracks.voice) add(this.tracks.voice, this.voiceGain);
    this.startedAt = at;
    this.playing = true;
    music.onended = () => {
      if (!this._nodes.includes(music)) return; // parada por nós, não chegou ao fim
      this._stopNodes();
      this.offset = 0;
      this.onEnd();
    };
  }

  _stopNodes() {
    const nodes = this._nodes;
    this._nodes = [];
    this.playing = false;
    for (const node of nodes) {
      node.onended = null;
      node.stop();
      node.disconnect();
    }
  }
}
