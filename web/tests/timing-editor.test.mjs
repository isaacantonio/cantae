import { test } from "node:test";
import assert from "node:assert/strict";
import { changed, fmt, mark, nudge, startsOf } from "../js/timing-editor.js";

test("nudge moves one line and respects neighbours", () => {
  assert.deepEqual(nudge([1, 2, 3], 1, 0.1), [1, 2.1, 3]);
  assert.deepEqual(nudge([1, 2, 3], 1, -5), [1, 1.05, 3]);
  assert.deepEqual(nudge([1, 2, 3], 1, 5), [1, 2.95, 3]);
  assert.deepEqual(nudge([0.05, 2], 0, -1), [0, 2]);
});

test("mark sets start and pushes overrun lines keeping spacing", () => {
  assert.deepEqual(mark([1, 2, 3], 0, 1.5), [1.5, 2, 3]);
  assert.deepEqual(mark([1, 2, 3], 0, 2.5), [2.5, 3.5, 4.5]);
  assert.deepEqual(mark([1, 2, 3], 1, -1), [1, 0, 3]);
});

test("helpers", () => {
  assert.deepEqual(startsOf([{ start: 1.234 }]), [1.23]);
  assert.equal(changed([1, 2], [1, 2]), false);
  assert.equal(changed([1, 2], [1, 2.1]), true);
  assert.equal(fmt(65.25), "1:05.3");
});
