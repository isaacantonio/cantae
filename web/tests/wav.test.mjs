import { test } from "node:test";
import assert from "node:assert/strict";
import { encodeWav } from "../js/wav.js";

test("encodeWav gera WAV PCM 16 bits mono", () => {
  const samples = new Float32Array([0, 0.5, -0.5, 1, -1]);
  const buf = encodeWav(samples, 16000);
  const v = new DataView(buf);
  const str = (o) => String.fromCharCode(...new Uint8Array(buf, o, 4));
  assert.equal(buf.byteLength, 44 + 2 * samples.length);
  assert.equal(str(0), "RIFF");
  assert.equal(str(8), "WAVE");
  assert.equal(v.getUint16(22, true), 1);
  assert.equal(v.getUint32(24, true), 16000);
  assert.equal(v.getInt16(44 + 2 * 3, true), 32767);
  assert.equal(v.getInt16(44 + 2 * 4, true), -32768);
});
