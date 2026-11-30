# The left hand, intermediate

The left hand for an intermediate pianist, about ABRSM grade 3 to 5: an accompaniment that supports the melody without competing with it, in figures a hand plays from one position. It is written from the chords and the song's groove, not a band part copied. `arranging-rules.md` gives what every arrangement shares; this file gives this hand.

## The figures

- **Simple figures, chosen for the song's style:**
  - a compact broken chord, root, fifth and third within an octave;
  - an Alberti bass, low-high-middle-high, for a gentle verse;
  - a bass note with a two-note chord above it, struck on the backbeat;
  - a light stride or an alternating bass, root and fifth, only where the song's groove asks for it;
  - held fifths or a held root for a drop, an intro or an ending.
- **With a cover, the cover's groove** simplified to the nearest of these figures: its rhythm kept, its voicings thinned.
- **One figure per section.** Settle it, name it under "Left-hand figures" in `notes.md`, and write it the same in every bar of the section and its repeats, varied only where the band varies: a stop, a hit, the section's last bar.
- **About four to six attacks a bar at most.** No continuous wide arpeggios, no fast octave leaps over and over, no bass on every kick.

## Which notes

- **The chord's root,** not every bass note: a slash bass only where the song plays one, and a walk only where the bass walks into a section.
- **No tensions,** no `9`, `11` or `13`; a seventh only where the song's harmony leans on it. Chord tones the band holds, as "The left hand against the band" in the docs reads them.
- **Register:** the bass about C2 to C3, the chords about C3 to C4, always below the right hand's lowest note.
- **Bass and chord close together.** Where the bass and a chord above it alternate less than half a second apart, a quarter note above 120 bpm say, keep the chord's middle within 16 semitones of the bass: raise the bass, or take the chord lower. Further apart, the `jump` rule flags the figure.
- **Hits and stops** follow "Keep the feel" in `arranging-rules.md`: a single note or an octave on the hit, then silence.

## The limits

The check, run with `--intermediate` as your right-hand file says, reports `notes`, `span`, `jump`, `repeat` and `crossing` on this hand; fix them as "Fixing the check" in `arranging-rules.md` says, with the limits below, and `repeat` by holding the note or striking it again on the next beat. It must flag nothing on `LH`: at most 4 keys held, a span up to an octave, short moves between attacks, no key struck again within 150 ms, and the hands apart.

The report says the left hand is written within the intermediate limits.
