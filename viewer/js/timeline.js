// The whole song in miniature under the stage: a ruler, whose seek bar moves the playhead, over
// a lane of notes for each hand. A drag over the lanes picks a passage, in the hands whose lanes
// it touches; a click there seeks.
import { style } from "./style.js";
import { clock } from "./transport.js";

// The seek bar's thumb is this wide (controls.css), and its centre travels the bar's width less
// the thumb's own. The lanes keep to the same track, so the playhead sits under the thumb.
const INSET = 7;
const RULER = 26; // px, as .seek's height in controls.css
const CLICK = 4; // px: a shorter drag is a click
// Seconds: an arrow key's move of a passage's edge, and a passage's least length.
export const STEP = 0.1;
const TICKS = [5, 10, 15, 30, 60, 120, 300, 600];
const TICK_GAP = 64; // px between the ruler's times, at least

export function xAt(seconds, duration, width) {
  return INSET + (seconds / duration) * (width - 2 * INSET);
}

export function secondsAt(x, duration, width) {
  const share = (x - INSET) / (width - 2 * INSET);
  return Math.min(1, Math.max(0, share)) * duration;
}

// Seconds between the ruler's times: the least round step that leaves room for each.
export function tickStep(duration, width) {
  const fits = (step) => (step / duration) * (width - 2 * INSET) >= TICK_GAP;
  return TICKS.find(fits) ?? TICKS.at(-1);
}

// The hands of a drag from one height to another over the two lanes, the right hand's on top.
export function handsBetween(from, to, height) {
  const lanes = [from, to].map((y) => (y < height / 2 ? "right" : "left"));
  return lanes[0] === lanes[1] ? lanes[0] : "both";
}

// A hand's notes as rects in a lane, its lowest note at the bottom and its highest at the top.
// offset is the music's start in the audio, whose time the timeline shows.
export function laneRects(notes, hand, { duration, offset, width, top, height, thick }) {
  const own = notes.filter((n) => n.hand === hand);
  const low = Math.min(...own.map((n) => n.pitch));
  const span = Math.max(1, Math.max(...own.map((n) => n.pitch)) - low);
  return own.map((n) => {
    const x = xAt(n.on + offset, duration, width);
    return {
      x,
      y: top + (1 - (n.pitch - low) / span) * (height - thick),
      // A gap after each note, so a repeated one reads as two.
      w: Math.max(1, xAt(n.off + offset, duration, width) - x - 0.5),
      h: thick,
    };
  });
}

// music() gives the notes and the offset; onPick gets a passage's start, end and hand, any of
// them, and whether the drag is over. Returns draw(), for new notes, and mark(passage).
export function timeline(root, audio, music, onPick) {
  const canvas = root.querySelector("canvas");
  const lanes = root.querySelector(".lanes");
  const band = root.querySelector(".passage");
  const edges = Object.fromEntries(
    ["start", "end"].map((name) => [name, band.querySelector(`.${name}`)]),
  );
  let passage = { start: null, end: null, hand: "both" };

  const known = () => Number.isFinite(audio.duration) && audio.duration > 0;

  const draw = () => {
    const { clientWidth: width, clientHeight: height } = canvas;
    if (!width || !height) return;
    const scale = window.devicePixelRatio || 1;
    canvas.width = Math.round(width * scale);
    canvas.height = Math.round(height * scale);
    if (!known()) return;
    const ctx = canvas.getContext("2d");
    ctx.scale(scale, scale);
    const { duration } = audio;

    ctx.fillStyle = style.cards.colour;
    ctx.globalAlpha = 0.62;
    ctx.font = `12px ${style.cards.fontFamily}`;
    ctx.textBaseline = "middle";
    const step = tickStep(duration, width);
    for (let t = 0; t <= duration; t += step) {
      const text = clock(t);
      const x = xAt(t, duration, width);
      // The first and the last time stay on the canvas; the rest are centred on their place.
      const half = ctx.measureText(text).width / 2;
      ctx.fillText(text, Math.min(width - 2 * half, Math.max(0, x - half)), 8);
    }
    ctx.globalAlpha = 1;

    const { notes, offset } = music();
    const lane = (height - RULER) / 2;
    const pad = 6;
    for (const [i, hand] of ["right", "left"].entries()) {
      ctx.fillStyle = style.hands[hand];
      const place = {
        duration, offset, width, top: RULER + i * lane + pad, height: lane - 2 * pad, thick: 2.5,
      };
      for (const { x, y, w, h } of laneRects(notes, hand, place)) ctx.fillRect(x, y, w, h);
    }
  };

  const mark = (next) => {
    passage = next;
    const { start, end, hand } = passage;
    // One mark alone shows as its line.
    band.hidden = !known() || (start === null && end === null);
    if (band.hidden) return;
    band.dataset.hand = hand;
    band.style.setProperty("--from", (start ?? end) / audio.duration);
    band.style.setProperty("--to", (end ?? start) / audio.duration);
    for (const [name, edge] of Object.entries(edges)) {
      edge.hidden = passage[name] === null;
      if (edge.hidden) continue;
      edge.setAttribute("aria-valuemax", audio.duration.toFixed(1));
      edge.setAttribute("aria-valuenow", passage[name].toFixed(1));
      edge.setAttribute("aria-valuetext", `${passage[name].toFixed(1)} seconds`);
    }
  };

  const at = (e) => {
    const box = lanes.getBoundingClientRect();
    return {
      seconds: secondsAt(e.clientX - box.left, audio.duration, box.width),
      y: e.clientY - box.top,
      height: box.height,
    };
  };
  // Follows one pointer from its press on target to its release. A cancelled one, a touch that
  // became a scroll, ends without done.
  const drag = (target, begin) => {
    target.addEventListener("pointerdown", (e) => {
      if (e.button !== 0 || !known()) return;
      e.stopPropagation();
      const { move, done, cancel } = begin(e);
      target.setPointerCapture(e.pointerId);
      const stop = new AbortController();
      const on = (name, act) => target.addEventListener(name, (event) => {
        if (event.pointerId !== e.pointerId) return;
        if (name !== "pointermove") stop.abort();
        act(event);
      }, { signal: stop.signal });
      on("pointermove", move);
      on("pointerup", done);
      on("pointercancel", cancel);
    });
  };

  drag(lanes, (press) => {
    const from = at(press);
    const before = passage;
    let moved = false;
    const pick = (e, settled) => {
      const to = at(e);
      const [first, last] = [from.seconds, to.seconds].sort((a, b) => a - b);
      const start = Math.min(first, audio.duration - STEP);
      onPick({
        start,
        end: Math.max(last, start + STEP),
        hand: handsBetween(from.y, to.y, from.height),
      }, settled);
    };
    return {
      move: (e) => {
        moved ||= Math.abs(e.clientX - press.clientX) >= CLICK;
        if (moved) pick(e, false);
      },
      done: (e) => {
        if (moved) pick(e, true);
        else audio.currentTime = from.seconds;
      },
      cancel: () => {
        if (moved) onPick(before, true);
      },
    };
  });

  // An edge stops short of the other one.
  const nudge = (name, seconds, settled) => {
    const { start, end } = passage;
    const least = name === "end" && start !== null ? start + STEP : 0;
    const most = name === "start" && end !== null ? end - STEP : audio.duration;
    onPick({ [name]: Math.min(most, Math.max(least, seconds)) }, settled);
  };
  for (const [name, edge] of Object.entries(edges)) {
    drag(edge, (press) => {
      const before = passage[name];
      // The strip is wider than its line: the edge moves by the drag, not to the pointer.
      const off = at(press).seconds - before;
      return {
        move: (e) => nudge(name, at(e).seconds - off, false),
        done: (e) => nudge(name, at(e).seconds - off, true),
        cancel: () => nudge(name, before, true),
      };
    });
    edge.addEventListener("keydown", (e) => {
      const way = {
        ArrowLeft: -1, ArrowDown: -1, ArrowRight: 1, ArrowUp: 1, Home: -Infinity, End: Infinity,
      }[e.key];
      if (!way || e.metaKey || e.ctrlKey || e.altKey) return;
      // Not the player's 5 s.
      e.preventDefault();
      e.stopPropagation();
      nudge(name, passage[name] + way * STEP * (e.shiftKey ? 10 : 1), true);
    });
  }

  new ResizeObserver(draw).observe(canvas);
  for (const name of ["loadedmetadata", "durationchange", "emptied"]) {
    audio.addEventListener(name, draw);
  }
  return { draw, mark };
}
