import { test } from "node:test";
import assert from "node:assert/strict";
import { detectPitch, rms, semitoneDistance } from "../js/pitch.js";

const SR = 44100;

function sine(freq, n = 2048, amp = 0.5) {
  const buf = new Float32Array(n);
  for (let i = 0; i < n; i++) buf[i] = amp * Math.sin((2 * Math.PI * freq * i) / SR);
  return buf;
}

test("detectPitch encontra senoide de 220 Hz", () => {
  const hz = detectPitch(sine(220), SR);
  assert.ok(hz !== null && Math.abs(hz - 220) < 2, `obtido ${hz}`);
});

test("detectPitch encontra senoide de 523 Hz", () => {
  const hz = detectPitch(sine(523.25), SR);
  assert.ok(hz !== null && Math.abs(hz - 523.25) < 4, `obtido ${hz}`);
});

test("detectPitch retorna null para silêncio e ruído", () => {
  assert.equal(detectPitch(new Float32Array(2048), SR), null);
  let seed = 1;
  const noise = new Float32Array(2048).map(() => {
    seed = (seed * 16807) % 2147483647;
    return seed / 2147483647 - 0.5;
  });
  assert.equal(detectPitch(noise, SR), null);
});

test("rms de senoide de amplitude 0,5 ≈ 0,354", () => {
  assert.ok(Math.abs(rms(sine(440)) - 0.3536) < 0.01);
});

test("semitoneDistance ignora a oitava", () => {
  assert.ok(Math.abs(semitoneDistance(220, 440)) < 1e-6);
  assert.ok(Math.abs(semitoneDistance(220, 233.08) - 1) < 0.01);
  assert.ok(Math.abs(semitoneDistance(440, 622.25) - 6) < 0.01);
  assert.ok(Math.abs(semitoneDistance(440, 415.3) - 1) < 0.01);
});
