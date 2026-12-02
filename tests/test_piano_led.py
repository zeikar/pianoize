import pytest
from test_backing import BAR, METER, band
from typer.testing import CliRunner

from pianoize import piano_led
from pianoize.arrangement import parse
from pianoize.cli import app
from pianoize.evidence import EvidenceError
from pianoize.notes import tempo_map

SIXTEENTH = 120


@pytest.fixture
def left_out(tick_midi, write_score):
    """The list of a score's lines against a piano of (on_tick, off_tick, pitch) notes, over
    `bars`."""

    def run(*lines, piano, bars=(1, 2), track="piano"):
        cover = tick_midi([(0, BAR * 4, 60, 80)])
        score = parse(write_score(*lines).read_text(encoding="utf-8"), METER.sixteenths_per_bar)
        source = band(tick_midi, piano, bass=[(0, BAR, 36)])
        found, read = piano_led.items(score, METER, tempo_map(cover), source, track, bars)
        return piano_led.report(found, read, METER).splitlines()

    return run


def total(left, read, octaves=0):
    return (
        f"piano: {left} of {read} notes not played at their pitch, {octaves} of them in another "
        "octave"
    )


def test_either_hand_and_either_role_plays_a_note(left_out):
    lines = ["bar 1 | C", "  M 0:E5:4", "  R 0:C5:4", "  L 0:C3:4"]
    piano = [(0, 480, 76), (0, 480, 72), (0, 480, 48)]
    assert left_out(*lines, piano=piano) == [total(0, 3)]


def test_a_note_no_hand_plays_is_listed_with_its_place(left_out):
    assert left_out("bar 1 | C", "  L 0:C3:4", piano=[(0, 480, 48), (480, 600, 59)]) == [
        "bar 1 pos 4  0:00.50  B3 (1)",
        total(1, 2),
    ]


@pytest.mark.parametrize(("late", "left"), [(0, 0), (1, 0), (2, 1)])
def test_a_note_within_a_sixteenth_plays_it(left_out, late, left):
    on = 480 + late * SIXTEENTH
    lines = left_out("bar 1 | C", "  L 4:C3:4", piano=[(on, on + 480, 48)])
    assert lines[-1] == total(left, 1)


def test_one_score_note_plays_one_transcribed_note(left_out):
    piano = [(0, 120, 48), (120, 240, 48)]
    assert left_out("bar 1 | C", "  L 0:C3:4", piano=piano) == [
        "bar 1 pos 1  0:00.12  C3 (1)",
        total(1, 2),
    ]


def test_another_octave_is_named_and_a_note_already_used_is_not_it(left_out):
    piano = [(0, 480, 60), (0, 480, 72)]
    assert left_out("bar 1 | C", "  L 0:C3:4", piano=piano) == [
        "bar 1 pos 0  0:00.00  C4 (4)  as C3",
        "bar 1 pos 0  0:00.00  C5 (4)",
        total(2, 2, 1),
    ]
    assert left_out("bar 1 | C", "  L 0:C4:4", piano=piano)[0] == "bar 1 pos 0  0:00.00  C5 (4)"


def test_only_the_bars_given_are_read(left_out):
    piano = [(0, 480, 48), (BAR, BAR + 480, 50), (2 * BAR, 2 * BAR + 480, 52)]
    assert left_out("bar 1 | C", "  L 0:C3:4", piano=piano, bars=(2, 2)) == [
        "bar 2 pos 0  0:02.00  D3 (4)",
        total(1, 1),
    ]


def test_a_note_across_the_bar_line_keeps_its_own_score_note(left_out):
    # The second bar's downbeat is not free for the first bar's last note a sixteenth before it.
    piano = [(BAR - 120, BAR, 48), (BAR, BAR + 480, 48)]
    lines = ["bar 1 | C", "  L 0:G3:4", "bar 2 | C", "  L 0:C3:4"]
    assert left_out(*lines, piano=piano, bars=(1, 1))[-1] == total(1, 1)


def test_a_sliver_is_not_read(left_out):
    assert left_out("bar 1 | C", "  L 0:C3:4", piano=[(0, 60, 59)]) == [total(0, 0)]


def test_a_track_the_source_lacks_is_an_error(left_out):
    with pytest.raises(EvidenceError, match="no track named 'organ'"):
        left_out("bar 1 | C", "  L 0:C3:4", piano=[(0, 480, 48)], track="organ")


def test_the_command_prints_the_list_and_exits_0(tmp_path, tick_midi, write_score):
    score = write_score("bar 1 | C", "  L 0:C3:4")
    cover, source = tmp_path / "cover.mid", tmp_path / "source.mid"
    tick_midi([(0, BAR * 4, 60, 80)]).save(cover)
    band(tick_midi, [(0, 480, 59)]).save(source)
    args = ["check-piano", str(score), "--cover", str(cover), "--source", str(source)]
    result = CliRunner().invoke(app, [*args, "--bars", "1-1"])
    assert result.exit_code == 0
    assert result.output.splitlines() == ["bar 1 pos 0  0:00.00  B3 (4)", total(1, 1)]
    assert CliRunner().invoke(app, args).exit_code == 2  # the bars are the section's
    missing = CliRunner().invoke(app, [*args, "--bars", "1-1", "--piano-track", "organ"])
    assert missing.exit_code == 1
    assert "no track named 'organ'" in " ".join(missing.output.split())
