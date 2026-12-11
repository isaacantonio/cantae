import { test } from "node:test";
import assert from "node:assert/strict";
import { findOnset, latencyMs } from "../js/calibration.js";

const SR = 44100;

test("findOnset encontra bipe inserido após ruído de fundo", () => {
  const n = SR; // 1 s
  const buf = new Float32Array(n);
  let seed = 7;
  for (let i = 0; i < n; i++) {
    seed = (seed * 16807) % 2147483647;
    buf[i] = (seed / 2147483647 - 0.5) * 0.002;
  }
  for (let i = 4410; i < 4410 + 2205; i++) buf[i] += 0.5 * Math.sin((2 * Math.PI * 1000 * i) / SR);
  const idx = findOnset(buf, SR);
  const win = Math.round(SR * 0.005);
  assert.ok(idx !== null && Math.abs(idx - 4410) <= win, `obtido ${idx}`);
});

test("findOnset retorna null sem bipe", () => {
  assert.equal(findOnset(new Float32Array(SR), SR), null);
});

test("latencyMs converte amostras em ms", () => {
  assert.equal(latencyMs(0, 8820, SR), 200);
});
