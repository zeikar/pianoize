// The revision panel: marks a passage while it plays and writes the prompt that asks the agent
// to revise it. The page changes nothing itself: the user pastes the prompt into the session
// that arranged the song, whose skill takes a passage by its time.
import { STEP } from "./timeline.js";

const HANDS = { both: "both hands", right: "the right hand only", left: "the left hand only" };

const ASKS = {
  simplify:
    "Make this passage easier to play, with fewer notes at once and fewer fast notes. Keep the melody.",
  melody:
    "The melody sounds wrong in this passage. Check it against the transcription and the recording, and correct it.",
};

// The marks after one is set at a time. One that would leave the passage empty, too short
// or backwards clears the other, which belongs to an earlier passage.
export function mark(marks, name, seconds) {
  const next = { ...marks, [name]: seconds };
  if (next.start !== null && next.end !== null && next.end - next.start < STEP) {
    next[name === "start" ? "end" : "start"] = null;
  }
  return next;
}

// 0:29.1: tenths, since a bar can be under a second.
export function moment(seconds) {
  const tenths = Math.round(seconds * 10);
  const s = Math.floor(tenths / 10);
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}.${tenths % 10}`;
}

// The prompt, or null while a mark or the user's own words are missing, or where the passage ends
// before the music starts. offset is that start in the audio, so the times are the arrangement's
// own, whatever plays before it.
export function revisionPrompt({ start, end }, { hand, ask, words }, offset = 0) {
  const what = ask === "own" ? words.trim() : ASKS[ask];
  if (start === null || end === null || end <= offset || !what) return null;
  const [from, to] = [start, end].map((seconds) => moment(Math.max(0, seconds - offset)));
  return (
    `Revise the pianoize arrangement from ${from} to ${to}, ${HANDS[hand]}:\n` +
    `${what}\n` +
    "Leave the rest of the arrangement as it is."
  );
}

// The panel, open while a passage is picked, with the player's two mark buttons and its hint.
// offset() gives the music's start in the audio, and onChange gets the passage: its start and
// its end, null where not marked, and its hand. Returns pick(passage, settled): a passage from
// the timeline, or part of one; until it is settled, a drag still moves it and no panel opens.
export function revisePanel(panel, player, audio, offset, onChange) {
  const { hand, ask, words, copy, close } = panel.elements;
  const buttons = {
    start: player.querySelector(".mark-start"),
    end: player.querySelector(".mark-end"),
  };
  const hint = player.querySelector(".hint");
  const prompt = panel.querySelector(".prompt");
  const lead = panel.querySelector(".lead-in");
  const status = panel.querySelector(".status");
  let marks = { start: null, end: null };

  const update = (settled = true) => {
    const { start, end } = marks;
    const known = Number.isFinite(audio.duration);
    for (const button of Object.values(buttons)) button.disabled = !known;
    const span = start !== null && end !== null ? `${moment(start)} to ${moment(end)}` : "";
    // The open panel says it too.
    if (span) hint.textContent = settled ? "" : span;
    else if (start !== null) hint.textContent = `From ${moment(start)}. Play on, then mark the end.`;
    else if (end !== null) hint.textContent = `Up to ${moment(end)}. Go back and mark the start.`;
    else hint.textContent = "Drag over the notes to pick a passage to revise.";
    if (settled) panel.hidden = !span;
    panel.querySelector(".span").textContent = span;
    words.hidden = ask.value !== "own";
    const text = revisionPrompt(
      marks, { hand: hand.value, ask: ask.value, words: words.value }, offset(),
    );
    copy.disabled = text === null;
    lead.hidden = text === null || !offset();
    lead.textContent = `The prompt counts from the music, which starts ${offset().toFixed(1)} s in.`;
    prompt.hidden = text === null;
    prompt.textContent = text ?? "";
    status.textContent = span && end <= offset() ? "This passage ends before the first note." : "";
    onChange({ ...marks, hand: hand.value });
  };
  const clear = () => {
    marks = { start: null, end: null };
    // The next passage may be marked with the buttons, which name no hand.
    hand.value = "both";
    update();
  };

  for (const [name, button] of Object.entries(buttons)) {
    // A click leaves the focus where it was, so the next Space pauses rather than marks again.
    button.addEventListener("mousedown", (e) => e.preventDefault());
    button.addEventListener("click", () => {
      const other = name === "start" ? "end" : "start";
      const had = marks[other] !== null;
      marks = mark(marks, name, audio.currentTime);
      // A new passage, not the old one's hand.
      if (had && marks[other] === null) hand.value = "both";
      update();
    });
  }
  close.addEventListener("click", () => {
    clear();
    // Its own button is gone with the panel.
    player.querySelector(".play").focus();
  });
  panel.addEventListener("input", () => update());
  // Enter in the form would load the page again.
  panel.addEventListener("submit", (e) => e.preventDefault());
  copy.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(prompt.textContent);
      status.textContent = "Copied. Paste it into the session that arranged the song.";
    } catch {
      getSelection().selectAllChildren(prompt);
      status.textContent = "The browser blocked the copy. The prompt is selected: copy it yourself.";
    }
  });
  // Other audio is another song or another version: its passages are its own.
  audio.addEventListener("emptied", clear);
  audio.addEventListener("error", clear);
  audio.addEventListener("loadedmetadata", () => update());
  update();

  return (picked, settled) => {
    const { hand: hands, ...rest } = picked;
    marks = { ...marks, ...rest };
    if (hands) hand.value = hands;
    update(settled);
  };
}
