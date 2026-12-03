"""A MIDI file's notes, by tick and by second, and its tempo map."""

import bisect
from collections.abc import Iterator
from dataclasses import dataclass

import mido

from .melody import _DRUM_CHANNEL

_DEFAULT_TEMPO = 500000  # microseconds per beat until the first set_tempo


@dataclass(frozen=True)
class Note:
    on_tick: int
    off_tick: int
    pitch: int
    velocity: int
    onset: float  # seconds
    offset: float


def tempo_map(midi: mido.MidiFile) -> list[tuple[int, float, int]]:
    """(tick, seconds at that tick, tempo from there on), from tick 0; tempo events may sit on any
    track."""
    changes: dict[int, int] = {}
    for track in midi.tracks:
        tick = 0
        for message in track:
            tick += message.time
            if message.type == "set_tempo":
                changes[tick] = message.tempo
    changes.setdefault(0, _DEFAULT_TEMPO)
    segments: list[tuple[int, float, int]] = []
    for tick in sorted(changes):
        if segments:
            last_tick, last_seconds, last_tempo = segments[-1]
            seconds = last_seconds + mido.tick2second(
                tick - last_tick, midi.ticks_per_beat, last_tempo
            )
        else:
            seconds = 0.0
        segments.append((tick, seconds, changes[tick]))
    return segments


def seconds_at(segments: list[tuple[int, float, int]], ticks_per_beat: int, tick: int) -> float:
    index = bisect.bisect_right([s[0] for s in segments], tick) - 1
    start, seconds, tempo = segments[index]
    return seconds + mido.tick2second(tick - start, ticks_per_beat, tempo)


def _pairs(track: mido.MidiTrack) -> Iterator[tuple[mido.Message, int, int]]:
    """(note-on, on_tick, off_tick) of each note of a track, without drums. A strike of a sounding
    pitch ends it there, and a note still sounding ends at the end of the track."""
    open_notes: dict[tuple[int, int], tuple[mido.Message, int]] = {}  # -> (note-on, on_tick)
    now = 0
    for message in track:
        now += message.time
        if message.is_meta or message.type not in ("note_on", "note_off"):
            continue
        if message.channel == _DRUM_CHANNEL:
            continue
        key = (message.channel, message.note)
        if key in open_notes:
            yield *open_notes.pop(key), now
        if message.type == "note_on" and message.velocity > 0:
            open_notes[key] = (message, now)
    for on, on_tick in open_notes.values():
        yield on, on_tick, now


def read(midi: mido.MidiFile, tracks: list[int] | None = None) -> list[Note]:
    """Every note by onset, without drums, paired per track; with `tracks`, only the notes of the
    tracks at those indexes, still timed by every track's tempo changes."""
    segments = tempo_map(midi)
    found: list[Note] = []
    for track in midi.tracks if tracks is None else [midi.tracks[i] for i in tracks]:
        for on, on_tick, off_tick in _pairs(track):
            found.append(
                Note(
                    on_tick,
                    off_tick,
                    on.note,
                    on.velocity,
                    seconds_at(segments, midi.ticks_per_beat, on_tick),
                    seconds_at(segments, midi.ticks_per_beat, off_tick),
                )
            )
    return sorted(found, key=lambda n: (n.onset, n.pitch, n.on_tick))


def tick_at(midi: mido.MidiFile, seconds: float) -> int:
    """The tick nearest a time in seconds: the inverse of the file's tempo map."""
    return tick_in(tempo_map(midi), midi.ticks_per_beat, seconds)


def tick_in(segments: list[tuple[int, float, int]], ticks_per_beat: int, seconds: float) -> int:
    """The tick nearest a time in seconds on a tempo map: the inverse of seconds_at."""
    index = max(bisect.bisect_right([s[1] for s in segments], seconds) - 1, 0)
    start, start_seconds, tempo = segments[index]
    return start + round(mido.second2tick(seconds - start_seconds, ticks_per_beat, tempo))
