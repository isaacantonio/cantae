// Fila do Modo DJ: em ordem ou aleatória, sem tela e sem som (só decide o que toca).

function shuffled(ids, random = Math.random) {
  const out = [...ids];
  for (let i = out.length - 1; i > 0; i--) {
    const j = Math.floor(random() * (i + 1));
    [out[i], out[j]] = [out[j], out[i]];
  }
  return out;
}

export class DjQueue {
  constructor({ shuffle = false } = {}) {
    this.shuffle = shuffle;
    this.songs = []; // ordem da biblioteca
    this.order = []; // ordem desta rodada
    this.pos = -1; // onde estamos em `order`
    this.current = null;
    this._round = null; // próxima rodada do aleatório, sorteada antes para "A seguir" acertar
  }

  /** Atualiza a lista de músicas sem mexer na que está tocando. */
  setSongs(ids) {
    const added = ids.filter((id) => !this.songs.includes(id));
    this.songs = [...ids];
    this._round = null;
    if (!ids.length) {
      this.order = [];
      this.pos = -1;
      this.current = null;
      return;
    }
    if (this.current === null) {
      this.order = this.shuffle ? shuffled(ids) : [...ids];
      this._go(0);
      return;
    }
    // Se a atual foi apagada, ficamos "entre" a anterior e a que vinha depois dela.
    const before = this.order.slice(0, this.pos + 1).filter((id) => ids.includes(id));
    const after = this.order.slice(this.pos + 1).filter((id) => ids.includes(id));
    if (this.shuffle) {
      for (const id of added) after.splice(Math.floor(Math.random() * (after.length + 1)), 0, id);
      this.order = [...before, ...after];
      this.pos = before.length - 1;
    } else {
      this.order = [...ids];
      this.pos = ids.includes(this.current) ? ids.indexOf(this.current) : before.length ? ids.indexOf(before.at(-1)) : -1;
    }
  }

  setShuffle(on) {
    if (on === this.shuffle) return;
    this.shuffle = on;
    this._round = null;
    if (!this.songs.length) return;
    const here = this.songs.includes(this.current);
    if (on) {
      this.order = [...(here ? [this.current] : []), ...shuffled(this.songs.filter((id) => id !== this.current))];
      this.pos = here ? 0 : -1;
    } else {
      this.order = [...this.songs];
      this.pos = this.songs.indexOf(this.current);
    }
  }

  peekNext() {
    if (!this.order.length) return null;
    if (this.pos + 1 < this.order.length) return this.order[this.pos + 1];
    return this._nextRound()[0];
  }

  next() {
    if (!this.order.length) return null;
    if (this.pos + 1 < this.order.length) return this._go(this.pos + 1);
    this.order = this._nextRound();
    this._round = null;
    return this._go(0);
  }

  prev() {
    if (!this.order.length) return null;
    const i = this.order[this.pos] === this.current ? this.pos - 1 : this.pos;
    if (i >= 0) return this._go(i);
    return this._go(this.shuffle ? 0 : this.order.length - 1);
  }

  /** Toca uma faixa escolhida. No aleatório, ela entra agora e as outras seguem na fila. */
  jump(id) {
    const i = this.order.indexOf(id);
    if (i < 0) return null;
    if (!this.shuffle) return this._go(i);
    if (i === this.pos) return this._go(i);
    this.order.splice(i, 1);
    if (i < this.pos) this.pos--;
    this.order.splice(this.pos + 1, 0, id);
    return this._go(this.pos + 1);
  }

  _go(i) {
    this.pos = i;
    this.current = this.order[i];
    return this.current;
  }

  _nextRound() {
    if (!this.shuffle) return this.order;
    if (!this._round) {
      this._round = shuffled(this.songs);
      // Não emenda a mesma música no fim de uma rodada e no começo da outra.
      if (this._round.length > 1 && this._round[0] === this.current) this._round.push(this._round.shift());
    }
    return this._round;
  }
}
