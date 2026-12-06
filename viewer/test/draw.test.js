import { test } from "node:test";
import assert from "node:assert/strict";
import { accent, coverCrop, showsWhole, titleLines, wholeFit } from "../js/draw.js";
import { style } from "../js/style.js";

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

test("a picture up to the limit's shape is shown whole", () => {
  assert.ok(showsWhole(640, 480, 4 / 3));
  assert.ok(showsWhole(1000, 1500, 4 / 3));
  assert.ok(!showsWhole(1920, 1080, 4 / 3));
});

test("under the sheet a 16:9 picture is shown whole too", () => {
  const { upTo, upToUnderSheet } = style.roll.whole;
  for (const [width, height] of [[1920, 1080], [1280, 720]]) {
    assert.ok(showsWhole(width, height, upToUnderSheet));
    assert.ok(!showsWhole(width, height, upTo));
  }
});

test("a whole picture is centred, as large as fits", () => {
  assert.deepEqual(wholeFit(1000, 1000, 2000, 1000), { x: 500, y: 0, w: 1000, h: 1000 });
  assert.deepEqual(wholeFit(500, 1000, 2000, 1000), { x: 750, y: 0, w: 500, h: 1000 });
});

test("a wide picture's square is its middle", () => {
  assert.deepEqual(coverCrop(1920, 1080, 1, 1), { x: 420, y: 0, w: 1080, h: 1080 });
});

// Every character half as wide as the text's size.
const measure = (text, size) => (text.length * size) / 2;
const title = { size: 200, twoSize: 160, worthIt: 1.15 };

test("a short title is one line at its full size", () => {
  assert.deepEqual(titleLines("A song", measure, 1000, title), { lines: ["A song"], size: 200 });
});

test("a title that breaks larger is on two lines", () => {
  const set = titleLines("A longer made up title", measure, 1000, title);
  assert.deepEqual(set, { lines: ["A longer", "made up title"], size: 153 });
});

test("a title that two lines make little larger stays on one", () => {
  // One line of 14 fits at 142; 160 on two is under 1.15 of it.
  assert.deepEqual(titleLines("A song made up", measure, 1000, title).lines, ["A song made up"]);
});

test("a title without a space shrinks on its line", () => {
  const set = titleLines("Abcdefghijklmnopqrst", measure, 1000, title);
  assert.deepEqual(set, { lines: ["Abcdefghijklmnopqrst"], size: 100 });
});

test("a title breaks at an ideographic space, or at several", () => {
  const wide = String.fromCharCode(0x3000);
  for (const space of [wide, "  "]) {
    const set = titleLines(`Abcdefghij${space}klmnopqrst`, measure, 1000, title);
    assert.deepEqual(set, { lines: ["Abcdefghij", "klmnopqrst"], size: 160 });
  }
});

const reading = { hues: 24, saturation: 0.25, brightness: 70, level: 235, none: "#a0c8dc" };
const pixels = (...colours) => colours.flatMap((rgb) => [...rgb, 255]);

test("the accent is the hue most vivid pixels share, brightened", () => {
  const teal = [20, 120, 100];
  assert.equal(accent(pixels(teal, teal, teal, [200, 30, 30]), reading), "#27ebc4");
});

test("pale and dark pixels have no say in the accent", () => {
  const dull = [[250, 250, 250], [250, 250, 250], [30, 0, 0], [30, 0, 0]];
  assert.equal(accent(pixels(...dull, [100, 100, 200]), reading), "#7676eb");
  assert.equal(accent(pixels(...dull), reading), "#a0c8dc");
});

test("a red on either side of the hue circle's start is red", () => {
  assert.equal(accent(pixels([200, 0, 10]), reading), "#eb000c");
  assert.equal(accent(pixels([200, 10, 0]), reading), "#eb0c00");
});

test("a transparent pixel has no say in the accent", () => {
  assert.equal(accent([255, 0, 0, 1, 255, 0, 0, 1, 0, 0, 255, 255], reading), "#0000eb");
});
