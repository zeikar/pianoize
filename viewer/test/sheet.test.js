import test from "node:test";
import assert from "node:assert/strict";
import { keptSheet } from "../js/picker.js";
import { FORMAT_VERSION, checkSheet, cursorAt, pageAt, placed, sounding } from "../js/sheet.js";
import { style } from "../js/style.js";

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

const arrangement = [
  { pitch: 60, hand: "right", on: 1, off: 1.5 },
  { pitch: 48, hand: "left", on: 1, off: 4 },
];
const sheet = (notes, extra = {}) => ({
  format_version: FORMAT_VERSION,
  pages: [{ svg: "<svg/>", start: 0, end: 8 }],
  notes,
  ...extra,
});

test("a sheet of the arrangement's notes is taken, tied pieces too", () => {
  const notes = [
    { id: "n1", hand: "right", pitch: 60, on: 1, off: 1.5, at: 1 },
    { id: "n2", hand: "left", pitch: 48, on: 1, off: 4, at: 1 },
    { id: "n3", hand: "left", pitch: 48, on: 1, off: 4, at: 2 },
  ];
  assert.equal(checkSheet(sheet(notes), arrangement).notes, notes);
});

test("a sheet of another arrangement is refused, the same rhythm on other keys too", () => {
  const right = { id: "n1", hand: "right", pitch: 60, on: 1, off: 1.5, at: 1 };
  for (const notes of [
    [right, { id: "n2", hand: "left", pitch: 50, on: 1, off: 4, at: 1 }],
    [right],
    [],
    [right, { id: "n2", hand: "left", pitch: 48, on: 1, off: 4, at: 1 }, { ...right, pitch: 62 }],
  ]) {
    assert.throws(() => checkSheet(sheet(notes), arrangement), /not the arrangement's/);
  }
});

test("a sheet of another version, or without pages, is refused", () => {
  assert.throws(() => checkSheet(sheet([], { format_version: 2 }), arrangement), /2.*1/);
  assert.throws(() => checkSheet(sheet([], { pages: [] }), arrangement), /no pages/);
  const timeless = { pages: [{ svg: "<svg/>", start: 0 }] };
  assert.throws(() => checkSheet(sheet([], timeless), arrangement), /without its picture/);
});

const file = (name) => ({ name });
const ours = [file("sheet.json"), sheet([
  { id: "n1", hand: "right", pitch: 60, on: 1, off: 1.5, at: 1 },
  { id: "n2", hand: "left", pitch: 48, on: 1, off: 4, at: 1 },
])];
const theirs = [file("old.json"), sheet([{ id: "n1", hand: "left", pitch: 50, on: 1, off: 4, at: 1 }])];

test("a sheet picked before its arrangement waits for it", () => {
  const problems = [];
  assert.equal(keptSheet(null, ours, null, false, problems), ours);
  assert.equal(keptSheet(ours, null, arrangement, true, problems), ours);
  assert.deepEqual(problems, []);
});

test("a refused sheet replaces nothing", () => {
  const problems = [];
  assert.equal(keptSheet(ours, theirs, arrangement, false, problems), ours);
  assert.equal(keptSheet(null, theirs, arrangement, false, problems), null);
  assert.equal(problems.length, 2);
  assert.match(problems[0], /^old.json: its notes are not the arrangement's$/);
});

test("a new arrangement drops a held sheet that isn't its own", () => {
  const problems = [];
  const other = [{ pitch: 52, hand: "left", on: 1, off: 4 }];
  assert.equal(keptSheet(ours, null, other, true, problems), null);
  assert.equal(keptSheet(ours, null, other, false, []), ours);
  assert.deepEqual(problems, ["sheet.json: its notes are not the arrangement's"]);
});
