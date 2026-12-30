# The left hand, a pianist's accompaniment

The left hand written as a pianist's accompaniment, from the chords and the band's sustained parts, not a band part copied: a low bass and a short chord above it. It stays playable by one hand whatever the right hand is, written within the check's limits or for listening. `arranging-rules.md` gives what every arrangement shares; this file gives this hand.

## Bass and chord

- **Bass and chord, in a pattern of the section's own.** Three parts: a low root, often an octave; a two-note chord just under the right hand, about F3 to C4; a single root or fifth between them. Where each falls in the bar is the pattern's, chosen from `left-hand-patterns.md` by what the drums, the strum and the bass play in that section. Read it before you settle the first figure. The two-note chord holds the chord's third, root and third or third and fifth, and on a `sus4` the fourth, never the third. It takes no tensions, no `9`, `11`, `b9` or `b13`, and a seventh only where the band piano holds it.
- **Don't play the bass guitar's rhythm on one low pitch under a held pad.** The bass keeps to its pattern's places, not to every kick: "The kick is where the bass is struck" in `reading-the-dump.md` gives the bass guitar's rhythm, not this hand's. Only where the kick pattern is the hook, in a riff section, follow the kick, with octaves and single notes and no held chord.
- **Re-strike, don't hold.** Only the lowest root or octave rings through the bar, by the pedal, not by its written length (`span` in "Fixing the check" in `arranging-rules.md`); the chord above it is short and struck again.

## Which notes

- **Take the chord's root, not every bass note.** A bass guitar line that climbs above its home register ("The left hand against the band" in the docs), above a root the band piano holds, is a fill, not a slash bass, even where it holds a note for a beat and "Finding the chord" in `reading-the-dump.md` would put the chord over it. A step between two roots inside a section is the bass guitar's too, though "Finding the chord" marks it `~` in `L`: this hand keeps the root. Follow the bass only where it marks a real slash chord, or walks or climbs into the next section: keep that motion through a turnaround rather than restate the previous root.
- **Only what the band's sustained parts agree on.** The left hand's bass and its two-note chord take only the band piano's held notes, the bass in its home register and the chord marker; a guitar strum's third counts too. The check's harmony-backing list reads this hand against the first three (step 7 of the workflow). A note only a moving line plays, a bass fill, a backing vocal's passing tone or a guitar run, stays out of the left hand, even where the score's chord names it. On a slash chord the two-note chord's upper note is the chord's fifth or root, not the bass note's fifth.
- **Push only with the band or the right hand.** A pattern's own off-beats are chosen for the section's band, so they are no push. Beyond them, push or anticipate only where the band piano or the bass pushes, or the right hand pushes a chord, written as "A push or a fill lands in every hand at once" in `arranging-rules.md` says; otherwise land on the downbeat. Don't invent walk-ups the bass doesn't play.

## Density and register

- **Density rises through the song.** The first verse takes about four or five attacks a bar, as its pattern has them, never a whole-bar pad; a later verse keeps the first's pattern, and takes a different one only where its drums are fuller, or where the piano led the first and the band joins (`piano-led-sections.md`), overriding the bars of a copy (step 5 of the workflow). A chorus strikes about five or six attacks a bar, as the strides and the rolled half-time have them, never fewer than five, and is heavier than the verse before it, through more attacks or through low octaves ("Velocity" in `arranging-rules.md`), which a verse strikes at `0` alone, if at all, so under a verse of rolling eighths it can strike less often; a pre-chorus strikes no less often than the verse before it, about as often as the chorus. A chord or an octave counts as one attack. This outranks the pattern `left-hand-patterns.md` would choose, except where the band itself thins the section (below). No bar takes more than about ten.
- **Drops, builds and hits.** A drop or breakdown holds one bass note or a fifth for the bar; a build strikes it again once, late, at `12`, unless the whole band hits every beat there or the drums fill alone ("Into a section" in `arranging-rules.md`). On a hit, octaves or a power chord, struck together with the right hand, then silence, or the drums' fill where they fill alone after it ("Into a section"); a walk-up on `12` to `14` only where the band plays one. A solo-piano intro or ending may hold its fifths.
- **Register.** The bass about C#1 to C#3, mostly Eb2 to C#3, its low octaves down to about Eb1 in a chorus; the two-note chords about F3 to C4; nothing above about E4, and always below the right hand's lowest note.

## One figure per section

Settle each section's figure, name it under "Left-hand figures" in `notes.md`, and write it the same in every bar, varied only where the band varies. A verse takes one from its first bar to its last, unless the drums or the strum change inside it; a chorus doesn't share its verse's.

## Playable by one hand

The check, run without `--full`, must flag nothing on `LH`. It reports `notes`, `span`, `jump` and `crossing` on this hand; their limits and fixes are in "Fixing the check" in `arranging-rules.md`.

Where your right-hand file runs the check with `--full`, run it once more without `--full` after that run prints `clean`: fix every `LH` finding and ignore the `RH` ones, whose exit 1 is expected there. Then run both again, until the first prints `clean` and the second flags nothing on `LH`.

The report says the left hand is written within the check's limits.
