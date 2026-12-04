import test from "node:test";
import assert from "node:assert/strict";
import { cursorAt, pageAt, placed, sounding } from "../sheet.js";
import { style } from "../style.js";

const pages = [
  { svg: "a", start: 0, end: 8 },
  { svg: "b", start: 8, end: 12 },
];
const shown = (t) => pageAt(pages, t).svg;

test("the page turns exactly at its end", () => {
  assert.equal(shown(0), "a");
  assert.equal(shown(7.999), "a");
  assert.equal(shown(8), "b");
});

test("before the music the first page shows, and after it the last", () => {
  assert.equal(shown(-2), "a");
  assert.equal(shown(12), "b");
  assert.equal(shown(60), "b");
});

const notes = [
  { id: "n1", on: 1, off: 1.5, at: 1, x: 100, w: 10 },
  { id: "n2", on: 1, off: 4, at: 1, x: 112, w: 10 },
  // The piece n2 is tied to.
  { id: "n3", on: 1, off: 4, at: 2, x: 300, w: 10 },
];

test("the cursor is on every note of the latest place", () => {
  assert.equal(cursorAt(notes, 0.99), null);
  assert.deepEqual(cursorAt(notes, 1), { left: 100, right: 122 });
  assert.deepEqual(cursorAt(notes, 1.9), { left: 100, right: 122 });
});

test("the cursor steps to a tied piece and stays there", () => {
  assert.deepEqual(cursorAt(notes, 2), { left: 300, right: 310 });
  assert.deepEqual(cursorAt(notes, 50), { left: 300, right: 310 });
});

test("a chord's heads sound from its onset, each to its own end, tied pieces too", () => {
  const ids = (t) => sounding(notes, t).map((n) => n.id);
  assert.deepEqual(ids(0.99), []);
  assert.deepEqual(ids(1), ["n1", "n2", "n3"]);
  assert.deepEqual(ids(1.5), ["n2", "n3"]);
  assert.deepEqual(ids(4), []);
});

const band = { height: 300, margin: 4 };

test("the staves sit in the band's middle", () => {
  assert.equal(placed({ top: 60, bottom: 180, h: 220 }, band), 30);
});

test("a page with notes far off its staves is kept inside the band", () => {
  assert.equal(placed({ top: 150, bottom: 270, h: 285 }, band), 4);
  assert.equal(placed({ top: 20, bottom: 140, h: 290 }, band), 6);
});

test("the felt strip is no higher than the room kept for it", () => {
  assert.ok(style.keyboard.edgeHeight <= style.sheet.margin);
});
