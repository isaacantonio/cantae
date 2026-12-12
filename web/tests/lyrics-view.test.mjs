import { test } from "node:test";
import assert from "node:assert/strict";
import { lineAt, nextEntryIn, wordProgress } from "../js/lyrics-view.js";

const lines = [
  { start: 5, end: 7, text: "a b", words: [{ text: "a", start: 5, end: 6 }, { text: "b", start: 6, end: 7 }] },
  { start: 8, end: 9, text: "c", words: [{ text: "c", start: 8, end: 9 }] },
  { start: 20, end: 21, text: "d", words: [{ text: "d", start: 20, end: 21 }] },
];

test("lineAt antes da primeira linha é -1", () => {
  assert.equal(lineAt(lines, 0), -1);
});

test("lineAt mostra a linha com meio segundo de antecedência", () => {
  assert.equal(lineAt(lines, 4.6), 0);
  assert.equal(lineAt(lines, 7.4), 0);
  assert.equal(lineAt(lines, 7.6), 1);
});

test("lineAt após a última linha continua na última", () => {
  assert.equal(lineAt(lines, 100), 2);
});

test("wordProgress", () => {
  assert.deepEqual(wordProgress(lines[0], 4), [0, 0]);
  assert.deepEqual(wordProgress(lines[0], 5.5), [0.5, 0]);
  assert.deepEqual(wordProgress(lines[0], 8), [1, 1]);
});

test("nextEntryIn só aparece em intervalos longos", () => {
  assert.equal(nextEntryIn(lines, 0), 5);
  assert.equal(nextEntryIn(lines, 6), null); // cantando
  assert.equal(nextEntryIn(lines, 7.5), null); // intervalo curto
  assert.equal(nextEntryIn(lines, 12), 8);
  assert.equal(nextEntryIn(lines, 30), null); // acabou
});
