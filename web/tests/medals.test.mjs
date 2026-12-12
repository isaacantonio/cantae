import { test } from "node:test";
import assert from "node:assert/strict";
import { cheerFor, maxScore, medalsFor } from "../js/medals.js";

const cfg = { timingPoints: 700, pitchPoints: 300, wordsBonusPoints: 300 };
const ids = (r) => medalsFor(r, cfg).map((m) => m.id);

test("max score", () => assert.equal(maxScore(cfg), 1300));

test("great performance gets top medals, max 3", () => {
  const m = ids({ timing: 690, pitch: 280, ratio: 0.95, total: 1250 });
  assert.deepEqual(m, ["show", "tempo", "afinado"]);
});

test("in time but off key is a shower singer", () => {
  assert.ok(ids({ timing: 500, pitch: 40, ratio: 0.6, total: 700 }).includes("chuveiro"));
});

test("invented lyrics only when words were verified", () => {
  assert.ok(ids({ timing: 400, pitch: 150, ratio: 0.1, total: 580 }).includes("lala"));
  assert.ok(!ids({ timing: 400, pitch: 150, ratio: 0, total: 550, verified: false }).includes("lala"));
});

test("late singer and fallback", () => {
  assert.ok(ids({ timing: 100, pitch: 150, ratio: 0.5, total: 400 }).includes("sempressa"));
  assert.deepEqual(ids({ timing: 300, pitch: 150, ratio: 0.5, total: 600 }), ["coragem"]);
});

test("cheer tiers", () => {
  assert.equal(cheerFor(1200, cfg), "Que voz! 🔥");
  assert.equal(cheerFor(900, cfg), "Mandou muito bem!");
  assert.equal(cheerFor(600, cfg), "Boa! Dá pra subir mais.");
  assert.equal(cheerFor(100, cfg), "O importante é se divertir!");
});
