// Every colour and every size of the frame lives here; no other module holds one. The page
// around the frame takes its colours from here too, and keeps only its layout sizes in its CSS.
// Timing (frame rate, where the music starts) lives in Python, not here.
export const style = {
  width: 1920,
  height: 1080,
  background: "#14161a",

  // The roll's light: darker at the top of the frame, so the notes come out of the dark, and
  // lighter near the keys, where they land.
  roll: {
    top: "#0c0e11",
    bottom: "#1c1f27",
    // The light laid over a background picture, see-through enough to show it and dark
    // enough to keep the notes and their glow standing out.
    over: {
      top: "rgba(12, 14, 17, 0.6)",
      bottom: "rgba(28, 31, 39, 0.45)",
    },
    // A picture no wider than this, width over height, is shown whole in the middle of the roll,
    // over itself filling the roll and blurred by `blur` pixels. A wider one fills the roll. Under
    // the sheet the roll is too low for that to show a face, so a 16:9 picture is whole there.
    whole: { upTo: 4 / 3, upToUnderSheet: 16 / 9, blur: 40 },
    // A faint line up from each C, so the eye finds the octaves.
    octaveLine: "rgba(255, 255, 255, 0.05)",
    octaveLineWidth: 1,
  },

  // The sheet music above the roll, on paper the white keys' colour, for it to be read as print.
  sheet: {
    height: 300, // what sheet.py engraves the pages for, as the margin above and below them
    margin: 4,
    fill: "#f2f2f0",
    ink: "#15171b",
    // A sounding notehead's colours: the hands', darker, to stand out on paper.
    right: "#0b9a5c",
    left: "#1668d6",
    // A bar of shade on the latest notes: pad past them sideways, reach past the staves, and no
    // nearer the band's edges than top.
    cursor: { colour: "rgba(58, 62, 71, 0.16)", pad: 7, reach: 40, top: 8, radius: 6 },
    // Round a notehead's box, where its edge's smoothed pixels are.
    headPad: 1,
  },

  keyboard: {
    height: 200,
    whiteKey: "#f2f2f0",
    // The shadow the felt casts on the white keys' tops, fading out over shadowHeight pixels.
    whiteShadow: "rgba(0, 0, 0, 0.4)",
    shadowHeight: 26,
    blackKey: "#15171b",
    // A black key lightens towards its front, where a bevel catches the light.
    blackKeyFront: "#2c2f37",
    bevel: "#4a4e58",
    bevelHeight: 7,
    // Visible space between neighbouring white keys, in pixels.
    gap: 2,
    // A black key's size as a fraction of a white key's width and the keyboard's height.
    blackWidthRatio: 0.6,
    blackHeightRatio: 0.62,
    // A strip across the top of the keys, like a piano's felt, marking where notes land.
    edge: "#3a3e47",
    edgeHeight: 4,
  },

  // A key is filled with its hand's colour while pressed, and the falling notes use the same.
  // Green for the right hand and blue for the left, as Synthesia does.
  hands: {
    right: "#3ddc97",
    left: "#4aa3ff",
  },

  // The hands' colours near white: a pressed key's top, a note's edge, the flare's and the
  // sparks' hot cores.
  light: {
    right: "#c6fbe3",
    left: "#d0e7ff",
  },

  notes: {
    cornerRadius: 6,
    // Shaved off a note's end so two strikes of one key do not merge into one bar.
    endGap: 4,
    // Pixels kept free on each side of a note inside its key's lane.
    inset: 2,
    // A rim of the background's colour around a note, so a black-key note shows where it
    // overlaps a white-key note of the same hand.
    outline: 2,
    // A glow around each note, added to what lies under it: strokes of [width, opacity] in
    // the hand's colour, from the outside in.
    glow: [
      [22, 0.06],
      [12, 0.1],
      [6, 0.16],
    ],
    // A line of the hand's light colour just inside a note's edge.
    edgeWidth: 1.5,
    edgeOpacity: 0.6,
  },

  // Where a sounding note meets its key, a light on the keys' top edge: it flashes at the
  // note-on and glows while the note sounds. Its size is width × height at rest, flash times
  // more at the note-on, the extra fading with a time constant of decay seconds.
  flare: {
    width: 120,
    height: 76,
    flash: 1.3,
    decay: 0.12,
    opacity: 0.95,
  },

  // A column of the hand's light up from a sounding note's key, fading out at height pixels
  // and width times the key's width.
  beam: {
    height: 300,
    width: 2.6,
    opacity: 0.38,
  },

  // Sparks from where a note meets its key: a burst at the note-on, then a stream while it
  // sounds. They fly up and out by up to spread radians from straight up, slow down at drag
  // per second, drift up at rise pixels a second like embers, and fade over at most life
  // seconds. Speeds are pixels a second; size is a spark's diameter in pixels.
  sparks: {
    burst: 19,
    burstSpeed: 1150,
    rate: 25.6,
    speed: 520,
    spread: 0.8,
    drag: 3.2,
    rise: 90,
    life: 1.1,
    size: 16,
  },

  fall: {
    // How long a note takes to fall from the top of the roll to the keyboard.
    seconds: 3,
  },

  // The page around the frame takes its other colours, its font and its corner radius from
  // the frame's (main.js's theme()); this one is its own.
  page: {
    error: "#ff8a80",
  },

  cards: {
    fontFamily: "Helvetica Neue, Arial, sans-serif",
    titleSize: 72,
    lineSize: 40,
    // Space between one line's em box and the next's, so the title keeps its own room.
    lineGap: 24,
    colour: "#e8e8e8",
    // The title card lies over the first falling notes, and fades out over the last of these
    // seconds before the first one sounds.
    fadeSeconds: 0.5,
    shadow: "rgba(0, 0, 0, 0.8)",
    shadowBlur: 18,
  },

  // The video's thumbnail, drawn at the frame's size; ffmpeg scales it to 1280x720.
  thumbnail: {
    // How far it zooms in on the frame, keeping the keys at the bottom.
    zoom: 4 / 3,
    // The dark band behind the lines, fading out down the picture.
    band: {
      height: 570,
      top: "rgba(8, 9, 12, 0.92)",
      middle: "rgba(8, 9, 12, 0.55)",
      end: "rgba(8, 9, 12, 0)",
    },
    top: 72,
    lineGap: 30,
    maxWidth: 1760,
    title: { size: 168, weight: 700, colour: "#ffffff" },
    subtitle: { size: 87, weight: 500, colour: "#e8e8e8" },
    tag: { size: 54, weight: 500, colour: "#8fe8c0" },
    shadow: "rgba(0, 0, 0, 0.9)",
    shadowBlur: 36,
    // With a background picture, which is drawn as a cover at the left, the lines beside it.
    cover: {
      zoom: 1.2,
      box: { x: 72, y: 64, size: 720 },
      edge: { colour: "rgba(255, 255, 255, 0.92)", width: 7 },
      // The light round the cover and the lines, in the cover's strongest colour.
      glow: { opacity: 0.75, blur: 60 },
      accent: {
        sample: 64, // the picture is read at this size, squared
        hues: 24,
        saturation: 0.25, // a pixel paler or darker than these two is not counted
        brightness: 70,
        level: 235,
        none: "#a0c8dc",
      },
      // The cover, out of focus, behind the notes.
      backdrop: {
        blur: 64,
        filter: "saturate(1.6) brightness(0.75)",
        tint: 0.55,
        light: { top: "rgba(8, 9, 12, 0.3)", bottom: "rgba(8, 9, 12, 0.05)" },
      },
      // The dark behind the lines: from no dark at `from` to all of it at `to`, and down to
      // `fade` of the roll's height before it fades out.
      scrim: { from: 660, to: 1000, colour: "#08090c", fade: 0.8, opacity: 0.6 },
      // Between the cover and the lines, and right of the lines.
      gap: 76,
      right: 72,
      // Avenir Next has no Japanese, which comes from Hiragino Sans; both are macOS's.
      fontFamily: "'Avenir Next', 'Hiragino Sans', 'Helvetica Neue', Arial, sans-serif",
      colour: "#ffffff",
      title: { size: 250, twoSize: 215, worthIt: 1.15, weight: 700 },
      // The other lines: at most this size, and this share of the title's.
      line: { size: 92, share: 0.6, weight: 600 },
      leading: 1.16,
      lineGap: 40,
      shadow: "rgba(0, 0, 0, 0.85)",
      // The lines' shadow, as a share of their size.
      shadowSpread: 0.28,
    },
  },
};
