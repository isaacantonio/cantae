import test from "node:test";
import assert from "node:assert/strict";
import { DjQueue } from "../js/dj-queue.js";

const ids = ["a", "b", "c", "d", "e"];
const walk = (q, n) => Array.from({ length: n }, () => q.next());

test("em ordem: começa na primeira, avança e recomeça no fim", () => {
  const q = new DjQueue();
  q.setSongs(ids);
  assert.equal(q.current, "a");
  assert.equal(q.peekNext(), "b");
  assert.deepEqual(walk(q, 5), ["b", "c", "d", "e", "a"]);
});

test("em ordem: voltar vai para a anterior e dá a volta na primeira", () => {
  const q = new DjQueue();
  q.setSongs(ids);
  q.jump("b");
  assert.equal(q.prev(), "a");
  assert.equal(q.prev(), "e");
});

test("aleatório: ninguém repete até todas tocarem, e a rodada nova não emenda a mesma música", () => {
  for (let i = 0; i < 200; i++) {
    const q = new DjQueue({ shuffle: true });
    q.setSongs(ids);
    const first = [q.current, ...walk(q, 4)];
    assert.deepEqual([...first].sort(), ids);
    const peek = q.peekNext();
    const second = walk(q, 5);
    assert.equal(second[0], peek);
    assert.notEqual(second[0], first[4]);
    assert.deepEqual([...second].sort(), ids);
  }
});

test("aleatório: voltar refaz o caminho", () => {
  const q = new DjQueue({ shuffle: true });
  q.setSongs(ids);
  const a = q.current;
  const b = q.next();
  q.next();
  assert.equal(q.prev(), b);
  assert.equal(q.prev(), a);
  assert.equal(q.prev(), a);
});

test("aleatório: escolher uma faixa não faz as outras repetirem nem sumirem", () => {
  const q = new DjQueue({ shuffle: true });
  q.setSongs(ids);
  const first = q.current;
  const last = q.order[4];
  q.jump(last);
  assert.equal(q.current, last);
  assert.deepEqual([first, last, ...walk(q, 3)].sort(), ids);
});

test("ligar e desligar o aleatório não troca a música atual", () => {
  const q = new DjQueue();
  q.setSongs(ids);
  q.jump("c");
  q.setShuffle(true);
  assert.equal(q.current, "c");
  assert.deepEqual(["c", ...walk(q, 4)].sort(), ids);
  q.jump("c");
  q.setShuffle(false);
  assert.equal(q.current, "c");
  assert.equal(q.next(), "d");
});

test("música nova entra sem mexer na atual e ainda toca nesta rodada", () => {
  const o = new DjQueue();
  o.setSongs(["a", "c"]);
  o.jump("c");
  o.setSongs(["a", "b", "c", "d"]);
  assert.equal(o.current, "c");
  assert.equal(o.next(), "d");
  for (let i = 0; i < 100; i++) {
    const q = new DjQueue({ shuffle: true });
    q.setSongs(ids);
    const played = [q.current, q.next()];
    q.setSongs([...ids, "f"]);
    assert.equal(q.current, played[1]);
    assert.deepEqual([...played, ...walk(q, 4)].sort(), [...ids, "f"]);
  }
});

test("apagar a música atual: a próxima é a que viria depois dela", () => {
  const q = new DjQueue();
  q.setSongs(ids);
  q.jump("c");
  q.setSongs(["a", "b", "d", "e"]);
  assert.equal(q.peekNext(), "d");
  assert.equal(q.next(), "d");
});

test("lista vazia e lista de uma música só", () => {
  const q = new DjQueue({ shuffle: true });
  q.setSongs([]);
  assert.equal(q.current, null);
  assert.equal(q.next(), null);
  assert.equal(q.prev(), null);
  q.setSongs(["a"]);
  assert.equal(q.current, "a");
  assert.equal(q.next(), "a");
  assert.equal(q.prev(), "a");
});
