"""The cover and the melody bar by bar as text: an arranging agent's only view of the song. Every
tick is rounded to the nearest half-sixteenth before its bar is taken, so an onset played just
ahead of a bar line reads on the downbeat it anticipates. A triplet's onsets on the `C` and `I`
lines print on thirds of a sixteenth instead (_sixths)."""

import math
from collections import defaultdict
from collections.abc import Iterator

import mido

from . import bars, notes
from .bars import halves, nearest
from .evidence import markers
from .finding import clock
from .melody import _DRUM_CHANNEL, pitch_name

# General MIDI percussion keys by printed name; every other key reads as `other`.
DRUM_GROUPS = {
    "kick": {35, 36},
    "snare": {38, 40},
    "hihat": {42, 44, 46},
    "cymbal": {49, 51, 57},
}
_OTHER = "other"
# A `C` or `I` onset prints on a third of a sixteenth where its quarter-note beat holds a
# triplet: two onsets of its line within _THIRD_WINDOW of a third, one a third past a sixteenth
# and one two thirds past. The window is half the distance from a third to the nearest
# half-sixteenth, so an onset this near a third is always nearer it than the half grid; a
# transcribed triplet note can sit about a fifteenth of a sixteenth off its third, which a
# tighter window would miss. Both kinds are required: sixteenths played a steady third late put
# every onset a third past a sixteenth and none two thirds past, so they keep the half grid.
# Within such a beat, an onset within _SNAP of a third the beat strikes goes onto it too, so a
# chord one of whose notes was transcribed a little further off still prints as one attack; a
# third the beat doesn't strike takes none, so a straight note played late keeps the half grid.
# An onset halfway between two sixteenths is _SNAP from a third and keeps the half grid.
_THIRD_WINDOW = 1 / 12
_SNAP = 1 / 6


def _later(value: float) -> int:
    """The nearest integer, a tie going later, as `halves` rounds."""
    return math.floor(value + 0.5)


def _sixths(meter: bars.Meter, ticks: list[int]) -> list[int]:
    """Each of a line's onset ticks in sixths of a sixteenth from tick 0: its half-sixteenth
    (`halves`) times 3, or, in a quarter-note beat that holds a triplet (_THIRD_WINDOW), the
    third of a sixteenth the beat strikes that it is within _SNAP of, times 2. Eighth-note
    triplets, three onsets a beat, so print at 0, 1.333 and 2.667 rather than the 0, 1.5 and 2.5
    the half grid bends them to."""
    sixteenth = meter.sixteenth_ticks
    beat_ticks = 4 * sixteenth

    def beat(tick: int) -> tuple[int, int]:
        bar, into = divmod(tick, meter.bar_ticks)
        return bar, into // beat_ticks

    def third_of(tick: int, window: float) -> int | None:
        third = _later(3 * tick / sixteenth)
        if third % 3 and abs(tick / sixteenth - third / 3) <= window:
            return third
        return None

    struck: defaultdict[tuple[int, int], set[int]] = defaultdict(set)
    for tick in ticks:
        third = third_of(tick, _THIRD_WINDOW)
        if third is not None:
            struck[beat(tick)].add(third)
    found = []
    for tick in ticks:
        here = struck[beat(tick)]
        third = third_of(tick, _SNAP - 1e-9) if {t % 3 for t in here} == {1, 2} else None
        found.append(2 * third if third in here else 3 * halves(meter, tick))
    return found


def _length(meter: bars.Meter, on: int, off_tick: int, struck: set[int]) -> int:
    """A note's length in sixths of a sixteenth, from its onset in sixths, `on`, to its end. The
    end is the third of a sixteenth it is within _THIRD_WINDOW of where its line strikes that
    third, `struck` (sixths), and the length then comes to whole thirds, so each note of a
    triplet reads `1.333`; for a note starting on a third, also where the third is nearer than
    the half grid. Otherwise the end is its rounded half-sixteenth, as everywhere else, and a note
    from a third to the half grid reads in sixths, `1.167`. Never negative."""
    at = off_tick / meter.sixteenth_ticks
    third = _later(3 * at)
    half = 3 * halves(meter, off_tick)
    struck_there = third % 3 and abs(at - third / 3) <= _THIRD_WINDOW and 2 * third in struck
    if struck_there and (2 * third - on) % 2 == 0:
        return max(0, 2 * third - on)
    if on % 3 and third % 3 and abs(at - third / 3) < abs(at - half / 6):
        return max(0, 2 * third - on)
    return max(0, half - on)


def _number(sixths: int) -> str:
    """Sixths of a sixteenth as the dump prints a position or a duration: `9.5` on the half grid,
    `9.333` on a third."""
    return f"{sixths / 6:g}" if sixths % 3 == 0 else f"{sixths / 6:.3f}"


def _drum_hits(source: mido.MidiFile) -> Iterator[tuple[float, str]]:
    """(seconds, group) of every strike on the drum channel of any track. A drum's note-off means
    nothing, so there is no pairing."""
    segments = notes.tempo_map(source)
    for track in source.tracks:
        tick = 0
        for message in track:
            tick += message.time
            if (
                message.type == "note_on"
                and message.velocity > 0
                and message.channel == _DRUM_CHANNEL
            ):
                group = next((n for n, keys in DRUM_GROUPS.items() if message.note in keys), _OTHER)
                yield notes.seconds_at(segments, source.ticks_per_beat, tick), group


def lines(
    cover: mido.MidiFile,
    melody: mido.MidiFile | None,
    bar_range: tuple[int, int] | None = None,
    source: mido.MidiFile | None = None,
    every_bar: bool = False,
    drums: bool = False,
    every_note: bool = False,
    velocity: bool = False,
) -> list[str]:
    """Per bar, `=== bar N  m:ss.ss` and the markers starting in it, a `C` line of the cover's
    attacks and a `V` line of the melody, positions and durations in sixteenths. With `source`,
    tsumugi's transcription, a bar whose `V` line is empty, or with `every_bar` any bar, gets an
    `I` line per named track of the source that strikes a note in it, drums left out, in the
    source's order: the track's name and its top line, the highest note of each attack, or with
    `every_note` each attack's every note, by pitch, comma-separated; with `velocity` each note's
    velocity follows its duration, as on the `C` line. With `drums` too, a `D`
    line follows every `V` line: the source's drum hits, kick, snare, hihat, cymbal then other,
    each group a name and its positions in sixteenths, groups two spaces apart, `D ` for a bar
    without hits. The melody, the markers and the source are placed by their
    seconds on the cover's tempo map. Bars run from 1 to the cover's last, or past it to the last
    any note or marker rounds into; `bar_range`, first and last inclusive, keeps the bars of it
    that exist. Without a `melody`, as on an instrumental, every `V` line is empty and, with a
    `source`, every bar gets its `I` lines."""
    meter = bars.meter(cover)
    per_bar = 6 * meter.sixteenths_per_bar  # sixths of a sixteenth, the `C` and `I` lines' unit

    def place(tick: int) -> tuple[int, str]:
        """The 1-based bar of a rounded tick and its position, `pos:`."""
        bar, sixteenths = nearest(meter, tick)
        return bar, f"{sixteenths:g}:"

    heads: defaultdict[int, list[str]] = defaultdict(list)
    # bar -> sixths of a sixteenth into it -> (pitch, duration, velocity) of each note struck there
    struck: defaultdict[int, defaultdict[int, list]] = defaultdict(lambda: defaultdict(list))
    sung: defaultdict[int, list[str]] = defaultdict(list)
    for seconds, text in markers(cover):
        bar, pos = place(notes.tick_at(cover, seconds))
        # A line break in a marker would start a line the agent cannot place, and a run of
        # spaces would read as the gap between two header fields.
        heads[bar].append(pos + " ".join(text.split()))
    played = notes.read(cover)
    onsets = _sixths(meter, [note.on_tick for note in played])
    struck_at = set(onsets)
    for note, on in zip(played, onsets, strict=True):
        length = _length(meter, on, note.off_tick, struck_at)
        struck[on // per_bar + 1][on % per_bar].append((note.pitch, length, note.velocity))
    for note in notes.read(melody) if melody is not None else []:
        on, off = notes.tick_at(cover, note.onset), notes.tick_at(cover, note.offset)
        bar, pos = place(on)
        sung[bar].append(
            f"{pos}{pitch_name(note.pitch)}({(halves(meter, off) - halves(meter, on)) / 2:g})"
        )
    segments = notes.tempo_map(cover)
    # bar -> an `I` line, without its `I `, per track of the source striking in it, in order
    instruments: defaultdict[int, list[str]] = defaultdict(list)
    for index, track in enumerate(source.tracks if source else []):
        name = " ".join(track.name.split())  # as a marker's text, so a name reads as one field
        if not name:
            continue
        # as `struck`, for this track
        attacks: defaultdict[int, defaultdict[int, list]] = defaultdict(lambda: defaultdict(list))
        # tick_in on the one map: tick_at would rebuild it for each of a band's many notes.
        line_notes = [
            (
                note.pitch,
                notes.tick_in(segments, meter.ticks_per_beat, note.onset),
                notes.tick_in(segments, meter.ticks_per_beat, note.offset),
                note.velocity,
            )
            for note in notes.read(source, [index])
        ]
        onsets = _sixths(meter, [on_tick for _, on_tick, _, _ in line_notes])
        line_at = set(onsets)
        for (pitch, _, off_tick, struck_with), on in zip(line_notes, onsets, strict=True):
            length = _length(meter, on, off_tick, line_at)
            attacks[on // per_bar + 1][on % per_bar].append((pitch, length, struck_with))
        for bar, chords in attacks.items():
            line = [
                f"{_number(at)}:"
                + ",".join(
                    f"{pitch_name(p)}({_number(d)}{f',{v}' if velocity else ''})"
                    for p, d, v in (sorted(chord) if every_note else [max(chord)])
                )
                for at, chord in sorted(chords.items())
            ]
            instruments[bar].append("  ".join([name, *line]))

    # bar -> group -> half-sixteenths into it
    hits: defaultdict[int, defaultdict[str, set[int]]] = defaultdict(lambda: defaultdict(set))
    for seconds, group in _drum_hits(source) if drums and source else []:
        half = halves(meter, notes.tick_in(segments, meter.ticks_per_beat, seconds))
        hits[half // (2 * meter.sixteenths_per_bar) + 1][group].add(
            half % (2 * meter.sixteenths_per_bar)
        )

    last = max([bars.bar_count(cover, meter), *heads, *struck, *sung, *instruments, *hits])
    first, final = bar_range or (1, last)
    found: list[str] = []
    for bar in range(max(first, 1), min(final, last) + 1):
        start = notes.seconds_at(segments, meter.ticks_per_beat, (bar - 1) * meter.bar_ticks)
        found.append("  ".join([f"=== bar {bar}", clock(start), *heads[bar]]))
        attacked = [
            f"{_number(at)}:"
            + ",".join(f"{pitch_name(p)}({_number(d)},{v})" for p, d, v in sorted(chord))
            for at, chord in sorted(struck[bar].items())
        ]
        found.append("C " + "  ".join(attacked))
        found.append("V " + "  ".join(sung[bar]))
        if drums:
            groups = [
                " ".join([name, *(f"{half / 2:g}" for half in sorted(hits[bar][name]))])
                for name in [*DRUM_GROUPS, _OTHER]
                if hits[bar][name]
            ]
            found.append("D " + "  ".join(groups))
        if every_bar or not sung[bar]:
            found += ["I " + line for line in instruments[bar]]
    return found
