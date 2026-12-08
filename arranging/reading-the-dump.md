# Reading the dump

How to read `<out>/bars.txt`, the dump `pianoize dump-bars` writes, and turn it into `notes.md`: the sections, a chord per bar, the melody, the hits and the stops, and with a source the band under `C`. The workflow gives the commands and the files; this file gives the reading. The dump's format is in pianoize's `docs/arranging.md`, under "Dumping".

The dump is your only view of the song. It is models' transcriptions, `C`, the melody and, with a source, the band's instruments, and each is wrong in places. Read what the notes agree on, and check every guess against the song's repeats.

## The lines

Four made-up bars, dumped with a source, `--every-bar` and `--drums`:

```
=== bar 1  0:00.00  0:F
C 0:F2(16,70),C4(8,62),F4(8,64),A5(4,90)  4:C6(4,92)  8:A5(4,88)  12:G5(0,38),G5(4,86)
V 0:A4(4)  4:C5(4)  8:A4(3.5)  12:G4(3.5)
D kick 0 8  snare 4 12  hihat 0 2 4 6 8 10 12 14  cymbal 0
I vocal_harmony  0:F4(4)  4:A4(4)  8:F4(3.5)  12:E4(3.5)
I strings  0:C5(16)
I electric_bass  0:F2(8)  8:F2(6)  14:E2(2)
=== bar 2  0:02.00  0:F
C 0:D2(8,72),A3(6,66),C4(6,68),F4(6,64),F5(6,94)  7:A#1(1,110),A#2(1,108),D4(1,112),F4(1,110),A#4(1,114),D5(1,112)
V 0:F4(6)  12:D4(2)  14:F4(2)
D kick 0 7  snare 7  cymbal 7
I strings  0:C5(6)  7:D5(1)
I electric_bass  0:D2(6)  7:A#1(1)
=== bar 3  0:04.00  0:Bb
C 0:A#1(15.5,70),F3(3.5,60),A#3(3.5,60),D4(3.5,60),D6(8,92)  4:F3(3.5,60),A#3(3.5,60),D4(3.5,60)  8:F3(3.5,60),A#3(3.5,60),D4(3.5,60),C6(7.5,90)  12:F3(3.5,60),A#3(3.5,60),D4(3.5,60)
V 0:D5(8)  8:C5(0)  8:C5(7)
D kick 0
I synth_lead  0:F5(0.5)  2:F5(0.5)  4:F5(0.5)  6:F5(0.5)  8:F5(0.5)  10:F5(0.5)  12:F5(0.5)  14:F5(0.5)
I electric_bass  0:A#1(16)
=== bar 4  0:06.00  0:Bb
C 0:A#1(6,72),F3(2,64),A#3(2,64),D4(2,64),D5(2,90)  2:F5(2,86)  4:A#5(2,84)  6:A#1(2,70),A5(2,82)  8:F2(8,70),A3(8,60),C4(8,60),F4(8,60),C6(8,88)
V
D kick 0 6 8  snare 4 12  hihat 0 2 4 6 8 10 12 14  other 14
I brass  0:D5(2)  2:F5(2)  4:A#5(2)  6:A5(2)  8:C6(8)
I strings  0:D4(8)  8:C4(8)
I electric_bass  0:A#1(6)  6:A#1(2)  8:F2(8)
```

- **The header:** the bar's number, the time it starts (`m:ss.ss`, which the user can find in the song) and the chord markers, each at its position (`0:F`).
- **`C`:** the cover's attacks or, on the transcription paths, the band piano's and bass's, as your front end says. Each is a position, then the notes struck there, lowest first, each as `name(duration,velocity)`.
- **`V`:** the melody, one note at a time, each as `position:name(duration)`.
- **`D`:** with `--drums`, the drums' hits in the bar, grouped as `kick`, `snare`, `hihat`, `cymbal` and `other`, each with its positions; a bar without drums prints `D ` alone. "The drums" below reads them.
- **`I`:** only with a source, in every bar with `--every-bar`, sung bars included, and without it only in a bar whose `V` line is empty: one line per instrument of tsumugi's transcription that strikes a note in the bar, named as tsumugi names its tracks (`brass`, `flute_pipe`, `distorted_guitar`, `electric_bass`), then its top line, the highest note of each attack, as `position:name(duration)`; with `--every-note`, each attack's every note, lowest first, comma-separated, as `0:C4(8),G4(8)`. A note held into the bar from the one before prints only in the bar it was struck in.

Pitches are spelled with sharps: `A#1` is the B♭ you write `Bb1` in the score. `C4` is middle C.

## Positions and decimals

- Positions and durations count sixteenths. In 4/4 the beats fall on `0`, `4`, `8` and `12`, the off-beat eighths on `2`, `6`, `10` and `14`, and the odd numbers are the sixteenths between. In 3/4 the beats are `0`, `4` and `8`; in 6/8 the two dotted beats are `0` and `6`.
- Everything is rounded to the nearest half-sixteenth, so `.5` is the finest step, except a triplet's onsets on the `C` and `I` lines. A lone `.5` among whole positions is most often a loose onset, halfway between two sixteenths: write it on the one the same figure uses in the bars around it or in its repeats. It can also be a triplet the dump bent, below.
- A position with three decimals, `9.333` or `10.667`, is a third of a sixteenth: on the `C` and `I` lines the dump prints one only where a quarter-note beat holds both an onset a third past a sixteenth and one two thirds past, so it is a triplet. A run of them, `8`, `9.333`, `10.667`, is an eighth-note triplet figure: write each note at the position printed, with the duration printed (`1.333`), never rounded to the half grid, which bends a triplet into an uneven, off-beat rhythm. A duration in sixths, `1.167`, is a note from a third to the half grid.
- **Triplets the dump still bends.** `V` and `D` stay on the half grid, and so does a `C` or `I` beat without both kinds of third. These shapes print bent on any line; where the figure's feel, its repeats or the recording say triplet, write them on thirds:
  - an eighth-note triplet on `V` or `D`: `0`, `1.5`, `2.5` for `0`, `1.333`, `2.667`;
  - a shuffle, two notes a beat: `0`, `2.5` for `0`, `2.667`;
  - a quarter-note triplet: `8`, `10.5`, `13.5` for `8`, `10.667`, `13.333`;
  - a triplet starting off the beat: `2`, `3.5`, `4.5` for `2`, `3.333`, `4.667`;
  - a triplet with its last note rested: `0`, `1.5` for `0`, `1.333` (with its middle note rested it is the shuffle's shape).

  A lone `.5`, or two in a beat, can be one of these: check the bars around it before calling it a loose onset.
- An onset played a hair before a bar line already prints at `0:` of the bar it anticipates. A real anticipation, a push, prints late in the bar before (`14:` or `15:`) and holds over the bar line.
- `(0)` is a sliver, under half a sixteenth long: almost always a stray of the transcription.

## Markers are a model's guesses

The markers are the chords a model predicted. Decide each chord from the notes, and treat the marker as a hint.

The guesses go wrong in known ways. A minor seventh is read as the major chord on its third, and a minor chord over its third as the major chord on that bass: bar 2's marker says `F`, while its bass is D under A, C and F, which is `Dm7`. An augmented chord is read as major. A long melody note pulls the guess toward a chord built on it. A marker can also come a beat early or late: it prints where the model put it.

## Finding the chord

- **The bass decides first.** The lowest note of the bar's first attack, held long, is the root or the slash bass: bar 1's `F2(16,70)` and bar 3's `A#1(15.5,70)`. With a source, the band's own bass, `electric_bass`'s `I` line, outranks `C`'s lowest note: where it holds another note for a beat or more, the chord sits over that bass, unless it is a blip, one short note the section's repeats don't have. A step between two roots, like bar 1's `14:E2` into bar 2's D, is a passing bass: mark it `~` in `L`.
- **Then the long notes above it.** Notes held a beat or more in the middle register are the chord: bar 1's `C4` and `F4` over `F2` make F. Short high notes are the melody and its ornaments.
- **Leave the melody out.** The `V` notes, and `C`'s top line where it doubles them, pass through notes outside the chord.
- **A bass that moves inside the bar moves the chord.** Write the chord at the position the bass changes, or as a slash chord over a passing bass (`C/E`).
- **When a bar is unclear**, read the same bar in a repeat of its section: a chorus played three times usually shows the chord plainly in one of them.

## Hits, stops and syncopation

- **A hit** is an attack with many notes, low and high at once, louder than the bars around it, and short: bar 2's attack at `7`, six notes at velocities 108 to 114 against 60 to 94 in the bars around it, each one sixteenth long. Hits often fall off the beat.
- **A stop** is a stretch with no `C` attack and no note held through it, often right after a hit, while `V` goes on: bar 2 from 8 to the end, where the melody sings `12:D4` and `14:F4` alone. Check the durations: a gap without attacks is no stop when the notes before it are still sounding.
- **Syncopation** is a run of the bass and the chords on off-beats (`2`, `6`, `10`, `14`, or odd sixteenths), or a chord at `14` that changes the harmony before the next bar.
- **Density** shows the texture: compare how many attacks each bar has. A bar suddenly thinner or busier than its neighbours is a break, a fill or a hit.

Velocity only helps you find these moments. The arrangement has no dynamics beyond the melody's lift, so a hit is written with its notes and its timing ("Velocity" in `arranging-rules.md`).

## The drums

With `--drums`, the `D` line shows the kit. It is the plainest view of the song's form and of its stops.

- **The groups:** `kick`, `snare`, `hihat`, `cymbal` and `other`, each with its positions in sixteenths, as bar 1's `D kick 0 8  snare 4 12  hihat 0 2 4 6 8 10 12 14  cymbal 0`. A group that doesn't play in the bar is left out; a bar without drums prints `D ` alone.
- **The kick is where the bass is struck.** Bass and kick lock together, so the kick's positions are where the left hand's bass falls.
- **The snare is the backbeat**, mostly `4` and `12` in 4/4.
- **The hi-hat's rate is the pulse**, eighths or sixteenths. It sets how fast the section moves, not what the left hand strikes.
- **A crash**, in `cymbal`, marks a hit, as bar 2's at `7`, or the start of a section, as bar 1's at `0`.
- **`other`**, the toms among it, is mostly fills, at the end of a phrase or into the next section, as bar 4's at `14`.
- **A change of pattern is a change of section.** A new kick pattern, or half-time, where the snare moves from `4 12` to `8` alone, starts a section, even where the chords go on as before.
- **A band that adds parts inside a section** changes its figure there without starting a new one: toms or a ride taken up, the strum or the bass's rhythm getting busier (a held root turning to quarters, a walk), the band piano's figure getting busier, or a layer entering, each lasting to the section's end. A fill, a crash or a hit is not such a change: it is written in its own bar, and the figure goes on after it. Note each under "Rhythm section" in `notes.md` with the bar it starts at.
- **A breakdown** is the kit thinned to a kick on the downbeat, or dropped, while the band holds its chords, as in bar 3. The arrangement thins with it: it holds its chords, or keeps only the figure the band keeps going there, such as bar 3's pulse.
- **Bars without drums are a change of texture**, an intro or a breakdown, not a stop. A stop is only where `C` and the `I` lines show no attack and no note held through it, as "A stop" above reads the durations: bar 2 after its hit.
- **The strums** are the guitars' `I` lines: their positions are the strum pattern, and their top note is the top of a voicing, not a tune.
- **Runs of `.5`.** Where a whole track, or `C`, prints half a sixteenth early, bar after bar, at `3.5`, `7.5` and `11.5` while the drums play `4`, `8` and `12`, that is the transcription's offset for the track, not the band pushing. Write it on the sixteenth where the drums are. Its downbeat notes then print at `15.5` of the bar before, and belong to `0` of the next. A real push is the band together ahead of the beat, the kick or a crash with it, and comes back in the section's repeats.

## The melody

- **Skip the strays.** A `(0)` sliver, like bar 3's `8:C5(0)` before `8:C5(7)`, and a blip far from the line around it are transcription noise. So is a quick re-strike of the pitch just sung, unless a repeat of the phrase has it too, or the voice sings another word there: a syllable on the same pitch looks the same.
- **Compare the repeats.** Run `pianoize compare-repeats '<melody>' --cover '<cover>' --stems '<stems>'`, leaving out `--stems '<stems>'` without a table. It lists the sung notes one repeat of a phrase has and another lacks, tags after a chorus included ("Comparing a melody's repeats" in the docs), and it is evidence, not the answer key. Weigh each:
  - A held note of the same pitch that another repeat strikes twice: the transcription merges syllables more than singers do, so strike it again as the repeats that have it, unless the words differ there or most repeats hold it.
  - With a table, a place where `audio` gives the listed pitch and the transcription another: the recording and the other repeats agree against it, so write theirs.
  - `audio C4, E4 late`: the singer reaches the listed pitch late, after the transcription's. Write it as the other repeats have it where it is a short figure they all share, a dip or a neighbour note, and the chord allows it; otherwise read the bar with `read-stem` before you change it.
  - A note only one repeat has, with `audio -` beside it, may be a stray: it goes where the phrase reads whole without it. One with another pitch beside it is weighed as `audio-check.md` weighs a `pitch` or an `octave` line.
  - That a repeat lacks a note is no reason to leave it out of the others. The repeat may be the one that lost it.

  Record each listed note under "Melody" in `notes.md`: what the bars have now, and why. A note lost in every repeat isn't on the list, nor a lost pickup or last syllable at the edge of a repeat: compare those in the dump yourself.
- **A dump without a melody** (an instrumental, dumped without `--melody`) has every `V` line empty: it is "Where `V` is silent" in every bar, and each bar has its `I` lines. Record the instrument that carries the tune per section.
- **Where `V` is silent**, an instrument usually carries the tune: find it in the `I` lines ("The instrument lines" below). Where all of them are silent and the song surely isn't, record the gap in `notes.md`.

## The instrument lines

Where no one sings, in an intro, an interlude, a bridge or an ending, the tune moves to an instrument. The `I` lines keep each instrument apart. With `--every-bar` they print in every bar, so they also show what the band plays under the voice, which `C` often leaves out.

- **Find the line that carries the tune**: a riff or a lead with a shape of its own, in a register above the chords, that comes back when the section repeats. In bar 4, `brass` climbs `D5 F5 A#5`, falls to `A5` and lands on `C6`, and `C`'s top line follows it: that is the hook. Note which instrument carries each section in `notes.md`.
- **A hook's notes can be split among tracks:** one drops a passing note that another strikes, and a repeat gives it to a third. Before writing a riff or a hook, compare the line you chose with every other `I` line, bar by bar and in each repeat, by pitch name in any octave. With a stem table, read the bars where they disagree, or where the line holds or rests mid-phrase ("Reading a stem" in `audio-check.md`). Add a note another track has where it fills a gap in the line or turns it, in the line's own octave, and only with more than that one track for it: a repeat of the phrase has it, another track strikes it too, or the stem sounds it. Without any of these, it is a stray. A run, an arpeggio, a doubling or a second voice around the line is not the tune and never goes on `M`, since a hook that gathers every instrument's notes turns busy; it goes on `R` only as your hand file says. This is not for an improvised solo, nor for a section where the piano has the tune (`piano-led-sections.md`). Record what you compared, added and left out under "Melody" in `notes.md`, a note a repeat or another track backs under "Inferred, filled and copied" too, and one the stem settled under "Audio check" instead.
- **Two tunes at once are two lines, not one.** Where two instruments each play a line of their own in the same bars, a riff and an answer to it, say, `M` takes one: the one that carries the tune in the section's other bars, or where both run through it, the one other tracks double, and failing that the one that moves less and is struck with the beat. The other goes on `R` under it, or stays out. Alternating their notes makes a third tune neither plays. One instrument answering in the other's rests is different: the answer follows on `M`. The rule above adds a note a line lost, not a second line.
- **An improvised solo** doesn't come back when its section repeats: a lead on a track like `distorted_guitar`, with semitone staircases of short notes where the guitar bent. It has no tune to take as written: read `instrumental-solos.md`.
- **Chords and the bass:** `strings`, `piano` and a strummed guitar mostly play chords, so their top line is the top of a voicing, not a tune (`--every-note` prints the whole voicing). `electric_bass` is the bass line: check your chord's bass against it ("Finding the chord").
- **A pad and a line on one track:** a track such as `strings` can hold both, chords struck together near each bar line and held, and one moving line. The line is the moving notes, one at a time; the chord attacks are the pad's, not the line's, and an upper note that appears only with the pad's attack is the pad's too.
- **A strum and a lead on one track:** a guitar track, `distorted_guitar` most of all, can hold the rhythm guitar and the lead guitar at once: full chords from the low strings up, on the strum's rhythm, and over them a line that moves a note or two at a time. That line is the lead; two notes moving together a third or a sixth apart are a harmonised lead, the tune and a voice beside it. The chords are the rhythm part's ("The strums" above), and their top note is no part of the lead. A bar where the line stops mid-phrase while the strum goes on may be the transcription losing the lead under the chords, not the lead resting: with a stem table, read the bar from the recording as "Reading a stem" in `audio-check.md` says; without one, fill it as "Infer and fill" in `arranging-rules.md` says, or leave it, and record the bar under "Inferred, filled and copied" in `notes.md` for the user to listen to.
- **A backing vocal**, `vocal_harmony`, mostly sings a second line with the lead, a third or a sixth from it, as bar 1's `F4 A4 F4 E4` under `A4 C5 A4 G4`: the right hand's inner voice under the melody ("Take from the band" in `arranging-rules.md`), unless it sings above the lead ("The vocals stem reads one voice" in `audio-check.md`). Where the lead is silent, take it as a tune only where it is one.
- **They are transcriptions too.** A line can drop notes, split a held note, add a stray or jump an octave. Read it against the section's repeats and `C`, as you read `V`.
- **Under the voice**, the band often plays something worth keeping that `C` leaves out: a fill between two vocal phrases, a riff under the singing, a countermelody, or a pulse, a synth or strings repeating a chord tone in eighths, as bar 3's `synth_lead`. Record each per section under "The band" in `notes.md`. A fill where `V` rests can go on top of the right hand; under a sung note, the melody stays on top.

## Reading a long dump

A full song is 150 to 200 bars, three lines each, and with a source a `D` line and up to a dozen `I` lines more. Read it in passes:

1. **The headers.** Skim the bar times, the markers and the `D` lines for the section boundaries: where a chord pattern starts again, where the drums crash, change pattern or drop out, where the melody enters after a gap.
2. **The sections.** Most sections span 4, 8 or 16 bars. Name each with its bars in `notes.md`, and mark which later ones repeat which: the same markers, the same bass, the same melody.
3. **One section at a time.** Read each closely, as the workflow's dump command prints it with `--bars 21-36` added, and write its chords, hits, stops, band and melody entries into `notes.md` before scoring it.
4. **The repeats.** Compare each repeat with its first appearance bar by bar. A changed melody line, an added hit, a different last bar, a dropped bar, or drums and a band that drop out, hold or change figure is an override, or a sign the repeat is not one. The model behind `C` varies its own notes between repeats too; the `D` and `I` lines tell where the band itself changed.
