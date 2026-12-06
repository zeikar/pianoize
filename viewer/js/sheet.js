// The sheet music above the roll. Python engraves a picture a page; this places it, tints the
// sounding notes and marks the time.

export const FORMAT_VERSION = 1;

// The sheet JSON, checked as roll.js's load checks the arrangement's: a file picked on the home
// page can be anything. It prints every note of the arrangement and no other, or it would show
// an older revision's notes.
export function checkSheet(json, notes) {
  if (json.format_version !== FORMAT_VERSION) {
    throw new Error(
      `sheet format_version ${json.format_version}, this viewer reads ${FORMAT_VERSION}`,
    );
  }
  const page = (p) => typeof p?.svg === "string" && Number.isFinite(p.start) && p.end > p.start;
  if (!Array.isArray(json.pages) || !json.pages.length || !json.pages.every(page)) {
    throw new Error("the sheet has no pages, or a page without its picture or its time");
  }
  // A note tied over a bar line is printed in pieces, so the sheet lists it more than once.
  const key = (n) => `${n.hand} ${n.pitch} ${n.on} ${n.off}`;
  const printed = new Set(Array.isArray(json.notes) ? json.notes.map(key) : []);
  const played = new Set(notes.map(key));
  if (printed.size !== played.size || ![...played].every((k) => printed.has(k))) {
    throw new Error("its notes are not the arrangement's");
  }
  return json;
}

// The page to show at music time t: the first page before the music and the last after it.
export function pageAt(pages, t) {
  return pages.find((page) => t < page.end) ?? pages.at(-1);
}

// The column of the latest of a page's printed notes at t, as its left and right; null before the
// page's first. A tied note's later pieces each have their own place, so the cursor steps to them.
export function cursorAt(notes, t) {
  const past = notes.filter((n) => n.at <= t);
  if (!past.length) return null;
  const latest = Math.max(...past.map((n) => n.at));
  const column = past.filter((n) => n.at === latest);
  return {
    left: Math.min(...column.map((n) => n.x)),
    right: Math.max(...column.map((n) => n.x + n.w)),
  };
}

// The notes whose key is down at t, every tied piece of one among them.
export function sounding(notes, t) {
  return notes.filter((n) => n.on <= t && t < n.off);
}

// How far down the band a page goes: its staves in the middle, so that they stay at one height
// from page to page, unless that would push the page past the band's margin.
export function placed(page, { height, margin }) {
  const centred = height / 2 - (page.top + page.bottom) / 2;
  return Math.min(Math.max(centred, margin), height - margin - page.h);
}

// The pages ready to draw: each one's notes and staves measured, and its picture rasterised, so
// that a frame only copies pixels. `sheet` is the sheet JSON, each page's SVG in it.
export async function loadSheet(sheet, style) {
  const known = new Map(sheet.notes.map((n) => [n.id, n]));
  const pages = [];
  for (const { svg, start, end } of sheet.pages) {
    pages.push({ start, end, ...(await loadPage(svg, known, style.sheet)) });
  }
  return { pages };
}

async function loadPage(text, known, look) {
  const svg = new DOMParser().parseFromString(text, "image/svg+xml").documentElement;
  if (svg.namespaceURI !== SVG || svg.localName !== "svg") {
    throw new Error("a page of the sheet is not an SVG");
  }
  const [, , w, h] = (svg.getAttribute("viewBox") ?? "").split(/\s+/).map(Number);
  if (!(w > 0 && h > 0)) throw new Error("a page of the sheet has no size");
  // Without a size of its own an SVG takes its container's, and so would the boxes read below.
  svg.setAttribute("width", w);
  svg.setAttribute("height", h);
  // The pictures are drawn through an <img>, which runs no script and fetches nothing.
  const sized = new XMLSerializer().serializeToString(svg);
  const host = document.createElement("div");
  host.style.cssText = "position: absolute; left: 0; top: 0; visibility: hidden";
  host.append(inert(svg));
  document.body.append(host);
  let notes, lines;
  try {
    const origin = host.firstElementChild.getBoundingClientRect();
    notes = [...host.querySelectorAll("g.note")].map((g) => {
      const head = g.querySelector("g.notehead");
      if (!head) throw new Error("a note of the sheet has no head");
      const box = head.getBoundingClientRect();
      const at = { x: box.x - origin.x, y: box.y - origin.y, w: box.width, h: box.height };
      return { ...known.get(g.id), ...at };
    });
    lines = [...host.querySelectorAll("g.staff > path")].map(
      (line) => line.getBoundingClientRect().y - origin.y,
    );
  } finally {
    host.remove();
  }

  // Verovio paints in the document's colour and the default fill, so both inherit from its root.
  const paint = (selector, colour) => `${selector} { color: ${colour}; fill: ${colour} }`;
  const root = "svg.definition-scale";
  const left = notes.filter((n) => n.hand === "left").map((n) => `#${n.id}`);
  const heads = [
    `${root} * { visibility: hidden }`,
    `${root} g.notehead, ${root} g.notehead * { visibility: visible }`,
    paint(root, look.right),
    ...(left.length ? [paint(`:is(${left.join()})`, look.left)] : []),
  ];
  return {
    w,
    h,
    notes,
    top: Math.min(...lines),
    bottom: Math.max(...lines),
    ink: await raster(sized, paint(root, look.ink), w, h),
    heads: await raster(sized, heads.join("\n"), w, h),
  };
}

const SVG = "http://www.w3.org/2000/svg";
// The shapes Verovio draws with. The measured copy keeps only these: the home page takes a sheet
// picked from anywhere, and that copy is in the page itself. Its own <style> goes too, since a
// style there styles the whole page; the heads' and the staff lines' places don't depend on it.
const SHAPES = new Set(
  "svg g defs symbol use path polygon polyline line rect circle ellipse desc title".split(" "),
);

// Their geometry, and their names for each other. Every paint and resource attribute goes: CSS
// reads them, and CSS can fetch in more ways than a match on their values could catch.
const GEOMETRY = new Set(
  "d points x y x1 y1 x2 y2 cx cy r rx ry width height transform viewBox id class".split(" "),
);

// A copy of a page with nothing but those shapes and their geometry, so nothing in it runs,
// fetches or styles the page. It is cleaned while it belongs to the parsed document, where nothing
// loads: an <img> made in this page fetches its src before it is ever shown.
function inert(svg) {
  const copy = svg.cloneNode(true);
  for (const element of [...copy.querySelectorAll("*")]) {
    if (element.namespaceURI !== SVG || !SHAPES.has(element.localName)) element.remove();
  }
  for (const element of [copy, ...copy.querySelectorAll("*")]) {
    for (const { name, value } of [...element.attributes]) {
      const inside = /^(xlink:)?href$/.test(name) && /^#[\w-]+$/.test(value);
      const kept = inside || /^xmlns(:|$)/.test(name) || (!name.includes(":") && GEOMETRY.has(name));
      if (!kept) element.removeAttribute(name);
    }
  }
  return document.importNode(copy, true);
}

// The picture of an SVG with a style of ours laid over its own.
async function raster(svg, css, w, h) {
  const styled = svg.replace("<defs>", `<style>${css}</style><defs>`);
  const url = URL.createObjectURL(new Blob([styled], { type: "image/svg+xml" }));
  const image = new Image();
  image.src = url;
  try {
    await image.decode();
  } finally {
    URL.revokeObjectURL(url);
  }
  const canvas = document.createElement("canvas");
  canvas.width = w;
  canvas.height = h;
  canvas.getContext("2d").drawImage(image, 0, 0, w, h);
  return canvas;
}

// The band at music time tMusic: the paper, closed by a strip like the keys' felt, the cursor, the
// page in ink and the sounding noteheads in their hands' colours.
export function drawSheet(ctx, sheet, tMusic, style) {
  const look = style.sheet;
  const { edge, edgeHeight } = style.keyboard;
  ctx.fillStyle = look.fill;
  ctx.fillRect(0, 0, style.width, look.height);
  ctx.fillStyle = edge;
  ctx.fillRect(0, look.height - edgeHeight, style.width, edgeHeight);

  const page = pageAt(sheet.pages, tMusic);
  const y = placed(page, look);
  const column = cursorAt(page.notes, tMusic);
  if (column) {
    const { pad, reach, top, radius } = look.cursor;
    const from = Math.max(top, y + page.top - reach);
    const to = Math.min(look.height - edgeHeight - top, y + page.bottom + reach);
    ctx.fillStyle = look.cursor.colour;
    ctx.beginPath();
    ctx.roundRect(column.left - pad, from, column.right - column.left + 2 * pad, to - from, radius);
    ctx.fill();
  }
  ctx.drawImage(page.ink, 0, y);
  for (const n of sounding(page.notes, tMusic)) {
    const pad = look.headPad;
    ctx.save();
    ctx.beginPath();
    ctx.rect(n.x - pad, y + n.y - pad, n.w + 2 * pad, n.h + 2 * pad);
    ctx.clip();
    ctx.drawImage(page.heads, 0, y);
    ctx.restore();
  }
}
