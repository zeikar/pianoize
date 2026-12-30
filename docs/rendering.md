# Rendering

How pianoize turns a two-hand arrangement into a falling-notes video: the notes as JSON, the title card, the sheet music above the notes, a preview in a browser, and the MP4 with its thumbnail. The `make-video` skill runs them and writes the upload's text ([Running the skill](#running-the-skill)). The commands read the MIDI `build-arrangement` writes ([docs/arranging.md](arranging.md)) and render it with the SoundFont as [`pianoize render`](#rendering-a-midi-file) does. The CLI never calls an LLM, and the same inputs give the same JSON, sheet music, audio and frames. The reasons are in [docs/decisions.md](decisions.md).

```
pianoize render MIDI -o OUT.wav
pianoize export-arrangement ARRANGED.mid -o ARRANGED.json
pianoize export-sheet ARRANGED.mid --sheet SCORE.txt --keys KEYS -o SHEET.json
pianoize preview-video ARRANGED.mid --cards CARDS.txt [--background PICTURE] [--sheet SCORE.txt --keys KEYS]
pianoize render-video ARRANGED.mid --cards CARDS.txt -o OUT.mp4 [--background PICTURE] [--sheet SCORE.txt --keys KEYS]
```

## Rendering a MIDI file

`pianoize render MIDI -o OUT.wav [--soundfont SF2] [--gain G] [--no-drums]` renders one MIDI file with FluidSynth and prints the peak amplitude. `--soundfont` defaults to `$PIANOIZE_SOUNDFONT`; without either, it is a usage error. `--gain` defaults to 0.5. The piano plays every note, drums included; `--no-drums` leaves out the drum channel, for listening to a band's MIDI such as `source.mid`. It warns when the peak could clip; lower `--gain` then.

The piano is heard in a small hall: `reverb.py` adds one fixed reverb to every render, the video's included, without changing its length. Its values are that file's constants, with no option for them.

## The arrangement JSON

`pianoize export-arrangement ARRANGED.mid -o OUT.json` writes the notes of a two-hand MIDI as the JSON the viewer draws. The viewer reads nothing else about the music. The MIDI must have a track named `Right Hand` and one named `Left Hand`, as `build-arrangement` names them.

| field | meaning |
| --- | --- |
| `format_version` | The format's version, `1`. |
| `notes` | Every note of both hands, sorted by `on`, then `pitch`, then `hand` (`left` before `right`). |
| `notes[].pitch` | The MIDI pitch, 21 to 108: the 88 keys, A0 to C8. |
| `notes[].hand` | `right` or `left`, from the track the note is on. |
| `notes[].on` | The onset in seconds, through the MIDI's tempo map, rounded to 6 decimals. |
| `notes[].off` | The end in seconds, rounded the same way. A pitch struck again before its note-off ends at the new strike. |

The file has one note a line, so a re-run diffs clean:

```json
{"format_version": 1, "notes": [
{"pitch": 72, "hand": "right", "on": 0.0, "off": 0.5},
{"pitch": 48, "hand": "left", "on": 0.0, "off": 2.0},
{"pitch": 74, "hand": "right", "on": 0.5, "off": 1.0},
{"pitch": 76, "hand": "right", "on": 1.0, "off": 2.0}
]}
```

It prints the notes per hand and the MIDI's length, from its first tick to its last, which is where the pedal and the ring-out end:

```
notes: 3 right hand, 1 left hand
length: 2.0 s
```

- **Errors.** An `-o` that is the MIDI, under any spelling the disk takes for it, is refused with `would overwrite an input` and exits 2. A MIDI without a `Right Hand` or a `Left Hand` track, with two tracks of one name, or with a pitch off the keyboard prints `error: …` and exits 1, writing nothing.
- **Repeatable.** The same MIDI gives byte-identical JSON.
- **Breaking changes.** A change to this format is breaking and bumps `format_version`. `viewer/js/roll.js` refuses a file with another version, and `tests/test_roll.py` checks that this page's example, the export and the viewer agree on the number.

## The cards file

A cards file is a UTF-8 text file with the title card's lines. A line with only `---` ends it, and nothing after it is drawn. It lives in `work/` with the song's text; the song's title and artists are not in the repository.

```
A Made-up Song
Someone

---
Arrangement: tsumugi-piano-cover, edited
Piano sound: a made-up credit line
```

- **Splitting.** The title card ends at the file's first line that is `---` once stripped; without one, the whole file is the title card. Nothing after that line is drawn.
- **Trimming.** Each line loses its trailing spaces, and the title card loses its blank lines at the start and the end. A blank line inside it stays, and takes a line's room. Its first line is drawn large, the rest smaller.
- **Errors.** An empty title card is refused with `error: …` and exit 1. A cards file that can't be read as UTF-8 is refused the same way.

## The background

`--background PICTURE`, on `preview-video` and `render-video`, draws a picture behind the falling notes: a JPEG, PNG or WebP (`.jpg`, `.jpeg`, `.png`, `.webp`). Without it the roll is its dark gradient, as before.

- **Fit.** A picture no wider than 4:3, a square cover say, is shown whole in the middle of the roll, the frame above the keys, over a copy of itself that fills the roll, blurred (`roll.whole`). The blur is a canvas filter, which Chrome, the video's browser, has; a preview in a browser without it shows that copy sharp. A wider one fills the roll without stretching: scaled to cover it, and its middle kept, so a 16:9 one loses its top and bottom and its subject should sit in its middle band. Under [the sheet music](#the-sheet-music) the picture fits the lower roll below it, and is whole up to 16:9 (`upToUnderSheet`).
- **Dimmed.** The roll's light goes over it, see-through: `style.js`'s `roll.over`, darker at the top. The octave lines, the notes and their light are drawn over both.
- **On the thumbnail** the picture is the cover beside the title ([The thumbnail](#the-thumbnail)).
- **Where it lives.** Like the cards file, the picture stays in `work/` and is copied into the run's directory, never into the repository. Its credit goes in the upload's description.
- **Errors.** A file with another suffix is refused with `error: …` and exit 1, before anything renders. A picture Chrome can't decode stops the page, so `render-video` ends with `node failed`. A `--background` that does not exist, or an `-o` that is the picture, is a usage error.

## The sheet music

`--sheet SCORE.txt --keys KEYS`, on `preview-video` and `render-video`, draws the arrangement as sheet music in a white band across the top of the frame, 300 pixels high, with the notes falling below it. Without it the frame is the roll alone. `SCORE.txt` is the score `build-arrangement` made `ARRANGED.mid` from ([docs/arranging.md](arranging.md)).

- **`--keys`** is the key from bar 1, then each change of key with its bar, ascending: `'Db 42:D 60:Db'`. A key is a letter with an optional `#` or `b`, and an `m` for minor, whose signature is its relative major's: at most seven sharps or flats. The keys only choose the signatures and the accidentals; the notes are the score's, spelled as it spells them.
- **On screen.** A page is 4 bars, and turns at their end. A shaded bar marks the latest notes, and a notehead is in its hand's colour while its key is down, green or blue and darker than the roll's; then it is ink again. The staves stay at one height from page to page. Colours and sizes are `style.js`'s `sheet`.
- **The voices.** `M` and `R` share the treble staff: one voice where they move together in a bar or only one sounds, otherwise `M` with its stems up over `R` with its stems down. `L` is the bass staff. A role is one voice, so a note held past the role's next one is printed up to it, and a gap of a sixteenth or less between two is closed. The falling notes still show the lengths played.
- **The values.** Everything is placed on thirty-seconds, the nearest one, and split with ties where a value would hide a beat. A note that runs past the last written bar is printed in the bars it reaches.
- **The accidentals** hold to the bar's end on their line, for both voices of a staff, as a reader expects.
- **The octave lines.** Bars whose top note reaches G6, and whose lowest is C5 or higher, are printed an octave lower under an 8va; bars whose lowest note is F1 or lower, and whose highest is C3 or lower, an octave higher over an 8vb.
- **The size.** The whole song is engraved at one scale, the largest at which its tallest page fits the band and its densest page is not squeezed.
- **What it needs:**
  - a playable score: one `check-arrangement` finds clean without `--full`;
  - the score the MIDI was built from: every note in the same hand, from the same tick to the same tick, as `build-arrangement` writes it;
  - 4/4, or a meter whose bar is as long, 2/2 or 8/8, which is printed as 4/4; or 3/4, whose eighths are beamed by the bar where every short note is an eighth, and whose rests show each beat after the first, but not 6/8, as long a bar in dotted beats;
  - no more than a tenth of its tokens off the sixteenth grid, in position or duration (one with a `.5` is off it);
  - no key struck twice within a thirty-second, in one hand or both;
  - no chord with three spellings of one staff position (`Cb5+C5+C#5`), in one role or in `M` and `R` starting together;
  - every change of key within the printed bars;
  - no page too tall or too dense to read in the band even at the smallest scale.
- **Output.** A line before the peak: the pages, and how many tokens are off the sixteenth grid and so printed in thirty-seconds:

  ```
  sheet: 44 pages, 12 of 2150 tokens off the sixteenth grid
  ```
- **Errors.** `--sheet` without `--keys`, `--keys` without `--sheet`, and a `--keys` that doesn't parse are usage errors. A score that lacks any of the above prints `error: …` and exits 1 before the audio is rendered. One that isn't playable prints its first findings with the `check-arrangement` command that lists them all.
- **On the thumbnail** there is no sheet: it would be too small to read.
- **Repeatable.** The same score, MIDI and keys give a byte-identical sheet JSON, with the Verovio version `pyproject.toml` pins. `tests/test_sheet.py` reads the printed notes back from the notation and compares them with the MIDI's.

### Exporting the sheet

`pianoize export-sheet ARRANGED.mid --sheet SCORE.txt --keys KEYS -o SHEET.json` writes the sheet as one JSON file, for the [home page](#on-github-pages) to draw above the notes with the arrangement JSON and its audio. It checks and notates as `--sheet` does, prints the same line, and stops with the same errors; an `-o` that is the MIDI or the score is refused with `would overwrite an input` and exits 2. `preview-video` and `render-video` write the same file into the run's directory.

| field | meaning |
| --- | --- |
| `format_version` | The format's version, `1`. `viewer/js/sheet.js` refuses another, and `tests/test_sheet.py` checks the two agree. |
| `pages` | A page per 4 bars: `svg`, its SVG as Verovio engraved it, and `start` and `end`, its time in music seconds. |
| `notes` | Every printed note: `id`, its id in its page's SVG; `hand`; `pitch`, the MIDI key; `on` and `off`, those of the note it prints, as the arrangement JSON has them; and `at`, the seconds of the place it is printed, later than `on` for a piece tied to the one before. |

A song's file is a few megabytes, most of it the pages' SVG.

## Previewing

`pianoize preview-video ARRANGED.mid --cards CARDS.txt [--background PICTURE] [--sheet SCORE.txt --keys KEYS] [--soundfont SF2] [--gain G]` serves the video as a page to watch in a browser. `--soundfont` defaults to `$PIANOIZE_SOUNDFONT`, and `--gain` to 0.5, as in `render`.

```
peak 0.412
preview: http://127.0.0.1:52341/
press Ctrl-C to stop
```

It exports the notes, renders the audio with FluidSynth, pads or cuts it to the video's timeline ([below](#the-timeline)), and prints the peak, with a `warning: peak … may clip; lower --gain` on stderr at 0.99 or more. Then it serves the page and waits.

- **The URL** is on 127.0.0.1 only, on a free port, so nothing off the machine can read the song.
- **The player** is under the picture: play and pause, the time, and a timeline of the whole song, with a lane of notes for each hand. A click on the picture or Space plays or pauses, the arrow keys seek 5 s, and a click on the timeline seeks there.
- **Asking for a revision.** A drag over the timeline's notes picks a passage, in the hand whose lane it stays in or in both, and so do "Mark start" and "Mark end" while it plays. Its edges can be dragged, or moved with the arrow keys by 0.1 s, or 1 s with Shift, and Home and End take one as far as it goes. The panel that opens beside the picture takes the hands and the change, simpler, a corrected melody or the user's own words, and "Copy prompt" copies the request, to paste into the session that arranged the song. Its times are the music's, without the title card's lead-in, and the panel says so. The page changes no note itself.
- **The effects panel**, opened with "Effects" in the player, has a slider for each of the glow, the flare, the beam and the sparks, from 0% (off) to 200%, and a reset. It changes only what this page draws: the video draws `style.js`'s values, so a level worth keeping goes into `style.js`. The picture follows the hidden `<audio>` element's clock, so a seek moves the picture too. The page loads its audio whole, so the preview needs no range requests.
- **Stopping.** Ctrl-C stops it, and so do `kill <pid>` and closing the terminal: SIGTERM and SIGHUP take the same path as Ctrl-C.
- **Scratch files.** The run's files are in a `.preview-*` directory beside the MIDI, which the stop removes, so the song's files stay in `work/`.
- **Errors.** As for `render-video` below. The preview needs no Node, Chrome or ffmpeg, only a browser.

## Rendering the video

`pianoize render-video ARRANGED.mid --cards CARDS.txt -o OUT.mp4 [--background PICTURE] [--sheet SCORE.txt --keys KEYS] [--soundfont SF2] [--gain G]` writes the MP4, and beside it `OUT.jpg`, its [thumbnail](#the-thumbnail). One run does this, in order:

1. With `--sheet`, checks the score and notates it.
2. Checks the cards, copies the background if there is one, engraves the sheet if there is one and exports the notes.
3. Renders the audio with FluidSynth, pads or cuts it to the timeline and picks the thumbnail's moment.
4. Matches its loudness ([below](#the-loudness)).
5. Starts the local server on 127.0.0.1.
6. Captures the page in Chrome, a PNG per frame.
7. Pipes the frames and the audio into ffmpeg.
8. Captures the thumbnail once, and has ffmpeg encode it as a JPEG.
9. Replaces `OUT.jpg` and `OUT.mp4` with the results.

Its scratch directory, `.video-*`, sits beside `OUT.mp4` and is removed when the run ends. The files are replaced only at the end, so a failed or interrupted run leaves any existing ones as they were. It prints the peak, the same warning, the loudness match, then the frame count, the video's length and the thumbnail:

```
peak 0.412
loudness: -24.2 LUFS, +7.9 dB to -16.3 LUFS, held by the -1 dBTP ceiling
frames: 5400
length: 90.0 s
thumbnail: video.jpg
```

A video named with `.jpg` is refused, since its thumbnail would take its name.

### The loudness

ffmpeg's `ebur128` filter measures the padded audio's integrated loudness and true peak, and the audio is scaled by one gain to -16 LUFS (`LOUDNESS_TARGET` in `video.py`), up or down. Where that would take the true peak past -1 dBTP (`TRUE_PEAK_CEILING`), the gain stops there, short of the target, and the line says `held by the -1 dBTP ceiling`. There is no compressor or limiter, so the piano's attacks and its balance stay as rendered. `--gain` still sets FluidSynth's level, and the peak warning still means the render itself may clip. The preview and `render`'s WAV are not matched.

### The thumbnail

1280×720, YouTube's size, as a JPEG. It shows the moment with the most notes on screen, falling or sounding, among the music's quarter-seconds, the earliest on a tie. The frame there is zoomed in, the keys kept at the bottom, and centred on the middle pitch of those notes.

- **With a [background picture](#the-background),** the picture is a cover at the left, undimmed, its edge lit in its own strongest colour. One no wider than 4:3 is whole; a wider one gives its middle square. The title card's lines are beside it, set from the left in white: the first large, broken in two at a space where that makes it clearly larger, the rest smaller and all one size. A line too wide for its room shrinks to fit, and so do all of them where together they are taller than the cover. Two lines leave the title the most room. Behind the notes is the picture again, out of focus and dark, tinted with that colour, and a dark scrim keeps the notes back behind the lines. Its sizes and colours are `style.js`'s `thumbnail.cover`. The font is macOS's Avenir Next, with Hiragino Sans for Japanese; elsewhere the lines take the next font of `fontFamily`.
- **Without one,** the frame is zoomed in by 4/3. A dark band fades down over its top, and the title card's lines go on it: the first large, the last as a small tag in the right hand's light, any between them as a subtitle. A line too wide for the band shrinks to fit. Its sizes and colours are `style.js`'s `thumbnail`.

It is drawn at the frame's size and scaled down by ffmpeg.

### The timeline

| part | seconds |
| --- | --- |
| Title card | 0 to 2, in the middle of the roll as the first notes fall in, fading out over its last `cards.fadeSeconds` (0.5, in `viewer/js/style.js`) |
| Music | its first note sounds at 2 (`INTRO_SECONDS`), to the nearest frame. A rest before it longer than that is cut. The music runs to the later of the audio's end and the MIDI's end, rounded up to a whole frame; the video ends there |

The audio's end is about 3 s after the MIDI's, where FluidSynth stops and the reverb has died away; the MIDI's end is its last tick. The frame rate is `FPS` = 60. These constants are in `src/pianoize/video.py`.

### The format

1920×1080 at 60 fps. H.264 (libx264, CRF 18), yuv420p, tagged BT.709. AAC at 192 kbit/s. The moov atom is at the front (`+faststart`), so it plays while it downloads.

### The tools

- **Chrome** is the installed Google Chrome, driven through `playwright-core` from `viewer/`. No browser is downloaded.
- **ffmpeg** and **FluidSynth** run as subprocesses. They are separately installed tools.
- **Node.js** runs `viewer/tools/capture.mjs`. Install its one dependency in `viewer/` with `npm ci`, in an installed plugin or package again after each update.

### Errors

Usage errors exit 2: an `-o` that is the MIDI, the cards file, the SoundFont, the background or the score (`would overwrite an input`), a MIDI, cards file, background or score that does not exist, the [sheet's](#the-sheet-music) two options without each other, and no `--soundfont` with `$PIANOIZE_SOUNDFONT` unset. Everything else prints `error: …` and exits 1:

- an `-o` that is a directory, before anything renders;
- `node not found on PATH; install Node.js`;
- `ffmpeg not found on PATH; install ffmpeg`;
- `playwright-core is not installed; run npm ci in …/viewer`;
- `ffmpeg failed to measure the loudness (N): …`;
- the arrangement, cards, background and sheet errors above, a SoundFont FluidSynth can't load, a missing FluidSynth, and a failed ffmpeg, whose last lines are printed;
- `node failed (N); its error is above`, when Chrome did not start or the page did not load.

Ctrl-C and `kill` stop the capture and ffmpeg, close Chrome, and leave no scratch directory.

### Repeatability

Two renders of the same inputs with the same Chrome and ffmpeg gave identical frames, and identical MP4 bytes. Chrome updates itself, so the frames can change between Chrome versions.

## The viewer

`viewer/` is the page, plain ES modules with no build step. Python serves it and the run's files, and Chrome captures it. It is also published on GitHub Pages ([below](#on-github-pages)), and the package on PyPI carries a copy inside `pianoize/`.

| file | what it is for |
| --- | --- |
| `index.html`, `css/style.css`, `css/controls.css` | The page: the canvas, the player under it, the panels beside it, and on the home page the project's introduction and the file picker. `controls.css` styles the picker, the player, the timeline and the panels, `style.css` the rest. The CSS takes its colours, font and corner radius from `style.js` through custom properties that `main.js` sets; only the page's own layout sizes are in it. |
| `js/style.js` | Every colour, the frame's sizes, and the fall time (`fall.seconds`). No other module holds one. Timing that is not the fall time lives in Python. |
| `js/keyboard.js` | The 88 keys: their layout, the positions and sizes of the white and black keys, and drawing them, each lit by the hand pressing it, with the felt's shadow and the black keys' bevels. |
| `js/sheet.js` | The sheet music: checks the sheet JSON against the arrangement, loads its pages so that nothing in them runs, fetches or restyles the page, finds the noteheads on them, and draws the band with the page at a time, its cursor and its sounding notes. |
| `js/falling.js` | Draws the falling notes and their glow. |
| `js/sparks.js` | The light where a note meets its key: the flare, the beam and the sparks, each a function of the time alone. |
| `js/effects.js` | The effects panel, and `tune()`, which scales the glow, the flare, the beam and the sparks by its levels. |
| `js/roll.js` | The data: `FORMAT_VERSION`, loading the notes, the title card's opacity at a time, which keys are pressed, and the falling notes' rectangles. |
| `js/draw.js` | Draws one frame at a time `t` on the canvas: the roll's background, over the run's picture if it has one, the falling notes under the keyboard and the light over both, the sheet's band, or a card. |
| `js/picker.js` | The file picker: takes the chosen or dropped files, checks the JSONs and the audio, and shows what is missing and what went wrong. It draws nothing. |
| `js/transport.js` | The player: play and pause, the time, the seek bar, and the click and keys for them, over the `<audio>` element. |
| `js/timeline.js` | The timeline: draws the times and each hand's notes, seeks on a click, and picks a passage on a drag. |
| `js/revise.js` | The revision panel: the passage's marks, and the prompt that asks the agent to revise it. |
| `js/main.js` | Loads the manifest, the notes, the picture and the sheet, and runs the page in one of its three modes. |
| `tools/capture.mjs` | Loads the page in Chrome and writes a PNG per frame to stdout, with Chrome's fast PNG encoder. |
| `images/social.png` | The page's link preview (`og:image`), which is also the README's hero and the repository's social preview: a 1920×960 frame the viewer drew from made-up notes, beside the name and the tagline. |
| `tools/social.html`, `tools/social.mjs` | Draw `images/social.png`. The page holds the notes, the text and its layout, with the colours and the font from `style.js`; `node tools/social.mjs` captures it in Chrome, without the GPU so that a run with nothing changed writes the same bytes. Run it again when the look changes. |
| `images/sheet.png`, `images/sheet-score.txt` | The README's picture of the sheet music: a 1920×1080 preview frame of the made-up phrase in `sheet-score.txt`, whose comments say how to draw it again. |
| `images/revise.png` | The README's picture of a revision being asked for: the home page at 1280×800, 1.5 pixels to one, playing the same made-up phrase with its sheet at 13.3 s, with the left hand picked from 9.6 to 14.4 s. |
| `images/tower-of-flower.webp` | The README's moving clip: four bars of the Tower of Flower video, 338 of its 60 fps frames from 63.05 s, every second one scaled to 960×540 with ffmpeg and joined with `img2webp -loop 0 -lossy -q 70 -m 6 -d 33`. |
| `test/` | Node tests of the layout, the data, the sparks, the effects' tuning, the timeline's places, the revision prompt, the background's fit, the sheet's page, cursor and place, and the thumbnail's title and colour. |

- **The manifest.** The run's directory is served at `/run/`. `/run/manifest.json` names the run's `arrangement.json` and `audio.wav`, its background picture or `null` and its `sheet.json` ([the sheet JSON](#exporting-the-sheet)) or `null`, and holds the cards' lines and the timeline's `music_start`, `title_end`, `music_end` and `end`.
- **Three modes.** With a run and no query, the page is the preview: the canvas fills the window above the player and beside an open panel, and a frame is drawn at the audio's time on every animation frame. With `?capture` only the canvas shows, at its own size, and the page draws nothing by itself; `capture.mjs` calls `window.pianoize.drawAt(t)` for frame `i` at `t = i / FPS` and screenshots it. Where `run/manifest.json` is a 404, as on GitHub Pages, it is the home page. It fetches the run's files by relative paths, so it works below a path too.
- **The sync rule.** A key lights while `on <= tMusic < off`, where `tMusic` is the video's time minus `music_start`. A note's key lights on the first frame at or after its onset, so within one frame (1/60 s) of the sound's start. The sync test measured the key lighting on the onset's frame, while the Salamander piano's attack passes −40 dBFS (0.01) about 20 ms later. The flare, the beam and the sparks start at the note-on too, and none reaches the keys' bottom 40 pixels, which the test reads.
- **Tests.** `cd viewer && npm ci && npm test` runs the Node tests. They need no browser.
- **The npm cache** is npm's default, `~/.npm`.

The Python tests are `tests/test_roll.py`, `tests/test_sheet.py`, `tests/test_video.py` and `tests/test_serve.py`. `uv run --frozen pytest -m "not video and not tsumugi"` skips the slow ones that capture in Chrome and encode; an `-m` of your own replaces the default's `not tsumugi`, so it is named again. The sync test also needs `PIANOIZE_SOUNDFONT` and FluidSynth.

### On GitHub Pages

The page is at <https://zeikar.dev/pianoize/>; `zeikar.github.io/pianoize/` redirects there. It is the project's home page: what pianoize does, the stage with an empty keyboard and the file picker on it, the player, and the steps that make an arrangement. It asks for two files, and takes a third, chosen with its button or dropped anywhere on the page:

- **The arrangement JSON**, from `pianoize export-arrangement`, which the arranging skills run beside the render. A file that isn't JSON, has another `format_version`, has no `notes` array or has a pitch off the 88 keys is refused with its error. A MIDI is refused with a pointer to `export-arrangement`.
- **Its audio**, such as the WAV `pianoize render` writes from the same MIDI. Any audio the browser plays will do; its metadata is read in a scratch element first, and audio the browser can't play is refused. It is required: the `<audio>` element is the page's clock.
- **Its sheet JSON**, optional, from `pianoize export-sheet`, which the arranging skills run for a playable arrangement: the sheet music above the notes, as in the video. A sheet of another `format_version`, without pages, or that doesn't print every note of the arrangement and no other (by hand, pitch, `on` and `off`) is refused; one picked first waits for its arrangement, and a new arrangement drops a sheet that isn't its own. A picked file can come from anyone: the pictures go through an `<img>`, which runs no script and fetches nothing; the copy measured in the page keeps only the SVG shapes Verovio draws with and their geometry, and drops every paint, style, event and link attribute.

A refused file replaces nothing, so what plays keeps playing. The error shows in the picker while a file is missing, and beside the files' names at the top once both play.

The files are read in the browser and sent nowhere. The picker lists which of the files it has, so they can come one at a time. A pick replaces the files of the kinds it holds: new audio keeps the arrangement, and a new arrangement on the same audio keeps its place. Once both are there, the page becomes the preview's: the introduction and the steps go, the stage and the player fill the window, and the focus is on Play. The files' names and "Choose other files" are at the top. A passage is picked and its prompt copied [as in the preview](#previewing). The audio's 0 s is the music's 0 s, so there are no cards and no lead-in: notes that start in the first 3 s (`fall.seconds`) are already falling at 0 s. On a phone the picker sits under the stage, since the roll is too short to hold it.

`.github/workflows/pages.yml` publishes it on a push to `main` that touches `viewer/` or the workflow, and on a manual run. The repository's Pages source is set to GitHub Actions; without that, the deploy fails. It uploads only `index.html`, `css/`, `js/` and `images/social.png`, not `tools/`, the README's `images/sheet.png`, `images/sheet-score.txt`, `images/revise.png` and `images/tower-of-flower.webp`, the tests or the npm files.

## Running the skill

The `make-video` skill, in `.agents/skills/make-video/`, turns an approved arrangement into an upload. It writes the title card, takes the song's official art for the background when the user gives no picture, asking where there is none it can use, shows the card and the picture before the render, runs `render-video` for the MP4 and its thumbnail, looks at the thumbnail, and writes `upload.md` beside them: the title and the description, with its credits and hashtags, in English, and any other language the user asks for, the tags, and the upload settings the arrangement's terms allow ([decision](decisions.md#the-viewer-and-the-video)). Its `references/upload.md` gives the file's shape. It uploads nothing; the user does.
