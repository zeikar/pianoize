import { pressed, titleOpacity } from "./roll.js";
import { drawKeyboard } from "./keyboard.js";
import { drawNotes } from "./falling.js";
import { drawSheet } from "./sheet.js";
import { drawSparks, rgba } from "./sparks.js";

// The frame for video time t. data holds the notes, the key layout, the title card's lines and
// the timeline; every colour and size comes from style. The roll runs from 0 s, so the first notes
// fall in while the title card lies over it, and with a sheet it starts below it. A bare frame
// leaves the roll's background transparent, keeping only its octave lines, for the thumbnail to lay
// its own under it.
export function drawFrame(ctx, t, data, style, bare = false) {
  if (!bare) {
    ctx.fillStyle = style.background;
    ctx.fillRect(0, 0, style.width, style.height);
  }
  const tMusic = t - data.timeline.music_start;
  const rollTop = data.sheet ? style.sheet.height : 0;
  drawRoll(ctx, data.layout, style, data.background, bare, rollTop);
  // The keys go over the notes, which slide under them, and the light where they meet goes
  // over both.
  drawNotes(ctx, data.notes, tMusic, data.layout, style, rollTop);
  drawKeyboard(ctx, data.layout, pressed(data.notes, tMusic), style);
  drawSparks(ctx, data.notes, tMusic, data.layout, style);
  // The home page and the thumbnail have no cards.
  const opacity = titleOpacity(t, data.timeline, style.cards.fadeSeconds);
  if (opacity > 0 && data.cards) {
    ctx.save();
    ctx.globalAlpha = opacity;
    // Over the falling notes, the shadow keeps the lines readable.
    ctx.shadowColor = style.cards.shadow;
    ctx.shadowBlur = style.cards.shadowBlur;
    drawCard(ctx, data.cards.title, style, rollTop, data.layout[0].y);
    ctx.restore();
  }
  // Last: the notes' glow, the beams and the sparks go past the roll's top.
  if (data.sheet) drawSheet(ctx, data.sheet, tMusic, style);
}

// The thumbnail, drawn at the frame's size for ffmpeg to scale down: with a background picture the
// picture beside the title, without one the title over the notes.
export function drawThumbnail(ctx, data, style) {
  if (data.background) drawCoverThumbnail(ctx, data, style);
  else drawNotesThumbnail(ctx, data, style);
}

// The part of the frame a thumbnail zooms in on: down to the keys, centred on the notes' pitch.
function thumbnailView(data, style, zoom) {
  const w = style.width / zoom;
  const h = style.height / zoom;
  const key = data.layout.find((k) => k.pitch === data.thumbnail.pitch);
  const x = Math.min(Math.max(key.x + key.w / 2 - w / 2, 0), style.width - w);
  return { x, y: style.height - h, w, h };
}

// The frame at the thumbnail's moment, zoomed in to fill it. `under`, if given, draws below the
// notes, in the thumbnail's own coordinates: it goes into the frame before the notes, so that
// their glow adds light to it as in the video.
function drawMoment(ctx, data, style, zoom, under = null) {
  const view = thumbnailView(data, style, zoom);
  const frame = document.createElement("canvas");
  frame.width = style.width;
  frame.height = style.height;
  const fctx = frame.getContext("2d");
  if (under) {
    fctx.setTransform(1 / zoom, 0, 0, 1 / zoom, view.x, view.y);
    under(fctx);
    fctx.setTransform(1, 0, 0, 1, 0, 0);
  }
  // Without the sheet, too small to read in a thumbnail, and without the title card: the
  // thumbnail's lines are its own, and its moment may come before the card's end.
  const t = data.timeline.music_start + data.thumbnail.music_seconds;
  drawFrame(fctx, t, { ...data, cards: null, sheet: null }, style, Boolean(under));
  ctx.drawImage(frame, view.x, view.y, view.w, view.h, 0, 0, style.width, style.height);
}

// Without a picture: the moment, a dark band over its top, and the title card's lines on the band.
// The first line is the title, the last a tag in the right hand's light, and any between them a
// subtitle; a line too wide for the band shrinks to fit.
function drawNotesThumbnail(ctx, data, style) {
  const look = style.thumbnail;
  const lines = thumbnailLines(ctx, data.cards.title, style);
  drawMoment(ctx, data, style, look.zoom);

  const band = ctx.createLinearGradient(0, 0, 0, look.band.height);
  band.addColorStop(0, look.band.top);
  band.addColorStop(0.7, look.band.middle);
  band.addColorStop(1, look.band.end);
  ctx.fillStyle = band;
  ctx.fillRect(0, 0, style.width, look.band.height);

  ctx.save();
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.shadowColor = look.shadow;
  ctx.shadowBlur = look.shadowBlur;
  for (const line of lines) {
    ctx.font = line.font;
    ctx.fillStyle = line.colour;
    ctx.fillText(line.text, style.width / 2, line.y + line.size / 2);
  }
  ctx.restore();
}

// With a picture: the picture as a cover at the left, its edge lit in its own colour, the title
// card's lines beside it, and the moment behind them over the picture out of focus. A picture too
// wide to show whole in the roll gives its middle square.
function drawCoverThumbnail(ctx, data, style) {
  const look = style.thumbnail.cover;
  const { image } = data.background;
  // The part of the picture shown, drawn from the picture itself: a copy at its own size could be
  // larger than a canvas can be.
  const part = showsWhole(image.width, image.height, style.roll.whole.upTo)
    ? { x: 0, y: 0, w: image.width, h: image.height }
    : coverCrop(image.width, image.height, 1, 1);
  const colour = accent(sampled(image, part, look.accent.sample), look.accent);

  const rollHeight = (data.layout[0].y - (style.height - style.height / look.zoom)) * look.zoom;
  drawMoment(ctx, data, style, look.zoom, (under) => {
    under.fillStyle = style.background;
    under.fillRect(0, 0, style.width, style.height);
    drawBackdrop(under, image, part, colour, style, rollHeight);
  });
  drawScrim(ctx, look.scrim, style.width, rollHeight);

  const { box } = look;
  const fit = wholeFit(part.w, part.h, box.size, box.size);
  const [x, y] = [box.x + fit.x, box.y + fit.y];
  ctx.save();
  ctx.shadowColor = rgba(colour, look.glow.opacity);
  ctx.shadowBlur = look.glow.blur;
  ctx.fillStyle = style.background;
  ctx.fillRect(x, y, fit.w, fit.h);
  ctx.shadowColor = "transparent";
  ctx.imageSmoothingQuality = "high";
  ctx.drawImage(image, part.x, part.y, part.w, part.h, x, y, fit.w, fit.h);
  ctx.strokeStyle = look.edge.colour;
  ctx.lineWidth = look.edge.width;
  ctx.strokeRect(x, y, fit.w, fit.h);
  ctx.restore();
  drawCoverLines(ctx, data.cards.title, colour, style);
}

// The title card's lines beside the cover, its first the title.
function drawCoverLines(ctx, [title, ...rest], colour, style) {
  const look = style.thumbnail.cover;
  const { box } = look;
  ctx.save();
  const left = box.x + box.size + look.gap;
  const width = style.width - look.right - left;
  const font = (weight, size) => `${weight} ${size}px ${look.fontFamily}`;
  const measure = (weight) => (text, size) => {
    ctx.font = font(weight, size);
    return ctx.measureText(text).width;
  };
  const first = titleLines(title, measure(look.title.weight), width, look.title);
  // All one size, and smaller than the title however small that came out.
  const most = Math.min(look.line.size, first.size * look.line.share);
  const second = Math.min(
    ...rest.map((text) => shrunk(measure(look.line.weight)(text, most), most, width)),
  );
  const lines = [
    ...first.lines.map((text) => ({ text, size: first.size, weight: look.title.weight })),
    ...rest.map((text) => ({ text, size: second, weight: look.line.weight })),
  ];
  const gap = rest.length ? look.lineGap : 0;
  const whole = lines.reduce((sum, line) => sum + line.size * look.leading, gap);
  // No taller than the picture's box, however many lines there are.
  const scale = Math.min(1, box.size / whole);
  let top = box.y + (box.size - whole * scale) / 2;
  ctx.textAlign = "left";
  ctx.textBaseline = "middle";
  ctx.fillStyle = look.colour;
  lines.forEach(({ text, size, weight }, i) => {
    const drawn = Math.floor(size * scale);
    if (i === first.lines.length) top += gap * scale;
    const middle = top + (size * scale * look.leading) / 2;
    ctx.font = font(weight, drawn);
    // A dark shadow first, for the notes behind, and then the picture's colour as its light.
    for (const shadow of [look.shadow, rgba(colour, look.glow.opacity)]) {
      ctx.shadowColor = shadow;
      ctx.shadowBlur = drawn * look.shadowSpread;
      ctx.fillText(text, left, middle);
    }
    top += size * scale * look.leading;
  });
  ctx.restore();
}

// The picture filling the thumbnail above the keys, out of focus, in its own strongest colour and
// dark, under the notes.
function drawBackdrop(ctx, image, part, colour, style, height) {
  const { blur, filter, tint, light } = style.thumbnail.cover.backdrop;
  ctx.save();
  ctx.beginPath();
  ctx.rect(0, 0, style.width, height);
  ctx.clip();
  const { x, y, w, h } = coverCrop(part.w, part.h, style.width, height);
  // Drawn past the edges, where the blur would let the dark in.
  const past = 3 * blur;
  ctx.filter = `blur(${blur}px) ${filter}`;
  ctx.drawImage(
    image, part.x + x, part.y + y, w, h, -past, -past, style.width + 2 * past, height + 2 * past,
  );
  ctx.filter = "none";
  ctx.globalCompositeOperation = "color";
  ctx.fillStyle = rgba(colour, tint);
  ctx.fillRect(0, 0, style.width, height);
  ctx.globalCompositeOperation = "source-over";
  drawLight(ctx, light, style.width, height);
  ctx.restore();
}

// Darkens the lines' side of the roll, so the notes stay behind the words, fading out towards the
// cover and the keys.
function drawScrim(ctx, { from, to, colour, opacity, fade }, width, height) {
  const scrim = document.createElement("canvas");
  scrim.width = width;
  scrim.height = height;
  const sctx = scrim.getContext("2d");
  const across = sctx.createLinearGradient(from, 0, to, 0);
  across.addColorStop(0, rgba(colour, 0));
  across.addColorStop(1, rgba(colour, opacity));
  sctx.fillStyle = across;
  sctx.fillRect(0, 0, width, height);
  sctx.globalCompositeOperation = "destination-in";
  const down = sctx.createLinearGradient(0, height * fade, 0, height);
  down.addColorStop(0, "#000000");
  down.addColorStop(1, rgba("#000000", 0));
  sctx.fillStyle = down;
  sctx.fillRect(0, 0, width, height);
  ctx.drawImage(scrim, 0, 0);
}

// The pixels of a part of a picture, scaled to size × size, as RGBA bytes.
function sampled(image, part, size) {
  const small = document.createElement("canvas");
  small.width = size;
  small.height = size;
  const ctx = small.getContext("2d");
  ctx.imageSmoothingQuality = "high";
  ctx.drawImage(image, part.x, part.y, part.w, part.h, 0, 0, size, size);
  return ctx.getImageData(0, 0, size, size).data;
}

// The title card's lines as the thumbnail sets them: each one's text, font, colour, size and top.
function thumbnailLines(ctx, lines, style) {
  const look = style.thumbnail;
  let y = look.top;
  return lines.map((text, i) => {
    const kind = i === 0 ? look.title : i === lines.length - 1 ? look.tag : look.subtitle;
    const font = (size) => `${kind.weight} ${size}px ${style.cards.fontFamily}`;
    ctx.font = font(kind.size);
    const width = ctx.measureText(text).width;
    const size = width > look.maxWidth ? Math.floor((kind.size * look.maxWidth) / width) : kind.size;
    const line = { text, font: font(size), colour: kind.colour, size, y };
    y += size + look.lineGap;
    return line;
  });
}

// The roll's background above the keys: its light, over the run's picture if it has one, and a
// line up from each C. A bare roll has only the lines.
function drawRoll(ctx, layout, style, background, bare, top) {
  const height = layout[0].y - top;
  ctx.save();
  ctx.translate(0, top);
  if (!bare) {
    if (background) drawPicture(ctx, background.roll, style, style.width, height);
    else drawLight(ctx, style.roll, style.width, height);
  }
  ctx.fillStyle = style.roll.octaveLine;
  const width = style.roll.octaveLineWidth;
  for (const k of layout) {
    if (k.pitch % 12 === 0) ctx.fillRect(Math.round(k.x - width / 2), 0, width, height);
  }
  ctx.restore();
}

// The background picture filling a width × height area at the top left, under the roll's light
// laid over it. The picture comes scaled to the roll, so it is drawn whole there.
function drawPicture(ctx, picture, style, width, height) {
  const { x, y, w, h } = coverCrop(picture.width, picture.height, width, height);
  ctx.drawImage(picture, x, y, w, h, 0, 0, width, height);
  drawLight(ctx, style.roll.over, width, height);
}

// A light, from its top colour down to its bottom one, over a width × height area.
function drawLight(ctx, light, width, height) {
  const g = ctx.createLinearGradient(0, 0, 0, height);
  g.addColorStop(0, light.top);
  g.addColorStop(1, light.bottom);
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, width, height);
}

// The lines centred as a block between `top` and `bottom`: the first at the title size, the rest
// at the line size.
function drawCard(ctx, lines, style, top, bottom) {
  const { cards } = style;
  const sizes = lines.map((_, i) => (i === 0 ? cards.titleSize : cards.lineSize));
  const height = sizes.reduce((sum, size) => sum + size, 0) + cards.lineGap * (lines.length - 1);
  let y = top + (bottom - top - height) / 2;
  ctx.fillStyle = cards.colour;
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  lines.forEach((line, i) => {
    ctx.font = `${sizes[i]}px ${cards.fontFamily}`;
    ctx.fillText(line, style.width / 2, y + sizes[i] / 2);
    y += sizes[i] + cards.lineGap;
  });
}

// The part of a width × height picture that fills an area of areaWidth × areaHeight without
// stretching: all of it one way, the middle of it the other.
export function coverCrop(width, height, areaWidth, areaHeight) {
  const scale = Math.max(areaWidth / width, areaHeight / height);
  const w = areaWidth / scale;
  const h = areaHeight / scale;
  return { x: (width - w) / 2, y: (height - h) / 2, w, h };
}

// Where a whole width × height picture goes in the middle of an area, as large as fits.
export function wholeFit(width, height, areaWidth, areaHeight) {
  const scale = Math.min(areaWidth / width, areaHeight / height);
  const w = width * scale;
  const h = height * scale;
  return { x: (areaWidth - w) / 2, y: (areaHeight - h) / 2, w, h };
}

// Whether a width × height picture is shown whole in the roll, rather than filling it.
export function showsWhole(width, height, upTo) {
  return width / height <= upTo;
}

// A line's size so that it is no wider than `width`, from its width at `size`.
function shrunk(measured, size, width) {
  return measured > width ? Math.floor((size * width) / measured) : size;
}

// A title on one line, or broken in two at the space that lets it be largest, an ideographic one
// too, where that makes it clearly larger. `measure(text, size)` is a text's width at a size; a
// title on one line is at most `size`, and each of two at most `twoSize`.
export function titleLines(title, measure, width, { size, twoSize, worthIt }) {
  const fits = (lines, most) =>
    Math.min(...lines.map((line) => shrunk(measure(line, most), most, width)));
  const line = title.trim();
  let best = { lines: [line], size: fits([line], size) };
  const one = best.size;
  const words = line.split(/\s+/);
  for (let i = 1; i < words.length; i += 1) {
    const lines = [words.slice(0, i).join(" "), words.slice(i).join(" ")];
    const two = fits(lines, twoSize);
    if (two > one * worthIt && two > best.size) best = { lines, size: two };
  }
  return best;
}

// The strongest colour of a picture's RGBA bytes, as "#rrggbb": the hue most of its vivid pixels
// share, their mean raised to `level`. A picture with no vivid pixel has `none`.
export function accent(pixels, { hues, saturation, brightness, level, none }) {
  const bins = Array.from({ length: hues }, () => ({ rgb: [0, 0, 0], weight: 0 }));
  for (let i = 0; i < pixels.length; i += 4) {
    const rgb = [pixels[i], pixels[i + 1], pixels[i + 2]];
    const [r, g, b] = rgb;
    const max = Math.max(...rgb);
    const range = max - Math.min(...rgb);
    if (max < brightness || range < saturation * max) continue;
    const sixth =
      max === r ? ((g - b) / range + 6) % 6 : max === g ? (b - r) / range + 2 : (r - g) / range + 4;
    const bin = bins[Math.floor((sixth / 6) * hues) % hues];
    const weight = (range / max) ** 2 * max * pixels[i + 3];
    bin.weight += weight;
    rgb.forEach((value, c) => (bin.rgb[c] += value * weight));
  }
  const top = bins.reduce((a, b) => (b.weight > a.weight ? b : a));
  if (top.weight === 0) return none;
  const scale = level / Math.max(...top.rgb);
  return `#${top.rgb.map((v) => Math.round(v * scale).toString(16).padStart(2, "0")).join("")}`;
}
