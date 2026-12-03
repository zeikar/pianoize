"""A MIDI file's chord markers and the notes of its named tracks, as tsumugi writes both: evidence
to weigh, never the answer key."""

import mido

from . import notes


class EvidenceError(ValueError):
    pass


def markers(midi: mido.MidiFile) -> list[tuple[float, str]]:
    """(seconds, text) of every marker, by time, the text as written. Nothing else is read: a
    tsumugi file can carry lyrics in its text and lyrics messages."""
    if midi.type == 2:
        raise EvidenceError("a type 2 MIDI file's tracks share no timeline to place markers on")
    found = []
    now = 0.0
    for message in midi:  # iterating a MidiFile merges the tracks and applies the tempo map
        now += message.time
        if message.type == "marker":
            found.append((now, message.text))
    return found


def track_notes(midi: mido.MidiFile, name: str) -> list[notes.Note]:
    """The notes of the tracks named `name`, timed by the whole file's tempo map, which tsumugi
    writes on a track of its own."""
    chosen = [i for i, track in enumerate(midi.tracks) if track.name == name]
    if not chosen:
        names = ", ".join(repr(track.name) for track in midi.tracks if track.name)
        raise EvidenceError(f"no track named {name!r}; tracks named: {names or 'none'}")
    return notes.read(midi, chosen)
