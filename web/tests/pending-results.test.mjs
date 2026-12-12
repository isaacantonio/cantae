import { test } from "node:test";
import assert from "node:assert/strict";

const store = new Map();
globalThis.localStorage = {
  getItem: (k) => (store.has(k) ? store.get(k) : null),
  setItem: (k, v) => store.set(k, String(v)),
};
const { OFFLINE_MSG, saveResultSafe } = await import("../js/api.js");
const pending = () => JSON.parse(store.get("cantae.pendingResults") || "[]");

test("servidor fora: guarda o placar e envia depois", async () => {
  store.clear();
  assert.equal(await saveResultSafe({ n: 1 }, async () => { throw new Error(OFFLINE_MSG); }), null);
  assert.deepEqual(pending(), [{ n: 1 }]);
  const sent = [];
  await saveResultSafe({ n: 2 }, async (r) => (sent.push(r), { ok: true }));
  assert.deepEqual(sent, [{ n: 1 }, { n: 2 }]);
  assert.deepEqual(pending(), []);
});

test("placar recusado pelo servidor não fica guardado para sempre", async () => {
  store.clear();
  await saveResultSafe({ n: 1 }, async () => { throw new Error("Informe o nome do jogador."); });
  assert.deepEqual(pending(), []);
});

test("guarda no máximo 50 placares", async () => {
  store.clear();
  const offline = async () => { throw new Error(OFFLINE_MSG); };
  for (let i = 0; i < 60; i++) await saveResultSafe({ n: i }, offline);
  assert.equal(pending().length, 50);
  assert.equal(pending()[49].n, 59);
});

test("lixo no armazenamento não quebra o salvamento", async () => {
  store.clear();
  store.set("cantae.pendingResults", "{quebrado");
  assert.deepEqual(await saveResultSafe({ n: 1 }, async () => ({ ok: 1 })), { ok: 1 });
});
