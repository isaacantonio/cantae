import { test } from "node:test";
import assert from "node:assert/strict";
import { entryDots, lineAt, nextEntryIn, wordProgress } from "../js/lyrics-view.js";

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

test("entryDots conta 3, 2, 1 antes da primeira linha", () => {
  assert.equal(entryDots(lines, 3), 0); // ainda cedo
  assert.equal(entryDots(lines, 3.6), 3);
  assert.equal(entryDots(lines, 4.2), 2);
  assert.equal(entryDots(lines, 4.9), 1);
  assert.equal(entryDots(lines, 5.2), 0); // já está cantando
});

test("entryDots só aparece depois que a linha anterior acabou e se houver pausa", () => {
  assert.equal(entryDots(lines, 6.8), 0); // ainda cantando a linha anterior
  assert.equal(entryDots(lines, 7.2), 2); // pausa de 1 s entre 7 e 8
  const corrido = [lines[0], { ...lines[1], start: 7.3 }];
  assert.equal(entryDots(corrido, 7.1), 0); // pausa curta demais
  assert.equal(entryDots(lines, 18.6), 3);
  assert.equal(entryDots(lines, 30), 0); // acabou
});