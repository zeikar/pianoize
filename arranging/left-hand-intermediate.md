# The left hand, intermediate

The left hand for an intermediate pianist, about ABRSM grade 3 to 5: an accompaniment that supports the melody without competing with it, in figures a hand plays from one position. It is written from the chords and the song's groove, not a band part copied. `arranging-rules.md` gives what every arrangement shares; this file gives this hand.

## The figures

- **The simplest patterns of `left-hand-patterns.md`,** chosen for the section as its "Choosing one" says, from these alone:
  - held (1), a held fifth or root, for a drop or a last chord, never a whole section, as its table says; a solo-piano intro or ending may hold its fifths;
  - broken (2), a broken chord, for a quiet verse;
  - Alberti (5), for a gentle verse with no low bass;
  - boom-chick (6), a bass with a two-note chord on the backbeat;
  - stride, once (8), only where the song's groove drives, a chorus say;
  - dotted (12) or half-time (15), three strikes, for a slow or thinned section;
  - half-time, rolled (18), for a pre-chorus or a chorus over half-time drums; where the chord changes at `8`, here and in 15, its new root goes up into the chord's register, the third right above it, not a tenth;
  - quarters (16), single roots or octaves on the beats, for a few bars where the whole band hits them;
  - walk (17), only where the bass walks into the next section.

  Where "Choosing one" names another, take the nearest of these: broken for rolling (3), boom-chick for the off-beat comps (10, 11), dotted for 3-3-2 (13), stride, once for the other strides and the octave drive (7, 9, 14), half-time, rolled for its falling form (19), and held for the open tenth (4). Its density rule, "Density rises through the song" in `left-hand-accompaniment.md`, is not this hand's: a chorus may take a fuller pattern than its verse, within the attacks below.
- **Arpeggios in single notes.** Every strike of broken (2) and Alberti (5) is one key, so broken opens on its root alone, not the octave its pattern shows. Two keys struck inside a moving figure are what makes it hard at this level. Two-note chords belong to the block-chord patterns, where the hand strikes and rests: boom-chick, stride, dotted and half-time (6, 8, 12, 15), and to the rolled half-time (18), whose singles lead up to one held chord. Every pattern but broken keeps the octaves and fifths its bar shows, and a hit may be an octave.
- **With a cover, the cover's groove** simplified to the nearest of these patterns: its rhythm kept, its voicings thinned.
- **One pattern per section.** Settle it, name it under "Left-hand figures" in `notes.md` by the pattern's name, and write it the same in every bar of the section and its repeats, varied only where the band varies: a stop, a hit, the section's last bar.
- **About four to six attacks a bar at most,** Alberti's eight excepted, since they keep the hand in one place. No continuous wide arpeggios, no fast octave leaps over and over, no bass on every kick.

## Which notes

- **The chord's root,** not every bass note: a slash bass only where the song plays one, and a walk only where the bass walks into a section.
- **No tensions,** no `9`, `11` or `13`; a seventh only where the song's harmony leans on it. Chord tones the band holds, as "The left hand against the band" in the docs reads them.
- **Register:** the bass about C2 to C3, the chords about C3 to C4, always below the right hand's lowest note.
- **Bass and chord close together.** The `jump` rule measures between the middles of two attacks: where the bass and a chord above it alternate less than a quarter of a second apart, an eighth note above 120 bpm say, keep the chord's middle within 11 semitones of the bass; less than half a second apart, a quarter note above 120 bpm, within 16; and never more than 24, two octaves, at any speed. Raise the bass, or take the chord lower.
- **Hits and stops** follow "Keep the feel" in `arranging-rules.md`: a single note or an octave on the hit, then silence.

## The limits

The check, run with `--level intermediate` as your right-hand file says, reports `notes`, `span`, `jump`, `repeat` and `crossing` on this hand; fix them as "Fixing the check" in `arranging-rules.md` says, with the limits below, and `repeat` by holding the note or striking it again on the next beat. It must flag nothing on `LH`: at most 4 keys held, a span up to an octave, short moves between attacks, no key struck again within 150 ms, and the hands apart.

The report says the left hand is written within the intermediate limits.
