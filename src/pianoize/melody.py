"""A melody MIDI's notes in seconds, kept to one voice, and the names of pitches."""

from typing import NamedTuple

import mido

_PITCH_NAMES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")


class Note(NamedTuple):
    onset: float  # seconds
    offset: float
    pitch: int


# Notes this close together are one attack spread by the transcriber, not two melody notes.
_SAME_ONSET = 0.030
_DRUM_CHANNEL = 9


def notes(midi: mido.MidiFile) -> list[Note]:
    """Every note of every track by onset, without drums. A note struck again while sounding ends at
    the new strike, and a note still sounding at the end of the file ends there."""
    open_notes: dict[tuple[int, int], float] = {}
    found: list[Note] = []
    now = 0.0
    for message in midi:  # iterating a MidiFile merges the tracks and applies the tempo map
        now += message.time
        if message.is_meta or message.type not in ("note_on", "note_off"):
            continue
        if message.channel == _DRUM_CHANNEL:
            continue
        key = (message.channel, message.note)
        starts = message.type == "note_on" and message.velocity > 0
        if key in open_notes:
            found.append(Note(open_notes.pop(key), now, message.note))
        if starts:
            open_notes[key] = now
    found.extend(Note(onset, now, pitch) for (_, pitch), onset in open_notes.items())
    return sorted(found)


def monophonic(melody: list[Note]) -> list[Note]:
    """One voice: of notes starting within 30 ms of each other the highest stays, and each note
    ends at the next one's onset."""
    groups: list[list[Note]] = []
    for note in sorted(melody):
        if groups and note.onset - groups[-1][0].onset <= _SAME_ONSET:
            groups[-1].append(note)
        else:
            groups.append([note])
    kept = [max(group, key=lambda n: n.pitch) for group in groups]
    return [
        Note(
            note.onset,
            min(note.offset, kept[i + 1].onset) if i + 1 < len(kept) else note.offset,
            note.pitch,
        )
        for i, note in enumerate(kept)
    ]


def pitch_name(pitch: int) -> str:
    return f"{_PITCH_NAMES[pitch % 12]}{pitch // 12 - 1}"
