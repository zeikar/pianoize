"""The band piano's notes a score leaves out, for the sections where both hands are the piano's own
part: listed for the arranger to add or justify, never flagged. The transcription is placed as the
dump places it, by its seconds on the cover's tempo map, each onset rounded to the nearest
half-sixteenth, and a note shorter than playability.SUNG_MIN is a sliver, not read. A score note of
either hand plays a transcribed one of its pitch when they start within NEAR_HALVES of each other:
nearest pairs first, and each score note plays one, so a struck-again key needs its own note. A
transcribed note left is listed, with the octave it is played in when a score note that plays
nothing else has its pitch class there."""

from bisect import bisect_left
from dataclasses import dataclass

import mido

from . import evidence
from .arrange import separate_restrikes
from .arrangement import Score, notes_of
from .bars import Meter, halves
from .finding import clock
from .melody import pitch_name
from .notes import tick_in
from .playability import SUNG_MIN

NEAR_HALVES = 2  # a sixteenth: a part transcribed off the grid is written on it


@dataclass(frozen=True)
class Item:
    on: int  # half-sixteenths from the start
    length: int
    start: float  # seconds
    pitch: int
    played: int | None  # the pitch in another octave that stands for it


def _pairs(
    wanted: list[tuple[int, int]], played: list[tuple[int, int]], same: int
) -> dict[int, int]:
    """The score note that plays each transcribed one, as indices, pitches compared modulo `same`,
    nearest onsets first, then nearest pitches. `played` is by onset."""
    onsets = [on for on, _ in played]
    near = []
    for i, (on, pitch) in enumerate(wanted):
        for j in range(bisect_left(onsets, on - NEAR_HALVES), len(played)):
            if onsets[j] > on + NEAR_HALVES:
                break
            if (played[j][1] - pitch) % same == 0:
                near.append((abs(onsets[j] - on), abs(played[j][1] - pitch), i, j))
    paired: dict[int, int] = {}
    taken: set[int] = set()
    for _, _, i, j in sorted(near):
        if i not in paired and j not in taken:
            paired[i] = j
            taken.add(j)
    return paired


def items(
    score: Score,
    meter: Meter,
    tempo_map: list[tuple[int, float, int]],
    source: mido.MidiFile,
    track: str,
    bars: tuple[int, int],
) -> tuple[list[Item], int]:
    """The notes of the source's `track` starting in `bars` that the score doesn't play, by time
    then pitch, and the count of those read. A track the source lacks raises EvidenceError."""
    bar = 2 * meter.sixteenths_per_bar
    low, high = (bars[0] - 1) * bar, bars[1] * bar
    read = []
    for note in evidence.track_notes(source, track):
        if note.offset - note.onset < SUNG_MIN:
            continue
        on, off = (
            halves(meter, tick_in(tempo_map, meter.ticks_per_beat, seconds))
            for seconds in (note.onset, note.offset)
        )
        read.append((on, note.pitch, max(off - on, 1), note.onset))
    read.sort()
    built = separate_restrikes(notes_of(score, meter), meter)
    played = sorted((halves(meter, note.on_tick), note.pitch) for note in built)
    # Every transcribed note is paired, so one just outside the bars keeps the score note it has.
    exact = _pairs([(on, pitch) for on, pitch, _, _ in read], played, 128)
    spare = [note for j, note in enumerate(played) if j not in set(exact.values())]
    left = [i for i in range(len(read)) if i not in exact]
    other = _pairs([read[i][:2] for i in left], spare, 12)
    found = []
    for k, i in enumerate(left):
        on, pitch, length, start = read[i]
        if low <= on < high:
            stands = spare[other[k]][1] if k in other else None
            found.append(Item(on, length, start, pitch, stands))
    return found, sum(low <= on < high for on, _, _, _ in read)


def report(found: list[Item], read: int, meter: Meter) -> str:
    """A line per note left out, `bar N pos P  m:ss.ss  B3 (D)`, then `  as B2` when another octave
    stands for it; then `piano: K of N notes not played at
    their pitch, J of them in another octave`."""
    lines = []
    for item in found:
        bar, rest = divmod(item.on, 2 * meter.sixteenths_per_bar)
        stands = "" if item.played is None else f"  as {pitch_name(item.played)}"
        lines.append(
            f"bar {bar + 1} pos {rest / 2:g}  {clock(item.start)}  {pitch_name(item.pitch)} "
            f"({item.length / 2:g}){stands}"
        )
    octaves = sum(item.played is not None for item in found)
    lines.append(
        f"piano: {len(found)} of {read} notes not played at their pitch, {octaves} of them in "
        "another octave"
    )
    return "\n".join(lines)
