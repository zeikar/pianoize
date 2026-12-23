import test from "node:test";
import assert from "node:assert/strict";
import { handsBetween, laneRects, secondsAt, tickStep, xAt } from "../js/timeline.js";

const near = (a, b) => assert.ok(Math.abs(a - b) < 1e-9, `${a} is not ${b}`);

test("a time's place is on the seek bar's thumb, 7 px in from each end", () => {
  assert.equal(xAt(0, 60, 614), 7);
  assert.equal(xAt(60, 60, 614), 607);
  assert.equal(xAt(30, 60, 614), 307);
});

test("a place gives its time back, and one off the track the nearest end", () => {
  for (const seconds of [0, 12.3, 60]) near(secondsAt(xAt(seconds, 60, 614), 60, 614), seconds);
  assert.equal(secondsAt(-50, 60, 614), 0);
  assert.equal(secondsAt(900, 60, 614), 60);
});

test("the ruler's times keep apart, whatever the song's length and the page's width", () => {
  assert.equal(tickStep(60, 1000), 5);
  assert.equal(tickStep(60, 320), 15);
  assert.equal(tickStep(240, 1000), 30);
  assert.equal(tickStep(36000, 320), 600);
});

test("a drag asks about the hands whose lanes it touches", () => {
  assert.equal(handsBetween(10, 30, 88), "right");
  assert.equal(handsBetween(60, 80, 88), "left");
  assert.equal(handsBetween(10, 80, 88), "both");
  assert.equal(handsBetween(80, 10, 88), "both");
});

test("a lane has its own hand's notes, the highest on top, after the audio's lead-in", () => {
  const notes = [
    { pitch: 60, hand: "right", on: 0, off: 1 },
    { pitch: 72, hand: "right", on: 1, off: 2 },
    { pitch: 40, hand: "left", on: 0, off: 2 },
  ];
  const place = { duration: 10, offset: 2, width: 114, top: 20, height: 40, thick: 4 };
  const [low, high] = laneRects(notes, "right", place);
  assert.deepEqual([low.x, low.y, low.h], [27, 56, 4]);
  assert.deepEqual([high.x, high.y], [37, 20]);
  near(low.w, 9.5);
  // One pitch alone has no span to spread over.
  assert.equal(laneRects(notes, "left", place)[0].y, 56);
  assert.deepEqual(laneRects([], "left", place), []);
});
