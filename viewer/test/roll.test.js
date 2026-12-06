import test from "node:test";
import assert from "node:assert/strict";
import { FORMAT_VERSION, load, noteRects, pressed, titleOpacity } from "../js/roll.js";
import { keyLayout } from "../js/keyboard.js";
import { style } from "../js/style.js";

const FALL = 3;
const TOP = 0;
const BOTTOM = 880;
const layout = keyLayout(1920, BOTTOM, 200, style.keyboard);
const rects = (notes, t) => noteRects(notes, t, layout, TOP, BOTTOM, FALL, style.notes);

test("load accepts version 1 and returns the notes", () => {
  const notes = [{ pitch: 60, hand: "right", on: 0, off: 1 }];
  assert.deepEqual(load({ format_version: FORMAT_VERSION, notes }), notes);
});

test("load rejects version 2 naming both versions", () => {
  assert.throws(() => load({ format_version: 2, notes: [] }), /2.*1/);
});

test("load rejects a missing notes array and a pitch off the keys", () => {
  assert.throws(() => load({ format_version: FORMAT_VERSION }), /no notes array/);
  for (const pitch of [20, 109, 60.5, undefined]) {
    const notes = [{ pitch, hand: "right", on: 0, off: 1 }];
    assert.throws(() => load({ format_version: FORMAT_VERSION, notes }), /off the 88 keys/);
  }
});

test("the title is whole until its fade, half gone midway, and gone at its end", () => {
  const opacity = (t) => titleOpacity(t, { music_start: 1, title_end: 3 }, 0.5);
  assert.equal(opacity(0), 1);
  assert.equal(opacity(2.5), 1);
  assert.equal(opacity(2.75), 0.5);
  assert.equal(opacity(3), 0);
  assert.equal(opacity(20), 0);
});

test("pressed with one note and after its end", () => {
  const notes = [{ pitch: 60, hand: "right", on: 1, off: 2 }];
  assert.deepEqual([...pressed(notes, 1.5)], [[60, "right"]]);
  assert.equal(pressed(notes, 0.5).size, 0);
  assert.equal(pressed(notes, 2).size, 0);
});

test("pressed: the latest onset wins an overlap of both hands", () => {
  const notes = [
    { pitch: 60, hand: "right", on: 1, off: 3 },
    { pitch: 60, hand: "left", on: 2, off: 4 },
  ];
  assert.equal(pressed(notes, 1.5).get(60), "right");
  assert.equal(pressed(notes, 2.5).get(60), "left");
  assert.equal(pressed(notes.toReversed(), 2.5).get(60), "left");
});

test("a note due in half the fall time sits halfway down", () => {
  const [r] = rects([{ pitch: 60, hand: "right", on: FALL / 2, off: FALL / 2 + 100 }], 0);
  assert.equal(r.y, TOP);
  assert.equal(r.y + r.h, BOTTOM / 2);
});

test("a note's bottom is at the keyboard at its onset", () => {
  const [r] = rects([{ pitch: 60, hand: "right", on: 1, off: 2 }], 1);
  assert.equal(r.y + r.h, BOTTOM);
});

test("a note is clamped and shrinking between on and off, and gone at off", () => {
  const n = [{ pitch: 60, hand: "right", on: 1, off: 2 }];
  const early = rects(n, 1.2)[0];
  const late = rects(n, 1.8)[0];
  assert.equal(early.y + early.h, BOTTOM);
  assert.equal(late.y + late.h, BOTTOM);
  assert.ok(late.h < early.h);
  assert.equal(rects(n, 2).length, 0);
});

test("a note more than the fall time away is not returned", () => {
  const n = [{ pitch: 60, hand: "right", on: FALL, off: FALL + 1 }];
  assert.equal(rects(n, 0).length, 0);
  assert.equal(rects(n, 0.1).length, 1);
});

test("a black-key note takes the black key's lane", () => {
  const [r] = rects([{ pitch: 61, hand: "left", on: 1, off: 2 }], 0);
  const key = layout.find((k) => k.pitch === 61);
  assert.equal(r.x, key.x + style.notes.inset);
  assert.equal(r.w, key.w - 2 * style.notes.inset);
});

test("under the sheet the notes fall from its bottom, cut there", () => {
  const under = (notes, t) => noteRects(notes, t, layout, 300, BOTTOM, FALL, style.notes);
  const [due] = under([{ pitch: 60, hand: "right", on: FALL / 2, off: FALL / 2 + 0.1 }], 0);
  assert.equal(due.y + due.h, (300 + BOTTOM) / 2);
  const [entering] = under([{ pitch: 60, hand: "right", on: FALL - 0.1, off: FALL + 1 }], 0);
  assert.equal(entering.y, 300);
  assert.ok(entering.h > 0);
});
