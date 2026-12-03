import mido
import pytest

from pianoize import evidence

# The transcription counts 60 bpm at 480 ticks per beat, so 480 ticks are a second; its tempo
# sits only on the conductor track.
MARKERS = [(0, "Am7"), (1440, "Bb")]
BASS = [(0, 720, 36, 80), (960, 1920, 29, 80)]


def source_midi(tick_midi) -> mido.MidiFile:
    meta = [(tick, mido.MetaMessage("marker", text=text)) for tick, text in MARKERS]
    meta += [
        (0, mido.MetaMessage("lyrics", text="la la")),
        (0, mido.MetaMessage("text", text="words")),
    ]
    source = tick_midi([], tempos=[(0, 60)], meta=meta)
    for name, played in (("electric_bass", BASS), ("piano", [(0, 2880, 70, 80)])):
        named = tick_midi(played, meta=[(0, mido.MetaMessage("track_name", name=name))])
        source.tracks.append(named.tracks[0])
    return source


def test_markers_read_markers_only(tick_midi):
    found = evidence.markers(source_midi(tick_midi))
    assert found == [(0.0, "Am7"), (pytest.approx(3.0), "Bb")]


def test_markers_refuse_a_type_2_file(tick_midi):
    midi = source_midi(tick_midi)
    midi.type = 2
    with pytest.raises(evidence.EvidenceError, match="share no timeline"):
        evidence.markers(midi)


def test_track_notes_reads_the_named_track_on_the_files_tempo_map(tick_midi):
    found = evidence.track_notes(source_midi(tick_midi), "electric_bass")
    assert [(n.pitch, n.onset, n.offset) for n in found] == [(36, 0.0, 1.5), (29, 2.0, 4.0)]


def test_an_unknown_track_is_refused_naming_the_tracks(tick_midi):
    with pytest.raises(evidence.EvidenceError, match="no track named 'bass'.*'electric_bass'"):
        evidence.track_notes(source_midi(tick_midi), "bass")


def test_a_file_without_track_names_says_so(tick_midi):
    with pytest.raises(evidence.EvidenceError, match="; tracks named: none$"):
        evidence.track_notes(tick_midi(BASS), "electric_bass")
