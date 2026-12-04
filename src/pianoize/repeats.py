"""The sung notes one repeat of a phrase has and another lacks, listed for the arranger to weigh and
never flagged: the words differ between verses, so a singer can add or drop a note, and a note the
transcription lost in every repeat is in none of them. The melody is kept to one voice and to notes
of playability.SUNG_MIN or more, as check-arrangement --melody reads it, and placed as the dump
places it: by its seconds on the cover's tempo map, rounded to the nearest half-sixteenth. Then:

- the melody is laid over itself, later by 1, 2, 3, … whole bars. Two notes match when their pitch
  is the same and they start within NEAR_HALVES of each other, nearest pairs first, each note once;
- a stretch repeats where the matches outweigh the rest: along the bars a matched pair counts 2, a
  note without one -1, and a stretch is the best run of that sum, ended once it falls DROP below
  its best or to nothing, and cut every time it reaches the distance it was laid over. Each piece
  needs FEWEST matched pairs and a SHARE of its notes matched. Where two stretches compare
  overlapping bars with overlapping bars, the one with the higher sum stays, and on a tie the
  smaller distance;
- a stretch is widened at both ends to the farthest matched pair of the phrase it stops in, at most
  a bar, where a phrase ends at a rest of a quarter or more on both sides. The sum can end at a
  match with misses after it, so a note lost among a phrase's last ones would fall outside it. One
  before a repeat's first matched note or after its last is still outside;
- matched notes are one sung note, across all its repeats. Where a repeat compared with one of its
  occurrences has none, what the repeat has there decides. A note of its pitch held through half of
  it or more, and matched itself, is a syllable the transcription may have merged: listed, since a
  pitch reading can't tell. A note of its pitch there without a match is the note itself, sung
  earlier or later: not listed. Another
  pitch struck there is another line, and another pitch held or a rest is a note it may not sing:
  with a stem table, each is listed only where the vocals sound the note's pitch there: as their
  main pitch, or reached late (_late), since a singer often reaches a note late; without one, the
  struck pitch is not listed and the other two are."""

from bisect import bisect_left
from dataclasses import dataclass

from . import melody, stems
from .bars import Meter, halves
from .finding import clock
from .melody import pitch_name
from .notes import seconds_at, tick_in
from .playability import SUNG_MIN

# A sixteenth, about how far apart two repeats' onsets land, and the half the rounding can add.
NEAR_HALVES = 3
REST_HALVES = 8  # a quarter's rest ends a phrase: a breath, longer than a consonant's gap
FEWEST = 4  # matched pairs: three notes of a scale recur by chance
SHARE = 5 / 6  # of a stretch's notes matched: below it the two are two lines, not one sung twice
DROP = 2 * 3  # three matches' worth: what follows is another line
# Half a sixteenth, the dump's finest step: a note reached late holds its pitch that long in one
# unbroken run, where vibrato on the next semitone touches it only in scattered frames.
LATE_HALVES = 1


@dataclass(frozen=True)
class Sung:
    """A sung note in half-sixteenths from the start, and its seconds."""

    on: int
    off: int
    pitch: int
    start: float
    end: float


@dataclass(frozen=True)
class Stretch:
    first: tuple[int, int]  # the earlier side, in half-sixteenths, from its first onset to its last
    shift: int  # how much later the other side is, more than the side is long
    pairs: tuple[tuple[int, int], ...]  # the matched notes' indices, in both sides
    score: int

    @property
    def second(self) -> tuple[int, int]:
        return self.first[0] + self.shift, self.first[1] + self.shift


@dataclass(frozen=True)
class Gap:
    """A repeat without the note: where it would sound, up to the next onset there, the index of
    the note it has there, or None, and whether it is listed only as the note reached late."""

    on: int
    off: int
    covered: int | None
    late: bool = False


@dataclass(frozen=True)
class Item:
    has: tuple[int, ...]  # the indices of the note's occurrences, by time
    gaps: tuple[Gap, ...]


def read(sung, meter: Meter, tempo_map: list[tuple[int, float, int]]) -> list[Sung]:
    found = []
    for note in melody.monophonic(melody.notes(sung)):
        if note.offset - note.onset < SUNG_MIN:
            continue
        on, off = (
            halves(meter, tick_in(tempo_map, meter.ticks_per_beat, seconds))
            for seconds in (note.onset, note.offset)
        )
        found.append(Sung(on, max(off, on + 1), note.pitch, note.onset, note.offset))
    return found


def _bar(meter: Meter) -> int:
    return 2 * meter.sixteenths_per_bar


def _matches(line: list[Sung], onsets: list[int], shift: int) -> dict[int, int]:
    """The index each note is matched with `shift` later, nearest pairs first."""
    near = []
    for i, note in enumerate(line):
        at = note.on + shift
        for j in range(bisect_left(onsets, at - NEAR_HALVES), len(line)):
            if onsets[j] > at + NEAR_HALVES:
                break
            if line[j].pitch == note.pitch:
                near.append((abs(onsets[j] - at), i, j))
    matched: dict[int, int] = {}
    taken: set[int] = set()
    for _, i, j in sorted(near):
        if i not in matched and j not in taken:
            matched[i] = j
            taken.add(j)
    return matched


def _runs(line: list[Sung], matched: dict[int, int], shift: int) -> list[Stretch]:
    """The stretches of one shift, before any is dropped for another."""
    taken = set(matched.values())
    # By the earlier side's place: a matched pair once, then the notes of either side without one.
    events = [(line[i].on, 2, i) for i in matched]
    events += [(note.on, -1, -1) for i, note in enumerate(line) if i not in matched]
    events += [(note.on - shift, -1, -1) for j, note in enumerate(line) if j not in taken]
    # Outside where both sides have notes there is nothing to compare.
    low, high = line[0].on, line[-1].on
    # A matched pair has both sides, whichever lies later.
    events = sorted(e for e in events if e[1] > 0 or low <= e[0] <= high - shift)
    found = []
    start = total = best = best_at = 0
    for index, (_, worth, _) in enumerate([*events, (0, -len(events) * 2 - DROP, -1)]):
        if total == 0:
            start = index
        total = max(total + worth, 0)
        if total > best:
            best, best_at = total, index
        if best and (total == 0 or best - total >= DROP):
            # A phrase sung over and over lies on itself: cut at the distance, so no side overlaps.
            # A note without a match at a cut stays in the piece it falls in.
            pieces: dict[int, list[tuple[int, int, int]]] = {}
            for event in events[start : best_at + 1]:
                pieces.setdefault((event[0] - events[start][0]) // shift, []).append(event)
            for piece in pieces.values():
                pairs = sorted((i, matched[i]) for _, worth, i in piece if worth > 0)
                notes = 2 * len(pairs) + sum(worth < 0 for _, worth, _ in piece)
                if len(pairs) >= FEWEST and 2 * len(pairs) >= SHARE * notes:
                    score = sum(worth for _, worth, _ in piece)
                    side = piece[0][0], piece[-1][0]
                    found.append(Stretch(side, shift, tuple(pairs), score))
            total = best = 0
    return found


def _overlap(a: tuple[int, int], b: tuple[int, int]) -> bool:
    return a[0] <= b[1] and b[0] <= a[1]


def _rests(line: list[Sung], i: int, j: int) -> bool:
    """Whether a phrase ends between two notes."""
    return any(line[k + 1].on - line[k].off >= REST_HALVES for k in range(min(i, j), max(i, j)))


def _widened(line: list[Sung], run: Stretch, matched: dict[int, int], bar: int) -> Stretch:
    """The stretch out to the farthest matched pair of the phrases it starts and stops in, at most a
    bar either way, its side shorter than its distance."""
    pairs = sorted(matched.items())
    start, end = run.first
    for step, edge in ((-1, pairs.index(run.pairs[0])), (1, pairs.index(run.pairs[-1]))):
        k = edge + step
        while 0 <= k < len(pairs):
            (i, j), (i0, _), (near_i, near_j) = pairs[k], pairs[edge], pairs[k - step]
            on = line[i].on
            low, high = min(start, on), max(end, on)
            # A note lost at a rest leaves one on its own side only: the phrase ends on both.
            rest = _rests(line, i, near_i) and _rests(line, j, near_j)
            if abs(on - line[i0].on) > bar or rest or high - low >= run.shift:
                break
            start, end = low, high
            k += step
    inside = tuple(pair for pair in pairs if start <= line[pair[0]].on <= end)
    return Stretch((start, end), run.shift, inside, run.score)


def stretches(line: list[Sung], meter: Meter) -> list[Stretch]:
    """The repeated stretches, widened, by place and distance."""
    if not line:
        return []
    onsets = [note.on for note in line]
    found: list[Stretch] = []
    for shift in range(_bar(meter), line[-1].on - line[0].on + 1, _bar(meter)):
        found += _runs(line, _matches(line, onsets, shift), shift)
    kept: list[Stretch] = []
    for run in sorted(found, key=lambda s: (-s.score, s.shift, s.first)):
        if not any(_overlap(run.first, k.first) and _overlap(run.second, k.second) for k in kept):
            kept.append(run)
    wide = [_widened(line, run, _matches(line, onsets, run.shift), _bar(meter)) for run in kept]
    return sorted(wide, key=lambda s: (s.first, s.shift))


def _seconds(meter: Meter, tempo_map: list[tuple[int, float, int]], half: int) -> float:
    return seconds_at(tempo_map, meter.ticks_per_beat, round(half * meter.sixteenth_ticks / 2))


def _main(table: stems.Table, start: float, end: float) -> int | None:
    """The vocals' main pitch between the seconds start and end, or None where they don't sound."""
    heard = stems.heard(table, stems.PITCH_STEM, [(start, end)])[0]
    return heard[0][0] if heard else None


def _late(
    table: stems.Table,
    line: list[Sung],
    pitch: int,
    meter: Meter,
    tempo_map: list[tuple[int, float, int]],
    at: int,
    end: int,
) -> bool:
    """Whether the vocals reach `pitch` late between the half-sixteenths `at` and `end`: in one
    run of LATE_HALVES or more, away from every pitch transcribed there or up to NEAR_HALVES
    later, which may be sung that early (stems.reached)."""
    away = {note.pitch for note in line if note.on < end + NEAR_HALVES and at < note.off}
    least = _seconds(meter, tempo_map, at + LATE_HALVES) - _seconds(meter, tempo_map, at)
    start, stop = _seconds(meter, tempo_map, at), _seconds(meter, tempo_map, end)
    return stems.reached(table, pitch, start, stop, away) >= least


def _span(line: list[Sung], at: int, length: int) -> tuple[int, int]:
    """The half-sixteenths a note `length` long would sound at `at`, up to the next onset there."""
    following = (note.on for note in line if note.on > at + NEAR_HALVES)
    return at, min(at + length, next(following, at + length))


def items(
    line: list[Sung],
    found: list[Stretch],
    meter: Meter,
    tempo_map: list[tuple[int, float, int]],
    table: stems.Table | None = None,
) -> list[Item]:
    """The notes a repeat lacks, by their first occurrence."""
    parent = list(range(len(line)))

    def root(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    def lacking(index: int, at: int, matched_there: set[int]) -> Gap | None:
        """The gap where a repeat has no match for the note, or None where it isn't listed."""
        note = line[index]
        struck = next((i for i, o in enumerate(line) if abs(o.on - at) <= NEAR_HALVES), None)
        held = next((i for i, o in enumerate(line) if o.on <= at < o.off), None)
        if any(
            other.pitch == note.pitch
            and i not in matched_there
            and other.on < at + note.off - note.on
            and at < other.off
            for i, other in enumerate(line)
        ):
            return None
        length = note.off - note.on
        span = _span(line, at, length)
        same = held is not None and line[held].pitch == note.pitch
        if same and 2 * (line[held].off - at) >= length:
            return Gap(*span, held)
        if table is None:
            return Gap(*span, held) if struck is None else None
        seconds = (_seconds(meter, tempo_map, span[0]), _seconds(meter, tempo_map, span[1]))
        there = held if struck is None else struck
        main = _main(table, *seconds)
        if main == note.pitch:
            return Gap(*span, there)
        # Where the note's place is silent, its pitch may come as late as two repeats' onsets
        # land apart, past the next onset; where another pitch is sung there, a run past the
        # next onset is that onset's note.
        end = at + length + NEAR_HALVES if main is None else span[1]
        if _late(table, line, note.pitch, meter, tempo_map, at, end):
            return Gap(*span, there, late=True)
        return None

    lacks: list[tuple[int, Gap]] = []
    for stretch in found:
        low, high = stretch.first
        matched, taken = {i for i, _ in stretch.pairs}, {j for _, j in stretch.pairs}
        for i, j in stretch.pairs:
            a, b = sorted((root(i), root(j)))
            parent[b] = a
        for index, note in enumerate(line):
            if low <= note.on <= high and index not in matched:
                gap = lacking(index, note.on + stretch.shift, taken)
            elif low <= note.on - stretch.shift <= high and index not in taken:
                gap = lacking(index, note.on - stretch.shift, matched)
            else:
                continue
            if gap is not None:
                lacks.append((index, gap))
    members: dict[int, list[int]] = {}
    for index in range(len(line)):
        members.setdefault(root(index), []).append(index)
    gaps: dict[int, list[Gap]] = {}
    for index, gap in sorted(lacks, key=lambda lack: (lack[1].on, lack[0])):
        known = gaps.setdefault(root(index), [])
        near = [line[i].on for i in members[root(index)]] + [other.on for other in known]
        if all(abs(on - gap.on) > NEAR_HALVES for on in near):
            known.append(gap)
    return sorted(
        (Item(tuple(members[key]), tuple(listed)) for key, listed in gaps.items() if listed),
        key=lambda item: (line[item.has[0]].on, item.has[0]),
    )


def _place(meter: Meter, half: int) -> str:
    bar, rest = divmod(half, _bar(meter))
    return f"bar {bar + 1} pos {rest / 2:g}"


def report(
    line: list[Sung],
    found: list[Stretch],
    listed: list[Item],
    meter: Meter,
    tempo_map: list[tuple[int, float, int]],
    table: stems.Table | None = None,
) -> str:
    """`compared: bars A-B, C-D, …`, the bars in some stretch; then per listed note a line per
    occurrence, `bar N pos P  m:ss.ss  PITCH (D)`, and indented under them one per repeat without
    it, `not at bar N pos P  m:ss.ss  HAS`, HAS the transcribed note there or `-`; with a stem
    table, each of these ends with what the vocals sound through the note's length there, up to the
    next note, their main pitch, `audio PITCH` or `audio -`. A repeat's line where they reach the
    listed note's pitch only late adds it: `audio PITCH, LISTED late`. Last, `repeats: K notes in
    some repeats only`."""

    def audio(start: float, end: float) -> str:
        if table is None:
            return ""
        main = _main(table, start, end)
        return f"  audio {'-' if main is None else pitch_name(main)}"

    bar = _bar(meter)
    covered = sorted(
        {
            n
            for s in found
            for side in (s.first, s.second)
            for n in range(side[0] // bar + 1, side[1] // bar + 2)
        }
    )
    runs: list[list[int]] = []
    for number in covered:
        if runs and number == runs[-1][1] + 1:
            runs[-1][1] = number
        else:
            runs.append([number, number])
    compared = ", ".join(f"{low}-{high}" for low, high in runs) or "none"
    lines = [f"compared: bars {compared}"]
    for item in listed:
        for index in item.has:
            note = line[index]
            lines.append(
                f"{_place(meter, note.on)}  {clock(note.start)}  {pitch_name(note.pitch)} "
                f"({(note.off - note.on) / 2:g}){audio(note.start, note.end)}"
            )
        for gap in item.gaps:
            start, end = (_seconds(meter, tempo_map, half) for half in (gap.on, gap.off))
            sounding = "-"
            if gap.covered is not None:
                other = line[gap.covered]
                sounding = f"{pitch_name(other.pitch)} from {_place(meter, other.on)}"
            late = f", {pitch_name(line[item.has[0]].pitch)} late" if gap.late else ""
            lines.append(
                f"  not at {_place(meter, gap.on)}  {clock(start)}  {sounding}"
                f"{audio(start, end)}{late}"
            )
    lines.append(f"repeats: {len(listed)} notes in some repeats only")
    return "\n".join(lines)
