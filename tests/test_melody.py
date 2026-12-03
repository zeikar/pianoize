import mido

from pianoize import melody

TICKS = 480


def melody_midi(*events: tuple[float, float, int], channel: int = 0) -> mido.MidiFile:
    """A one-track MIDI at 120 bpm with (onset_s, offset_s, pitch) notes."""
    messages = []
    for onset, offset, pitch in events:
        messages.append((onset, "note_on", pitch))
        messages.append((offset, "note_off", pitch))
    messages.sort(key=lambda m: m[0])
    mid = mido.MidiFile(ticks_per_beat=TICKS)
    track = mido.MidiTrack()
    mid.tracks.append(track)
    track.append(mido.MetaMessage("set_tempo", tempo=500000, time=0))
    last = 0
    for seconds, kind, pitch in messages:
        tick = round(seconds * 2 * TICKS)
        track.append(mido.Message(kind, note=pitch, velocity=64, channel=channel, time=tick - last))
        last = tick
    return mid


def test_notes_pairs_across_tracks_and_ignores_drums():
    mid = melody_midi((1.0, 1.5, 64))
    other = mido.MidiTrack()
    other.append(mido.Message("note_on", note=67, velocity=80, time=0))
    other.append(mido.Message("note_on", note=67, velocity=0, time=TICKS))  # velocity 0 ends it
    other.append(mido.Message("note_on", note=36, velocity=80, channel=9, time=0))
    mid.tracks.append(other)
    assert melody.notes(mid) == [(0.0, 0.5, 67), (1.0, 1.5, 64)]


def test_notes_closes_a_dangling_note_at_the_end_of_the_file():
    mid = mido.MidiFile(ticks_per_beat=TICKS)
    track = mido.MidiTrack()
    mid.tracks.append(track)
    track.append(mido.Message("note_on", note=60, velocity=80, time=0))
    track.append(mido.Message("note_on", note=62, velocity=80, time=TICKS))
    assert melody.notes(mid) == [(0.0, 0.5, 60), (0.5, 0.5, 62)]


def test_monophonic_keeps_the_highest_of_a_double_and_cuts_at_the_next_onset():
    polyphonic = [
        melody.Note(*n) for n in [(0.0, 2.0, 60), (0.02, 1.0, 64), (0.5, 1.5, 62), (1.0, 2.0, 65)]
    ]
    assert melody.monophonic(polyphonic) == [(0.02, 0.5, 64), (0.5, 1.0, 62), (1.0, 2.0, 65)]


def test_monophonic_groups_by_the_first_onset_not_by_chaining():
    chained = [melody.Note(*n) for n in [(0.0, 1.0, 60), (0.025, 1.0, 62), (0.05, 1.0, 64)]]
    assert [p for _, _, p in melody.monophonic(chained)] == [62, 64]


def test_pitch_name():
    assert melody.pitch_name(60) == "C4"
    assert melody.pitch_name(66) == "F#4"
