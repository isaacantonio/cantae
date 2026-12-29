import { test } from "node:test";
import assert from "node:assert/strict";
import { cheerFor, maxScore, medalsFor, scoreFactor } from "../js/medals.js";

const cfg = { timingPoints: 700, pitchPoints: 300, shortMaxPoints: 500 };
const ids = (r) => medalsFor(r, cfg).map((m) => m.id);

test("max score", () => assert.equal(maxScore(cfg), 1000));

test("short version is worth the same in every song", () => {
  assert.equal(maxScore(cfg) * scoreFactor(true, cfg), 500);
  assert.equal(maxScore(cfg) * scoreFactor(false, cfg), 1000);
});

test("great performance gets top medals, max 3", () => {
  assert.deepEqual(ids({ timing: 690, pitch: 280, total: 970 }), ["show", "tempo", "afinado"]);
});

test("in time but off key is a shower singer", () => {
  assert.ok(ids({ timing: 500, pitch: 40, total: 540 }).includes("chuveiro"));
});

test("late singer and fallback", () => {
  assert.ok(ids({ timing: 100, pitch: 150, total: 250 }).includes("sempressa"));
  assert.deepEqual(ids({ timing: 300, pitch: 150, total: 450 }), ["coragem"]);
});

test("cheer tiers", () => {
  assert.equal(cheerFor(900, cfg), "Que voz! 🔥");
  assert.equal(cheerFor(700, cfg), "Mandou muito bem!");
  assert.equal(cheerFor(500, cfg), "Boa! Dá pra subir mais.");
  assert.equal(cheerFor(100, cfg), "O importante é se divertir!");
});
