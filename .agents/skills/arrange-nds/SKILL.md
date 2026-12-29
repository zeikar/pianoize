---
name: arrange-nds
description: Use to write or revise a two-hand pianoize arrangement of a Nintendo DS game's song from the notes `extract-nds` read out of its ROM, a `source.mid` whose tracks are named like `t03-p018`. Examples include "arrange the song you extracted", "arrange this DS game's town theme for piano" and "take the high notes out of the DS arrangement's chorus". The default is a full arrangement for listening, made by starting from every note the game plays and taking away what is too much on a piano. Use playable mode on request and intermediate mode for an easier arrangement. Not for a recording of game music, from a link or an audio file (that is prepare-song, then arrange-transcription), for reading the ROM (extract-nds) or for the video (make-video).
---

# Arrange a Nintendo DS game's song for two hands

pianoize arranges a song for a falling-notes video (Synthesia style). This path starts from the game's own notes, `source.mid` as `extract-nds` read it: exact pitches, times and velocities, a track per instrument. Nothing has to be guessed at, so the arrangement goes the other way round from the transcription's: it begins with every note and takes away what is too much on a piano. No model's weights are involved, so the arrangement carries no model's terms; the song's own rights holder still decides what may be done with it.

**Delegate the arrangement to a separate arranger subagent.** It reads the long dump, writes the score and loops the build and the check in its own context, following the rule files its prompt names. You, the main session, gather the inputs, dispatch it, relay its report to the user and the user's answers back to it. Don't read the dump or write the score yourself: that is what keeps your context free for the user.

## Rules

- **Clean room.** The only input is the `source.mid` `extract-nds` read. Never give the arranger another arrangement of the song, a cover or a recording's transcription.

## Inputs

Ask the user for any input that is missing and stop until you have it.

- `<source>`: the song's `source.mid`, its tracks named like `t03-p018`. Where there is none, offer the `extract-nds` skill (`../extract-nds/SKILL.md`), which reads it from the user's ROM, and stop. A `source.mid` with tracks named `piano` or `electric_bass` is a transcription: hand off to `../arrange-transcription/SKILL.md`.
- `<out>`: an output directory of its own under `work/`, such as `work/<song>-piano/`.
- `<loop>`: where the loop runs, from the `loop:` line of the extraction, and how many times to play it: `from 4 bars in to 36, play it twice`, `from 4 bars in to 36, play it once`, or `none`. The line's own `played once` is about `source.mid`, not the user's choice. Once is the default. Where the song played once is shorter than about a minute, tell the user its length and ask whether to play the loop twice. The `extract-nds` skill keeps its command and output in `extract.txt` beside `source.mid`. Where that is missing, extract the song again into a new scratch directory with the meter and pickup `source.mid` has, and check that the length it prints is the same; without the ROM, ask the user, or go on with `none`.
- `<mode>`: `full`, the default, for listening: every line of the game's, less what is too much on a piano, no limits on the hands; `playable`, when the user asks for one both hands can play, at an advanced level; or `intermediate`, when the user asks for an intermediate or easier arrangement: both hands within an intermediate pianist's limits. The last two choose what to take from the game's parts instead of taking away.
- For the render at the end: FluidSynth on `PATH` and a piano SoundFont, `<sf2>`, unless `$PIANOIZE_SOUNDFONT` names one. Without either, the arranger exports anyway and gives the MIDI in place of the WAV.

## The command line

In Codex, resolve `../../..` from the directory containing this `SKILL.md` to get the plugin root. In Claude Code, use `${CLAUDE_PLUGIN_ROOT}`. Read **`../../../arranging/main-session.md`** and follow it to set the command line and dispatch the arranger with the prompt below.

## Modes

| `<mode>` | `Right hand:` | `Left hand:` |
| --- | --- | --- |
| `full`, the default | `<root>/arranging/right-hand-taking-away.md` | `<root>/arranging/left-hand-taking-away.md` |
| `playable` | `<root>/arranging/right-hand-playable.md` | `<root>/arranging/left-hand-accompaniment.md` |
| `intermediate` | `<root>/arranging/right-hand-intermediate.md` | `<root>/arranging/left-hand-intermediate.md` |

Dispatch the arranger with this prompt, its `Right hand:` and `Left hand:` lines from the mode's row:
```
Skill: arrange-nds
Workflow: <root>/arranging/workflow.md
Front end: <root>/arranging/front-end-nds.md
Right hand: <the mode's right hand above>
Left hand: <the mode's left hand above>
Command line: <the command line>
Docs: <the docs directory>
Source: '<source>'
Melody: none
Loop: <loop>
Out: '<out>'
SoundFont: '<sf2>' (or: $PIANOIZE_SOUNDFONT, or: none)
Task: arrange
```

**While it works,** the user can hear what it starts from: `pianoize render '<source>' --no-drums -o '<out>/all-notes.wav'` plays every melodic note on the piano, at the game's own loudness; add `--soundfont '<sf2>'` as the prompt does. It is the arrangement's opposite end, to compare with.

## Listening

A full arrangement is settled by ear, a passage at a time. Beside what `../../../arranging/main-session.md` has you relay, tell the user which lines were taken out whole, which were kept over the tune and which bursts were joined or kept, by time. Where the user is torn over one of them, have the arranger make the other version in a new directory, so that the two can be heard side by side. Copy the whole of `<out>` there but `arranged.*`: the arranger's script, `first-score.txt` and `removed.json` are what it changes a version with. Send the new `Out:` line with the task.

## Output files

All in `<out>`. This path adds these; the rest are under "Output files" in `../../../arranging/main-session.md`.

| file | written by | holds |
| --- | --- | --- |
| `grid.mid` | `build-grid` | the song's tempo map and meter, with its bass and chord voices: the cover of every command |
| `first-score.txt`, `first.mid` | the arranger, `build-arrangement` | in `full` mode, every melodic note of the source, where the taking away starts |
| `removed.json` | the arranger | in `full` mode, every note taken away: its bar, position, track, pitch, velocity and reason |

## Additional resources

- **`../../../arranging/main-session.md` and `../../../arranging/workflow.md`:** the two sides. Yours: the command line, the rules, the steps from dispatch to approval, and the output files. The arranger's: its rules, commands, steps, `notes.md` outline and report, and the rule files it reads beside it.
- **`../../../arranging/front-end-nds.md`:** what a game's notes are and are not, the grid, the tune, the loop and the ending.
- **`../../../arranging/right-hand-taking-away.md` and `../../../arranging/left-hand-taking-away.md`:** the full mode's method, for both hands: what goes first, how to weigh a note by its velocity and the passage's density, and what stays as it is.
- **`../../../arranging/right-hand-playable.md`, `../../../arranging/left-hand-accompaniment.md`, `../../../arranging/right-hand-intermediate.md` and `../../../arranging/left-hand-intermediate.md`:** the hands of the other two modes, as the other arranging skills use them.
- **pianoize's `agents/arranger.md` and `docs/arranging.md`:** the subagent's definition, its tools limited to the shell and the files; the score format, every command, the check's limits and the output formats.
