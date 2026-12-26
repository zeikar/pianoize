# Front end: a game's own notes

What you arrange from when this is your front end: `source.mid` as `extract-nds` read it from a Nintendo DS game's own data. Nothing was transcribed, so there is no recording to check against, no cover and no sung melody.

## Clean room

The only input is `<source>`, and what pianoize makes from it in `<out>`. Never read another arrangement of the song, in `work/` or anywhere else, unless your task is a revision that names it. Record the input and your prompt's `Loop:` line under "Clean room" at the top of `notes.md`, right after "Dispatch".

## What the source holds

- **Its notes are the game's,** with their exact pitch, timing and velocity, so there are no strays to skip and no errors to infer around: what the shared files say about the transcription's errors doesn't apply. An instrument can still sit an octave off where its samples' pitch was unclear: where a voice seems to, leave it and name it in the report, for the user to judge.
- **A name is a track and a program,** not an instrument: `t03-p018` is what track 3 plays on program 18. A line can pass from one name to another where its track changes instrument, so follow the track number. Tell the bass, the chords and the tune by register and rhythm, and record which is which under "Grid tracks" and "Melody" in `notes.md`. Where a shared file names `piano` or `electric_bass`, read the tracks you recorded.
- **Echo is written out.** A game has no reverb, so it imitates one: the same key struck again softly a sixteenth or so later, or a second track that copies another a moment late. `extract-nds` leaves out most such tracks, not all.
- **No chord markers:** decide the chords from the bass and the voices over it.
- **Drums:** the `D` line names a hit by General MIDI's keys, which a game may not follow. Where a backbeat reads as `other`, take it for the snare.

## Grid

Step 1 of the workflow, in one command: `pianoize build-grid '<source>' -o '<out>/grid.mid' --track '<bass>' --track '<chords>'`, with the bass and one track for each voice that carries the chords ("Building the grid from a transcription" in the docs). To see the names, run it first without `--track`: its error lists them. Record the tracks under "Grid tracks" in `notes.md`. Don't regrid: the tempo map is the song's own, so every `'<cover>'` in a command stands for `'<out>/grid.mid'`.

## The dump and the tune

- **Add `--velocity` to every dump,** whatever your hands: it is how echo shows, a repeat clearly softer than the strike.
- **`C` is the attacks of the grid's tracks,** a part of the band and not a pianist's part. The `I` lines are the whole of it.
- **The tune is the `I` line that carries it,** chosen per section and recorded under "Melody" in `notes.md` with its octave. Every `V` line is empty.
- **In a playable or intermediate arrangement,** leave echo out, and where one voice is a keyboard part that leads a section, read `piano-led-sections.md` before step 3 of the workflow. A full arrangement doesn't use that file.

## The check's lists

`check-arrangement` reads one track for the chords and one for the bass: give `--piano-track` the fullest chord voice and `--bass-track` the bass. A left-hand note another voice of the source plays there is backed, though the list has it as `unbacked`: name that voice under "Harmony backing" in `notes.md`, one line for a run of bars, and change nothing.

## The loop and the ending

Most of a game's music loops. The source plays the loop once and stops where it would go back. Your prompt's `Loop:` line says where the loop runs and how many times to play it: `from 4 bars in to 36` is bars 5 to 36, and `from 2.5 bars in to 26.5` starts in the middle of bar 3 and turns in the middle of bar 27.

- **Twice:** the second pass is a plain copy, `bars A-B = C-D`: bar N of the loop comes again as bar N plus the loop's length. Where the loop turns inside a bar, that bar holds the end of one pass and the start of the next, so write it out. Change nothing in the second pass: the game plays the same notes again. The source is silent there, so the check's lists name every copied bar: say so once in `notes.md`.
- **Play it once whatever the line says,** and say why in your report, where the tempo changes to another value inside the loop, since past the grid's end the build keeps the last one, or where the loop's length is no whole number of bars, which a copy can't express.
- **The ending.** Where the last bar doesn't already close the song, as a fanfare's does, write a short one on the tonic, in a bar or two past the last, from what the song's opening or its last bars play. Name it in your report, since the game doesn't play it.
