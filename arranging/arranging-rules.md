# Arranging rules

How to write the score, whatever your front end and your hands: what to keep of the song, what to take from the band, what to leave out, and how to answer each finding of `pianoize check-arrangement`. The workflow gives the commands and the files; this file gives the judgment every arrangement shares, and your front end and your two hand files give the rest. The score format and the check's limits are in pianoize's `docs/arranging.md`, under "The score format" and "Checking".

The goal is a piano arrangement for a falling-notes video, written from the inputs your front end gives, for two hands as your right- and left-hand files write them. A listener should know the song at once and feel its groove, and a viewer should be able to read every note as it falls.

## Keep the feel

- **Keep the signature rhythmic moments**: band hits, stop-time and syncopations. They are what a listener recognises, more than any voicing. Write each on the grid where the dump shows it: a hit at `7` stays at `7`, not on the beat at `8`.
- **A hit** is short notes in both hands at once, low and high. Give it the pedal of its own, lifted at the hit and pressed again, or let it sound dry; the pedal stays down only through hits another instrument holds ("Pedal").
- **A stop** is silence in the accompaniment: end every note before it, and lift the pedal there without pressing again, with an `x` position or `pedal=none`. The melody may go on alone.
- **A push** across a bar line is a chord struck late in the bar before, at `14` say, and held over the bar line. Give the bar a chord at that position (`bar 8 | 0:F 14:G`), so the check reads the pushed notes against the chord they belong to.
- **A push or a fill lands in every hand at once.** Where the band pushes a chord, every hand that sounds it strikes it at the push, and none strikes it again on the downbeat while the pushed chord is held; `M` keeps the sung rhythm. A hand that takes an off-beat stroke from a fill goes back to the beat where the fill is left out. One hand striking a fraction of a sixteenth after the others, or off the beat with nothing in the song answering it, is heard as a wrong beat; a pattern's own off-beats, chosen for the section's band, are not such a stroke. The check doesn't compare the hands' rhythms, so read each push and fill for it.

Made up, from the bars of the example in `reading-the-dump.md`: the hit at 7, then a stop under the melody's pickup:

```
format 1
# Made-up: the two bars of the dump in reading-the-dump.md, the hit at 7, then the stop.
== verse | pedal=chord
bar 1 | F
  M 0:A5:4 4:C6:4 8:A5:4 12:G5:4
  R 0:C5+F5:8 8:C5+F5:4
  L 0:F2:8 8:C3:8
bar 2 | 0:Dm7 7:Bb | pedal=0,7,x8
  M 0:F5:6 12:D5:2 14:F5:2
  R 0:A4+C5:6 7:F4+Bb4+D5:1
  L 0:D2+A2:6 7:Bb1+Bb2:1
```

## Where no one sings

In a section without vocal, an intro, an interlude, a bridge or an ending, an instrument carries the tune, and such a section sounds weaker than the sung ones.

- **The right hand takes the instrument line that carries the tune**, from its `I` line ("The instrument lines" in `reading-the-dump.md`): a brass or synth riff, a guitar or flute lead. Keep its rhythm and its notes, with those "A hook's notes can be split among tracks" in `reading-the-dump.md` adds, and write it as `M`, in the octave the next two rules give, rather than `C`'s top note. Where the lead is an improvised solo that leans on bends and sustain, follow `instrumental-solos.md` instead.
- **In a sung song, the lead sits no lower than the sung melody does.** Where its transcribed octave puts it under the register the melody has in the sung sections around it, move it up by whole octaves, as one line, until it is there; a lead already there or above stays. Left an octave under, it sounds like an inner part, and its section sinks. The transcription's octave for a lead is weak evidence, a distorted guitar's most of all; with a stem table, "Read a lead's listed notes as a line" in `audio-check.md` says when the recording settles it. A section the band's piano leads keeps the piano's octaves, and a song with no sung melody the octave your front end has you choose per section.
- **Two kinds of line are exceptions, even where they carry the section.** Every other lead follows the rule above. Record each under "Melody" in `notes.md` with its octave, and name it in the report. `M` stays on top all the same, but for a low riff's chord notes marked `^`.
  - **A riff the song plays low, well under the voice,** goes up one octave, or stays where it is if it already clears the left hand. `R`'s chords may share its register, struck with its notes, not between them. Take out only a chord note on the riff's own key, one a second from a riff note while both sound, and one above the riff's top note; the left hand stays below both. In a right hand written for listening, mark each chord note over a lower riff note `^`; a playable or intermediate one takes it out. Don't go up a second octave to get clear of the chords: two octaves up, one was heard as too high. Low in the transcription alone is not enough: take a riff as low only where its repeats, or another track doubling it, agree and, with a stem table, the stem doesn't read it higher. In doubt, follow the rule above and name the riff in the report.
  - **A moving line of a bar or two that leads into an instrument's lead,** not into the voice, may sit an octave under the register the rule above gives, where up there it would be as high as the lead it leads into or higher. Thin the chords under it. A held note, or any line into the voice, stays up: held notes lowered there were heard as a sudden fall. A burst follows "Into a section" instead.
- **The voice keeps its last note.** Where the lead comes in while a sung note still holds, in `V` and, with a stem table, in the vocals stem, the sung note stays on `M` to its end, and `M` passes to the lead there, in the register the lead's rule above or its exceptions give. A phrase of the lead's that is over before that end goes on `R` an octave down, under the held note, in its own rhythm; a lead that only holds a note there waits for the end. A phrase that starts under the sung note and runs on past it is never split, its start an octave down on `R` and the rest on `M`: the tune is heard to leap an octave in the middle. End the sung note where that phrase starts, and write the whole phrase on `M`; where it opens on a held note, leave that note out and end the sung note where the phrase first moves. Cut the note there, or where the lead's pickup is what the ear follows, and nowhere else, and name each place in the report. A burst follows "Into a section" instead.
- **Keep the lead's line its own.** A chord struck between two of the lead's notes, its top within a few steps of them, is heard as a note of the line. A rhythm part transcribed on the lead's own track ("A strum and a lead on one track" in `reading-the-dump.md`) is the accompaniment's: its chords stay an octave or more under the lead, a riff kept low excepted, or go to the left hand's figure.
- **A known line is written as the song has it.** A riff, a hook or a composed line keeps its leaps, its repeated notes and its uneven rhythm, not smoothed into a more pianistic one: smoothed, it is further from the song than the transcription's errors left it. Where your prompt gives a stem table, `audio-check.md` says how the recording settles a doubtful note.
- **The left hand** plays there as your left-hand file says, as in the sung sections.

## Into a section

The last bar or two before a section often hold a burst that throws the song into it: a guitar or piano fill, a climbing string or synth run, a glissando, or a drum fill alone. Without it the section enters flat. Read those bars at every entry, its repeats too: their `D` and `I` lines, or `C` without a source, and with a stem table a long note there that may hide a run ("A held note inside a fast figure" in `audio-check.md`).

- **Take the burst that stands out,** one to an entry, as one line. It goes on `M` only where neither the voice nor an instrument's tune sounds; anywhere else the whole of it goes on `R` under the tune, never split between the two. It leads into the section's first note, or into the sung pickup, with no gap but the song's own. What `R` holds gives way to it, and its steps outside the chord are marked `~`. The left hand goes on as its own file says, a bass that walks or climbs into the section included. A fast texture that goes on for more than two bars is no burst: written out, it clutters.
- **Thin it before you leave it out.** Nothing in it is finer than a sixteenth. A faster run or a glissando keeps its direction, its first and last notes and as many of the scale's or the chord's between as the time holds. One that would climb over the tune goes down an octave, the whole run, never single notes of it. Leave it out only where neither works.
- **Only what the song plays.** Where nothing runs into the section, write no run of your own, nor one for a sweep or a riser without clear pitches. With a stem table, read the burst with `read-stem`, and leave it out only where every stem that could hold its instrument is silent there or plainly plays something else: a keyboard can sound in `other` as well as in `piano`. Readings that scatter are what a fast run gives: they don't rule it out.
- **Where the drums fill alone,** no other instrument striking anything but a stray, strike the last chord again with the fill, whether the band's chord still rings there or has stopped: two or three of its notes on `R` and its bass on `L`, on the beats the fill covers, `R` in eighths at most where the snare or the toms get denser. Their sixteenths and rolls are not followed: struck on a piano, they are heard as too many. This wins over a playable hand file's rule to hold a fast repeated figure, but not over the check's limits. A sung note there stays on `M`. A bar where the drums keep their beat is no fill, and a fill under a band that plays on gets no strikes of its own. A band that hits and lets the hit ring is not playing on: a drum fill, not the drums' beat, in the space from one hit to the next, or after the last, is the drums alone, even for half a bar. A note or two that another instrument slips in at the fill's end, leading to the next chord, is taken too. Where the drums are silent too, a chord that still rings is held, and only where nothing rings is it a stop. Where no chord has sounded yet, the drums open the song alone: strike none.

In a section the piano leads, the piano's own fill follows `piano-led-sections.md`; the end of an improvised solo follows `instrumental-solos.md`; a fill the cover renders best is copied from it, as `front-end-cover.md` says; and an intermediate hand's rules on runs and repeats win over these. Record under "Into each section" in `notes.md` what the band plays into each entry, and whether it is taken, thinned or left out, and why.

## Take from the band

With a source, the dump shows the band under `C` in every bar. `C` leaves parts of the band out, as your front end says; take back the ones the song is known by. Record what each section takes under "The band" in `notes.md`.

- **The backing vocal under the melody.** Where `vocal_harmony` sings with the lead, `R` takes its line under `M`, a third or a sixth below, in the octave your right-hand file says. Its notes are chord tones, or passing tones marked `~`. Where it sings above the lead, the lead still goes on `M`, in the octave of the phrase around it: a harmony laid over the lead is heard as the tune, and the lead is lost. The backing line goes on `R` in the nearest octave that puts it under the lead as `M` has it, and stays out where that is the left hand's register. One exception, since there the ear follows the voice that moves: a phrase of its own that the upper voice sings goes on `M`, three notes or more while the lead holds one note for about half a bar or longer, that note under it on `R`, or two notes or more while the lead rests. A pitch struck again over a held lead, a single step or a late start is no such phrase. Voice every repeat of a passage alike.
- **Riffs and fills in the voice's gaps** go on top of the right hand where `V` rests, as "Where no one sings" says of a section.
- **Stops and breakdowns follow the band, not `C`.** Where the drums and the band stop after a hit, end every accompaniment note there, even where `C` lets a chord ring. Where the drums thin to a kick on the downbeat and the band holds its chords, drop the section's running figure: hold the chords, or keep only the figure the band keeps going there.
- **A repeat copies only what repeats.** A copied section takes its source's texture with it: check each copied bar's `D` and `I` lines against its source bar's, and override where the band drops out, holds or changes figure. `check-arrangement --source` lists the copied bars whose band plays much more or much less than their source bar's; a change of figure at the same density it can't see.

## Infer and fill

The transcriptions differ from the song in places: a chord dropped or wrong, a phrase of the melody missing or an octave off, a hit smeared over two attacks. Where the dump is wrong or silent, infer what the song plays from the same passage elsewhere in the song, the bass line, the melody's long notes and the key, and write that. Record each place in `notes.md` with what you inferred and why: the user listens there first.

## Leave out the transcription's errors

- slivers and one-sixteenth blips no other part confirms;
- a very fast run rounded onto the grid into a false line; one the song plays into a section is thinned instead ("Into a section");
- a note off the chord against the other parts;
- a note held on past the band's next chord.

## Velocity

pianoize strikes the melody, `M`, a little louder than every other note, and writes no other dynamics. So whatever you put on `M` is heard as the tune, and a wrong note there stands out; and weight comes from register, doubling and note count. A hit is loud by being many notes at once, low and high. A quiet passage is few notes in the middle register.

## Readable when falling

- **No slivers.** Write nothing much shorter than a sixteenth unless it is a deliberate grace note.
- **One pattern per section.** A left-hand figure kept through a section reads better than a new one every bar.
- **Never one key struck again on every eighth,** even where the band's synth does that: on a piano it sounds like a stuck note, and as it falls it reads as one. A chord struck through a drum fill ("Into a section") is the exception.

## Pedal

- `chord`, the default, changes the pedal at each chord: right for most bars. It lifts at the bar line too, so a bar on the same harmony as the bar before lifts there for nothing, and a passage written that way sounds empty. Let the harmony ring: give such a bar `hold`, which lifts nowhere in it, so the pedal changes only where the harmony does. A bar that changes chord partway through isn't held, since a held bar never lifts: write its positions as a list, `8` for one that keeps the harmony up to a change at 8. And `hold` rings only after a bar whose pedal ends down, `chord` or a list whose last position presses again: after a stop or a `none` bar it stays up, so the bar after a stop starts the pedal again with `chord`.
- A list where the hits need it: `0,7,x8` changes at the downbeat and at a hit at 7, then lifts at 8 for a dry stop. A hit or a stop inside a held stretch still keeps its own pedal, as "Keep the feel" says, except hits another instrument holds through, below: give that bar a list, since `hold` itself can't lift.
- `none` for stop-time and for passages that must sound dry, and for short detached chords repeated on one harmony, as a band's piano often plays a pre-chorus: they are played dry, and pedalling each one holds what the player lets go.
- Hits on one harmony that another instrument holds through, as the strings may under a section's last hits, keep the pedal down from the first to the last, though the piano and the guitar strike them short: it changes where that harmony starts, with `chord` or a list, and the bars after are `hold`.
- pianoize itself lifts the pedal where a note would ring a semitone or a minor ninth against one the pedal is holding; leave that to it. But where a last chord rings on under a figure played after it, each lift drops the chord: end those bars' pedal in `!`, `chord!` in the bar it is struck in, or a list with the strike's place, `0,8!`, where it is struck partway through, and `hold!` in the bars after, which turns pianoize's lifts off there. The chord and the figure keep their short lengths, but the build, and the pedal with it, ends a beat after the last note does: hold the figure's last note, or the chord's bass, as long as the chord should ring.

## Chords and passing tones

- **Write the chord the notes say, not the marker's guess.** Decide it from the bass and the long notes ("Finding the chord" in `reading-the-dump.md`), and keep `notes.md`'s chord per bar in step with the score.
- **Position a change where the bass moves** (`0:Am 8:G/B`), and use a slash chord for an inversion or a moving bass.
- **Use the qualities the docs' table lists**, and tensions in parentheses where the accompaniment plays them (`Am7(9)`).
- **A quality the table lacks**, such as a plain diminished triad, `sus2` or `7#9`, doesn't stop the run. Write the nearest quality whose tones you play (a diminished triad as `dim7` or `m7b5`, `sus2` as `add9`), mark any chord tone outside it `~` (the `#9` over a `7`), and record the place under "Gaps" in `notes.md`, naming the quality the song needs. The table can gain it later.
- **Mark a passing tone `~`** on `R` or `L`: a note off the chord on purpose, such as a step in a walking bass or a neighbour note. A note that clashes for a whole beat is no passing tone: it is a wrong chord or a wrong note.

## Fixing the check

Each finding names its bar, position, hand and rule. The limits below are the advanced level's, the check's default; a hand file that runs it with `--level intermediate` gives that level's own, and the fixes stay the same. Fix every flagged one; never quiet the check by marking notes `~` that aren't passing tones or by moving the melody off `M`.

- **`notes`, `N held`:** more than seven keys in one hand at an attack, notes still held from earlier attacks included. End the held notes before the attack, or drop doubled and inner notes.
- **`notes`, `struck twice`:** one pitch struck twice in one hand at one tick, mostly `M` doubled on `R`. Drop the `R` note, or move it an octave down.
- **`span`:** a hand's held keys wider than a twelfth (flagged) or a tenth (listed). Move the outer note an octave in, drop it, or end a held note sooner. A listed span may stay where the music needs it, now and then.
- **`jump`:** a hand's attack moving too far too fast from its previous one, measured between the middles of the two attacks: 19 semitones or more in under 0.2 s, 26 or more in under 0.36 s, or more than 36 at any speed. Voice the chord near the one before, keep the figure compact, or drop the note that stretches the leap.
- **`repeat`:** with `--level intermediate` only, one key struck again in one hand too soon after its previous attack. Hold the note instead, or strike it again on the next beat.
- **`crossing`:** the left hand's top at or above the right hand's bottom. Move the left-hand note an octave down or the `R` note up, or end the earlier note before the other hand's attack.
- **`melody`:** an `M` note under another right-hand note: an `R` note above the melody, struck with it or while it is held, an `R` note still held above a new `M` note, or two `M` notes at once. Voice `R` under the melody, end the held note before the `M` attack, or keep one `M` note and move the other to `R` under it. Mark a note `^`, over the melody on purpose, only where `piano-led-sections.md`, `right-hand-taking-away.md` or "Where no one sings", for a low riff, allows it.
- **`harmony`:** an `R` or `L` note outside its chord at its onset. Decide what is wrong: the note (move it to a chord tone), the chord (the notes say another: fix the chord, and `notes.md`), the chord's position (the change comes earlier or later), or nothing, because it is a real passing tone: mark it `~`.
