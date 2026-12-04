// The sheet music above the roll. Python engraves a picture a page; this places it, tints the
// sounding notes and marks the time.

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
// that a frame only copies pixels. `sheet` is sheet.json and `svgs` its pages' text.
export async function loadSheet(sheet, svgs, style) {
  const known = new Map(sheet.notes.map((n) => [n.id, n]));
  const pages = [];
  for (const [i, page] of sheet.pages.entries()) {
    pages.push({ ...page, ...(await loadPage(svgs[i], known, style.sheet)) });
  }
  return { pages };
}

async function loadPage(svg, known, look) {
  const [, w, h] = svg.match(/viewBox="0 0 (\S+) (\S+)"/).map(Number);
  // Without a size of its own an SVG takes its container's, and so would the boxes read below.
  const sized = svg.replace("<svg ", `<svg width="${w}" height="${h}" `);
  const host = document.createElement("div");
  host.style.cssText = "position: absolute; left: 0; top: 0; visibility: hidden";
  host.innerHTML = sized;
  document.body.append(host);
  const origin = host.firstElementChild.getBoundingClientRect();
  const notes = [...host.querySelectorAll("g.note")].map((g) => {
    const box = g.querySelector("g.notehead").getBoundingClientRect();
    const at = { x: box.x - origin.x, y: box.y - origin.y, w: box.width, h: box.height };
    return { ...known.get(g.id), ...at };
  });
  const lines = [...host.querySelectorAll("g.staff > path")].map(
    (line) => line.getBoundingClientRect().y - origin.y,
  );
  host.remove();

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
