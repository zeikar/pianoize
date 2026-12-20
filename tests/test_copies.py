import pytest
from test_dump import named, source_midi

from pianoize import copies
from pianoize.arrangement import parse
from pianoize.bars import Meter
from pianoize.notes import tempo_map

# At 480 ticks a beat, 120 bpm: 1920 a 4/4 bar, 240 an eighth.
METER = Meter(480, 4, 4)
BAR = 1920
EIGHTHS = [(i * 240, i * 240 + 200) for i in range(8)]


def in_bar(bar, spans, pitch):
    return [(on + (bar - 1) * BAR, off + (bar - 1) * BAR, pitch, 80) for on, off in spans]


@pytest.fixture
def listed(tick_midi, write_score):
    """The copies list for a score of `format 1` and the lines given, on an eight-bar 4/4
    cover, against a source of the tracks given."""

    def run(*lines, tracks=()):
        cover = tick_midi([(0, BAR * 8, 60, 80)])
        score = parse(write_score(*lines).read_text(encoding="utf-8"), METER.sixteenths_per_bar)
        source = source_midi(tick_midi, *tracks)
        return copies.report(*copies.items(score, METER, tempo_map(cover), source))

    return run


SCORE = ("bar 1 | A", "  L 0:A2:16", "bars 2-2 = 1-1")


def test_a_copy_whose_band_matches_its_source_is_not_listed(tick_midi, listed):
    bass = named(tick_midi, "electric_bass", in_bar(1, EIGHTHS, 33) + in_bar(2, EIGHTHS, 33))
    assert listed(*SCORE, tracks=[bass]) == "copies against the band: 0 of 1 differ"


def test_a_part_entering_in_the_copy_is_listed_with_both_counts(tick_midi, listed):
    bass = named(tick_midi, "electric_bass", in_bar(2, EIGHTHS, 33))
    drums = named(tick_midi, "drums", in_bar(2, EIGHTHS[::2], 36), channel=9)
    assert listed(*SCORE, tracks=[bass, drums]) == (
        "bar 2  copy of 1  electric_bass 8/0  drums 4/0\ncopies against the band: 1 of 1 differ"
    )


@pytest.mark.parametrize(
    ("source", "copy", "differs"),
    [
        (3, 8, False),  # under three times: a strum's jitter
        (2, 6, True),  # three times: held notes to eighths
        (0, 3, False),  # under four strikes
        (4, 0, True),  # the part stops in the copy
    ],
)
def test_a_part_differs_at_four_strikes_and_three_times_the_other(
    tick_midi, listed, source, copy, differs
):
    played = in_bar(1, EIGHTHS[:source], 33) + in_bar(2, EIGHTHS[:copy], 33)
    report = listed(*SCORE, tracks=[named(tick_midi, "electric_bass", played)])
    assert report.endswith(f"{int(differs)} of 1 differ")


def test_the_voices_and_an_overridden_bar_are_not_compared(tick_midi, listed):
    voice = named(tick_midi, "melody", in_bar(2, EIGHTHS, 69))
    bass = named(tick_midi, "electric_bass", in_bar(3, EIGHTHS, 33))
    lines = (*SCORE, "bars 3-3 = 1-1", "bar 3 | A", "  L 0:A2:2")
    assert listed(*lines, tracks=[voice, bass]) == "copies against the band: 0 of 1 differ"


def test_a_copy_of_a_copy_is_compared_with_the_bar_whose_notes_it_carries(tick_midi, listed):
    # Bar 3 copies bar 2, itself a copy of bar 1: its band matches bar 2's, not bar 1's.
    bass = named(tick_midi, "electric_bass", in_bar(2, EIGHTHS, 33) + in_bar(3, EIGHTHS, 33))
    assert listed(*SCORE, "bars 3-3 = 2-2", tracks=[bass]) == (
        "bar 2  copy of 1  electric_bass 8/0\n"
        "bar 3  copy of 1  electric_bass 8/0\n"
        "copies against the band: 2 of 2 differ"
    )


def test_the_drums_come_last_whatever_their_track(tick_midi, listed):
    drums = named(tick_midi, "drums", in_bar(2, EIGHTHS, 36), channel=9)
    bass = named(tick_midi, "electric_bass", in_bar(2, EIGHTHS, 33))
    assert listed(*SCORE, tracks=[drums, bass]).startswith(
        "bar 2  copy of 1  electric_bass 8/0  drums 8/0\n"
    )


def test_tracks_sharing_a_name_are_one_part(tick_midi, listed):
    first = named(tick_midi, "piano", in_bar(2, EIGHTHS[:4], 60))
    second = named(tick_midi, "piano", in_bar(2, EIGHTHS[4:], 64))
    assert listed(*SCORE, tracks=[first, second]).startswith("bar 2  copy of 1  piano 8/0\n")


def test_a_score_copying_no_bar_prints_nothing(tick_midi, listed):
    bass = named(tick_midi, "electric_bass", in_bar(1, EIGHTHS, 33))
    assert listed("bar 1 | A", "  L 0:A2:16", tracks=[bass]) is None


def test_bars_are_placed_by_seconds_on_the_cover_in_its_meter(tick_midi, write_score):
    # A 3/4 cover at 60 bpm: a bar lasts 3 s. The source, at 120 bpm, plays eighths from 3 s.
    meter = Meter(480, 3, 4)
    cover = tick_midi([(0, 1440 * 4, 60, 80)], tempos=[(0, 60)])
    score = parse(write_score("bar 1 | A", "  L 0:A2:12", "bars 2-2 = 1-1").read_text(), 12)
    start = 3 * 960
    bass = named(
        tick_midi,
        "electric_bass",
        [(start + i * 240, start + i * 240 + 200, 33, 80) for i in range(6)],
    )
    found = copies.items(score, meter, tempo_map(cover), source_midi(tick_midi, bass))
    assert copies.report(*found).startswith("bar 2  copy of 1  electric_bass 6/0\n")


def test_a_chord_is_one_attack(tick_midi, listed):
    strums = [(on, off, pitch, 80) for on, off in EIGHTHS[:4] for pitch in (45, 52, 57)]
    guitar = named(
        tick_midi, "distorted_guitar", [(on + BAR, off + BAR, p, v) for on, off, p, v in strums]
    )
    assert listed(*SCORE, tracks=[guitar]).startswith("bar 2  copy of 1  distorted_guitar 4/0")
