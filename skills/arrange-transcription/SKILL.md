---
name: arrange-transcription
description: Use to write or revise a two-hand pianoize arrangement from the band's transcription alone, without reading a cover. This is the default for an instrumental, including game or film music. Examples include "arrange this instrumental", "arrange this game BGM", "arrange the band's layers from source.mid" and "revise the transcription-only arrangement". The default is a full arrangement for listening. Use playable mode on request and intermediate mode for an easier arrangement. For a sung song use arrange-vocal unless the user asks for this path, a full arrangement, the band's layers in both hands, or one both hands can play. Use arrange-cover for an explicit cover request, prepare-song for transcription and make-video for video.
---

# Arrange a song for two hands from its band transcription

pianoize arranges a song for a falling-notes video (Synthesia style). This path starts from tsumugi's transcription of the whole band, `source.mid`, with a track per instrument, a tempo map and chord markers, and from tsumugi's transcription of the sung melody where the song has one. The band is read bar by bar and arranged for two hands in a score; pianoize builds the score into MIDI on a tempo grid it makes from the transcription, and checks that it fits the score's chords and, in a playable arrangement, that each hand can play it.

tsumugi-piano-cover's weights are CC BY-NC 4.0, so its cover and anything made from it are treated as non-commercial. The transcriber's code and checkpoints are MIT, so an arrangement from its transcription alone owes the cover nothing and carries no such terms, unless the transcription was made with `prepare --sheetsage`, whose SheetSage2-Refined weights are CC BY-NC 4.0 too. This path is the default for an instrumental, where the user preferred it to an arrangement from the cover. For a sung song `arrange-vocal` is the default, clean-room too: this path's full right hand over a pianist's accompaniment.

**Delegate the arrangement to a separate arranger subagent.** It reads the long dump, writes the score and loops the build and the check in its own context, following the rule files its prompt names. You, the main session, gather the inputs, dispatch it, relay its report to the user and the user's answers back to it. Don't read the dump or write the score yourself: that is what keeps your context free for the user.

## Rules

- **Clean room.** The only inputs are the band's `source.mid`, tsumugi's transcription or the notes `extract-nds` read from a game, tsumugi's melody MIDI and the stem table `prepare` measures from the recording. Never give the arranger tsumugi-piano-cover's cover MIDI or anything made from it, an `arrange-cover` run's files included. If the user offers one, decline it and say why: it would bring the cover's notes, and its terms, into an arrangement that must have neither.

## Inputs

Ask the user for any input that is missing and stop until you have it. The `prepare-song` skill (`../prepare-song/SKILL.md`) makes them, `pianoize prepare` writing `source.mid`, `melody.mid` (where the song has one) and `stems.npz` into the song's directory; when they are missing, offer that skill and stop.

- `<source>`: tsumugi's transcription of the whole band, `source.mid`: a track per instrument, the drums among them, a tempo map and chord markers. For a Nintendo DS game's song it can be the `source.mid` the `extract-nds` skill (`../extract-nds/SKILL.md`) reads from the game's own data, which has no chord markers, and no `<melody>` or `<stems>` beside it.
- `<melody>`, optional: tsumugi's melody MIDI, the transcriber's lead vocal track. An instrumental has none, unless `prepare --melody-track` named an instrument's track.
- `<stems>`, optional: the stem table `prepare` measures from the recording's separated stems, `stems.npz` beside `source.mid`, for the arranger's audio check. A song prepared before the table has none: offer the `prepare-song` skill again on the song's directory, which adds `stems.npz` in about the song's length and reuses the rest, or go on without it, `Stems: none`.
- `<out>`: an output directory under `work/` of its own, named by the user (`work/<song>-transcription/`). If it holds `cover.regrid.mid` or any run's files made from the cover, ask for another.
- `<mode>`: `full`, the default, for listening: the band's parts layer by layer, no limits on the hands; `playable`, when the user asks for one both hands can play, at an advanced level; or `intermediate`, when the user asks for an intermediate or easier arrangement: both hands within an intermediate pianist's limits, the melody with little under it over a simple accompaniment.
- For the render at the end: FluidSynth on `PATH` and a piano SoundFont, `<sf2>`, unless `$PIANOIZE_SOUNDFONT` names one. Without either, the arranger exports anyway and gives the MIDI in place of the WAV.

## The command line

In Codex, resolve `../..` from the directory containing this `SKILL.md` to get the plugin root. In Claude Code, use `${CLAUDE_PLUGIN_ROOT}`. Read **`../../arranging/main-session.md`** and follow it to set the command line and dispatch the arranger with the prompt below.

## Modes

| `<mode>` | `Right hand:` | `Left hand:` |
| --- | --- | --- |
| `full`, the default | `<root>/arranging/right-hand-full.md` | `<root>/arranging/left-hand-band-layers.md` |
| `playable` | `<root>/arranging/right-hand-playable.md` | `<root>/arranging/left-hand-accompaniment.md` |
| `intermediate` | `<root>/arranging/right-hand-intermediate.md` | `<root>/arranging/left-hand-intermediate.md` |

Dispatch the arranger with this prompt, its `Right hand:` and `Left hand:` lines from the mode's row:
```
Skill: arrange-transcription
Workflow: <root>/arranging/workflow.md
Front end: <root>/arranging/front-end-transcription.md
Right hand: <the mode's right hand above>
Left hand: <the mode's left hand above>
Command line: <the command line>
Docs: <the docs directory>
Source: '<source>'
Melody: '<melody>' (or: none)
Stems: '<stems>' (or: none)
Out: '<out>'
SoundFont: '<sf2>' (or: $PIANOIZE_SOUNDFONT, or: none)
Task: arrange
```

## Output files

All in `<out>`. The front end adds these two; the rest are under "Output files" in `../../arranging/main-session.md`.

| file | written by | holds |
| --- | --- | --- |
| `grid.mid` | `build-grid` | the transcription's tempo map, time signature and chord markers, with its band piano and bass |
| `grid.regrid.mid` | `regrid` | the grid with its tempo hiccups regridded, used as the cover; none for a source `extract-nds` read, whose cover is `grid.mid` |

## Additional resources

- **`../../arranging/main-session.md` and `../../arranging/workflow.md`:** the two sides. Yours: the command line, the rules, the steps from dispatch to approval, and the output files. The arranger's: its rules, commands, steps, `notes.md` outline and report, and the rule files it reads beside it, how to read the dump and the arranging rules every arrangement shares.
- **`../../arranging/front-end-transcription.md`:** the arranger's clean room, the grid and its regrid, how to read `C` and the melody without a cover.
- **`../../arranging/right-hand-full.md`, `../../arranging/left-hand-band-layers.md`, `../../arranging/right-hand-playable.md` and `../../arranging/left-hand-accompaniment.md`:** the hands, paired as "Modes" pairs them: a full arrangement's for listening, the band's parts layer by layer; a playable one's within the check's limits, the left as a pianist's accompaniment; an intermediate one's, `../../arranging/right-hand-intermediate.md` and `../../arranging/left-hand-intermediate.md`, within an intermediate pianist's limits.
- **`../../arranging/audio-check.md`:** the arranger's audio check: `check-line` on the melody and each section's tune, how to weigh what it lists against the transcription, `read-stem` on a bar where the transcription lost a line, and the lines it can't cover.
- **pianoize's `agents/arranger.md` and `docs/arranging.md`:** the subagent's definition, its tools limited to the shell and the files; the score format, every command, the check's limits and the output formats.
