"""A Nintendo DS game's own music data as a band MIDI: the sequences (SSEQ) in the ROM's sound
archives (SDAT), each with the instrument bank (SBNK) and the samples (SWAR) it plays through.

A sequence holds the notes the game plays, so nothing here is transcribed. What it doesn't hold is
added or measured: a meter, and the octave each instrument's sample really sounds in."""

import struct
from collections import defaultdict
from dataclasses import dataclass, field, replace
from functools import cache

import mido
import numpy as np

# A sequence counts 48 ticks to a quarter note. The MIDI counts ten times as many, so a sixteenth
# stays a whole number of ticks at the resolution the rest of pianoize writes.
TICKS = 48
_SCALE = 10
_DEFAULT_BPM = 120  # the sound driver's, for a sequence that sets none
_SLOWEST = 4  # bpm; MIDI can't write a slower tempo
_DRUM_CHANNEL = 9
_CRASHES = (49, 52, 55, 57)  # by General MIDI's keys
# No song runs this many commands on one track; damaged data that loops without advancing does.
_MAX_COMMANDS = 1_000_000

# An echo is a second track with the same notes a little late, no louder: at most an eighth note,
# past which a repeat is a canon, and nearly every note, since a loop or a cut drops a few.
_ECHO_TICKS = 24
_ECHO_SHARE = 0.9
_ECHO_NOTES = 8
_ECHO_KEYS = 3  # a repeated note or two matches itself a little late
_UNISON = 0.5  # a voice that matches this much with no delay doubles the other instead

# How sure the measured pitch must be before a sample's notes move an octave.
_PERIODIC = 0.9  # the autocorrelation at the measured period
_SAME = 0.98  # a shorter period counts as the pitch only when it repeats as well as the best one
_WEAK = 0.5  # below this the written pitch's own period doesn't repeat, so the sample is lower


class NdsError(ValueError):
    pass


def _unpack(form: str, data: bytes, at: int) -> int:
    try:
        return struct.unpack_from("<" + form, data, at)[0]
    except struct.error as exc:
        raise NdsError(f"the data ends early, at {at:#x}") from exc


def _u8(data: bytes, at: int) -> int:
    return _unpack("B", data, at)


def _u16(data: bytes, at: int) -> int:
    return _unpack("H", data, at)


def _u32(data: bytes, at: int) -> int:
    return _unpack("I", data, at)


def _u24(data: bytes, at: int) -> int:
    return _u16(data, at) | _u8(data, at + 2) << 16


# --- the ROM and its sound archives ---


_SEQUENCE, _BANK, _WAVES = 0, 2, 3  # the kinds of record in an archive's INFO block


@dataclass(frozen=True)
class Archive:
    data: bytes

    def record(self, kind: int, index: int) -> int | None:
        """Where the INFO record of a file is, or None for an unused number."""
        info = _u32(self.data, 0x18)
        table = info + _u32(self.data, info + 8 + 4 * kind)
        if index >= _u32(self.data, table):
            return None
        offset = _u32(self.data, table + 4 + 4 * index)
        return info + offset if offset else None

    def file(self, kind: int, index: int) -> bytes:
        record = self.record(kind, index)
        if record is None:
            raise NdsError(f"the sound archive has no file for number {index}")
        entry = _u32(self.data, 0x20) + 12 + 16 * _u16(self.data, record)
        start, size = _u32(self.data, entry), _u32(self.data, entry + 4)
        return self.data[start : start + size]

    def names(self) -> dict[int, str]:
        """The sequences' names by number; a game built without them has none."""
        symbols = _u32(self.data, 0x10)
        if not symbols:
            return {}
        table = symbols + _u32(self.data, symbols + 8)
        found = {}
        for index in range(_u32(self.data, table)):
            offset = _u32(self.data, table + 4 + 4 * index)
            if offset:
                start = symbols + offset
                found[index] = self.data[start : self.data.find(b"\0", start)].decode("latin-1")
        return found


@dataclass(frozen=True)
class Song:
    name: str
    archive: Archive
    index: int


def archives(rom: bytes) -> list[Archive]:
    """Every sound archive among the ROM's files."""
    table, size = _u32(rom, 0x48), _u32(rom, 0x4C)
    if not size or table + size > len(rom):
        raise NdsError("not a Nintendo DS ROM: its file table lies outside the file")
    found = []
    for entry in range(table, table + size, 8):
        start, end = _u32(rom, entry), _u32(rom, entry + 4)
        if rom[start : start + 4] == b"SDAT":
            found.append(Archive(rom[start:end]))
    if not found:
        raise NdsError("no SDAT sound archive in it: the game keeps its music in another format")
    return found


def songs(rom: bytes) -> list[Song]:
    """Every sequence, sound effects included, in the archives' order. One without a name is
    `seq` and its number."""
    found = []
    for archive in archives(rom):
        names = archive.names()
        info = _u32(archive.data, 0x18)
        count = _u32(archive.data, info + _u32(archive.data, info + 8))
        for index in range(count):
            if archive.record(_SEQUENCE, index) is not None:
                found.append(Song(names.get(index) or f"seq{index:04d}", archive, index))
    return found


# --- a sequence's tracks ---


@dataclass(frozen=True)
class Note:
    tick: int
    length: int
    key: int
    velocity: int
    program: int


@dataclass
class _Track:
    notes: list[Note] = field(default_factory=list)
    tempos: list[tuple[int, int]] = field(default_factory=list)
    # (track number, where its commands start, the tick it starts at)
    opened: list[tuple[int, int, int]] = field(default_factory=list)
    loop: tuple[int, int] | None = None
    end: int = 0


# Each command's parameter bytes, for the ones that change neither the notes nor the timing: pan,
# bends, vibrato, envelopes and the like. Volume and expression are read below.
_SKIPPED = {
    **dict.fromkeys((0xC0, 0xC2, 0xC4, 0xC5, 0xC6, 0xC9, 0xCA, 0xCB, 0xCC, 0xCD), 1),
    **dict.fromkeys((0xCE, 0xCF, 0xD0, 0xD1, 0xD2, 0xD3, 0xD6), 1),
    **dict.fromkeys((0xE0, 0xE3, 0xFE), 2),
    **dict.fromkeys(range(0xB0, 0xBE), 3),  # variables, which only the commands refused below read
}


def _length(data: bytes, at: int) -> tuple[int, int]:
    value = 0
    while True:
        byte = _u8(data, at)
        at += 1
        value = value << 7 | byte & 0x7F
        if not byte & 0x80:
            return value, at


def _run(data: bytes, base: int, start: int, tick: int, until: int | None = None) -> _Track:
    """Play one track from a tick: to its end or its first jump back, or, given `until`, round its
    loop up to that tick."""
    track = _Track()
    at, transpose, waits, program, volume, expression = start, 0, True, 0, 127, 127
    ties = False
    seen: dict[int, int] = {}
    calls: list[int] = []
    repeats: list[list[int]] = []  # [where the repeated passage starts, passes left]
    for _ in range(_MAX_COMMANDS):
        if until is not None and tick >= until:
            break
        if not calls:
            seen.setdefault(at, tick)
        command = _u8(data, at)
        at += 1
        if command < 0x80:
            velocity = _u8(data, at)
            length, at = _length(data, at + 1)
            loudness = min(127, round(velocity * volume * expression / 127**2))
            key = min(127, max(0, command + transpose))
            last = track.notes[-1] if track.notes else None
            if ties and last and last.key == key and last.tick + last.length == tick:
                track.notes[-1] = replace(last, length=last.length + length)
            elif loudness:
                track.notes.append(Note(tick, length, key, loudness, program))
            tick += length if waits else 0
        elif command == 0x80:
            length, at = _length(data, at)
            tick += length
        elif command == 0x81:
            program, at = _length(data, at)
        elif command == 0x93:
            track.opened.append((_u8(data, at), base + _u24(data, at + 1), tick))
            at += 4
        elif command == 0x94:
            target = base + _u24(data, at)
            if target in seen:
                if track.loop is None:
                    track.loop = (seen[target], tick)
                if until is None or track.loop[0] == track.loop[1]:
                    break
            at = target
        elif command == 0x95:
            calls.append(at + 3)
            at = base + _u24(data, at)
        elif command == 0xFD:
            at = calls.pop() if calls else at
        elif command == 0xC1:
            volume, at = _u8(data, at), at + 1
        elif command == 0xD5:
            expression, at = _u8(data, at), at + 1
        elif command == 0xC3:
            transpose, at = _unpack("b", data, at), at + 1
        elif command == 0xC8:
            ties, at = bool(_u8(data, at)), at + 1
        elif command == 0xC7:
            waits, at = bool(_u8(data, at)), at + 1
        elif command == 0xD4:
            repeats.append([at + 1, _u8(data, at)])
            at += 1
        elif command == 0xFC:
            if repeats and repeats[-1][1] == 0:  # 0 passes: for ever
                raise NdsError("a track repeats a passage for ever, which is not supported")
            if repeats:
                repeats[-1][1] -= 1
                if repeats[-1][1]:
                    at = repeats[-1][0]
                else:
                    repeats.pop()
        elif command == 0xE1:
            track.tempos.append((tick, _u16(data, at)))
            at += 2
        elif command == 0xFF:
            break
        elif command in _SKIPPED:
            at += _SKIPPED[command]
        elif command in (0xA0, 0xA1, 0xA2):
            raise NdsError("it plays by random numbers or the game's state, not one fixed way")
        else:
            raise NdsError(f"unknown command {command:#04x} at {at - 1:#x}")
    else:
        raise NdsError("a track never ends")
    # A track that waits for none of its notes ends with the last of them, not with its commands.
    tails = [] if track.loop else [note.tick + note.length for note in track.notes]
    track.end = max([tick, *tails])
    return track


@dataclass(frozen=True)
class Sequence:
    """A sequence played from its start through its loop once."""

    tracks: dict[int, list[Note]]
    tempos: list[tuple[int, int]]  # (tick, bpm), from tick 0
    loop: tuple[int, int] | None  # the longest loop's ticks; None for one that ends
    end: int

    @property
    def seconds(self) -> float:
        changes = [*self.tempos, (self.end, 0)]
        return sum(
            (after - tick) * 60 / (bpm * TICKS)
            for (tick, bpm), (after, _) in zip(changes, changes[1:], strict=False)
        )


def _held(notes: list[Note], end: int) -> list[Note]:
    """The notes cut at the end; one of length 0 is held to the track's next note."""
    starts = sorted({note.tick for note in notes})
    following = dict(zip(starts, [*starts[1:], end], strict=True))
    return [
        replace(note, length=min(note.length or following[note.tick] - note.tick, end - note.tick))
        for note in notes
    ]


def read(song: Song) -> Sequence:
    data = song.archive.file(_SEQUENCE, song.index)
    if data[:4] != b"SSEQ":
        raise NdsError("its file is not a sequence")
    base = _u32(data, 0x18)
    starts, once, waiting = {}, {}, [(0, base, 0)]
    while waiting:  # any track may open others, and at any time
        number, start, tick = waiting.pop(0)
        if number not in starts:
            starts[number] = (start, tick)
            once[number] = _run(data, base, start, tick)
            waiting += once[number].opened
    # The tracks loop each on its own; the longest pass sets the end, and the others go round.
    end = max(track.end for track in once.values())
    played = {number: _run(data, base, *at, end) for number, at in sorted(starts.items())}
    tempos = {0: _DEFAULT_BPM}
    changes = [change for track in played.values() for change in track.tempos]
    # By tick alone: of two changes on one tick the later command holds, not the faster tempo.
    for tick, bpm in sorted(changes, key=lambda change: change[0]):
        if bpm < _SLOWEST:
            raise NdsError(f"a tempo of {bpm} bpm")
        tempos[tick] = bpm
    loops = [track.loop for track in once.values() if track.loop and track.notes]
    return Sequence(
        {number: _held(track.notes, end) for number, track in played.items() if track.notes},
        sorted(tempos.items()),
        max(loops, key=lambda loop: loop[1] - loop[0], default=None),
        end,
    )


def after_rest(sequence: Sequence, ticks: int) -> Sequence:
    """The sequence with a rest before it, which puts the first downbeat on a bar line."""
    return Sequence(
        {
            number: [replace(note, tick=note.tick + ticks) for note in notes]
            for number, notes in sequence.tracks.items()
        },
        [(tick + ticks if tick else 0, bpm) for tick, bpm in sequence.tempos],
        sequence.loop and (sequence.loop[0] + ticks, sequence.loop[1] + ticks),
        sequence.end + ticks,
    )


# --- the instruments ---


_SAMPLE, _SQUARE, _NOISE, _DRUM_SET, _KEY_SPLIT = 1, 2, 3, 16, 17

# The IMA ADPCM step sizes and index moves.
_STEPS = (
    *(7, 8, 9, 10, 11, 12, 13, 14, 16, 17, 19, 21, 23, 25, 28, 31, 34, 37, 41, 45, 50, 55, 60),
    *(66, 73, 80, 88, 97, 107, 118, 130, 143, 157, 173, 190, 209, 230, 253, 279, 307, 337, 371),
    *(408, 449, 494, 544, 598, 658, 724, 796, 876, 963, 1060, 1166, 1282, 1411, 1552, 1707, 1878),
    *(2066, 2272, 2499, 2749, 3024, 3327, 3660, 4026, 4428, 4871, 5358, 5894, 6484, 7132, 7845),
    *(8630, 9493, 10442, 11487, 12635, 13899, 15289, 16818, 18500, 20350, 22385, 24623, 27086),
    *(29794, 32767),
)
_MOVES = (-1, -1, -1, -1, 2, 4, 6, 8)


def _adpcm(data: bytes) -> list[int]:
    value, index = _unpack("h", data, 0), min(88, _u8(data, 2) & 0x7F)
    samples = []
    for byte in data[4:]:
        for code in (byte & 15, byte >> 4):
            step = _STEPS[index]
            change = step >> 3
            change += step >> 2 if code & 1 else 0
            change += step >> 1 if code & 2 else 0
            change += step if code & 4 else 0
            value = max(-32767, value - change) if code & 8 else min(32767, value + change)
            index = min(88, max(0, index + _MOVES[code & 7]))
            samples.append(value)
    return samples


def _wave(waves: bytes, index: int) -> tuple[np.ndarray, int]:
    """A sample's steady part, its loop where it has one long enough to measure, and its rate."""
    at = _u32(waves, 0x3C + 4 * index)
    form, loops, rate = _u8(waves, at), _u8(waves, at + 1), _u16(waves, at + 2)
    before, size = 4 * _u16(waves, at + 6), 4 * _u32(waves, at + 8)
    data = waves[at + 12 : at + 12 + before + size]
    if form == 0:
        samples, start = np.frombuffer(data, "i1"), before
    elif form == 1:
        samples, start = np.frombuffer(data[: len(data) // 2 * 2], "<i2"), before // 2
    else:
        samples, start = np.array(_adpcm(data)), 2 * (before - 4)
    if loops and len(samples) - start > 2000:
        samples = samples[start:]
    return samples.astype(float), rate


def octaves_off(samples: np.ndarray, rate: int, root: int) -> int | None:
    """How many octaves above the key it is mapped to a sample sounds, None where that is unclear.

    From the autocorrelation: the shortest period that repeats as well as the best one is the
    pitch, and for a lower octave the root's own period must not repeat, so a sample with a little
    of the octave below in it stays where it is written."""
    quarter = len(samples) // 4
    part = samples[quarter : quarter + 8192]
    part = part - part.mean() if len(part) else part
    size = len(part)
    if size < 256 or not rate or not part.any():
        return None
    spectrum = np.abs(np.fft.rfft(part, 2 * size)) ** 2
    again = np.fft.irfft(spectrum)[:size] / (size - np.arange(size))
    again /= again[0]
    low, high = max(2, rate // 4000), min(size // 2, rate // 30)
    peaks = [lag for lag in range(low, high) if again[lag - 1] <= again[lag] >= again[lag + 1]]
    if not peaks:
        return None
    best = max(again[lag] for lag in peaks)
    lag = next(lag for lag in peaks if again[lag] >= _SAME * best)
    interval = 69 + 12 * np.log2(rate / lag / 440) - root
    octaves = round(interval / 12)
    if best < _PERIODIC or abs(interval - 12 * octaves) > 0.5:
        return None
    if octaves < 0:
        written = round(rate / (440 * 2 ** ((root - 69) / 12)))
        if written < 1 or again[max(1, written - 1) : written + 2].max() >= _WEAK * best:
            return None
    return octaves


class Bank:
    """What a sequence's programs play: samples by key, the console's square waves, its noise."""

    def __init__(self, archive: Archive, index: int) -> None:
        self._archive = archive
        self._data = archive.file(_BANK, index)
        record = archive.record(_BANK, index)
        self._waves = [_u16(archive.data, record + 4 + 2 * slot) for slot in range(4)]
        self._octaves = cache(self._measure)  # each program measured once

    def _region(self, program: int, key: int) -> tuple[int, int, int]:
        """(the program's kind, the kind of what the key plays, where its parameters are)"""
        if program >= _u32(self._data, 0x38):
            return 0, 0, 0
        entry = _u32(self._data, 0x3C + 4 * program)
        kind, at = entry & 0xFF, entry >> 8 & 0xFFFF
        if kind == _DRUM_SET:
            first, last = _u8(self._data, at), _u8(self._data, at + 1)
            if not first <= key <= last:
                return kind, 0, 0
            at += 2 + 12 * (key - first)
        elif kind == _KEY_SPLIT:
            splits = [_u8(self._data, at + n) for n in range(8)]
            part = next((n for n, last in enumerate(splits) if key <= last), None)
            if part is None:
                return kind, 0, 0
            at += 8 + 12 * part
        else:
            return kind, kind, at
        return kind, _u16(self._data, at), at + 2

    def _measure(self, program: int) -> int:
        """The octaves a program sounds above its keys. An instrument is sampled at several keys
        and tuned as one, so it moves as a whole, and only when more than half its samples have a
        clear pitch and all of those say the same. Inharmonic partials, a bell's or a timpani's,
        mislead the measuring of single samples, and moved one by one they would scramble a
        line."""
        samples = set()
        for key in range(128):
            _, plays, at = self._region(program, key)
            if plays == _SAMPLE and _u16(self._data, at + 2) < 4:
                form = (_u16(self._data, at + 2), _u16(self._data, at), _u8(self._data, at + 4))
                samples.add(form)
        found = [self._sample_octaves(*sample) for sample in samples]
        clear = [octaves for octaves in found if octaves is not None]
        agree = len(set(clear)) == 1 and 2 * len(clear) > len(found)
        return clear[0] if agree else 0

    def _sample_octaves(self, slot: int, wave: int, root: int) -> int | None:
        try:
            return octaves_off(*_wave(self._archive.file(_WAVES, self._waves[slot]), wave), root)
        except NdsError:  # often one no song plays, so it is no reason to refuse this one
            return None

    def sounds(self, program: int, key: int) -> tuple[bool, int] | None:
        """Whether a key of a program is a drum, and the octaves it sounds above the key; None for
        one that plays nothing."""
        kind, plays, at = self._region(program, key)
        if plays not in (_SAMPLE, _SQUARE, _NOISE):
            return None
        if kind == _DRUM_SET or plays == _NOISE:
            return True, 0
        return False, self._octaves(program) if plays == _SAMPLE else 0


# --- the band MIDI ---


@dataclass(frozen=True)
class Band:
    voices: dict[str, list[Note]]  # by track name, at the pitch each sounds
    drums: list[Note]
    octaves: dict[str, int]  # the voices whose notes moved, and by how many octaves
    echoes: list[tuple[str, str, int]]  # (the voice left out, what it echoes, ticks late)
    silent: int  # the notes on keys their instrument has no sound for


def _echo(voice: list[Note], of: list[Note]) -> int | None:
    """How many ticks late `voice` repeats `of`, or None when it is no echo of it. An echo is no
    louder than the notes it repeats, whatever else `of` plays."""
    if len(voice) < _ECHO_NOTES or len({note.key for note in voice}) < _ECHO_KEYS:
        return None
    struck = {(note.tick, note.key): note.velocity for note in of}

    def repeated(late: int) -> list[tuple[int, int]]:
        """(its velocity, the repeated note's) of each note of `voice` that repeats one"""
        pairs = ((note.velocity, struck.get((note.tick - late, note.key))) for note in voice)
        return [(own, other) for own, other in pairs if other is not None]

    if len(repeated(0)) >= _UNISON * len(voice):
        return None
    for late in range(1, _ECHO_TICKS + 1):
        pairs = repeated(late)
        if len(pairs) >= _ECHO_SHARE * len(voice):
            return late if sum(own - other for own, other in pairs) <= 0 else None
    return None


def band(sequence: Sequence, bank: Bank) -> Band:
    """The notes by instrument. A track that changes program is several instruments in turn, so a
    voice is one track's notes on one program, `t03-p018`; every drum goes to one voice."""
    voices: dict[str, list[Note]] = defaultdict(list)
    moved: dict[str, int] = {}
    drums, silent = [], 0
    for number, notes in sorted(sequence.tracks.items()):
        for note in notes:
            sound = bank.sounds(note.program, note.key)
            if sound is None:
                silent += 1
                continue
            is_drum, octaves = sound
            if is_drum:
                drums.append(note)
                continue
            name = f"t{number:02d}-p{note.program:03d}"
            key = note.key + 12 * octaves
            if octaves and 0 <= key <= 127:
                note = replace(note, key=key)
                moved[name] = octaves
            voices[name].append(note)
    echoes = []
    for name in list(voices):
        for other in voices:
            late = _echo(voices[name], voices[other]) if other != name else None
            if late is not None:
                echoes.append((name, other, late))
                del voices[name]
                break
    # An echo can stay on one instrument while the track it follows changes: then it repeats no
    # single voice, only the track.
    for name in list(voices):
        for track in dict.fromkeys(other[:3] for other in voices if other[:3] != name[:3]):
            whole = [note for other in voices if other[:3] == track for note in voices[other]]
            late = _echo(voices[name], whole)
            if late is not None:
                echoes.append((name, track, late))
                del voices[name]
                break
    octaves = {name: moved[name] for name in voices if name in moved}
    return Band(dict(voices), sorted(drums, key=lambda n: (n.tick, n.key)), octaves, echoes, silent)


def beat_weights(played: Band, meter: tuple[int, int]) -> list[float]:
    """The share of the band's weight that starts on each beat of the bar: every attack on a beat
    counts its length, up to a whole note, three times over below C3, and a crash as much as a
    long chord. The downbeat is usually the heaviest, so a heavier beat hints at a pickup."""
    beat = TICKS * 4 // meter[1]
    weights = [0.0] * meter[0]
    for notes in played.voices.values():
        for note in notes:
            if note.tick % beat == 0:
                weight = min(note.length, 4 * TICKS) * (3 if note.key < 48 else 1)
                weights[note.tick // beat % meter[0]] += weight
    for note in played.drums:
        if note.tick % beat == 0 and note.key in _CRASHES:
            weights[note.tick // beat % meter[0]] += 600
    total = sum(weights) or 1
    return [weight / total for weight in weights]


def _track(name: str, events: list[tuple[int, int, mido.Message]], end: int) -> mido.MidiTrack:
    track = mido.MidiTrack([mido.MetaMessage("track_name", name=name)])
    now = 0
    for tick, _, message in sorted(events, key=lambda event: event[:2]):
        track.append(message.copy(time=(tick - now) * _SCALE))
        now = tick
    track.append(mido.MetaMessage("end_of_track", time=(end - now) * _SCALE))
    return track


def _restruck(notes: list[Note]) -> list[Note]:
    """The notes with one still sounding when its key is struck again cut there, so that each
    note-off in the MIDI ends the note it belongs to."""
    following: dict[int, int] = {}
    cut = []
    for note in sorted(notes, key=lambda note: (note.tick, note.length), reverse=True):
        length = min(note.length, following.get(note.key, note.tick + note.length) - note.tick)
        if length > 0:  # of two on one tick, the longer is kept
            cut.append(replace(note, length=length))
            following[note.key] = note.tick
    return cut[::-1]


def midi(sequence: Sequence, played: Band, meter: tuple[int, int]) -> mido.MidiFile:
    """A type 1 file: the tempos and the meter, a track per voice, then `drums`."""
    built = mido.MidiFile(type=1, ticks_per_beat=TICKS * _SCALE)
    signature = mido.MetaMessage("time_signature", numerator=meter[0], denominator=meter[1])
    tempos = [
        (tick, 1, mido.MetaMessage("set_tempo", tempo=mido.bpm2tempo(bpm)))
        for tick, bpm in sequence.tempos
    ]
    built.tracks.append(_track("tempo", [(0, 0, signature), *tempos], sequence.end))
    # A channel per track of the game's, so one track's note doesn't cut another's on the same key;
    # the sixteenth, should a sequence use all, shares the last.
    free = [channel for channel in range(16) if channel != _DRUM_CHANNEL]
    order = list(dict.fromkeys(name[:3] for name in played.voices))
    voices = [
        (name, free[min(order.index(name[:3]), len(free) - 1)], notes)
        for name, notes in played.voices.items()
    ]
    if played.drums:
        voices.append(("drums", _DRUM_CHANNEL, played.drums))
    for name, channel, notes in voices:
        events = []
        for note in _restruck(notes):
            on = mido.Message("note_on", channel=channel, note=note.key, velocity=note.velocity)
            off = mido.Message("note_off", channel=channel, note=note.key)
            events += [(note.tick, 1, on), (note.tick + note.length, 0, off)]
        built.tracks.append(_track(name, events, sequence.end))
    return built


def bank_of(song: Song) -> Bank:
    record = song.archive.record(_SEQUENCE, song.index)
    return Bank(song.archive, _u16(song.archive.data, record + 4))
