"""The copied bars whose band plays much more or much less than in the bar they were copied from:
a copy takes its source bar's texture, so where the band joins, drops out or thickens in the
repeat, the copy no longer follows it. Read from tsumugi's transcription, evidence to weigh,
never flagged."""

from collections import Counter
from dataclasses import dataclass

import mido

from . import evidence
from .arrangement import Score
from .bars import Meter, halves
from .dump import _drum_hits
from .notes import tick_in
from .stems import _STEM_CLASSES

DRUMS = "drums"
# A part differs when, in one of the two bars, it strikes at least DENSE_MIN attacks and at
# least DENSER times as many as in the other: a part that enters or stops, or a bass going from
# held notes to eighths. A transcribed part, the band piano most often, varies up to about twice
# its count from one repeat to the next, which is no change of texture.
DENSE_MIN = 4
DENSER = 3


@dataclass(frozen=True)
class Item:
    bar: int
    source: int
    parts: tuple[tuple[str, int, int], ...]  # (part, attacks in the copy, in its source bar)


def _attacks(
    source: mido.MidiFile, meter: Meter, tempo_map: list[tuple[int, float, int]]
) -> dict[str, Counter[int]]:
    """Per part, its attacks per bar: the distinct half-sixteenths its notes start on, placed by
    their seconds on the cover's tempo map. The parts are the source's named tracks but the
    voices, and the drums, every strike on the drum channel, as one part."""
    voices = set(_STEM_CLASSES["vocals"])
    found: dict[str, Counter[int]] = {}

    def add(part: str, starts: set[int]) -> None:
        bars = found.setdefault(part, Counter())
        for start in starts:
            bars[start // (2 * meter.sixteenths_per_bar) + 1] += 1

    def place(seconds: float) -> int:
        return halves(meter, tick_in(tempo_map, meter.ticks_per_beat, seconds))

    # In the source's order; a name two tracks share is one part, as the dump reads it.
    names = dict.fromkeys(
        t.name for t in source.tracks if t.name and t.name not in voices | {DRUMS}
    )
    for name in names:
        add(name, {place(note.onset) for note in evidence.track_notes(source, name)})
    add(DRUMS, {place(seconds) for seconds, _ in _drum_hits(source)})
    return {part: bars for part, bars in found.items() if bars}


def _differs(copy: int, original: int) -> bool:
    denser, sparser = max(copy, original), min(copy, original)
    return denser >= DENSE_MIN and denser >= DENSER * sparser


def items(
    score: Score, meter: Meter, tempo_map: list[tuple[int, float, int]], source: mido.MidiFile
) -> tuple[list[Item], int]:
    """The copied bars whose band differs from their source bar's, by bar, each with the parts
    that differ in the source's track order, drums last; and the count of copied bars."""
    attacks = _attacks(source, meter, tempo_map)
    copied = [bar for bar in score.bars if bar.copied_from is not None]
    found = []
    for bar in copied:
        parts = tuple(
            (part, bars[bar.number], bars[bar.copied_from])
            for part, bars in attacks.items()
            if _differs(bars[bar.number], bars[bar.copied_from])
        )
        if parts:
            found.append(Item(bar.number, bar.copied_from, parts))
    return found, len(copied)


def report(found: list[Item], copied: int) -> str | None:
    """A line per copied bar that differs, `bar N  copy of S  PART A/B …`, A the part's attacks
    in the copy and B in its source bar, then `copies against the band: K of C differ`; None for
    a score that copies no bar."""
    if not copied:
        return None
    lines = []
    for item in found:
        parts = "  ".join(f"{part} {here}/{there}" for part, here, there in item.parts)
        lines.append(f"bar {item.bar}  copy of {item.source}  {parts}")
    lines.append(f"copies against the band: {len(found)} of {copied} differ")
    return "\n".join(lines)
