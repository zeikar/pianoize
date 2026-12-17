# The right hand, intermediate

The right hand for an intermediate pianist, about ABRSM grade 3 to 5: the melody on top with little under it, comfortable to play, not a score that only looks impressive. Simplify the technique, not the song: the melody, the harmony, the signature rhythms and motifs, the phrasing and the structure stay as the song has them. `arranging-rules.md` gives what every arrangement shares; this file gives this hand, and where the two differ on how much to take, this file wins.

The dump runs without `--every-note`. The check runs with `--level intermediate`, and the arrangement is clean when it flags nothing.

## The melody and what sits under it

- **The melody is the top right-hand note,** one `M` note at a time, nothing on `R` above it while it sounds, in the octave your front end gives. It is the song's melody: its pitches and contour are never rewritten, replaced or embellished.
- **Under it, at most one or two notes on `R`,** chord tones within about a sixth below the melody, struck with a melody note on a strong beat or held under a long one. Many melody notes need nothing under them.
- **No octave doubling of a running melody.** Double a long note, a chorus's peak or a hit, now and then, where the hand is still.
- **Keep the hand in one position** through a phrase: notes under the melody that its fingers reach from where they are, not a new shape on every note.

## How much it takes

- **From the band, only what the song is known by and the hand can carry:** a signature riff or fill in the voice's gaps, written as `M` where no one sings ("Where no one sings" in `arranging-rules.md`). No backing-vocal line, counterline or band layer on `R`: this overrides "Take from the band" in `arranging-rules.md`.
- **Fast ornaments, runs and repeated notes go to their main notes.** A run becomes its first and last notes or the beat's note; a grace note goes unless it is the hook; a note the band repeats fast is held, or struck once a beat.
- **A melody's fast repeats on one pitch,** syllables sung on one note faster than the `repeat` limit, are merged into one held note, or struck once a beat. Its pitches stay; record each merged place under "Melody left out" in `notes.md`, since the check's vocal-notes list names the syllables merged.
- **Every note has a purpose.** Fullness comes from register and the left hand, not from notes added to sound sophisticated. When in doubt, take the simpler playable choice.
- **A chorus may be a little fuller than a verse** ("One velocity" in `arranging-rules.md`): one more note under the melody on its strong beats, still within the limits.

## The limits

The check, run with `--level intermediate`, reports `notes`, `span`, `jump` and `repeat` on this hand, and `crossing`, on `LH`, where the left hand reaches it. Fix them as "Fixing the check" in `arranging-rules.md` says, with these limits:

- **At most 4 keys held** at an attack, the melody's held notes included.
- **A span up to an octave:** wider is flagged; a major seventh or an octave is listed, and may stay where the music needs it, now and then.
- **Short moves:** 12 semitones or more in under 0.25 s, 17 or more in under 0.5 s, or more than 24 at any speed is flagged. Keep a phrase in one register, and move between phrases, in a rest.
- **`repeat`:** one key struck again within 150 ms. Hold the note instead, or strike it again on the next beat.
- **The hands stay apart:** the right hand's bottom above the left hand's top at every moment.

The report says the right hand is written within the intermediate limits.
