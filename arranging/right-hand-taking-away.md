# The right hand, by taking away

The method of a full arrangement of a game's own notes, for listening, not for playing. It covers both hands; `left-hand-taking-away.md` adds what is the left's. The other full arrangement chooses what to take from the band. This one starts from every note the game plays and takes away what is too much on a piano. Where this file and `arranging-rules.md` disagree, this file wins: it keeps repeated keys and short notes the game plays, and beside the ending it writes nothing the game doesn't, so a drum fill gets no chord strikes.

It is dumped with `--every-note --velocity` and checked with `--full`.

## 1. Write everything

Before step 4 of the workflow, write `<out>/first-score.txt`: every melodic note of the source, at its own pitch, time and length, the drums left out. Write it, and the scores after it, with a small script kept in `<out>` that reads `<source>` itself, since the dump rounds times to half-sixteenths: `uv run --project '<root>' python '<out>/<script>.py' '<source>' '<out>'`, where `mido` is installed and `<root>` is the directory above `arranging/`. It takes both paths as arguments and holds none of its own, so that a copy of it in another directory can't write over this version. If a sandbox blocks the command, request approval to run it outside, as for pianoize. pianoize still builds the MIDI. Build it to `<out>/first.mid` and compare it with the source note by note: none missing, none extra. It needn't pass the check. Every later change goes into the script, since an edit of `score.txt` made by hand is lost at its next run: say in `notes.md` how to run it.

## 2. Take away what is too much

Step 4 of the workflow is this, a section at a time, in the order below. The check flags the sections you haven't reached too: fix those you have, and the whole at the end.

1. **Echo.** A track that only copies another a moment later goes whole. A soft repeat of a key just struck is joined to the strike before it, which then lasts to the repeat's end.
2. **One key once.** Where two tracks strike one key together, keep it in the line that needs it to stay a line.
3. **Rattle.** A key struck again so fast that it blurs into a clatter: join the strikes, or keep the ones on the beats. A loud burst that carries the rhythm, a triplet in the chords say, can go either way: decide it, keep whole on one hand's keys what you keep, never split between the hands, and name it in the report.
4. **A line over the tune.** Compare each line's velocity and place with the tune's. The piano plays everything at nearly one level, so a faint line rises to the tune's strength.
   - Far softer than the tune and above it, it is a colour: take it out whole, or it becomes a second tune on top.
   - About as loud as the tune and above it, it is a real part. Take it out whole where the passage is dense, so that the tune is on top; keep it, marked `^`, where there is room. Name it in the report either way.
   - Under the tune, it stays, however soft.
5. **On the tune.** A backing note on the key the tune is striking or holding, or a second from it while both sound.
6. **Mud.** An octave double that adds only weight, and close notes low in the bass. Keep the double that holds the tune clear of a line in a fuller register.
7. **Density, last.** Look again at what is left. Where a passage is still crowded, take single notes out of its accompaniment, softest first. Where it has opened up, stop: a soft note may stay there if the passage is better for it, an echo included.

How to weigh a note:

- **Velocity ranks the candidates and never decides alone.** Use no cut-off: the same velocity can go in a crowded bar and stay in an open one. A loud note needs a stronger reason to go than a soft one.
- **Dense or sparse** is judged by the half bar, on the ear and on the falling-notes screen: how many notes, how many of its sixteenths are struck, and above all whether anything else moves there in that register.
- **A soft note you keep is struck as hard as the notes around it.** Keep it only where it still sounds right so.
- **A line goes for a whole passage or not at all.** The steps above may thin a line that stays, never so much that it can't be followed from its first note to its last, however soft the game plays it. Several can go on at once where the game has several.
- **Two things are no reason:** that hands couldn't play it, and that there are enough lines already.

## 3. Leave the rest alone

- **Keep each note's octave, onset and rhythm.** Lengths may change: a strike rings through its removed echo, and a note ends where it would sit on a neighbour.
- **The tune may go up an octave,** as one line for a whole section, where other parts of its register would bury it. The game keeps them apart by timbre, which one piano can't. Say so in the report. Move no other line, a voice that seems an octave off included: name that one in the report.
- **Put nothing in the space a removed line leaves** unless the game plays it there. Bring back a note you took out only for the sake of a line that is now gone.
- **Treat a passage that comes again as you treated it the first time,** where the game plays the same.

## The right hand

`M` takes the tune, one note at a time, and `R` the other parts above about middle C. A note over the tune, kept as "2. Take away what is too much" says, is marked `^`, on `L` as on `R`. The game's notes outside the chord are its own: mark them `~`.

## Record and report

- **`<out>/removed.json`:** every removed note, with its bar and position in the source, its track, pitch, velocity and reason, so that a revision can bring one back.
- **`notes.md`,** under "Taken away": the method, the counts by reason, and per section what went and why; under "Least sure", the places you would look at first.
- **The report** adds: the notes in the source, the notes kept and the counts by reason; each line taken out whole or kept over the tune, and each burst joined or kept, by bar and time, for the user to call missed, right or too much; and the places you were least sure of.

It also says that the right hand is written for listening, not for playing.
