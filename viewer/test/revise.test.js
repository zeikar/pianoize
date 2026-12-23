import test from "node:test";
import assert from "node:assert/strict";
import { mark, moment, revisionPrompt } from "../js/revise.js";

const NONE = { start: null, end: null };
const PASSAGE = { start: 29.12, end: 43 };
const SIMPLIFY = { hand: "left", ask: "simplify", words: "" };

test("a start and an end mark a passage, in either order", () => {
  assert.deepEqual(mark(mark(NONE, "start", 3), "end", 5), { start: 3, end: 5 });
  assert.deepEqual(mark(mark(NONE, "end", 5), "start", 3), { start: 3, end: 5 });
});

test("a mark that leaves no passage clears the other", () => {
  assert.deepEqual(mark({ start: 3, end: 5 }, "start", 8), { start: 8, end: null });
  assert.deepEqual(mark({ start: 3, end: 5 }, "end", 2), { start: null, end: 2 });
  assert.deepEqual(mark({ start: 3, end: null }, "end", 3), { start: null, end: 3 });
});

test("a moment is minutes, seconds and tenths, the tenths carried", () => {
  assert.equal(moment(0), "0:00.0");
  assert.equal(moment(29.12), "0:29.1");
  assert.equal(moment(59.96), "1:00.0");
  assert.equal(moment(125.5), "2:05.5");
});

test("the prompt names the passage, the hand and what to do", () => {
  const [first, ask, last] = revisionPrompt(PASSAGE, SIMPLIFY).split("\n");
  assert.equal(
    first, "Revise the pianoize arrangement from 0:29.1 to 0:43.0, the left hand only:",
  );
  assert.match(ask, /easier to play/);
  assert.equal(last, "Leave the rest of the arrangement as it is.");
});

test("its times are the music's, not the audio's", () => {
  assert.match(revisionPrompt(PASSAGE, SIMPLIFY, 4), /from 0:25\.1 to 0:39\.0/);
  // A start marked before the music is the music's start.
  assert.match(revisionPrompt({ start: 1, end: 10 }, SIMPLIFY, 4), /from 0:00\.0 to 0:06\.0/);
});

test("the user's own words go in as they are, trimmed", () => {
  const own = { hand: "both", ask: "own", words: "  hold the last chord\n" };
  assert.equal(revisionPrompt(PASSAGE, own).split("\n")[1], "hold the last chord");
});

test("there is no prompt without both marks, or without the user's own words", () => {
  assert.equal(revisionPrompt(NONE, SIMPLIFY), null);
  assert.equal(revisionPrompt({ start: 3, end: null }, SIMPLIFY), null);
  assert.equal(revisionPrompt(PASSAGE, { hand: "both", ask: "own", words: " " }), null);
});

test("a passage shorter than a step clears the other mark", () => {
  assert.deepEqual(mark({ start: 3, end: null }, "end", 3.04), { start: null, end: 3.04 });
});

test("there is no prompt for a passage that ends before the music starts", () => {
  assert.equal(revisionPrompt({ start: 0, end: 2 }, SIMPLIFY, 2), null);
});
