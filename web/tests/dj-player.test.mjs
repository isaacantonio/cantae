import test from "node:test";
import assert from "node:assert/strict";
import { DjPlayer } from "../js/dj-player.js";

// AudioContext de mentira: o relógio só anda quando o teste manda.
function fakeCtx() {
  const ctx = {
    currentTime: 0,
    destination: {},
    started: [],
    resume: async () => {},
    createGain: () => ({ gain: { value: 1 }, connect: (x) => x, disconnect() {} }),
    createBufferSource() {
      const n = {
        connect: (x) => x,
        disconnect() {},
        start: (at, offset) => ctx.started.push({ n, at, offset }),
        stop: () => (n.stopped = true),
      };
      return n;
    },
  };
  return ctx;
}
const song = (id, duration = 100) => ({ music: { id, duration }, voice: { id, duration } });
const setup = (load = async (id) => song(id)) => {
  const ctx = fakeCtx();
  let ends = 0;
  const p = new DjPlayer({ ctx, load, onEnd: () => ends++ });
  return { ctx, p, ends: () => ends };
};
const playingNodes = (ctx) => ctx.started.filter((s) => !s.n.stopped);

test("toca voz e instrumental no mesmo instante e do mesmo ponto", async () => {
  const { ctx, p } = setup();
  await p.open("a");
  const [m, v] = ctx.started;
  assert.equal(m.at, v.at);
  assert.equal(m.offset, v.offset);
  assert.equal(p.playing, true);
});

test("pausar guarda o ponto e continuar volta nele", async () => {
  const { ctx, p } = setup();
  await p.open("a");
  ctx.currentTime = p.startedAt + 30;
  p.pause();
  ctx.currentTime += 50;
  assert.equal(p.position(), 30);
  assert.equal(playingNodes(ctx).length, 0);
  p.resume();
  assert.equal(ctx.started.at(-1).offset, 30);
  assert.equal(playingNodes(ctx).length, 2);
});

test("adiantar funciona tocando e em pausa, sem passar do fim", async () => {
  const { ctx, p } = setup();
  await p.open("a");
  p.seek(60);
  assert.equal(playingNodes(ctx).length, 2);
  assert.equal(p.position(), 60);
  p.pause();
  p.seek(500);
  assert.equal(p.playing, false);
  assert.ok(p.position() <= 100);
  p.seek(-5);
  assert.equal(p.position(), 0);
});

test("trocar de faixa rápido: só a última toca", async () => {
  const waits = {};
  const { ctx, p } = setup((id) => new Promise((ok) => (waits[id] = () => ok(song(id)))));
  const a = p.open("a");
  const b = p.open("b");
  waits.b();
  assert.equal(await b, true);
  waits.a();
  assert.equal(await a, false);
  assert.equal(p.id, "b");
  assert.equal(playingNodes(ctx).length, 2);
  assert.equal(ctx.started[0].n.buffer.id, "b");
});

test("trocar de faixa cancela o carregamento da anterior", async () => {
  const signals = {};
  const { p } = setup((id, signal) => {
    signals[id] = signal;
    return id === "a" ? new Promise((_, no) => signal.addEventListener("abort", () => no(new Error("cancelado")))) : Promise.resolve(song(id));
  });
  const a = p.open("a");
  await p.open("b");
  assert.equal(await a, false); // cancelada não é erro
  assert.equal(signals.a.aborted, true);
  assert.equal(signals.b.aborted, false);
});

test("pausar enquanto carrega: abre sem tocar", async () => {
  let go;
  const { ctx, p } = setup(() => new Promise((ok) => (go = () => ok(song("a")))));
  const a = p.open("a");
  p.pause();
  go();
  await a;
  assert.equal(p.playing, false);
  assert.equal(ctx.started.length, 0);
  p.resume();
  assert.equal(p.playing, true);
});

test("fim da música avisa uma vez; parar ou trocar não avisa", async () => {
  const { ctx, p, ends } = setup();
  await p.open("a");
  const old = ctx.started[0].n;
  p.seek(10);
  old.onended?.();
  assert.equal(ends(), 0);
  playingNodes(ctx)[0].n.onended();
  assert.equal(ends(), 1);
  assert.equal(p.playing, false);
});

test("a próxima já carregada é aproveitada; se falhou, tenta de novo", async () => {
  const calls = [];
  let fail = true;
  const { p } = setup(async (id) => {
    calls.push(id);
    if (id === "c" && fail) throw new Error("x");
    return song(id);
  });
  await p.open("a");
  p.preload("b");
  p.preload("b");
  await p.open("b");
  assert.deepEqual(calls, ["a", "b"]);
  p.preload("c");
  await new Promise((r) => setTimeout(r));
  fail = false;
  assert.equal(await p.open("c"), true);
});

test("erro ao carregar chega em quem pediu", async () => {
  const { p } = setup(async () => {
    throw new Error("sem arquivo");
  });
  await assert.rejects(p.open("a"), /sem arquivo/);
  assert.equal(p.playing, false);
  assert.equal(p.loading, false);
});

test("volume e voz valem na hora", async () => {
  const { p } = setup();
  p.setVolume(0.4);
  p.setVoice(false);
  await p.open("a");
  assert.equal(p.master.gain.value, 0.4);
  assert.equal(p.voiceGain.gain.value, 0);
  p.setVoice(true);
  assert.equal(p.voiceGain.gain.value, 1);
});
