"""A playable score as sheet music: notated as MEI on a thirty-second grid, a grand staff with 4
bars a page, and engraved by Verovio as a picture a page, with the time each printed note sounds."""

import json
import re
from collections import Counter, defaultdict
from dataclasses import dataclass

import mido
import verovio

from . import arrange, arrangement, bars, roll
from . import notes as midi_notes
from .arrangement import HANDS, Score
from .melody import pitch_name

WIDTH, HEIGHT = 1920, 300  # the band; style.js's width and sheet.height
MARGIN = 4  # the band's room above and below the tallest page
PAGE_BARS = 4
# Verovio's scale. At the largest a page of eighths fills the band as the approved look does; under
# the smallest a staff is less than about 29 px of the 1080 px frame, too small to read.
SCALE_MAX, SCALE_MIN = 74, 40
# A page is squeezed into the band's width to no less than this share of the width its bars want.
# Verovio warns under 0.8 by its own figure, which runs a little under this one.
COMPRESSION_MIN = 0.85
OFF_GRID_MAX = 0.1  # the share of the tokens that may sit off the sixteenth grid

# A 4/4 bar's thirty-seconds, the grid everything is notated on; a 3/4 bar has 24.
_UNITS = 32
_LETTERS = "CDEFGAB"
_FIFTHS = {"F": -1, "C": 0, "G": 1, "D": 2, "A": 3, "E": 4, "B": 5}
_SHARPS = "FCGDAEB"  # the order a signature adds sharps in; flats come in the reverse
_ALTERS = {"": 0, "#": 1, "b": -1}
_KEY = re.compile(r"([A-G])([#b]?)(m?)")
_STAFF = {"right": 1, "left": 2}
_ROLES = {"right": "MR", "left": "L"}
_ACCID = {-1: "f", 0: "n", 1: "s"}
# A printed value's length in thirty-seconds -> its MEI dur and dots.
_VALUES = {1: (32, 0), 2: (16, 0), 3: (16, 1), 4: (8, 0), 6: (8, 1), 8: (4, 0), 12: (4, 1),
           16: (2, 0), 24: (2, 1), 32: (1, 0)}  # fmt: skip


def _step(letter: str, octave: int) -> int:
    """A staff position, counted in letters from C0."""
    return octave * 7 + _LETTERS.index(letter)


# A bar takes an octave line where a note of it needs a fourth ledger line and, the other way,
# every note of it written an octave nearer needs at most one.
_TREBLE_HIGH, _TREBLE_LOWEST = _step("G", 6), _step("C", 5)
_BASS_LOW, _BASS_HIGHEST = _step("F", 1), _step("C", 3)


# The version of the JSON dump writes; viewer/js/sheet.js refuses another.
FORMAT_VERSION = 1


class SheetError(ValueError):
    pass


@dataclass(frozen=True)
class Notation:
    mei: str
    notes: list[dict]  # each printed note's id, hand, on, off and at, in document order
    pages: list[tuple[float, float]]  # each page's start and end in seconds
    off_grid: int  # tokens off the sixteenth grid
    tokens: int


@dataclass(frozen=True)
class _Strike:
    letter: str
    alter: int
    octave: int
    pitch: int
    hand: str  # right | left
    tick: int
    place: int  # in thirty-seconds from the start, as its end is
    end: int
    bar: int


@dataclass
class _Event:
    """The strikes of a role that start together, as they are printed."""

    on: int
    off: int
    strikes: list[_Strike]


# A stretch of a bar in one voice: its place in the bar, its length, and what sounds, None a rest.
_Piece = tuple[int, int, _Event | None]


def parse_keys(text: str) -> list[tuple[int, int]]:
    """`Db 42:D 60:Db` as (bar, fifths) pairs: the key from bar 1, then each change with its bar."""
    keys: list[tuple[int, int]] = []
    for entry in text.split():
        place, colon, name = entry.rpartition(":")
        if keys and not colon:
            raise SheetError(f"{entry!r}: a change of key is BAR:KEY")
        if not keys and colon:
            raise SheetError(f"{entry!r}: the first key is from bar 1 and takes no bar")
        match = _KEY.fullmatch(name)
        fifths = None
        if match:
            fifths = _FIFTHS[match[1]] + 7 * _ALTERS[match[2]] - (3 if match[3] else 0)
        if fifths is None or abs(fifths) > 7:
            raise SheetError(f"{entry!r}: {name!r} is not a key with a signature, like Eb or F#m")
        if not colon:
            bar = 1
        elif place.isascii() and place.isdigit():
            bar = int(place)
        else:
            raise SheetError(f"{entry!r}: {place!r} is not a bar")
        if keys and bar <= keys[-1][0]:
            raise SheetError(
                f"{entry!r}: a change comes at bar 2 or later, and after the one before"
            )
        keys.append((bar, fifths))
    if not keys:
        raise SheetError("no key is given")
    return keys


def _strikes(score: Score, meter: bars.Meter) -> tuple[dict[str, list[_Strike]], int, int]:
    """Each role's strikes as the score writes them, and how many of its tokens sit off the
    sixteenth grid, of how many."""
    strikes: dict[str, list[_Strike]] = defaultdict(list)
    tokens = off_grid = 0
    for bar in score.bars:
        start = (bar.number - 1) * meter.bar_ticks
        for role, line in bar.lines.items():
            for token in line:
                position, pitches, duration = arrangement._token(token, score.sixteenths_per_bar)
                tokens += 1
                off_grid += position % 1 != 0 or duration % 1 != 0
                # The ticks notes_of, and so the build, gives it.
                on = start + round(position * meter.sixteenth_ticks)
                off = on + round(duration * meter.sixteenth_ticks)
                place = bars.halves(meter, on)
                end = max(place + 1, bars.halves(meter, off))
                names = token.split(":")[1].split("+")
                for name, (pitch, *_) in zip(names, pitches, strict=True):
                    name = name.removesuffix("^").removesuffix("~")
                    alter = _ALTERS[name[1:-1]]
                    hand = roll.HANDS[HANDS[role]]
                    strikes[role].append(
                        _Strike(
                            name[0], alter, int(name[-1]), pitch, hand, on, place, end, bar.number
                        )
                    )
    if off_grid > OFF_GRID_MAX * tokens:
        raise SheetError(
            f"{off_grid} of {tokens} tokens are off the sixteenth grid, more than "
            f"{OFF_GRID_MAX:.0%}: too many to read as sheet music"
        )
    _refuse_merged([strike for role in strikes.values() for strike in role])
    return strikes, off_grid, tokens


def _refuse_merged(strikes: list[_Strike]) -> None:
    """Two strikes of one key at one printed place would print as one, or as a unison of the
    hands nobody plays."""
    seen = set()
    for strike in strikes:
        key = strike.pitch, strike.place
        if key in seen:
            raise SheetError(
                f"bar {strike.bar}: {pitch_name(strike.pitch)} is struck twice within "
                "a thirty-second, which the sheet can't print apart"
            )
        seen.add(key)


def _match(
    score: Score, meter: bars.Meter, midi: mido.MidiFile
) -> dict[tuple[str, int, int], midi_notes.Note]:
    """The MIDI's note of each strike, by its hand, pitch and tick, once the MIDI is what the
    build makes of the score: the same ticks on and off, as the build's restrikes and tail leave
    them."""
    read = [
        (roll.HANDS[hand], note)
        for hand, index in roll.hand_tracks(midi).items()
        for note in midi_notes.read(midi, tracks=[index])
    ]
    built, _ = arrange.tail(
        arrange.separate_restrikes(arrangement.notes_of(score, meter), meter), meter
    )
    written = Counter((roll.HANDS[n.hand], n.pitch, n.on_tick, n.off_tick) for n in built)
    # Counted before the lookup below, which keeps one note of a key struck twice at one tick.
    sounding = Counter((hand, n.pitch, n.on_tick, n.off_tick) for hand, n in read)
    if written != sounding:
        raise SheetError(
            "the score's notes are not the MIDI's: run build-arrangement again, so the sheet "
            "shows what sounds"
        )
    return {(hand, n.pitch, n.on_tick): n for hand, n in read}


def _events(strikes: list[_Strike]) -> list[_Event]:
    """A role's events in order: one voice, so an event ends where the next starts, and a gap of a
    sixteenth or less before it is closed rather than printed as a rest."""
    by_place: dict[int, _Event] = {}
    for strike in strikes:
        event = by_place.setdefault(strike.place, _Event(strike.place, strike.end, []))
        event.off = max(event.off, strike.end)
        event.strikes.append(strike)
    events = [by_place[place] for place in sorted(by_place)]
    for event, following in zip(events, events[1:], strict=False):
        if event.off > following.on or following.on - event.off <= 2:
            event.off = following.on
    return events


def _refuse_stacked(roles: dict[str, list[_Event]], units: int = _UNITS) -> None:
    """Three spellings of one staff position that sound together print their heads on one spot,
    where Verovio draws them over each other. The treble's M and R count as one chord where they
    start together, though two voices print apart: the simplest rule that covers a merged chord."""
    chords: dict[tuple[str, int], list[_Strike]] = defaultdict(list)
    for role, events in roles.items():
        for event in events:
            chords["MR" if role in "MR" else role, event.on] += event.strikes
    for (_, on), chord in sorted(chords.items(), key=lambda item: item[0][1]):
        spellings = defaultdict(set)
        for strike in chord:
            spellings[strike.letter, strike.octave].add(strike.alter)
        for (letter, octave), alters in spellings.items():
            if len(alters) >= 3:
                raise SheetError(
                    f"bar {on // units + 1}: {letter}{octave} is written three ways in one "
                    "chord, which the sheet can't print apart"
                )


def _weight(place: int, units: int = _UNITS) -> int:
    """How strong a beat a place in the bar is: the bar's start, a 4/4 bar's middle, a beat, an
    eighth, a sixteenth, a thirty-second."""
    if place % units == 0:
        return 5
    if units == 32 and place % 16 == 0:
        return 4
    return next(3 - i for i, unit in enumerate((8, 4, 2, 1)) if place % unit == 0)


def _split(
    place: int, length: int, rest: bool = False, units: int = _UNITS
) -> list[tuple[int, int]]:
    """A span inside a bar as (place, length) values that exist, broken where it would hide a
    stronger beat than its own. Notes keep the usual syncopations, rests none, and no dots.
    In 3/4, whose beats are all as strong, a rest from beat 2 stops at beat 3, as a reader counts
    it."""
    own = _weight(place, units)
    hidden = [
        p
        for p in range(place + 1, place + length)
        if _weight(p, units) > own
        or (rest and units != 32 and place and _weight(p, units) == own == 3)
    ]
    syncopated = (place % 16 == 4 and length in (8, 12)) or (place == 8 and length in (16, 24))
    # In 3/4 a quarter across beat 3 is as plain as one across beat 2.
    syncopated |= units == 24 and place == 12 and length == 8
    plain = not rest or (length in _VALUES and not _VALUES[length][1])
    if length in _VALUES and plain and (not hidden or (syncopated and not rest)):
        return [(place, length)]
    if hidden:
        at = max(hidden, key=lambda p: (_weight(p, units), -p))
    else:
        at = place + max(value for value in (1, 2, 4, 8, 16) if value < length)
    return _split(place, at - place, rest, units) + _split(at, place + length - at, rest, units)


def _pieces(events: list[_Event], bar: int, units: int = _UNITS) -> list[_Piece]:
    """A voice's bar, counted from 0, as pieces that fill it."""
    start = bar * units
    found: list[_Piece] = []
    at = 0
    for event in events:
        on, off = max(event.on - start, 0), min(event.off - start, units)
        if on >= off:
            continue
        if on > at:
            found += [(*piece, None) for piece in _split(at, on - at, True, units)]
        found += [(*piece, event) for piece in _split(on, off - on, False, units)]
        at = off
    if at < units:
        found += [(*piece, None) for piece in _split(at, units - at, True, units)]
    return found


def _signature(fifths: int) -> dict[str, int]:
    """The letters a key signature alters."""
    if fifths >= 0:
        return dict.fromkeys(_SHARPS[:fifths], 1)
    return dict.fromkeys(_SHARPS[fifths:], -1)


def _key_at(keys: list[tuple[int, int]], bar: int) -> int:
    """The fifths in force at a bar, counted from 1."""
    return [fifths for start, fifths in keys if start <= bar][-1]


def _accidentals(
    voices: list[list[_Event]], bar: int, fifths: int, units: int = _UNITS
) -> set[tuple[int, str, int, int]]:
    """The (place, letter, octave, alter) of a staff's bar, counted from 0, that print their sign,
    read in time order across its voices. A note tied in prints none."""
    start = bar * units
    struck: dict[tuple[int, str, int], set[int]] = defaultdict(set)
    for event in (event for events in voices for event in events):
        if start <= event.on < start + units:
            for strike in event.strikes:
                struck[event.on, strike.letter, strike.octave].add(strike.alter)
    signature = _signature(fifths)
    state: dict[tuple[str, int], int | None] = {}
    printed = set()
    for (place, letter, octave), alters in sorted(struck.items()):
        current = state.get((letter, octave), signature.get(letter, 0))
        if alters != {current}:
            printed |= {(place, letter, octave, alter) for alter in alters}
        # Two spellings on one position leave a reader no one state, so the next there prints its
        # sign.
        state[letter, octave] = next(iter(alters)) if len(alters) == 1 else None
    return printed


def _octave_runs(
    events: list[_Event], hand: str, count: int, units: int = _UNITS
) -> list[tuple[int, int]]:
    """The (first, last) bars, counted from 0, of each run a staff prints under an octave line.
    Whole bars, so a bar's accidentals are as they would be without it."""

    def far(bar: int) -> bool:
        start = bar * units
        steps = [
            _step(strike.letter, strike.octave)
            for event in events
            if event.on < start + units and event.off > start
            for strike in event.strikes
        ]
        if not steps:
            return False
        if hand == "right":
            return max(steps) >= _TREBLE_HIGH and min(steps) >= _TREBLE_LOWEST
        return min(steps) <= _BASS_LOW and max(steps) <= _BASS_HIGHEST

    def tied(bar: int) -> bool:
        """Whether a note is tied over the bar's start."""
        return any(event.on < bar * units < event.off for event in events)

    runs = []
    bar = 0
    while bar < count:
        if not far(bar):
            bar += 1
            continue
        first = bar
        while bar < count and far(bar):
            bar += 1
        last = bar - 1
        # The ends of a tie are never written an octave apart.
        while first <= last and tied(first):
            first += 1
        while first <= last and tied(last + 1):
            last -= 1
        if first <= last:
            runs.append((first, last))
    return runs


class _Document:
    """The measures as they are written, with the ids and ties that join them."""

    def __init__(self, played: dict, at, units: int) -> None:
        self.played = played
        self.units = units
        self.at = at  # a place's seconds
        self.notes: list[dict] = []
        self.ties: dict[int, list[str]] = defaultdict(list)  # by the bar of the start note
        self.tied: dict[tuple[str, int, int], tuple[str, int]] = {}  # strike -> its last id and bar
        self.places: dict[tuple[str, int], list[tuple[int, str]]] = defaultdict(list)

    def note(
        self,
        strike: _Strike,
        bar: int,
        place: int,
        starts: bool,
        shown: bool,
        shift: int,
        value: str,
    ) -> str:
        """A printed note, `place` thirty-seconds from the start. One that doesn't start its
        strike is tied to the piece before it."""
        ident = f"n{len(self.notes) + 1}"
        key = strike.hand, strike.pitch, strike.tick
        note = self.played[key]
        self.notes.append(
            {
                "id": ident,
                "hand": strike.hand,
                "pitch": strike.pitch,
                "on": round(note.onset, 6),
                "off": round(note.offset, 6),
                "at": self.at(place),
            }
        )
        if not starts:
            # In the measure of its start, where Verovio looks for it; elsewhere a tie over a page
            # break loses its first half.
            before, its_bar = self.tied[key]
            self.ties[its_bar].append(f'<tie startid="#{before}" endid="#{ident}"/>')
        self.tied[key] = ident, bar
        self.places[strike.hand, bar].append((place, ident))
        sign = f' accid="{_ACCID[strike.alter]}"' if shown else ""
        if not shown and strike.alter:
            sign = f' accid.ges="{_ACCID[strike.alter]}"'
        return (
            f'<note xml:id="{ident}"{value} pname="{strike.letter.lower()}" '
            f'oct="{strike.octave + shift}"{sign}/>'
        )

    def layer(
        self, number: int, pieces: list[_Piece], bar: int, printed: set, shift: int, stem: str = ""
    ) -> str:
        """One voice of a staff's bar. A second voice's silence is empty space, not rests."""
        items: list[tuple[int, int, bool, str]] = []  # place, length, whether it can be beamed
        for place, length, event in pieces:
            dur, dots = _VALUES[length]
            value = f' dur="{dur}"' + (f' dots="{dots}"' if dots else "")
            if event is None:
                silence = "rest" if number == 1 else "space"
                items.append((place, length, False, f"<{silence}{value}/>"))
                continue
            absolute = bar * self.units + place
            starts = absolute == event.on
            chord = sorted(event.strikes, key=lambda s: (_step(s.letter, s.octave), s.alter))
            single = len(chord) == 1
            written = "".join(
                self.note(
                    strike,
                    bar,
                    absolute,
                    starts,
                    starts and (event.on, strike.letter, strike.octave, strike.alter) in printed,
                    shift,
                    value + stem if single else "",
                )
                for strike in chord
            )
            if not single:
                written = f"<chord{value}{stem}>{written}</chord>"
            items.append((place, length, length < 8, written))
        return f'<layer n="{number}">{_beamed(items, self.units)}</layer>'


def _beamed(items: list[tuple[int, int, bool, str]], units: int = _UNITS) -> str:
    """The items with their short notes beamed: by half bar in 4/4 and by bar in 3/4 where they
    are all eighths, else by beat."""
    written: list[str] = []
    run: list[tuple[int, int, bool, str]] = []

    def flush() -> None:
        text = "".join(item[3] for item in run)
        written.append(f"<beam>{text}</beam>" if len(run) > 1 else text)
        run.clear()

    span = 16 if units == 32 else units
    for half in range(0, units, span):
        part = [item for item in items if half <= item[0] < half + span]
        size = span if all(length == 4 for _, length, short, _ in part if short) else 8
        for item in part:
            if run and (not item[2] or item[0] // size != run[0][0] // size):
                flush()
            if item[2]:
                run.append(item)
            else:
                written.append(item[3])
        flush()
    return "".join(written)


def _treble(document: _Document, melody, rest, bar: int, printed: set, shift: int) -> str:
    """The right hand's bar: the melody's voice over the rest's where they move apart, and one
    voice where they move together or only one sounds."""
    units = document.units
    upper, lower = _pieces(melody, bar, units), _pieces(rest, bar, units)
    sounds = [any(event for *_, event in pieces) for pieces in (upper, lower)]

    def shape(pieces: list[_Piece]) -> list[tuple]:
        return [(p, d, event and (event.on, event.off)) for p, d, event in pieces]

    if all(sounds) and shape(upper) == shape(lower):
        joined = {
            id(top): _Event(top.on, top.off, top.strikes + low.strikes)
            for (*_, top), (*_, low) in zip(upper, lower, strict=True)
            if top and low
        }
        both = [(p, d, event and joined[id(event)]) for p, d, event in upper]
        return document.layer(1, both, bar, printed, shift)
    if all(sounds):
        return document.layer(1, upper, bar, printed, shift, ' stem.dir="up"') + document.layer(
            2, lower, bar, printed, shift, ' stem.dir="down"'
        )
    return _voice(document, upper if sounds[0] else lower, bar, printed, shift)


def _voice(document: _Document, pieces: list[_Piece], bar: int, printed: set, shift: int) -> str:
    if not any(event for *_, event in pieces):
        return '<layer n="1"><mRest/></layer>'
    return document.layer(1, pieces, bar, printed, shift)


def _keysig(fifths: int) -> str:
    return f"{abs(fifths)}{'s' if fifths > 0 else 'f'}" if fifths else "0"


def notate(score: Score, midi: mido.MidiFile, keys: list[tuple[int, int]]) -> Notation:
    """The score, which must be what `midi` plays, as an MEI document."""
    meter = bars.meter(midi)
    # 2/2 and 8/8, which tsumugi writes for some songs in 4/4, fill the same bar. 6/8 is as long as
    # 3/4 but beats in dotted quarters, which the grid's beats don't know.
    three = (meter.numerator, meter.denominator) == (3, 4)
    if meter.sixteenths_per_bar != 16 and not three:
        raise SheetError(
            f"the sheet is 4/4 or 3/4 only; the MIDI is {meter.numerator}/{meter.denominator}"
        )
    units = 2 * meter.sixteenths_per_bar
    strikes, off_grid, tokens = _strikes(score, meter)
    played = _match(score, meter, midi)
    roles = {role: _events(strikes.get(role, [])) for role in HANDS}
    _refuse_stacked(roles, units)
    last = max((event.off for events in roles.values() for event in events), default=0)
    count = max(len(score.bars), -(-last // units))
    for bar, _ in keys:
        if bar > count:
            raise SheetError(f"--keys changes key at bar {bar}; the sheet has {count} bars")

    segments = midi_notes.tempo_map(midi)

    def at(place: int) -> float:
        tick = place * meter.sixteenth_ticks / 2
        return round(midi_notes.seconds_at(segments, midi.ticks_per_beat, tick), 6)

    runs = {}
    for hand, names in _ROLES.items():
        staff = [event for role in names for event in roles[role]]
        runs[hand] = _octave_runs(staff, hand, count, units)
    # Written an octave lower under an 8va, higher over an 8vb.
    shifts = {
        (hand, bar): -1 if hand == "right" else 1
        for hand, found in runs.items()
        for first, end in found
        for bar in range(first, end + 1)
    }

    document = _Document(played, at, units)
    staves = []
    for bar in range(count):
        fifths = _key_at(keys, bar + 1)
        treble = _treble(
            document, roles["M"], roles["R"], bar,
            _accidentals([roles["M"], roles["R"]], bar, fifths, units),
            shifts.get(("right", bar), 0),
        )  # fmt: skip
        bass = _voice(
            document, _pieces(roles["L"], bar, units), bar,
            _accidentals([roles["L"]], bar, fifths, units), shifts.get(("left", bar), 0),
        )  # fmt: skip
        staves.append(f'<staff n="1">{treble}</staff><staff n="2">{bass}</staff>')
    lines: dict[int, list[str]] = defaultdict(list)
    for hand, found in runs.items():
        for first, end in found:
            start_id = min(document.places[hand, first], key=lambda p: p[0])[1]
            end_id = max(document.places[hand, end], key=lambda p: p[0])[1]
            side = "above" if hand == "right" else "below"
            lines[first].append(
                f'<octave staff="{_STAFF[hand]}" dis="8" dis.place="{side}" '
                f'startid="#{start_id}" endid="#{end_id}"/>'
            )

    changes = {bar - 1: fifths for bar, fifths in keys[1:]}
    written = []
    for bar, staff in enumerate(staves):
        if bar % PAGE_BARS == 0:
            written.append("<pb/>")
        if bar in changes:
            written.append(f'<scoreDef keysig="{_keysig(changes[bar])}"/>')
        controls = "".join(document.ties[bar] + lines[bar])
        written.append(f'<measure n="{bar + 1}">{staff}{controls}</measure>')
    mei = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<mei xmlns="http://www.music-encoding.org/ns/mei" meiversion="5.0">'
        "<meiHead><fileDesc><titleStmt><title/></titleStmt><pubStmt/></fileDesc></meiHead>"
        "<music><body><mdiv><score>"
        f'<scoreDef mnum.visible="false" keysig="{_keysig(keys[0][1])}" '
        f'meter.count="{3 if three else 4}" meter.unit="4">'
        '<staffGrp bar.thru="true" symbol="brace">'
        '<staffDef n="1" lines="5" clef.shape="G" clef.line="2"/>'
        '<staffDef n="2" lines="5" clef.shape="F" clef.line="4"/>'
        f"</staffGrp></scoreDef><section>{''.join(written)}</section>"
        "</score></mdiv></body></music></mei>\n"
    )
    pages = [
        (at(bar * units), at(min(bar + PAGE_BARS, count) * units))
        for bar in range(0, count, PAGE_BARS)
    ]
    return Notation(mei, document.notes, pages, off_grid, tokens)


def _render(mei: str, scale: int, **options) -> list[str]:
    """Each page's SVG."""
    toolkit = verovio.toolkit()
    toolkit.setOptions(
        {
            "pageWidth": WIDTH * 100 // scale,
            "pageHeight": HEIGHT * 100 // scale,
            "scale": scale,
            "breaks": "encoded",
            "adjustPageHeight": True,
            "header": "none",
            "footer": "none",
            "font": "Leland",
            "pageMarginLeft": 90,
            "pageMarginRight": 60,
            "pageMarginTop": 0,
            "pageMarginBottom": 0,
            "mnumInterval": 0,
            "spacingStaff": 8,
            "svgViewBox": True,
            # Verovio's own ids are random without it.
            "xmlIdSeed": 1,
            "minLastJustification": 0,
            **options,
        }
    )
    if not toolkit.loadData(mei):
        raise SheetError("Verovio can't read the sheet")
    return [toolkit.renderToSVG(page) for page in range(1, toolkit.getPageCount() + 1)]


def _size(svg: str) -> tuple[float, float]:
    """The width and height of a page's viewBox."""
    _, _, width, height = re.search(r'viewBox="([^"]+)"', svg)[1].split()
    return float(width), float(height)


def engrave(notation: Notation) -> tuple[list[str], int]:
    """Each page's SVG, and the one scale they share: the largest at which every page fits the
    band's height without its bars squeezed past reading."""
    # What the bars want unsqueezed, which grows in proportion to the scale.
    loose = _render(notation.mei, SCALE_MAX, noJustification=True, adjustPageWidth=True)
    natural = [_size(svg)[0] / SCALE_MAX for svg in loose]
    for scale in range(SCALE_MAX, SCALE_MIN - 1, -1):
        squeezed = [i for i, n in enumerate(natural) if WIDTH / (n * scale) < COMPRESSION_MIN]
        if squeezed:
            page, fault = squeezed[0], "dense"
            continue
        svgs = _render(notation.mei, scale)
        tall = [i for i, svg in enumerate(svgs) if _size(svg)[1] > HEIGHT - 2 * MARGIN]
        if not tall:
            return svgs, scale
        page, fault = tall[0], "tall"
    first = page * PAGE_BARS + 1
    raise SheetError(
        f"the page of bars {first}-{first + PAGE_BARS - 1} is too {fault} to read in the band, "
        "even at the sheet's smallest size"
    )


def dump(notation: Notation) -> str:
    """The sheet as the viewer reads it: its pages engraved, each page's SVG inline, so that one
    file carries the sheet to the home page as to a run."""
    svgs, _ = engrave(notation)
    pages = [
        {"svg": svg, "start": start, "end": end}
        for svg, (start, end) in zip(svgs, notation.pages, strict=True)
    ]
    data = {"format_version": FORMAT_VERSION, "pages": pages, "notes": notation.notes}
    return json.dumps(data) + "\n"
