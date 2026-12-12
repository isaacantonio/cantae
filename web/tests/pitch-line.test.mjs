import { test } from "node:test";
import assert from "node:assert/strict";
import { foldToNear, hzToMidi, noteSegments } from "../js/pitch-line.js";

test("hzToMidi", () => {
  assert.equal(hzToMidi(440), 69);
  assert.ok(Math.abs(hzToMidi(220) - 57) < 1e-9);
});

test("noteSegments merges steady frames and splits on jumps/silence", () => {
  const hz = [440, 441, 439, 440, 0, 0, 523.25, 523.25, 523.25, 523.25, 659.25];
  const segs = noteSegments({ hopS: 0.05, hz }, { minDur: 0.1 });
  assert.equal(segs.length, 2);
  assert.ok(Math.abs(segs[0].midi - 69) < 0.05);
  assert.ok(Math.abs(segs[0].t0 - 0) < 1e-9 && Math.abs(segs[0].t1 - 0.2) < 1e-9);
  assert.ok(Math.abs(segs[1].midi - 72) < 0.05);
});

test("foldToNear picks the closest octave", () => {
  assert.equal(foldToNear(57, 69), 69);
  assert.equal(foldToNear(70, 58), 58);
  assert.equal(foldToNear(64, 69), 64);
});
