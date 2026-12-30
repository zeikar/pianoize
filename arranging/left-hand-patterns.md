# Left-hand patterns

Rhythms for the left hand to choose from, section by section. It is a list, not a rule: `left-hand-accompaniment.md` gives the notes, the register and the limits, and this file gives the shapes; `left-hand-intermediate.md` takes the simplest of them. A section the band's piano leads (`piano-led-sections.md`) keeps that piano's left hand, and a section whose riff is the hook keeps the riff's rhythm ("Don't play the bass guitar's rhythm" in `left-hand-accompaniment.md`).

## Choosing one

1. **Read the section's rhythm first**, from "Rhythm section" in `notes.md`: the kick's and the snare's places on the `D` line, the places the strum's and the keys' `I` lines strike, and whether `electric_bass` holds, walks or plays straight eighths. A strum that strikes every eighth says nothing about accents: go by the drums and the bass.
2. **Choose the pattern that agrees with most of it:** its low notes with the kick, its chords with the snare or the strum's own places. No pattern agrees with all of it.
   - Snare on `4` and `12`: 6 in a verse, 7, 8 or 9 in a chorus or a pre-chorus.
   - A kick or a bass at `10`, or a bass that moves there: 9, or 11.
   - A strum or keys off the beat, at `6` and `12`: 10. At `4` and `10`: 11.
   - Accents in threes: 12 in a verse, 13 in a chorus.
   - The bass in straight eighths under a full band: 14.
   - Snare on `8` alone, half-time: 2 in a verse, 15 in a bridge, 18 in a pre-chorus or a chorus, by turns with 19 where the kick's groove is two bars long, the pair one pattern. In a pre-chorus or a chorus this line goes before the kick's, the bass's and the strum's above: a stride, or 9, puts its chords where no drum strikes.
   - The whole band hitting the beats: 16.
   - No drums: 2, 3 or 4; 5 for a light texture.

   **Density outranks this list and step 3.** Where the pattern you'd choose, from the drums or the band's own figure, strikes less often than "Density rises through the song" in `left-hand-accompaniment.md` asks, take a denser one that also fits, 8 before 6 and 18 before 15, even if the song has used it; except where the band itself thins the section ("Drops, builds and hits" there).
3. **A chorus is not its verse's pattern**, and a verse keeps one pattern to its end, unless its drums or strum change inside it. A pre-chorus may be a third, and a bridge a fourth. Where two fit as well, take the one the song hasn't used, except in a later verse, which keeps the first's ("Density rises through the song" in `left-hand-accompaniment.md`). Low octaves added to the verse's pattern are still the verse's pattern.
4. **In a verse the bass is a single root,** or an octave at `0` alone; a chorus takes its pattern's octaves. A first verse takes a pattern of four or five strikes, or three where the band's own accents are that few (12).
5. **Record it** under "Left-hand figures" in `notes.md`: the section, the pattern's name, and what in the band it follows. Name each in the report, so the user can ask for another by name.

**A chord change inside the bar:** every note held from before ends at the change, and the new root is struck there, as the pattern's low note is written, an octave only where it has one. A chord due there moves to the pattern's next strike, and the pattern goes on from that place, its singles taken from the new chord. In the half-time patterns (15, 18, 19) the chord stays on the snare at `8`: strike the new root there with the chord's third a tenth above it. Without the root the half-bar would stand on an inversion that no check flags. A change on the last beat or after it may be the chord alone. Walks, turnarounds, hits and stops leave the pattern ("Drops, builds and hits" and "Take the chord's root" in `left-hand-accompaniment.md`).

## The patterns

Positions are in sixteenths of a 4/4 bar. Each bar below is made up, on C, in the score's form. `C2` stands for the bass, an octave `C2+C3` for a low octave, `E3+G3` for the two-note chord, and a lone `G2` or `C3` for a fifth or a root: write the chord's own.

```
format 1
# Made-up bars: each is one pattern of the list below, in its order.
== patterns | pedal=chord
bar 1 | C
  L 0:C2+G2:16
bar 2 | C
  L 0:C2+C3:6 6:G2:4 10:C3:2 12:E3:4
bar 3 | C
  L 0:C2:2 2:G2:2 4:C3:2 6:E3:2 8:G3:2 10:E3:2 12:C3:2 14:G2:2
bar 4 | C
  L 0:C2:2 2:G2:2 4:E3:12
bar 5 | C
  L 0:C3:2 2:G3:2 4:E3:2 6:G3:2 8:C3:2 10:G3:2 12:E3:2 14:G3:2
bar 6 | C
  L 0:C2:4 4:E3+G3:4 8:G2:4 12:E3+G3:4
bar 7 | C
  L 0:C2+C3:4 4:E3+G3:2 6:G2:2 8:C2+C3:4 12:E3+G3:2 14:G2:2
bar 8 | C
  L 0:C2+C3:4 4:E3+G3:4 8:C2+C3:4 12:E3+G3:2 14:G2:2
bar 9 | C
  L 0:C2+C3:4 4:E3+G3:2 6:G2:4 10:C3:2 12:E3+G3:2 14:G2:2
bar 10 | C
  L 0:C2:4 4:G2:2 6:E3+G3:4 10:G2:2 12:E3+G3:4
bar 11 | C
  L 0:C2+C3:4 4:E3+G3:2 6:C3:4 10:E3+G3:2 12:G2:4
bar 12 | C
  L 0:C2+C3:6 6:E3+G3:6 12:G2:4
bar 13 | C
  L 0:C2+C3:3 3:G2:3 6:C3:2 8:C2+C3:3 11:G2:3 14:C3:2
bar 14 | C
  L 0:C2:2 2:C3:2 4:C2:2 6:C3:2 8:C2:2 10:C3:2 12:C2:2 14:C3:2
bar 15 | C
  L 0:C2+C3:8 8:E3+G3:6 14:G2:2
bar 16 | C
  L 0:C2+C3:4 4:C2+C3:4 8:C2+C3:4 12:C2+C3:4
bar 17 | C
  L 0:C2+C3:4 4:E2:4 8:G2:4 12:B2~:4
bar 18 | C
  L 0:C2+C3:4 4:G2:2 6:C3:2 8:E3+G3:6 14:G2:2
bar 19 | C
  L 0:C2+C3:4 4:G2:4 8:E3+G3:2 10:C3:2 12:G2:2 14:E2:2
```

| bar | name | shape | suits |
| --- | --- | --- | --- |
| 1 | held | a bass and its fifth, once | a breakdown or a last chord, never a whole section |
| 2 | broken | octave, fifth, root, third, `0 6 10 12` | a quiet verse, few or no drums |
| 3 | rolling | eighths up the chord and back | a pre-chorus or a ballad under long sung notes |
| 4 | open tenth | root, fifth, tenth, ringing; three strikes | an intro or a slow, sparse section |
| 5 | Alberti | bottom, top, middle, top | light, music-box textures; no low bass, so not under a full band |
| 6 | boom-chick | root, chord, fifth, chord, on the beats | a verse with a backbeat |
| 7 | stride | octave on `0` and `8`, chord on `4` and `12`, singles between | a driving chorus; the busiest of the strides |
| 8 | stride, once | the stride with one single, at the bar's end | a chorus or a pre-chorus the stride crowds |
| 9 | octave once | one low octave a bar, its second half pushed at `10` | a chorus with a kick or a bass at `10` |
| 10 | off-beat comp | a single bass, chords at `6` and `12` | a verse with a strum or keys off the beat |
| 11 | off-beat, octave | a low octave, chords at `4` and `10` | an intro or an interlude in the full band |
| 12 | dotted | long, long, short, `0 6 12`; three strikes | a slow groove, a Latin feel |
| 13 | 3-3-2 | accents in threes, in sixteenths | a riff or a post-chorus the band accents so |
| 14 | octave drive | root and octave in eighths | a fast chorus with a driving bass; heavy for long |
| 15 | half-time | octave on `0`, chord on `8`, single on `14`; three strikes | half-time drums in a bridge, or a section the band thins |
| 16 | quarters | octaves on every beat | hits on the beats, a few bars |
| 17 | walk | the bass line in quarters, its passing step marked `~` | a turnaround or a step into the next section, where the bass walks |
| 18 | half-time, rolled | 15 with the chord rolled up to the snare: octave on `0`, singles rising on `4` and `6`, chord held from `8`, single on `14` | a chorus or a pre-chorus over half-time drums |
| 19 | half-time, falling | octave on `0`, single on `4`, chord on `8`, singles falling to the next bar's root | the second bar of a pair with 18, where the kick strikes more often or the bass moves on |

In 3/4, the bass on `0` and the chord on `4` and `8`, or the broken and rolling shapes over three beats; in 6/8, root, fifth, octave or tenth in eighths, or the bass on the two strong beats with a chord between. In a shuffle or a triplet feel each off-beat eighth moves to two-thirds of its beat: `2.667`, `6.667`, `10.667`, `14.667`. The dump prints a shuffle's off-beats on the half grid, `2.5`, `6.5` and so on, on the hi-hat's `D` line and the strum's `I` line alike ("Positions and decimals" in `reading-the-dump.md`); write them at two-thirds.

The tempo decides which can be played. A drop from a chord to a low single an eighth later can be flagged `jump` from about 150 bpm: raise the single an octave, or the bass where it is followed by the chord, or take a pattern with fewer leaps. With a low bass, 10 can fail across the bar line at 180.
