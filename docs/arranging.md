# Arranging

How pianoize turns an arrangement an agent writes into a two-hand MIDI. An agent, the arranging skills' arranger subagent, reads a tsumugi-piano-cover MIDI, tsumugi's melody (an instrumental has none) and, where there is one, tsumugi's transcription of the whole band, and writes a per-bar score for two hands into `work/`. A Nintendo DS game's song comes from [`extract-nds`](preparing.md#extracting-from-a-nintendo-ds-game) in the transcription's place. On every path but the cover's, the grid [`build-grid`](#building-the-grid-from-a-transcription) makes from that source stands in for the cover. pianoize builds the score into MIDI on the cover's tempo grid, the melody a little louder than the rest, and checks that it is playable, unless it is a full arrangement written for listening, and fits its own chords. The CLI never calls an LLM: the same score and cover give byte-identical MIDI. The reasons are in [docs/decisions.md](decisions.md#an-agent-writes-the-arrangement).

## Workflow

The [arranging skills](#running-the-skills) run it in these steps: each skill's main session gathers the inputs and talks to the user, and its arranger subagent runs the steps and the revisions. The commands lay out the song and check the score; the agent decides every note.

1. **Front end.** From a cover, [`regrid`](#regridding) writes a copy of it with its tempo hiccups regridded; from the transcription alone, [`build-grid`](#building-the-grid-from-a-transcription) builds the grid that stands in for a cover, and `regrid` writes a copy of that, but for a game's extract, whose grid is used as it is. Every later command takes the copy as the cover. The spans `regrid` reports are named to the user at the listening, to be checked by ear. A cover that `prepare` generated on the steady tempo grid has no hiccups, and `regrid` prints `no tempo hiccups`; it stays for covers made before the grid and for songs whose fit was not applied ([the tempo grid](preparing.md#the-tempo-grid)).
2. **Dump.** [`dump-bars`](#dumping) prints the cover's attacks and tsumugi's melody bar by bar, on the cover's sixteenth grid, and with tsumugi's transcription, the drums and the top line of each instrument in every bar, sung bars included, or, for a full arrangement or a section the piano leads, every note of each.
3. **Read.** With a melody, [`compare-repeats`](#comparing-a-melodys-repeats) lists the sung notes one repeat of a phrase has and another lacks. The agent reads the dump whole and writes its notes: the sections and their bars, which sections repeat which, a chord per bar, the melody's entries, the hits and stop-times, and with a transcription the band: its bass, its drums, a backing vocal and the parts the cover leaves out. The cover's notes and markers are evidence, not truth. On the transcription paths, [`check-line`](#checking-a-line-against-the-audio) lists where a transcribed line and the recording's stems disagree, as more evidence to weigh: the agent checks the melody and each section's tune, writes the recording's reading where it is clear and keeps the transcription where it isn't. Where a line stops mid-phrase under its track's chords, or the tracks of a hook disagree, [`read-stem`](#reading-a-stem) prints what the stem sounds in that bar.
4. **Write, section by section.** The agent writes the [score](#the-score-format) one section at a time, reusing a repeated section with a [copy](#copies-and-overrides).
5. **Build.** [`build-arrangement`](#building) turns the score into a two-hand MIDI on the cover's tempo map.
6. **Check and fix.** [`check-arrangement`](#checking) checks that the accompaniment fits the score's own chords and, where a hand file keeps a hand within the check's limits, that the hand can play it. The right- and left-hand files set its flags: `--full` under a right hand written for listening, which drops the limits on the hands, and none under one kept within them; a left hand kept within the limits under a right hand for listening gets a second run without `--full`. The agent fixes every flagged finding, after each section and at the end, until the check prints `clean`. Given tsumugi's melody, the check also lists the vocal notes the top of the right hand leaves out; the agent adds each one or records why it stays out. Given the transcription, it also lists the left-hand notes the band doesn't back, each fixed or justified in `notes.md`. From a cover with a transcription, the agent then compares the finished score with the band bar by bar: the bass under each chord, the stops and breakdowns, copies included, and the parts it took.
7. **Render and export.** `pianoize render` ([docs/rendering.md](rendering.md#rendering-a-midi-file)) turns the MIDI into a WAV, and `pianoize export-arrangement` ([docs/rendering.md](rendering.md#the-arrangement-json)) into the JSON the falling-notes viewer plays with it, on the [home page](rendering.md#on-github-pages) as well. For a playable arrangement, `pianoize export-sheet` ([docs/rendering.md](rendering.md#exporting-the-sheet)) writes its sheet music for the viewer too.
8. **Listen.** The agent cannot hear the result, so the user is the last gate. They approve it, or name places; the agent revises those bars, overriding a copied bar where the copy is the cause, and builds, checks, renders and exports again.

## Regridding

`pianoize regrid COVER.mid -o OUT.mid` writes a copy of the cover with its tempo hiccups regridded. Use the copy as `COVER.mid` for every command: `dump-bars`, `build-arrangement` and `check-arrangement`.

- **Why.** Covers made on the steady tempo grid need no regrid ([the tempo grid](preparing.md#the-tempo-grid)). Every command counts bars from the cover's tempo map, which tsumugi takes from a beat tracker. Where the tracker squeezes a few of the song's bars into fewer grid bars, or stretches them over more, the grid's bar lines fall off the song's downbeats inside the run, so the dump prints the song's downbeats mid-bar there and a score can't place those bars. After the run they fall on downbeats again, but every bar is numbered off by the bars the run lost or gained. For example, a tracker may write four grid bars at about 125, 159 and 125 bpm against 175 around them, whose seconds are five bars at 175.
- **A hiccup** is a run of the tempo map's segments that starts and ends on bar lines of the cover's grid and is at most 4 bars long; segments shorter than a bar may sit inside it. And:
  - its tempo as a whole, its grid bars over its seconds, is more than 15% off the tempo just before the run and the one just after it. Not each segment's: on the test song 161 is 8% off 175, and the run as a whole 20%;
  - those two tempos agree within 5%, so the song's tempo resumes after the run: a lasting change of tempo is no hiccup;
  - its seconds come within 10 ms of a whole number of bars at their mean tempo. On the test song they come within about 1 ms.

  Runs are tried from the left, the shortest first, and the tempo just after a hiccup is never part of the next one.
- **What changes** is the tempo map and the ticks, never a note's time. Each hiccup's tempo changes become one, at its start: the tempo that fits that whole number of bars into its seconds, rounded to whole microseconds a beat, which moves its end by far less than a tick. Every event of every track then moves to the tick nearest the time it had. So the events inside a hiccup land on its new bars, and every event after it moves by the bars it gained or lost: one bar later, for five bars found in four. The type, the resolution, the track order and every other message stay as they were.
- **Output.** It prints a line per hiccup, its grid bars and old tempos, then the bars it holds at the new tempo, or `no tempo hiccups`:

  ```
  bars 3-6: 125.00, 159.09, 125.00 BPM -> 5 bars at 175.00
  ```

  It writes the copy either way, atomically, as `build-arrangement` does.
- **Check each span by ear** before using the copy: listen to the song there and count its bars. The rule can't tell a hiccup from every tempo change. A ritardando or a metric modulation that returns to tempo, and happens to last a whole number of bars at the tempo around it, looks the same: 140 then 100 bpm between bars at 175 last exactly three bars at 175.
- **Errors.** An `-o` that is the cover, under any spelling the disk takes for it, is refused with `would overwrite an input` and exits 2. A cover it can't read, a type 2 cover, or one whose [meter](#meter) changes prints `error: …` and exits 1, writing nothing.

## The score format

A score is a UTF-8 text file (a byte order mark is allowed), `score.txt` in the skill. It is read line by line, each line stripped first, so any line may be indented. Blank lines are skipped, and so are comments, lines starting with `#`; a `#` later in a line is no comment (`F#4`).

- **The format line.** The first line that is neither blank nor a comment is `format 1`, the format's version. A score without it, or with another number, is refused: `line 1: expected 'format 1', found 'bar 1 | C'`.
- **Sections.** `== verse` starts a section, and `== chorus | pedal=none` one with a [pedal](#pedal) for its bars. The name is for the reader; the build and the check don't use it.
- **Bars.** `bar N | CHORDS` starts bar N, and `bar N | CHORDS | pedal=MODE` one with its own pedal. The [hand lines](#hand-lines) after it, up to the next bar, section or copy line, belong to it. Bars count from 1 and come in order: each new bar is the one after the last bar defined, by a `bar` line or a [copy](#copies-and-overrides) (`expected bar 5`). A bar without hand lines is a rest.

A score needs at least one bar, and the build and the check need at least one note.

### Chords

One chord fills the bar: `bar 3 | Am`. Several take a position each, in sixteenths from the bar's start and strictly ascending: `bar 3 | 0:Am 8:G/B 12:C`. Each chord holds from its position to the next, and the first also from the bar's start. A bar needs a chord; `N.C.` is no chord. Chords are split at spaces, so a symbol has none inside.

A symbol is a root, a quality, optional tensions and an optional slash bass. The qualities, on root C:

| symbol | chord | semitones above the root | tones on C |
| --- | --- | --- | --- |
| `C` | major | 0 4 7 | C E G |
| `Cm` | minor | 0 3 7 | C Eb G |
| `C7` | dominant seventh | 0 4 7 10 | C E G Bb |
| `CM7` | major seventh | 0 4 7 11 | C E G B |
| `Cm7` | minor seventh | 0 3 7 10 | C Eb G Bb |
| `CmM7` | minor major seventh | 0 3 7 11 | C Eb G B |
| `Cm6` | minor sixth | 0 3 7 9 | C Eb G A |
| `C6` | sixth | 0 4 7 9 | C E G A |
| `Cdim7` | diminished seventh | 0 3 6 9 | C Eb Gb A |
| `Cm7b5` | half-diminished seventh | 0 3 6 10 | C Eb Gb Bb |
| `Csus4` | suspended fourth | 0 5 7 | C F G |
| `C7sus4` | seventh, suspended fourth | 0 5 7 10 | C F G Bb |
| `Cadd9` | added ninth | 0 2 4 7 | C D E G |
| `CM9` | major ninth | 0 2 4 7 11 | C D E G B |
| `Caug` | augmented | 0 4 8 | C E G# |

- **The root** is a letter `A` to `G` with an optional `#` or `b`: `F#m`, `Bb7`, `Ebsus4`. Qualities are case-sensitive: `M7` is the major seventh, `m7` the minor.
- **Tensions** follow the quality in parentheses, separated by commas: `9`, `b9`, `11`, `#11`, `13` and `b13`, 2, 1, 5, 6, 9 and 8 semitones above the root. `C7(9,13)`, `Am7(11)`, `C(b13)`.
- **A slash bass** comes last: `G/B`, `Bbadd9/D`, `Am7(9)/G`.
- **The tones the check accepts** under a chord are its quality's, its tensions and its slash bass. Nothing is checked under `N.C.`.

Any other symbol is refused. An unknown quality's error lists the valid ones: `bar 2: bad chord 'Cmaj7' (qualities: '', m, 7, M7, m7, mM7, m6, 6, dim7, m7b5, sus4, 7sus4, add9, M9, aug)`.

### Pedal

A section's `pedal=` is the default for its bars, and a bar's own `pedal=` sets that bar alone. A section without one keeps the previous section's, and a score starts at `chord`.

| mode | the pedal |
| --- | --- |
| `chord` | lifts at each chord of the bar and goes down again |
| `none` | lifts at the bar's start and stays up through the bar |
| `hold` | doesn't lift in the bar, not even at a chord change inside it: stays down, or up, as the bar before left it |
| a list, `0,x6,8` | lifts at each position and goes down again, except at a position written with `x`, where it only lifts |

A `!` at the end of any mode but `none` (`chord!`, `hold!`, `0,x8!`) turns off the build's own lifts in that bar, [the re-press](#building), so notes a semitone apart ring together there; the bar's own lifts stay. The pedal still comes up at the build's end, one beat after the last note-off.

The pedal goes down again 1/16 beat after its lift (see [Building](#building)). List positions are sixteenths, strictly ascending. A bar that doesn't lift at its start keeps the pedal as the bar before left it: after `pedal=0,x8`, a bar with `pedal=4` stays up until 4. `hold` is the way to ask for no lift at all, so a harmony held across a bar line rings through it; a score's first bar starts with the pedal up, so `hold` there leaves it up.

### Hand lines

After a bar line come up to three hand lines, one per role, each at most once a bar:

| role | hand | plays |
| --- | --- | --- |
| `M` | right | the melody |
| `R` | right | the right hand's other notes, under the melody |
| `L` | left | the left hand |

A line is its role and its tokens, separated by spaces: `M 0:E5:4 4:D5~:2 6.5:C5:1.5`. A token is `pos:notes:dur`:

- **`pos`** is where the notes start, in sixteenths from the bar's start: `0` is the downbeat and `4` the second beat in 4/4. A decimal places a note between sixteenths: `6.5` is a thirty-second after `6`. It runs from 0 up to, not including, the bar's length.
- **`notes`** is a note name, or several joined by `+` and struck together: `G4+C5`. A name is a letter, an optional `#` or `b`, and an octave digit. `C4` is middle C (MIDI 60) and `B3` the key below it; `Bb3` and `A#3` are the same key. A trailing `~` marks a passing tone, a note off the chord on purpose: `D5~`, `E4+F4~`. A trailing `^`, after any `~`, marks a note over the melody on purpose, on `R` or `L` only: `G5^`, `D5~^`.
- **`dur`** is how long the notes sound, in sixteenths, more than zero: `4` is a beat in 4/4 and `1.5` a dotted sixteenth. A duration may run past the bar line: `0:A4:20` in a 4/4 bar sounds on into the next bar.

A position or a duration is digits with an optional decimal point, which a digit must follow: `4`, `6.5` and `.5` are read, while `5.`, a sign and an exponent are refused. A sixteenth is a quarter of the cover's ticks per beat, and each position and duration lands on the nearest tick; a duration that rounds to no tick is refused.

`M` plays one note at a time. The check flags an `M` note below any right-hand note sounding while it is held, at its onset or at a later attack, a second `M` note included, so an octave doubling of the melody goes under it on `R`. `R` striking the melody's own pitch at the melody's tick strikes one key twice, which the check flags too. `~` matters only on `R` and `L`: the melody is never checked against the chord. A note marked `^` is left out of the top the melody is checked against, so a figure can sound over the tune where the arranger means it to; an `M` note under an unmarked note is still flagged, and `^` on `M` is refused.

### Copies and overrides

`bars A-B = C-D` defines bars A to B as a copy of bars C to D: each copied bar takes its source's chords, pedal setting and every hand line, moved by A − C bars. A is the next bar to define, the two ranges are as long (`bars 9-9 = 1-1` copies one bar), and the source is defined before A. The copy takes its source as it stands at the copy line, and a copied range can be copied again. The copied bars belong to the section the copy line is in, but keep their source's pedal.

A `bar N` line for a bar a copy defined overrides it. Written anywhere after the copy, it replaces the copied bar whole: chords, pedal and hand lines, so it carries every hand line the bar needs. It keeps the copied bar's section and pedal unless it sets `pedal=` itself. An override changes its bar only: a copy already taken from that bar keeps the bar as it was copied, and a copy written after the override copies the override. Each copied bar can be overridden once; a second `bar N`, or one for a bar no copy defined, is refused (`bar 4 is defined twice`).

### Meter

The score has no meter of its own. The build, the check and the dump take it from the cover's `time_signature`: a bar holds 16 sixteenths in 4/4, and 12 in 3/4 and in 6/8. Positions count sixteenths in every meter. A cover without a time signature is 4/4, the MIDI default, which also holds before a first signature written after tick 0. A signature with the same bar length as the first, 8/8 or 2/2 after 4/4, 6/8 after 3/4, is no change of meter, and the first signature stands. A cover whose meter changes otherwise is refused, naming the tick: `the cover changes meter at tick 92160, 4/4 to 3/4; the score format needs one meter`. So is a cover whose ticks per beat don't divide by 4, or whose bar doesn't hold a whole number of sixteenths.

### Errors

Reading stops at the first error, which names where it is: the bar and the token (`bar 3: token '4:H4:2': bad note 'H4'`), the copy (`bars 9-12: source 1-5 has a different length`), or the line outside any bar (`line 2: M line outside a bar`).

### Example

A made-up phrase, two bars written out, then repeated with a new ending:

```
format 1
# A made-up phrase: two bars, then the same two with a new ending.
== verse | pedal=chord
bar 1 | F
  M 0:A4:4 4:C5:4 8:A4:4 12:G4:4
  R 0:C4+F4:8 8:C4+F4:4
  L 0:F2:12 12:E2~:4
bar 2 | 0:Dm7 8:Bb | pedal=0,x6,8
  M 0:F4:6 8:D5:8
  R 0:A3+C4:6 8:F4:8
  L 0:D2:6 8:Bb1:8
bars 3-4 = 1-2
bar 4 | 0:C7sus4 8:C7 | pedal=chord
  M 0:G4:8 8:E4:8
  R 0:Bb3+C4:8 8:Bb3+C4:8
  L 0:C2+C3:16
```

- Bar 1's bass steps down through `E2~`, a passing tone, to bar 2's D.
- Bar 2 changes chord at its middle and stops short: the notes end at 6 and the pedal lifts there without going down (`x6`), so the bar is silent until the chord at 8.
- Bars 3 and 4 copy bars 1 and 2. Bar 4 is then overridden with a new ending. Its `pedal=chord` replaces the list it would otherwise keep from bar 2.

On a 4/4 cover, `check-arrangement` prints `clean` for it.

## Building

`pianoize build-arrangement SCORE.txt --cover COVER.mid -o OUT.mid` reads the score on the cover's meter and writes it as a type 1 MIDI at the cover's resolution. It prints the notes per hand, the pedal presses and the length, here for the example on a 120 bpm cover:

```
notes: 27 right hand, 8 left hand
pedal presses: 8
length: 8.5 s
```

- **Tracks.** Track 0, `Right Hand`, plays `M` and `R` on channel 0; track 1, `Left Hand`, plays `L` on channel 1. Each starts with its name and program 0, the acoustic grand piano. Track 0 also carries the cover's meter as a `time_signature` and the cover's tempo changes up to the build's end (120 bpm before the cover's first tempo). So the MIDI shares the cover's ticks and tempo map, and bar N of the score sounds where bar N of the cover does.
- **Ticks.** A token at `pos` in bar N starts `pos` sixteenths after the start of bar N and ends `dur` sixteenths later, each rounded to the nearest tick.
- **Velocity.** Every note-on of `M` has velocity 94, every other note-on 86, and every note-off 0. pianoize writes no other dynamics, by the user's choice ([decision](decisions.md#playable-arrangements)). Loudness is the render's `--gain`.
- **Restrikes.** A pitch struck again in the same hand while its earlier note still sounds cuts that note short, so a falling-notes view draws two notes: it ends 1/32 beat before the new strike, but lasts at least 1/16 beat where the new strike leaves room, and never ends later than written. Two strikes of one pitch in one hand at one tick can't be told apart: the first is cut to 1/16 beat, and the check flags them. The other hand's notes are never cut.
- **The tail.** The build ends one beat after the last note-off. The notes that end last ring on until 1/8 beat before that end, so the arrangement doesn't stop dead. Both tracks end there.
- **The pedal.** The sustain pedal (CC 64, 127 down and 0 up) follows each bar's [pedal mode](#pedal): a lift at each chord, at the bar's start, at each listed position or nowhere in a held bar, and a press 1/16 beat after each lift that goes down again. Both tracks carry the same pedal, each on its own channel, since sustain is per channel. A pedal still down at the end comes up at the build's end.
- **The re-press.** Where an attack would ring a semitone or a minor ninth against a note the pedal is holding, one released since the pedal went down, the pedal lifts at that attack and goes down again 1/16 beat later, except in a bar whose [pedal mode](#pedal) ends in `!`. A note whose key is still down doesn't count: a lift wouldn't stop it.
- **One tick, in order.** At one tick a lift comes first, then note-offs, a press and note-ons. A pitch released and struck at one tick sounds again, and a press doesn't catch the notes released at its tick.
- **Writing.** The file is written through a temporary file beside it that replaces it atomically, so a failed run leaves an existing `OUT.mid` as it was. The same score and cover give byte-identical output.
- **Errors.** An `-o` that is the score or the cover, under any spelling the disk takes for it, is refused with `would overwrite an input` and exits 2. A malformed score fails on its first [error](#errors), naming the bar and the token (`error: SCORE.txt: bar 3: token '4:H4:2': bad note 'H4'`), and exits 1, writing nothing. So do a score without notes (`the score has no notes`), a score not in UTF-8, and a cover the score can't be placed on: a type 2 file, whose tracks share no timeline, or a cover whose [meter](#meter) changes.

## Checking

`pianoize check-arrangement SCORE.txt --cover COVER.mid [--melody MELODY.mid] [--source SOURCE.mid [--piano-track NAME] [--bass-track NAME]] [--full | --level LEVEL]` checks the notes the build plays: the score read on the cover's meter, with restrikes cut as the build cuts them. It writes no file. The pedal and the tail are left out, so a note lasts from its onset to its end as written. Jumps are timed in seconds on the cover's tempo map. The limits in the table are for an advanced player, the default level, `--level advanced`; `--level intermediate` tightens them for an intermediate one, about ABRSM grade 3 to 5 ([decision](decisions.md#playable-arrangements)).

With `--full`, for a full arrangement, written for listening rather than playing, the limits on the hands are dropped: no `N held`, `span`, `jump` or `crossing` finding. A pitch struck twice in one hand and the `harmony` rule are checked as always. Since the hands may now cross, two rules reach over both:
- `notes` also flags a key struck while both hands hold it, `C4 in both hands`, on `LH`;
- `melody` flags an `M` note under the highest note not marked `^` held in either hand, not only in the right.

With `--level intermediate`, for an intermediate arrangement, the hands are held to tighter limits: `notes` flags more than 4 keys held in one hand; `span` flags more than 12 semitones, an octave, and lists 11 and 12; `jump` flags a shift of 12 semitones or more in under 0.25 s, 17 or more in under 0.5 s, or more than 24 at any speed. It also checks `repeat`, which no other level or mode checks. `crossing`, `melody`, `harmony` and a pitch struck twice are checked as at the advanced level. Each level's limits sit inside the one above, so a score clean at the intermediate level is clean at the advanced one. A full arrangement has no level: `--full` with `--level` is a usage error, and so is a level the check doesn't know.

A hand's attack is a tick where it strikes a note. A note is held at an attack when it was struck at or before it and is not yet released; a note released at that tick is not held. A key is a pitch, however many notes sound on it.

| rule | flagged | detail |
| --- | --- | --- |
| `notes` | at an attack of one hand, more than 7 keys held in it; or one pitch struck twice in one hand at one tick, such as an `M` note doubled on `R` | `8 held: C4 D4 E4 F4 G4 A4 B4 C5`, `C5 struck twice` |
| `span` | at an attack of one hand, its held keys spanning more than 19 semitones, a perfect twelfth. 17 to 19, wider than a major tenth, is listed, not flagged | `20 semitones, C3 to G#4` |
| `jump` | the centre of a hand's attack, halfway between its lowest and highest struck notes, moving from the hand's previous attack by 19 semitones or more in under 0.2 s, by 26 or more in under 0.36 s, or by more than 36 at any speed | `19 semitones in 100 ms` |
| `repeat` | with `--level intermediate` only: one key struck again in one hand less than 0.15 s after its previous attack in that hand | `C3 again in 125 ms` |
| `crossing` | at any attack, the left hand's highest held note at or above the right hand's lowest | `top C4 at or above RH bottom C4` |
| `melody` | an `M` note below the highest right-hand note not marked `^` held at any attack while it sounds, another `M` note included | `E4 under G4` |
| `harmony` | an `R` or `L` note not marked `~` whose pitch class is not among its [chord](#chords)'s tones at its onset. `M` notes are never checked, and nothing under `N.C.` | `L F3 over C` |

The report groups the findings by rule, in the table's order, each group headed `rule: N (K flagged)` and its findings by time, then hand:

```
span: 1 (0 flagged)
  bar 1 pos 0  LH  span  19 semitones, C3 to G4 (listed, not flagged)
melody: 1 (1 flagged)
  bar 2 pos 4.5  RH  melody  E5 under G5
harmony: 1 (1 flagged)
  bar 2 pos 0  LH  harmony  L F3 over C
problems: 2
```

A finding's line gives the bar and position of its attack, the hand (`RH` or `LH`), the rule and the detail, two spaces apart. A span listed but not flagged ends `(listed, not flagged)`. Pitches are spelled with sharps. The report's last line is `problems: K`, counting the flagged findings, or `clean` when none is flagged, so listed spans can still print above `clean`. With `--melody`, [the vocal notes left out](#the-melody-the-right-hand-leaves-out) follow it, and with `--source`, after them, [the left-hand notes the band doesn't back](#the-left-hand-against-the-band).

The command exits 1 while any finding is flagged, and 0 otherwise. A score or cover it can't read prints `error: …` and exits 1, as `build-arrangement` does, and so does a type 2 melody or source; a missing file or a bad option exits 2.

### The melody the right hand leaves out

With `--melody`, tsumugi's melody, a list follows the report: each vocal note the top of the right hand doesn't play.

- **The vocal notes** are the melody's, kept to one voice: of notes starting within 30 ms of each other the highest stays, and each ends at the next one's onset. A note shorter than 80 ms after that is a sliver of the transcription and is never listed.
- **A vocal note is played** when a top right-hand note of its pitch class in any octave starts within 70 ms of it, either side, timed in seconds on the cover's tempo map. A top note is the highest note the right hand holds at one of its attacks, struck at that attack, `M` or `R`, leaving out the notes marked `^`, over the melody on purpose. The melody is carried on top, so an inner voice under it plays no vocal note, nor does a top note struck earlier and still held; the left hand never does. An octave up counts, as the cover often plays the melody there.
- **Each line** is `bar N pos P  melody missing  E5 (D)`. The note is placed as the dump places the melody, by its seconds on the cover's tempo map with each end rounded to the nearest half-sixteenth, so it reads at the bar and position of its `V` entry, and `D` is its duration in sixteenths after the voice is kept to one. A last line counts them, `melody missing: K`, `melody missing: 0` when the right hand plays them all:

  ```
  clean
  bar 12 pos 4.5  melody missing  E5 (2)
  melody missing: 1
  ```

- **The list is never flagged**: it leaves the exit code and the `problems: K` or `clean` line as they were. Each listed note is added to the right hand, or its omission is a choice to record: a stray of the transcription, a run too fast to read as it falls.

### The left hand against the band

With `--source`, tsumugi's transcription, a list follows the report, after `--melody`'s: each left-hand note the band's sustained parts don't back, and each that rubs against the band's piano.

- **The band** is two tracks of the source and its markers. The band piano is the track `--piano-track` names, `piano` by default, and the bass the one `--bass-track` names, `electric_bass` by default, the tracks [`build-grid`](#building-the-grid-from-a-transcription) copies. tsumugi writes a track only for an instrument it hears, so a default that no track has reads none, and a band without a piano or a bass is checked against the parts it has. An empty name, `--bass-track ''`, reads none too. Each note and marker is placed by its seconds on the cover's tempo map, each end rounded to the nearest half-sixteenth, as the dump places the source everywhere but a triplet: a note the dump's `I` line prints at `9.333` is at `9.5` here.
- **Held.** A band-piano or bass note is held at a left-hand attack when its rounded onset is at or before the attack's rounded tick, its rounded end after it, and it lasts at least an eighth, four half-sixteenths, so a sixteenth run or a sliver never backs. A note released at the attack is not held.
- **The home register.** Only the bass's notes at or below B2, MIDI 47, back: an octave and a fifth above the open E string's E1 (28 + 19), the range a standard-tuned bass's roots sit in. A bass note at C3 or above is a fill or a line.
- **The marker in force** is the source's last marker at or before the attack, by its rounded tick. Its text is tsumugi's chord guess, `ROOT[:QUALITY][/BASS]`, or `N` for none, the root and the slash bass spelled with `#` or `b` as tsumugi respells them for the key: `Bb:m7/D`, `Gb`. The qualities are tsumugi's: `5`, the major, written as the root alone (`A#`), `-5`, `m`, `dim`, `aug`, `sus2`, `sus4`, `6`, `7`, `M7`, `m6`, `m7`, `mM7`, `7-5`, `m7-5`, `aug7`, `augM7`, `7sus4`, `dim7`, `add9`, `madd9`, `69` and `m69`; `-5` and `7-5` are the major triad and the dominant seventh with a flat fifth, and `m7-5` the half-diminished seventh. Tensions follow in parentheses, separated by commas: `9`, `b9`, `#9`, `11`, `#11`, `13` and `b13` (`Eb:7(b9)`). A quality or a tension outside these backs the root and the slash bass alone; `N`, or a text that is no chord, backs nothing.
- **Backed.** A left-hand note is backed when its pitch class is among the held band-piano notes', the held home-register bass notes' or the marker's.
- **The notes checked for backing** are, at each left-hand attack, each struck note not marked `~`, and one marked `~` only when it is the lowest left-hand note sounding there: no left-hand note struck at the attack, or earlier and still held, sits below it. An invented walk-up marked `~` is still a bass the band doesn't play; a `~` neighbour inside a dyad over a held root is not.
- **A semitone** is a struck left-hand note, `~` or not, with a held band-piano note exactly 1 or 13 semitones above or below it: a minor second or a minor ninth, which rub, as the build's [re-press](#building) counts them. A major seventh, or a semitone two octaves or more away, is the band's own colour, not a rub.
- **Each line** is one of two:
  - `bar N pos P  LH  unbacked  NOTE  bass …  piano …  marker …`, for a note checked for backing and not backed, giving the held home-register bass notes and the held band-piano notes, each by pitch, `-` for none, and the marker's text, `-` for none;
  - `bar N pos P  LH  semitone  NOTE against piano …`, naming the held band-piano notes a minor second or ninth from it.

  The place is the attack's, as the report gives it, and pitches are spelled with sharps. The lines run by time, `unbacked` before `semitone`, then by pitch. A last line counts both, `harmony backing: 0 unbacked, 0 semitone` when nothing is listed. A made-up example, a left hand striking `A#1+E3~+G3` where the bass holds A#1, the band piano D4 and F4, and the marker is `A#:m7`: the bass backs A#1, and E3~ sits over it, so only its semitone is listed.

  ```
  clean
  bar 12 pos 4  LH  unbacked  G3  bass A#1  piano D4 F4  marker A#:m7
  bar 12 pos 4  LH  semitone  E3 against piano F4
  harmony backing: 1 unbacked, 1 semitone
  ```

- **The list is never flagged**: it leaves the exit code and the `problems: K` or `clean` line as they were. The transcription and its markers are evidence, not the answer key, so each listed note is changed to one the band backs, or kept with its reason recorded: a line the band plays that its transcription misses, a voice the arrangement adds on purpose.
- **Errors.** A track name passed that no track of the source has prints `error: SOURCE.mid: no track named 'strings'; tracks named: …`, listing the tracks the source names, and exits 1 before the report. A type 2 source fails as a type 2 melody does.

### Copies against the band

With `--source`, a second list follows the backing's: each bar a `bars A-B = C-D` line copied, and no `bar N` block overrode, whose band plays much more or much less than in the bar it was copied from. A copy takes its source bar's texture, so where the band joins, stops or thickens in the repeat, the copy no longer follows it.

- **The parts** are the source's named tracks but the voices (`melody`, `vocal_harmony` and `choir`), each name one part, and the drums, every strike on the drum channel, as one part.
- **Attacks.** A part's attacks in a bar are the distinct half-sixteenths its notes start on, each placed by its seconds on the cover's tempo map, as [the backing](#the-left-hand-against-the-band) places them: a strummed chord is one attack.
- **A part differs** when, in one of the two bars, it has at least 4 attacks and at least 3 times as many as in the other: a part that enters or stops, or a bass going from held notes to eighths. A transcribed part, the band piano most often, varies up to about twice its count from one repeat to the next, which is no change of texture. The constants are named in `src/pianoize/copies.py`. None can be changed per song.
- **Each line** is `bar N  copy of S  PART A/B …`: the copied bar, the written bar whose notes it carries, which for a copy of a copy is not the range on the `bars` line, and each part that differs with its attacks in the copy, `A`, and in its source bar, `B`, in the source's track order, the drums last. A last line counts them against every copied bar, `copies against the band: K of C differ`; a score that copies no bar prints neither:

  ```
  bar 72  copy of 22  distorted_guitar 11/0  electric_bass 8/0  drums 4/0
  copies against the band: 1 of 34 differ
  ```

- **The list is never flagged**, as the backing's isn't. Each listed bar is overridden to follow its band, or kept with its reason recorded: a part the transcription heard in one repeat and lost in the other.

## Checking a line against the audio

`pianoize check-line LINE.mid --cover COVER.mid --stems STEMS.npz [--track NAME] [--stem STEM] [--bars A-B]` compares a line of notes with the stem table `prepare` measured from the recording's separated stems (`stems.npz`), and lists the notes the audio doesn't support and the stretches it sounds with no note. It writes no file. The table is evidence like the transcription, with errors of its own: the list is for the arranger to weigh, never flagged.

- **The line** is `--track NAME` of `LINE.mid`, or without it the file's one track with notes; every track of that name is read as one line. `LINE.mid` is tsumugi's melody, whose one track is read, or its transcription, a track per instrument. The cover gives the meter and the tempo map that place the report on bars, as [`check-arrangement`](#checking) takes them.
- **The stem** is `--stem`, else the one the track's name reads against: tsumugi's instrument classes by stem, `melody`, `vocal_harmony` and `choir` on `vocals`, `piano` and `electric_piano` on `piano`, the guitars on `guitar`, strings, brass, organ and the synths on `other`. A class listed under `guitar` or `piano` and under `other` reads against the named stem; one listed under `drums` and `other` reads `drums`, which the table doesn't measure, so its track is refused unless `--stem` names a stem. The table measures `vocals`, `guitar`, `other` and `piano`.
- **The rules.** No threshold is an absolute level: each is read against the stem's own loud level, the 95th percentile of its frame levels among the frames within 40 dB of its loudest, or against the line's own notes.
  - A frame sounds when its reading is within 30 dB of the loud level. On the vocals a frame's reading is its pitch and level; on the other stems, for a note at pitch p, it is the loudest semitone from an octave under p to an octave over it, the lead, and its level.
  - A note of 80 ms or more inside the table's time and pitches is read; a note's frames are those centred in it. On the other stems only the track's top line of those is read: a note that higher ones sound over in more than half its frames is not read and not counted, since the lead reads one line, and a chord's inner notes and a held pad's lower notes sit under it. On the vocals the line is first made one voice, as `check-arrangement --melody` reads it: of notes starting within 30 ms of each other the highest stays, and each note ends where the next begins, so a tail over the next note's attack is not judged against it. A note's length, as read and as printed, is its length as that voice.
  - `silent`: fewer than 30% of the note's frames sound.
  - Else the note is judged frame by frame, never by a median. A sounding vocals frame agrees when its pitch is within 0.7 semitone of the note; a sounding frame of another stem carries the note when the note's own semitone is within 10 dB of the lead. The note is supported when at least half its sounding frames agree or carry it.
  - Else the audio's reading is the commonest pitch, or lead, among the sounding frames that don't, a tie going lower: `octave` when it is the note an octave either side, else `pitch`.
  - `untranscribed`: a stretch of one pitch over the sounding frames no note covers, of the line, read or not, or of another track of the file that reads against the same stem, so a stretch is something no track of the stem has (on the other stems, the lead between the lowest and highest note read). Two runs of a pitch under 50 ms apart are one. A run has an onset where a frame's level is 6 dB or more over the level 50 ms earlier, and each onset in a run starts a stretch of its own, to the next onset or the run's end, so a quiet lead-in and the pickup after it are two stretches, the pickup printed at its rise; a run that only fades, a held note's tail, has none. A stretch is listed when it lasts 100 ms or more; when it is no slide, ending within 50 ms of the start of the next note of any track of the stem within a tone of it with its loudest frame in its last 50 ms; and when its mean level is not under every one of the line's four notes read before it and four after.
  - The constants are named in `src/pianoize/stems.py`. None can be changed per song.
- **The report** is a line per item by time, placed on the half grid as the dump places a `V` note (a triplet note `C` or `I` prints at `9.333` is listed at `9.5`): `bar N pos P  m:ss.ss  KIND  PITCH (LENGTH)  DETAIL`, the length in sixteenths. A note's detail is `audio READING SHARE`, the share of its frames that give the reading, or for `silent` that sound, the reading then `-`. A stretch's is its mean level against the median of the notes around it, `-7 dB`. A made-up example:

  ```
  bar 12 pos 4.5  0:23.41  pitch  E5 (2)  audio D5 90%
  bar 12 pos 8  0:23.90  octave  E5 (1)  audio E4 75%
  bar 13 pos 0  0:24.80  silent  G5 (4)  audio - 10%
  bar 20 pos 6  0:40.11  untranscribed  A4 (2.5)  -7 dB
  audio check: vocals, 3 of 361 notes unsupported, 1 untranscribed
  ```

  The last line counts the notes unsupported of the notes read, and the stretches. With `--bars A-B` only the notes whose printed bar is in A to B and the stretches rising there are listed and counted.
- **The list is never flagged**: the exit code is 0 whatever is listed. Expect errors of the table: the tracker's octave slips, a backing voice, reverb, another instrument of the same stem, a swell without an attack, which is never listed, and a legato pickup a tone from the next note of any track of the stem, read as a slide. Each item is a place to listen to, then to change the note or to keep it with its reason recorded.
- **Limits.** A sung note under A2 or over C6 and an instrument note outside C2 to B7 are not read and not counted. A short different pitch at the end of a held note isn't listed: most of the note's frames agree, so it is supported, and the note covers the stretch, so it is no `untranscribed` one; a line that turns just before its next note can be missed. On the instruments' stems only a track's top line is read, so a tune under another part of the same track isn't checked. A note the line misses where another track of the file that reads against the same stem has a note isn't listed, so a melody read from the transcription with `--track melody` lists no stretch `vocal_harmony` covers. A line on the bass or the drums, or on a track with no stem, can't be checked: the bass and the drums are separated but not measured, and `--stem` names only the four the table holds.
- **Errors.** A table that is no npz file, is damaged, is another version or lacks an array prints `error: STEMS.npz: …`; a file without exactly one track with notes and no `--track`, a `--track` the file lacks, a track name with no stem, or a stem outside the table or not measured prints `error: LINE.mid: …`, the last two naming `--stem` and the table's stems; a type 2 file, or a cover whose meter can't be read, prints `error: …` too. All exit 1 before the report. A missing file or a bad option exits 2.

### Reading a stem

`pianoize read-stem STEMS.npz --cover COVER.mid --stem STEM --bars A-B` prints what one stem of the table sounds in bars A to B, sixteenth by sixteenth, with no transcription beside it. `check-line` lists a sound only where no track of the stem has a note, so a phrase the transcription lost under a strummed chord or a pad is never listed; this is the table's own reading of such a bar. It writes no file.

- **The stem** is one the table holds: `vocals`, `guitar`, `other` or `piano`, or `guitar-centre`, a lead guitar without the rhythm guitars doubled left and right ([the stem table](preparing.md#the-stem-table)). The cover gives the meter and the tempo map, as `check-line` takes them. `--bars` is required: the command is for the few bars in doubt or a solo, not for a song. A bar past the table's end prints its header and no reading, as a silent one does.
- **The readings.** A sixteenth's frames are those centred in it.
  - On `guitar`, `other` and `piano`, each semitone's level is its mean over them. The sixteenth sounds when the loudest is within 30 dB of the stem's loud level. Its readings are the peaks, a semitone louder than the one under it and no quieter than the one over it, within 10 dB of the loudest: the three loudest, loudest first, a tie going lower.
  - On `vocals` and `guitar-centre` it sounds when half its frames or more do, and its one reading is their commonest pitch, a tie going lower, its level the mean of the frames at that pitch.
  - A reading's level is in dB against the stem's loud level, the one `check-line` reads against.
- **The output** is two lines a bar, headed as the dump heads one: `=== bar N  m:ss.ss`, then the stem's name and each sixteenth that sounds, `POSITION:PITCH(LEVEL)`, its readings comma-separated. A made-up example:

  ```
  === bar 40  1:18.00
  guitar  0:E5(-2),B4(-6)  1:E5(-3)  4:D5(-2),A4(-9),F#4(-11)  6:E5(-4)
  ```

- **It is evidence, not the answer key.** An instrument's overtones can outweigh its note, a distorted or bright one's most of all, so a reading can sit an octave or two over what is played: its pitch name is firmer than its octave. A stem holds every instrument the splitter put there, and the three readings are whichever are loudest, a chord's tones among them.
- **Errors.** A table it can't read and a stem the table doesn't hold, `guitar-centre` in one made before 0.29.0 among them, print `error: STEMS.npz: …`, the stem's as `check-line` words it or, for the centre, saying how to add it, and a type 2 cover or one whose meter can't be read `error: COVER.mid: …`; each exits 1. A `--bars` that is not `A-B` is a usage error, exit 2.

## Comparing a melody's repeats

`pianoize compare-repeats MELODY.mid --cover COVER.mid [--stems STEMS.npz]` lists the sung notes one repeat of a phrase has and another lacks. tsumugi can merge a syllable sung again on its pitch into one held note, or lose a passing note, in one repeat and not in the next; `check-line` can't see the first, since a pitch reading of two such syllables and of one long note is the same. It writes no file, and it compares phrases wherever they come back, a tag after a chorus too, not the sections an agent names.

- **The melody** is kept to one voice and to notes of 80 ms or more, as [`check-arrangement --melody`](#the-melody-the-right-hand-leaves-out) reads it, and placed as the dump places it, to the nearest half-sixteenth.
- **A repeat.** The melody is laid over itself 1, 2, 3, … whole bars later. Two notes match when their pitch is the same and they start within a sixteenth and a half of each other, the nearest first, each note once. Along the bars a matched pair counts 2 and a note without one takes 1 away: a stretch that repeats is the best run of that sum, ended once the sum falls 6 below its best or to nothing, and cut each time it reaches the distance, since a phrase sung over and over lies on itself. It needs four matched pairs, and five notes in six matched: under that the two are two lines. Where two stretches compare overlapping bars with overlapping bars, the one with the higher sum stays. Each is then widened at both ends to the farthest matched pair of the phrase it stops in, at most a bar, where a phrase ends at a rest of a quarter or more on both sides, so that a note lost among a phrase's last ones is compared too.
- **A listed note** is one a repeat has no match for, by what the repeat has there:
  - a note of its pitch held through half of it or more, matched itself: a syllable that may have been merged. It is listed, whatever the recording sounds;
  - another pitch held through, another pitch struck, or a rest: with a stem table, listed only where the vocals sound the note's pitch there: as their main pitch up to the next onset, or reached late. Reached late is one unbroken run of half a sixteenth or more up to the next onset, or, where the vocals sound no main pitch there, up to a sixteenth and a half past where the note would end; the run doesn't start with that window, and its frames are more than 0.7 of a semitone from every pitch the transcription has there or up to a sixteenth and a half later. A singer often reaches a note, a dip say, a sixteenth late, so that it isn't the main pitch, and may hold it past the next onset; where another pitch is sung through the note's place, a run past the next onset is that onset's note. A run from the window's first frame may be the note before ringing on, vibrato on a transcribed pitch touches the next semitone in short or scattered frames, and a later note may be sung early. So a dip sung within 0.7 of a semitone of the pitch the transcription has there isn't found. Without a table a pitch struck there is taken for another line and not listed, and the other two are listed;
  - a note of its pitch struck earlier or later, without a match: the same note, not listed.
- **The output** names the bars compared, then per listed note a line for each repeat that has it and, indented, one for each that doesn't: the place, the time, and what the transcription has there, `-` for a rest. With a table each ends with what the vocals sound there, their main pitch, as [`read-stem`](#reading-a-stem) reads them, and a repeat's line where they reach the listed pitch only late adds it: `audio C4, E4 late`. The last line counts the notes. A made-up example:

  ```
  compared: bars 9-24, 41-56
  bar 12 pos 8  0:22.00  E4 (2)  audio E4
    not at bar 44 pos 8  1:26.00  D4 from bar 44 pos 4  audio E4
  repeats: 1 notes in some repeats only
  ```

- **It is evidence, not the answer key,** and it exits 0 whatever it lists. The words differ between verses, so a singer adds a syllable or leaves one out: a listed note can be real in one repeat only. A note the transcription lost in every repeat is in none of them and can't be listed, nor can one before a repeat's first matched note or after its last, a lost pickup or last syllable, a phrase that comes back in another key isn't found, and a bar outside the ones compared is sung once or too differently. Without a table the list is longer, and each line has only the repeats to weigh it.
- **Errors.** A table it can't read prints `error: STEMS.npz: …`, and a type 2 melody or cover, or a cover whose meter can't be read, `error: …` naming the file; each exits 1.

## Checking a piano-led section

`pianoize check-piano SCORE.txt --cover COVER.mid --source SOURCE.mid --bars A-B [--piano-track NAME]` lists the band piano's notes in bars A to B that neither hand plays, for a section where both hands are the piano's own part. `--bars` is required: elsewhere the score takes only some of the piano.

- **The piano** is the track `--piano-track` names, `piano` by default, its notes of 80 ms or more placed by their seconds on the cover's tempo map, to the nearest half-sixteenth.
- **A note is played** when a score note of its pitch, in either hand and any role, starts within a sixteenth of it. Nearest pairs go first, and a score note plays one transcribed note, so a key struck twice needs two. The score is read as the build plays it.
- **The output** is a line per note left out, its place, time, pitch and length in sixteenths, with `as B2` where a score note that plays nothing else has its pitch class there in another octave, then a count. A made-up example:

  ```
  bar 6 pos 14  0:11.75  B3 (1)
  bar 9 pos 0  0:16.00  D3 (8)  as D4
  piano: 2 of 41 notes not played at their pitch, 1 of them in another octave
  ```

- **It exits 0 whatever it lists.** A stray the score leaves out, a note moved under the tune and a note the hand can't reach are on the list by choice. Lengths aren't compared: the pedal can hold a note the score writes short. A bad score, cover or source and a track the source lacks print `error: …` and exit 1; a missing or bad `--bars` exits 2.

## Dumping

`pianoize dump-bars COVER.mid [--melody MELODY.mid] [--source SOURCE.mid] [--every-bar] [--every-note] [--velocity] [--drums] [--bars A-B]` prints the cover and the melody bar by bar, three lines a bar, four with `--drums`, for the agent to arrange from, and with `--source`, the instruments of tsumugi's transcription in the bars without vocal, or with `--every-bar` too, in every bar. Three bars of a made-up cover, dumped with a source:

```
=== bar 1  0:00.00  0:F
C 0:F2(16,70),C4(8,62),F4(8,64),A5(4,90)  4:C6(4,92)  8:A5(4,88)  12:G5(0,38),G5(4,86)
V 0:A4(4)  4:C5(4)  8:A4(3.5)  12:G4(3.5)
=== bar 2  0:02.00  0:F
C 0:D2(8,72),A3(6,66),C4(6,68),F4(6,64),F5(6,94)  7:A#1(1,110),A#2(1,108),D4(1,112),F4(1,110),A#4(1,114),D5(1,112)
V 0:F4(6)  12:D4(2)  14:F4(2)
=== bar 3  0:04.00  0:Bb
C 0:A#1(6,72),D4(2,64),D5(2,90)  2:F5(2,86)  4:A#5(2,84)  6:A#1(2,70),A5(2,82)  8:F2(8,70),C4(8,60),C6(8,88)
V
I brass  0:D5(2)  2:F5(2)  4:A#5(2)  6:A5(2)  8:C6(8)
I electric_bass  0:A#1(6)  6:A#1(2)  8:F2(8)
```

- **The header** is `=== bar N`, the bar's start as `m:ss.ss` on the cover's tempo map, and each marker starting in the bar as `pos:text`, two spaces apart. Markers are the cover's `marker` messages, tsumugi's chord guesses, with each run of spaces and line breaks read as one space. `text` and `lyrics` messages, which can carry the song's words, are never read, in any file.
- **`C`** lists the cover's attacks, two spaces apart: the notes whose onsets round to one position, by pitch, each as `name(duration,velocity)`. Notes come from every track, drums left out.
- **`V`** lists the notes of `--melody`, tsumugi's melody, by onset, each as `pos:name(duration)`. They are placed by their seconds on the cover's tempo map, so a melody at another resolution lands on the cover's bars. Without `--melody`, as on an instrumental, every `V` line is empty, and with `--source` every bar then gets its `I` lines.
- **`I`**, with `--source SOURCE.mid`, tsumugi's transcription of the whole band with a track per instrument, follows the `V` line of a bar where that line is empty: one line per track that strikes a note in the bar, in the file's track order. Each is `I`, the track's name, then its top line, two spaces apart: the highest of the notes whose onsets round to one position, each as `pos:name(duration)`. A note held into the bar prints only in the bar it was struck in. Tracks without a name and drums, on channel 10, are left out, and a run of spaces or a line break in a name reads as one space. The notes are placed by their seconds on the cover's tempo map, as the melody's are. A bar with a `V` note has no `I` line, unless `--every-bar` is given: there the melody leads.
- **`--every-bar`** prints the `I` lines in every bar, sung bars included, after the `V` line; a bar without vocal prints as it does without it. A sung bar hides what the band plays under the voice: a fill between two phrases, a riff, a countermelody, a backing vocal, the band's own bass. The arranging skills dump the whole song with it and `--drums` where they have a transcription, and read a section at a time with `--bars A-B`. It needs `--source`: without one it is a usage error and exits 2.
- **`--every-note`** prints every note of each attack on the `I` lines, not only the top: `pos:` and the notes by pitch, comma-separated, each `name(duration)`, as in `I strings  0:C4(8),G4(8)  8:F4(8),A4(8)`. A full arrangement takes the band's inner voices and held chords from it. It needs `--source`: without one it is a usage error and exits 2.
- **`--velocity`** prints each `I` note's velocity after its duration, as the `C` line does: `I strings  0:G4(8,72)`. It is for a source whose velocities are the song's own, a [game's](preparing.md#extracting-from-a-nintendo-ds-game). It needs `--source` too.
- **`D`**, with `--drums` (which needs `--source`: without one it is a usage error and exits 2), follows the `V` line of every bar, before any `I` line: the drums' hits, as `D` and then up to five groups two spaces apart, each its name and the positions of its hits in sixteenths, ascending, each once: `D kick 0 6  snare 4 12  hihat 0 2 4 6 8 10 12 14  cymbal 0  other 14`. The groups are `kick` (General MIDI keys 35, 36), `snare` (38, 40), `hihat` (42, 44, 46), `cymbal` (49, 51, 57) and `other`, every other key, toms among them; a group without a hit in the bar is left out, and a bar with none prints `D `. The hits are the note-ons of channel 10 of any track, whatever it is named, placed by their seconds on the cover's tempo map as the `I` lines are.
- **Positions and durations** are in sixteenths. Every tick, onsets and ends alike, is rounded to the nearest half-sixteenth, a tie going later, before its bar and position are taken. So an onset up to a quarter of a sixteenth before a bar line prints at `0:` of the bar it anticipates, and a duration is the distance between its rounded ends: `(0)` is a sliver whose start and end round to the same half-sixteenth, or on the `C` and `I` lines to the same third, under half a sixteenth long.
- **Triplets** are the one exception, on the `C` and `I` lines only. A quarter-note beat holds a triplet where the same line (the cover's notes for `C`, the track for `I`) has an onset within a twelfth of a sixteenth of a third past a sixteenth and another within that of two thirds past. Call those thirds, the ones an onset of the beat sits within a twelfth of, the thirds the beat strikes. In such a beat, each onset within a sixth of a sixteenth of a third the beat strikes prints there, three decimals: eighth-note triplets print `8`, `9.333`, `10.667` rather than the `8`, `9.5`, `10.5` the half grid bends them to, and a chord a little off its third still prints as one attack. Every other onset keeps the half grid: a lone onset near a third, and sixteenths played a steady third late, which never reach two thirds past. For a note starting on a sixteenth or a third, the end goes to a third within a twelfth of it that its line strikes; for one starting on a third, also to a third nearer than the half grid; otherwise to the half grid. So each note of a triplet reads `(1.333)`, and a note from a third to the half grid reads in sixths, `(1.167)`. Ties round later, as on the half grid. The `V` and `D` lines, the markers and every other command's positions stay on the half grid; [docs/decisions.md](decisions.md) gives the reasons.
- **Pitches** are spelled with sharps: B♭ reads `A#`. `C4` is middle C.
- **The bars** run from 1 to the cover's last, a partial last bar counted whole, or past it to the last bar a cover note, a melody note, a source note, a marker or, with `--drums`, a drum hit rounds into. A bar with nothing in it still prints, with empty `C` and `V` lines.
- **`--bars A-B`** prints bars A to B, both included. A range not written `A-B`, starting below 1 or running backwards exits 2; one past the last bar prints what exists of it, which can be nothing.

A cover whose [meter](#meter) changes, or a type 2 cover, melody or source, prints `error: …` and exits 1.

## Building the grid from a transcription

`pianoize build-grid SOURCE.mid -o GRID.mid [--track NAME ...]` builds the cover for the paths that read none: they start from `source.mid`, tsumugi's transcription or a game's extract, and not from a cover MIDI.

- **The conductor** is the grid's first track. It holds every tempo change, time signature and chord marker of the source, from whichever track carries it, merged by tick, so the tempo map lands once. It has no notes, and it ends at the latest end of any source track, so the grid is as long as the transcription.
- **The tracks** follow in the source's order: each track whose name is one of the `--track` names, matched exactly. `--track` repeats, and its default is `piano` and `electric_bass`. A track keeps everything it carries but the conductor's messages, and ends where its source track did, so a note only the track's end closes keeps its length.
- **Output.** It prints what it wrote:

  ```
  conductor: 12 tempo changes, 1 time signatures, 48 markers
  piano: 530 notes
  electric_bass: 312 notes
  ```

  The same source gives byte-identical output, and the write is atomic, as `build-arrangement` does.
- **Errors.** An `-o` that is the source, under any spelling the disk takes for it, is refused with `would overwrite an input` and exits 2. A type 2 source, one with no tempo map or a `--track` name no track has prints `error: …` and exits 1, writing nothing. The name error lists the tracks the source names.
- **Then** [regrid](#regridding) the grid and use the copy as `COVER.mid` for every command; a grid from a game's extract, whose tempo map is the song's own, is used as it is. The `C` lines of the dump then show the band's piano and bass, not a cover's notes.

## Running the skills

Four arranging skills run the [workflow](#workflow) above. Two write from tsumugi's transcription under a clean-room rule, reading no cover: `arrange-vocal`, in `.agents/skills/arrange-vocal/`, for a sung song, a right hand for listening over a pianist's left hand; and `arrange-transcription`, in `.agents/skills/arrange-transcription/`, for an instrumental, the band's layers in both hands, or on request a playable arrangement. `arrange-nds`, in `.agents/skills/arrange-nds/`, writes from the notes `extract-nds` read out of a Nintendo DS game, by taking away from all of them what is too much on a piano. `arrange-cover`, in `.agents/skills/arrange-cover/`, writes from the cover. All four can write an intermediate arrangement on request.

Each `SKILL.md` gives the main session the inputs, modes and prompt for a separate arranger subagent. Claude Code registers [the arranger](../agents/arranger.md) as `pianoize:arranger` with shell and file tools only. In Codex, or whenever that type is unavailable, a fresh general-purpose subagent reads the same definition first. It follows the shell and file restriction by instruction. Both clients use the same [plugin files](#the-plugin).

The rest is in rule files the skills share, in `arranging/`: `SKILL.md` points the main session to `main-session.md`, and the prompt names the arranger's four by absolute path, the workflow, a front end and a file for each hand, which name the rest:

- `main-session.md`: the main session's command line, rules and steps, from the dispatch through the revisions to the approval, and the output files.
- `workflow.md`: the arranger's rules, commands, steps, `notes.md` outline and report. The arranger reads it first, then the three other files the prompt names.
- `reading-the-dump.md`: how to read the [dump](#dumping) into `notes.md`: the lines, the markers, the chords, the hits and stops, the drums, the melody and the instrument lines.
- `arranging-rules.md`: the judgment every arrangement shares: the feel, the sections where no one sings, the bars that run into a section, what to take from the band, inferring, the transcription's errors, velocity, readability, the pedal, the chords and how to fix each finding of the check.
- `instrumental-solos.md`: an improvised instrumental solo, written as arpeggios that follow its phrases rather than transcribed, or from the recording where the user asks for its own line; `arranging-rules.md` sends the arranger to it where a section has one.
- `piano-led-sections.md`: a section the band's piano carries, written from that piano's part in both hands and read against it by [`check-piano`](#checking-a-piano-led-section); `front-end-transcription.md` sends the arranger to it, and `front-end-nds.md` in a playable or intermediate arrangement.
- `audio-check.md`: [`check-line`](#checking-a-line-against-the-audio) on the melody and each section's tune, how to weigh its list, [`read-stem`](#reading-a-stem) on a bar where the transcription lost a line, and the lines it can't cover; `front-end-transcription.md` sends the arranger to it where the prompt gives a stem table, so it applies on the transcription paths.
- `front-end-cover.md`: the cover regridded, its notes, the melody off it, and the comparison with the band.
- `front-end-transcription.md`: the clean room, the grid [`build-grid`](#building-the-grid-from-a-transcription) makes and its regrid, and the dump and the melody without a cover.
- `front-end-nds.md`: what a game's own notes are, the grid without a regrid, the tune, the loop played once or twice, and the ending.
- `right-hand-playable.md`: the right hand within the check's limits.
- `right-hand-intermediate.md`: the right hand for an intermediate pianist, the melody with at most one or two notes under it, checked with `--level intermediate`.
- `right-hand-full.md`: the right hand for listening, every band part in its register, dumped with `--every-note` and checked with `--full`; it holds the layering rules a full left hand follows too.
- `right-hand-taking-away.md`: a full arrangement of a game's notes for listening, both hands' method: every note written first, then what is too much on a piano taken away, echo first, the game's velocities ranking what goes. Dumped with `--every-note --velocity` and checked with `--full`.
- `left-hand-taking-away.md`: the left hand of that method, the bass and the parts below middle C.
- `left-hand-cover.md`: the left hand from the cover's accompaniment, with the band's parts taken back, within the check's limits.
- `left-hand-band-layers.md`: the left hand for listening, the band's bass and the parts below middle C.
- `left-hand-accompaniment.md`: the left hand as a pianist's accompaniment, a low bass and a short chord, within the check's limits whatever the right hand is.
- `left-hand-patterns.md`: the rhythms `left-hand-accompaniment.md` chooses from, and `left-hand-intermediate.md` from its simplest, a pattern for each section, by what its drums, strum and bass play, within the density its section asks for.
- `left-hand-intermediate.md`: the left hand for an intermediate pianist, one of the simplest patterns of `left-hand-patterns.md` per section, a broken chord or an Alberti bass in single notes, or a bass with a two-note chord, within the intermediate limits.

The prompt combines one front end with one right hand and one left hand, as the skill's combination says, chosen by its mode where it has modes ([decision](decisions.md#playable-arrangements)):

| skill | default for | front end | right hand | left hand | check |
| --- | --- | --- | --- | --- | --- |
| `arrange-vocal`, standard (default) | a sung song | `front-end-transcription.md` | `right-hand-full.md` | `left-hand-accompaniment.md` | `--full` until clean, then once without it for the left hand |
| `arrange-vocal`, intermediate | | `front-end-transcription.md` | `right-hand-intermediate.md` | `left-hand-intermediate.md` | `--level intermediate` |
| `arrange-transcription`, full (default) | an instrumental | `front-end-transcription.md` | `right-hand-full.md` | `left-hand-band-layers.md` | `--full` |
| `arrange-transcription`, playable | | `front-end-transcription.md` | `right-hand-playable.md` | `left-hand-accompaniment.md` | without `--full` |
| `arrange-transcription`, intermediate | | `front-end-transcription.md` | `right-hand-intermediate.md` | `left-hand-intermediate.md` | `--level intermediate` |
| `arrange-nds`, full (default) | a Nintendo DS game's song | `front-end-nds.md` | `right-hand-taking-away.md` | `left-hand-taking-away.md` | `--full` |
| `arrange-nds`, playable | | `front-end-nds.md` | `right-hand-playable.md` | `left-hand-accompaniment.md` | without `--full` |
| `arrange-nds`, intermediate | | `front-end-nds.md` | `right-hand-intermediate.md` | `left-hand-intermediate.md` | `--level intermediate` |
| `arrange-cover`, playable (default) | on request | `front-end-cover.md` | `right-hand-playable.md` | `left-hand-cover.md` | without `--full` |
| `arrange-cover`, full | | `front-end-cover.md` | `right-hand-full.md` | `left-hand-band-layers.md` | `--full` |
| `arrange-cover`, intermediate | | `front-end-cover.md` | `right-hand-intermediate.md` | `left-hand-intermediate.md` | `--level intermediate` |

`arrange-vocal` is the default for a sung song ([decision](decisions.md#the-vocal-arrangement)), clean-room like `arrange-transcription`, the default for an instrumental ([decision](decisions.md#the-transcription-only-arrangement)). `arrange-nds` is for a source `extract-nds` read ([decision](decisions.md#a-games-song-is-arranged-by-taking-away)). In `arrange-vocal`'s default mode, `standard`, the check runs with `--full` until it prints `clean`, then once more without `--full` for the left hand, which must flag nothing on `LH`. `arrange-cover` runs when the user asks for the cover. Each skill writes its default mode unless the user asks for another, and its `intermediate` mode when the user asks for an intermediate or easier arrangement: both hands checked with `--level intermediate`. A playable arrangement is the advanced level, checked without `--level`.

The inputs come from `pianoize prepare` ([docs/preparing.md](preparing.md)), or for `arrange-nds` from `pianoize extract-nds`. On an instrumental, which has no `melody.mid` unless `prepare` was given `--melody-track`, `dump-bars` and `check-arrangement` run without `--melody`, and the dump's `V` lines are all empty.

The two clean-room skills' prompts also give the arranger a `Stems:` line, the [stem table](preparing.md#the-stem-table) `prepare` measures, `stems.npz`, for `check-line` and `read-stem`. A song prepared before the table has none: running `prepare` again adds it and reuses the rest, or the prompt says `Stems: none` and the arranger reports that nothing was checked against the recording. `arrange-cover`'s and `arrange-nds`'s prompts have no `Stems:` line.

### The plugin

[Install pianoize in Claude Code or Codex](../README.md#quick-start). Both marketplaces point at the repository root, so both clients install all seven skills in `.agents/skills/`, the shared rules in `arranging/`, the arranger definition, the docs, the Python CLI and the viewer together. The other three skills are [prepare-song](preparing.md#running-the-skill), which makes the arranging inputs from a recording, [extract-nds](preparing.md#extracting-from-a-nintendo-ds-game), which reads them from a Nintendo DS game, and [make-video](rendering.md#running-the-skill), which renders an approved arrangement and writes the upload text.

| client | plugin | marketplace | how a skill locates the installed root |
| --- | --- | --- | --- |
| Claude Code | `.claude-plugin/plugin.json` | `.claude-plugin/marketplace.json` | Claude Code expands `${CLAUDE_PLUGIN_ROOT}` in `SKILL.md`. |
| Codex | `.codex-plugin/plugin.json` | `.agents/plugins/marketplace.json` | The root is three directories above the folder containing `SKILL.md`. |

The skills run `uv run --project '<root>' pianoize <command> …` from the user's working directory, keeping `work/` there. In a Claude Code checkout, `.claude/settings.json` also registers the checkout as a marketplace and enables the plugin, so all seven skills run from the working tree once the first session's trust prompt is accepted; `claude plugin marketplace add .` does the same by hand. In Codex, `.agents/skills` gives a checkout the same seven skills with no plugin installed.

### Known gaps

The agent sessions that ran `arrange-cover` reported these, and they are not fixed:

- An override replaces a whole bar; there is no override per hand line. So an override that changes only the accompaniment restates the melody, and a later change to the source bar no longer reaches it. A note sung in only one statement of a repeat likewise needs an override.
- `regrid` reports its spans in the cover's old numbering, and nothing helps carry a score written before the regrid onto the new numbering.
- `--melody` keeps the higher of two vocal notes sung together, so where the lead is the lower of a harmony pair, the higher note is listed as missing, though the arranging rules put the lead on top.
- Reading the `I` lines needs judgment the skill doesn't fully give: no single instrument carries a whole instrumental, transcribed lines jump octaves inside a phrase, and nothing says when to take a sustained line or the stabs above it.
- A figure played slightly early prints its first note at the end of the previous bar.
- The dump runs past the song's last bar while the cover's last chord rings, so where the score ends is a judgment call.
