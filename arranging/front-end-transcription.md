# Front end: the transcription alone

What you arrange from when this is your front end: tsumugi's transcription of the whole band, `source.mid`, with a track per instrument, a tempo map and chord markers, and tsumugi's transcription of the sung melody, where the song has one. pianoize builds a tempo grid from the transcription that stands in for a cover. It reads no cover, so it owes tsumugi-piano-cover's CC BY-NC 4.0 weights nothing; the transcription itself is MIT, unless it was made with `prepare --sheetsage`, whose SheetSage2-Refined weights (CC BY-NC 4.0) take its beats and melody.

## Clean room

The only inputs are the band's `source.mid`, tsumugi's transcription or a game's extract, tsumugi's melody MIDI, the stem table `prepare` measured from the recording, and what pianoize makes from them in `<out>`. Never read, dump, copy from or compare against any of these, in `<out>` or anywhere else:

- tsumugi-piano-cover's cover MIDI, or anything made from it;
- the `bars.txt`, `notes.md`, `score.txt` or `arranged.mid` of an `arrange-cover` run.

If `<out>` holds `cover.regrid.mid` or such a run's files, stop and report it: the main session asks for another directory. Record the inputs under "Clean room" at the top of `notes.md`, right after "Dispatch".

## Inputs

`<source>`, `<melody>` and `<stems>` are the paths your prompt gives; `<melody>` and `<stems>` may be none. `<stems>` is the stem table, which `check-line`, `read-stem` and `compare-repeats` read.

## Grid and regrid

Step 1 of the workflow, in two commands:

1. **Grid:** `pianoize build-grid '<source>' -o '<out>/grid.mid'`. It writes the grid that stands in for a cover: the transcription's tempo map and chord markers, with its `piano` and `electric_bass` tracks ("Building the grid from a transcription" in the docs). If it refuses a track the source lacks, its error lists the tracks the source names: choose the ones that carry the band's chords and its bass, and run it again with a `--track` for each, `pianoize build-grid '<source>' -o '<out>/grid.mid' --track '<chords>' --track '<bass>'`. Record the tracks the grid holds under "Grid tracks" in `notes.md`.
2. **Regrid:** `pianoize regrid '<out>/grid.mid' -o '<out>/grid.regrid.mid'`. It writes a copy of the grid with its tempo hiccups regridded ("Regridding" in the docs). From here on, every `'<cover>'` in a command stands for that copy, `'<out>/grid.regrid.mid'`, the cover of every command. If it prints spans (`bars 40-43: … BPM -> 5 bars at 120.00`) rather than `no tempo hiccups`, record each under "Regridded spans" in `notes.md`: the user checks each by ear.

## A source read from a game

A source whose tracks are named `t00-p039` was read by `extract-nds` from a Nintendo DS game's own data, not transcribed. The rules in this file and the ones it names hold, except:

- **Its notes are the game's,** with their exact pitch and timing, so there are no strays to skip and nothing to check against a recording. An instrument can still sit an octave off where its samples' pitch was unclear.
- **A name is a track and a program,** not an instrument: `t03-p018` is what track 3 plays on program 18. A line can pass from one name to another where its track changes instrument, so follow the track number. Tell the bass, the chords and the tune by register and rhythm, and record which is which under "Grid tracks" and "Melody" in `notes.md`.
- **Grid:** it has no `piano` or `electric_bass`, so give `build-grid` a `--track` for the bass and one for each voice that carries the chords.
- **No regrid:** its tempo map is the song's own. Skip step 2 of "Grid and regrid"; every `'<cover>'` stands for `'<out>/grid.mid'`.
- **No chord markers:** decide the chords from the bass and the voices over it.
- **The check's band lists** read one track for the chords: give `--piano-track` the fullest chord voice. A left-hand note another voice of the source plays there is backed, though the list has it as `unbacked`: name that voice under "Harmony backing" in `notes.md`, one line for a run of bars, and change nothing. `check-piano` applies only where one voice is a keyboard part that leads.
- **Drums:** the `D` line names a hit by General MIDI's keys, which a game may not follow. Where a backbeat reads as `other`, take it for the snare.
- **Most loop in the game.** The source plays the loop once and stops where it would go back. Where its last bar doesn't already close the song, as a fanfare's does, it has no ending: write a short one on the tonic in a bar or two past its last, and say so in your report. Don't write a second pass: the source is silent there, so nothing could be checked against it.

## The dump

A piano cover already has a pianistic accompaniment; a band transcription has none: a bass line, a drum kit, strummed guitars and a keyboard part, each written for its own player. So you arrange the band for piano: you decide what each hand plays from what the band plays, rather than copying any one part.

- **`C` is the attacks of the grid's tracks, the band's piano and bass.** It is what the band plays, not a pianist's part.
- **`C`'s notes and the markers come from different models of the transcriber,** so where they agree, that is two readings, not one.
- **The bass line is `electric_bass`'s `I` line:** check your chords against it.
- **Before step 3 of the workflow, where the source has a piano or keyboard track, read `piano-led-sections.md`:** it says which sections take that part in place of your hand files.
- **A bar without drums**, an intro or a breakdown, takes its accompaniment from the strums, the band piano's figure in `C`, or the bass.
- **The band piano's stabs and pushes**, from `C`: chord tones under the melody where the band piano strikes short, or ahead of the bar line, a push written as "Keep the feel" in `arranging-rules.md` says.
- **A hit** is where the crash and the instruments strike together, written as "Keep the feel" says.

## The melody

- **The melody is `V` alone**, kept to one voice as `check-arrangement --melody` keeps it: of notes sung together the highest, each ending where the next begins. Where `V` holds two voices sung together, the lead is not always the highest: "The backing vocal under the melody" in `arranging-rules.md` says which goes on `M`. Skip its strays as "Skip the strays" in `reading-the-dump.md` says.
- **Choose its octave to fit the hands**, not off a cover. The melody stays the top right-hand note and above the left hand, so a vocal that sits in the accompaniment's register goes up an octave. Choose one octave per section and record it under "Melody" in `notes.md`.
- **Without a melody** every `V` line is empty. The tune is the `I` line that carries it, chosen per section from the dump's instrument lines and recorded under "Melody" in `notes.md`, with its octave.
- **Before step 3 of the workflow, where your prompt has a `Stems:` line, read `audio-check.md`:** it checks the melody and each section's tune against the recording, and says how to weigh what it lists.
- **Where `V` is wrong or silent** while someone surely sings, check it against `vocal_harmony`'s `I` line, an instrument doubling the tune, the section's repeats and, with a stem table, the audio check. `I melody` is `V`'s own track, so it can't confirm `V`. Write what the others agree on, and record the choice.
