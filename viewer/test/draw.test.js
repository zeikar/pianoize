import { test } from "node:test";
import assert from "node:assert/strict";
import { coverCrop, focusFit, showsWhole, wholeFit } from "../draw.js";

test("a picture wider than the area loses its sides equally", () => {
  const crop = coverCrop(3000, 1000, 2000, 1000);
  assert.deepEqual(crop, { x: 500, y: 0, w: 2000, h: 1000 });
});

test("a picture taller than the area loses its top and bottom equally", () => {
  const crop = coverCrop(1000, 1000, 2000, 1000);
  assert.deepEqual(crop, { x: 0, y: 250, w: 1000, h: 500 });
});

test("a picture of the area's shape is used whole, at any size", () => {
  assert.deepEqual(coverCrop(960, 440, 1920, 880), { x: 0, y: 0, w: 960, h: 440 });
});

test("a focus is put where the area asks for it", () => {
  // A square 1000 wide filling 1000 x 400: its row 450 goes 250 down, so it starts 200 above.
  const fit = focusFit(1000, 1000, 1000, 400, 0.45, 250, 200);
  assert.deepEqual(fit, { x: 0, y: -200, w: 1000, h: 1000 });
});

test("a focus near the top starts the picture lower", () => {
  assert.equal(focusFit(1000, 1000, 1000, 400, 0.1, 250, 200).y, 150);
});

test("a picture starts no lower than it may", () => {
  assert.equal(focusFit(1000, 1000, 1000, 400, 0, 250, 200).y, 200);
});

test("a focus near the bottom stops with the picture's end at the area's", () => {
  assert.equal(focusFit(1000, 1000, 1000, 400, 1, 250, 200).y, -600);
});

test("a picture wider than the area fills its height, its middle kept", () => {
  assert.deepEqual(focusFit(3000, 1000, 2000, 1000, 1, 100, 50), { x: -500, y: 0, w: 3000, h: 1000 });
});

test("a picture up to the limit's shape is shown whole", () => {
  assert.ok(showsWhole(640, 480, 4 / 3));
  assert.ok(showsWhole(1000, 1500, 4 / 3));
  assert.ok(!showsWhole(1920, 1080, 4 / 3));
});

test("a whole picture is centred, as large as fits", () => {
  assert.deepEqual(wholeFit(1000, 1000, 2000, 1000), { x: 500, y: 0, w: 1000, h: 1000 });
  assert.deepEqual(wholeFit(500, 1000, 2000, 1000), { x: 750, y: 0, w: 500, h: 1000 });
});
