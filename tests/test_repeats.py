from dataclasses import replace

import numpy as np
import pytest
from typer.testing import CliRunner

from pianoize import repeats, stems
from pianoize.bars import Meter
from pianoize.cli import app
from pianoize.notes import tempo_map

# At 480 ticks a beat and 120 bpm: a sixteenth 120 ticks and 125 ms, a 4/4 bar 2 s.
METER = Meter(480, 4, 4)
FS = 512 / 44100
# A made-up phrase: (position in sixteenths, pitch, length) over two bars.
PHRASE = [(0, 60, 4), (4, 64, 2), (6, 62, 6), (12, 65, 4), (16, 67, 4), (20, 64, 8)]


def sung(tick_midi, phrases):
    """A melody of (first bar, notes) phrases, each note (position, pitch, length)."""
    return tick_midi(
        [
            (round(120 * (16 * (bar - 1) + at)), round(120 * (16 * (bar - 1) + at + length)), p, 80)
            for bar, notes in phrases
            for at, p, length in notes
        ]
    )


def without(index, phrase=PHRASE, hold=False):
    """The phrase without one note, the one before it held through it with `hold`."""
    left = list(phrase)
    at, _, length = left.pop(index)
    if hold:
        start, pitch, _ = left[index - 1]
        left[index - 1] = (start, pitch, at + length - start)
    return left


def vocals(stem_table, phrases, seconds=40):
    """A table whose vocals sing the phrases, a voice with no rest inside a note."""
    frames = int(seconds / FS)
    pitch, level = np.full(frames, np.nan), np.full(frames, -127.5)
    for bar, notes in phrases:
        for at, p, length in notes:
            start, end = (int(0.125 * (16 * (bar - 1) + x) / FS) for x in (at, at + length))
            pitch[start:end], level[start:end] = p, 0
    return stems.load(stem_table(frames, pitch=pitch, level=level))


@pytest.fixture
def listed(tick_midi):
    """The report of a melody of phrases, on a 4/4 grid at 120 bpm."""

    def run(phrases, table=None):
        melody = sung(tick_midi, phrases)
        times = tempo_map(melody)
        line = repeats.read(melody, METER, times)
        found = repeats.stretches(line, METER)
        items = repeats.items(line, found, METER, times, table)
        return repeats.report(line, found, items, METER, times, table).splitlines()

    return run


def test_equal_repeats_list_nothing(listed):
    assert listed([(1, PHRASE), (9, PHRASE)]) == [
        "compared: bars 1-2, 9-10",
        "repeats: 0 notes in some repeats only",
    ]


def test_a_melody_without_repeats_compares_nothing(listed):
    other = [(0, 71, 2), (3, 69, 2), (7, 74, 2), (10, 61, 2), (17, 70, 2)]
    assert listed([(1, PHRASE), (9, other)]) == [
        "compared: bars none",
        "repeats: 0 notes in some repeats only",
    ]


def test_an_empty_melody_compares_nothing(listed):
    assert listed([]) == ["compared: bars none", "repeats: 0 notes in some repeats only"]


def test_a_merged_restrike_is_listed_whatever_the_recording_sounds(listed, stem_table):
    # The note at 4 is struck again at 6 in the first; the second holds one note through both.
    struck = [(0, 60, 4), (4, 62, 2), (6, 62, 6), *PHRASE[3:]]
    merged = without(2, struck, hold=True)
    for table in (None, vocals(stem_table, [(1, struck), (9, merged)])):
        audio = "" if table is None else "  audio D4"
        assert listed([(1, struck), (9, merged)], table)[1:] == [
            f"bar 1 pos 6  0:00.75  D4 (6){audio}",
            f"  not at bar 9 pos 6  0:16.75  D4 from bar 9 pos 4{audio}",
            "repeats: 1 notes in some repeats only",
        ]


def test_a_note_lost_under_a_held_one_is_listed_where_the_recording_sounds_it(listed, stem_table):
    lost = without(1, hold=True)
    phrases = [(1, PHRASE), (9, lost)]
    expected = [
        "bar 1 pos 4  0:00.50  E4 (2)  audio E4",
        "  not at bar 9 pos 4  0:16.50  C4 from bar 9 pos 0  audio E4",
        "repeats: 1 notes in some repeats only",
    ]
    assert listed(phrases, vocals(stem_table, [(1, PHRASE), (9, PHRASE)]))[1:] == expected
    # The recording holds the note too: the singer left it out.
    assert listed(phrases, vocals(stem_table, phrases))[1:] == [
        "repeats: 0 notes in some repeats only"
    ]


def test_without_a_table_a_held_note_is_listed_and_a_struck_one_is_not(listed):
    held = listed([(1, PHRASE), (9, without(1, hold=True))])
    assert held[-1] == "repeats: 1 notes in some repeats only"
    other = [*PHRASE[:1], (4, 69, 2), *PHRASE[2:]]
    assert listed([(1, PHRASE), (9, other)])[-1] == "repeats: 0 notes in some repeats only"


def test_a_wrong_pitch_is_listed_where_the_recording_sounds_the_repeats(listed, stem_table):
    other = [*PHRASE[:1], (4, 69, 2), *PHRASE[2:]]
    table = vocals(stem_table, [(1, PHRASE), (9, PHRASE)])
    assert "  not at bar 9 pos 4  0:16.50  A4 from bar 9 pos 4  audio E4" in listed(
        [(1, PHRASE), (9, other)], table
    )


def test_a_note_the_singer_reaches_late_is_listed(listed, stem_table):
    # The second repeat holds C4 through the E4 the first strikes. The voice holds C4 into the
    # E4's place and reaches E4 for its last three quarters of a sixteenth: not the main pitch.
    phrases = [(1, PHRASE), (9, without(1, hold=True))]
    late = [(0, 60, 5.25), (5.25, 64, 0.75), *PHRASE[2:]]
    lines = listed(phrases, vocals(stem_table, [(1, PHRASE), (9, late)]))
    assert "  not at bar 9 pos 4  0:16.50  C4 from bar 9 pos 0  audio C4, E4 late" in lines
    # E4 shorter than half a sixteenth is not the note.
    brief = [(0, 60, 5.6), (5.6, 64, 0.4), *PHRASE[2:]]
    assert listed(phrases, vocals(stem_table, [(1, PHRASE), (9, brief)]))[-1] == (
        "repeats: 0 notes in some repeats only"
    )


def test_a_note_reached_late_past_the_next_onset_is_listed(listed, stem_table):
    # The second repeat holds C4 through the E4 the first strikes, but the voice leaves C4 on time
    # and comes in on E4 three quarters of a sixteenth late, holding it past the D4 the
    # transcription strikes next: the note's place silent but for a quarter of a sixteenth of E4.
    phrases = [(1, PHRASE), (9, without(1, hold=True))]
    late = [(0, 60, 4), (5.75, 64, 1.25), (7, 62, 5), *PHRASE[3:]]
    lines = listed(phrases, vocals(stem_table, [(1, PHRASE), (9, late)]))
    assert "  not at bar 9 pos 4  0:16.50  C4 from bar 9 pos 0  audio -, E4 late" in lines


def test_a_pitch_sung_after_the_next_onset_belongs_to_it(listed, stem_table):
    # The voice holds C4 through E4's place, the main pitch there, and sings E4 from a quarter of
    # a sixteenth before the D4 the transcription strikes next: that onset's note, mistranscribed.
    phrases = [(1, PHRASE), (9, without(1, hold=True))]
    late = [(0, 60, 5.75), (5.75, 64, 1.25), (7, 62, 5), *PHRASE[3:]]
    lines = listed(phrases, vocals(stem_table, [(1, PHRASE), (9, late)]))
    assert lines[-1] == "repeats: 0 notes in some repeats only"


def test_the_next_note_sung_early_is_not_a_note_reached_late(listed, stem_table):
    # The second repeat rests where the first has E4 and strikes E4 after it; the voice starts
    # that E4 a sixteenth and a half early, in the window a late E4 would sound in.
    first = [(0, 60, 4), (4, 64, 2), (8, 64, 4), *PHRASE[3:]]
    second = [(0, 60, 4), (8, 64, 4), *PHRASE[3:]]
    early = [(0, 60, 4), (6.5, 64, 5.5), *PHRASE[3:]]
    lines = listed([(1, first), (9, second)], vocals(stem_table, [(1, first), (9, early)]))
    assert lines[-1] == "repeats: 0 notes in some repeats only"


def vibrato(stem_table, phrases, at, wobble):
    """`vocals`, the note at (bar, position) sung with `wobble(seconds)` added to its pitch."""
    table = vocals(stem_table, phrases)
    pitch = table.vocals_pitch.copy()
    bar, position = at
    note = next(n for b, notes in phrases if b == bar for n in notes if n[0] == position)
    first, last = (int(0.125 * (16 * (bar - 1) + x) / FS) for x in (position, position + note[2]))
    pitch[first:last] += wobble(np.arange(last - first) * FS)
    return replace(table, vocals_pitch=pitch)


def test_vibrato_on_the_transcribed_pitch_is_not_a_note_reached_late(listed, stem_table):
    # The second repeat sings D#4 where the first has E4, 30 cents sharp with a slow 35-cent
    # vibrato: its sharp side rounds to E4 for about 77 ms unbroken, more than half a sixteenth,
    # every frame within AGREE_SEMITONES of D#4.
    other = [PHRASE[0], (4, 63, 2), *PHRASE[2:]]
    phrases = [(1, PHRASE), (9, other)]
    table = vibrato(stem_table, phrases, (9, 4), lambda t: 0.3 + 0.35 * np.sin(2 * np.pi * 4 * t))
    assert listed(phrases, table)[-1] == "repeats: 0 notes in some repeats only"


def test_scattered_frames_of_the_pitch_are_not_a_note_reached_late(listed, stem_table):
    # The voice flickers to E4 every other frame under the C4 held through E4's place.
    phrases = [(1, PHRASE), (9, without(1, hold=True))]
    flicker = lambda t: 4 * (np.rint(t / FS) % 2)  # noqa: E731
    table = vibrato(stem_table, [(1, PHRASE), (9, without(1, hold=True))], (9, 0), flicker)
    assert listed(phrases, table)[-1] == "repeats: 0 notes in some repeats only"


def test_the_note_before_ringing_into_a_rest_is_not_a_note_reached_late(listed, stem_table):
    # The first repeat strikes E4 twice; the second rests where the second E4 is, and the voice's
    # first E4 rings on through the rest's first third: no new note there.
    twice = [(0, 64, 4), (4, 64, 2), *PHRASE[2:]]
    once = [(0, 64, 4), *PHRASE[2:]]
    rings = [(0, 64, 4.67), *PHRASE[2:]]
    lines = listed([(1, twice), (9, once)], vocals(stem_table, [(1, twice), (9, rings)]))
    assert lines[-1] == "repeats: 0 notes in some repeats only"


def test_a_rest_is_listed_where_the_voice_sounds_there(listed, stem_table):
    phrases = [(1, PHRASE), (9, without(1))]
    table = vocals(stem_table, [(1, PHRASE), (9, PHRASE)])
    assert "  not at bar 9 pos 4  0:16.50  -  audio E4" in listed(phrases, table)
    assert listed(phrases, vocals(stem_table, phrases))[1:] == [
        "repeats: 0 notes in some repeats only"
    ]


def test_a_note_struck_earlier_is_not_listed(listed):
    # Pushed by more than NEAR_HALVES, the same note reads as its own.
    pushed = [*PHRASE[:3], (10, 65, 6), *PHRASE[4:]]
    pushed[2] = (6, 62, 4)
    assert listed([(1, PHRASE), (9, pushed)])[-1] == "repeats: 0 notes in some repeats only"


@pytest.mark.parametrize(("late", "compared"), [(1, True), (1.5, True), (2, False)])
def test_repeats_about_a_sixteenth_apart_still_match(listed, late, compared):
    moved = [(at + late, pitch, length) for at, pitch, length in PHRASE]
    lines = listed([(1, PHRASE), (9, moved)])
    assert lines[0] == ("compared: bars 1-2, 9-10" if compared else "compared: bars none")
    assert lines[1:] == ["repeats: 0 notes in some repeats only"]


def test_a_note_lost_in_a_phrases_last_notes_is_listed(listed):
    # Two misses then one match lower the sum, so the stretch ends before them until it is widened.
    tag = [*PHRASE[:-1], (20, 64, 2), (22, 69, 2), (24, 71, 2), (26, 72, 4)]
    lost = [*PHRASE[:-1], (20, 64, 6), (26, 72, 4)]
    lines = listed([(1, tag), (9, lost)])
    assert [line for line in lines if line.startswith("  not")] == [
        "  not at bar 10 pos 6  0:18.75  E4 from bar 10 pos 4",
        "  not at bar 10 pos 8  0:19.00  E4 from bar 10 pos 4",
    ]


def test_a_merged_syllable_is_listed_with_the_next_note_close(listed):
    struck = [(0, 60, 2), (2, 62, 2), (4, 62, 1), (5, 64, 3), (8, 65, 4), (12, 67, 4)]
    merged = [(0, 60, 2), (2, 62, 3), *struck[3:]]
    assert "  not at bar 9 pos 4  0:16.50  D4 from bar 9 pos 2" in listed(
        [(1, struck), (9, merged)]
    )


def test_a_phrase_back_to_back_compares_only_itself(listed):
    phrase = [
        (0, 60, 4),
        (4, 62, 4),
        (8, 64, 4),
        (12, 65, 4),
        (16, 67, 4),
        (20, 65, 4),
        (24, 64, 8),
    ]
    assert listed([(1, phrase), (3, phrase)]) == [
        "compared: bars 1-4",
        "repeats: 0 notes in some repeats only",
    ]
    bar = [(0, 60, 4), (4, 64, 4), (8, 62, 4), (12, 65, 4)]
    assert listed([(n, bar) for n in range(1, 6)]) == [
        "compared: bars 1-5",
        "repeats: 0 notes in some repeats only",
    ]


@pytest.mark.parametrize("copy", [1, 2, 3, 4])
@pytest.mark.parametrize("index", [0, 6])
def test_a_note_lost_at_the_seam_of_two_repeats_is_listed(listed, copy, index):
    phrase = [
        (0, 60, 4),
        (4, 64, 2),
        (6, 62, 6),
        (12, 65, 4),
        (16, 67, 4),
        (20, 64, 4),
        (24, 62, 8),
    ]
    copies = [(2 * n + 3, without(index, phrase) if n == copy else phrase) for n in range(1, 5)]
    lines = listed(copies)
    # The melody's own first and last notes are its edge, where no repeat has a match beyond.
    edge = (copy, index) in ((1, 0), (4, 6))
    assert lines[-1] == f"repeats: {0 if edge else 1} notes in some repeats only"


def test_a_pickup_before_the_second_repeat_reaches_no_bar_before_the_song(listed):
    lines = listed([(1, PHRASE), (9, [(-1, 72, 1), *PHRASE])])
    assert lines == ["compared: bars 1-2, 9-10", "repeats: 0 notes in some repeats only"]


def test_a_last_note_a_little_later_in_the_first_repeat_is_matched(listed):
    phrase = [(0, 60, 4), (4, 64, 4), (8, 62, 4), (12, 65, 4)]
    late = [*phrase[:-1], (12.5, 65, 3)]
    assert listed([(1, late), (9, phrase)])[0] == "compared: bars 1-1, 9-9"


def test_the_printed_reading_is_the_one_that_listed_it(listed, stem_table):
    # The note is long in the first repeat, short in the second, and the third sings the short one.
    long = [(0, 60, 2), (4, 64, 8), (12, 65, 4), (16, 67, 4), (20, 69, 4)]
    short = [long[0], (4, 64, 2), *long[2:]]
    none = [long[0], *long[2:]]
    table = vocals(stem_table, [(1, long), (5, short), (9, short)])
    lines = listed([(1, long), (5, short), (9, none)], table)
    assert "  not at bar 9 pos 4  0:16.50  -  audio E4" in lines


def found_in(tick_midi, phrases):
    """The stretches of a melody of phrases, each side as (first, last) onsets in sixteenths."""
    melody = sung(tick_midi, phrases)
    found = repeats.stretches(repeats.read(melody, METER, tempo_map(melody)), METER)
    return [tuple((a / 2, b / 2) for a, b in (s.first, s.second)) for s in found]


def test_two_lines_that_share_some_notes_are_not_one(listed):
    line = [(4 * n, pitch, 4) for n, pitch in enumerate([60, 62, 64, 65, 67, 69, 71])]
    other = [(at, pitch + 7 if at in (8, 20) else pitch, n) for at, pitch, n in line]
    assert listed([(1, line), (9, other)])[0] == "compared: bars none"


def test_a_stretch_ends_where_another_line_begins(tick_midi):
    # The same phrase, then three other notes a side, a bar and more, then the same four notes.
    middle, end = [(24, 12), (36, 12), (48, 12)], [(60, 72), (64, 74), (68, 76), (72, 77)]
    lines = [
        [*PHRASE, *((at, pitch, n) for at, n in middle), *((at, p, 4) for at, p in end)]
        for pitch in (50, 53)
    ]
    lines[0][5] = lines[1][5] = (20, 64, 4)
    assert found_in(tick_midi, [(1, lines[0]), (9, lines[1])]) == [
        ((0, 20), (128, 148)),
        ((60, 72), (188, 200)),
    ]


def test_the_two_sides_of_a_stretch_never_overlap(tick_midi):
    bar = [(0, 60, 4), (4, 64, 4), (8, 62, 4), (12, 65, 4)]
    early = [(at - 0.5, pitch, length) for at, pitch, length in bar]
    for first, second in found_in(
        tick_midi, [(1, bar), (2, early), (3, bar), (4, early), (5, bar)]
    ):
        assert first[1] < second[0]


def test_a_reading_stops_at_the_next_onset(listed, stem_table):
    # The voice sings the lost note for an eighth, then the repeat's next note for longer.
    end = [*PHRASE[3:], (28, 60, 2), (30, 62, 2)]
    full = [PHRASE[0], (4, 64, 8), *end]
    lost = [PHRASE[0], (6, 62, 6), *end]
    table = vocals(stem_table, [(1, full), (9, [PHRASE[0], (4, 64, 2), *lost[1:]])])
    assert "  not at bar 9 pos 4  0:16.50  -  audio E4" in listed([(1, full), (9, lost)], table)


def test_a_held_note_that_ends_at_once_is_no_merged_syllable(listed):
    end = [*PHRASE[3:], (28, 60, 2), (30, 62, 2)]
    struck = [(0, 60, 4), (4, 60, 8), *end]
    other = [(0, 60, 4.5), (4.5, 69, 7.5), *end]
    assert listed([(1, struck), (9, other)]) == [
        "compared: bars 1-2, 9-10",
        "repeats: 0 notes in some repeats only",
    ]


def test_of_two_readings_of_the_same_bars_the_better_stays(tick_midi):
    # Two equal bars, sung twice: seven and nine bars apart match a bar each of what eight matches.
    bar = [(0, 60, 2), (4, 62, 2), (8, 64, 2), (12, 65, 2)]
    melody = sung(tick_midi, [(n, bar) for n in (1, 2, 9, 10)])
    found = repeats.stretches(repeats.read(melody, METER, tempo_map(melody)), METER)
    assert sorted({stretch.shift // 32 for stretch in found}) == [1, 8]


def test_a_sliver_is_not_read(listed):
    extra = sorted([*PHRASE, (10, 72, 0.5)])
    assert listed([(1, PHRASE), (9, extra)])[-1] == "repeats: 0 notes in some repeats only"


def test_a_short_tag_after_other_bars_is_compared(listed):
    tag = [(0, 60, 2), (2, 60, 2), (4, 59, 2), (6, 60, 4), (10, 62, 4)]
    between = [(0, 72, 2), (5, 70, 2), (9, 74, 2)]
    lines = listed([(1, tag), (4, between), (7, tag[:2] + tag[3:])])
    # 59 was lost and nothing is held there: a rest, listed without a table.
    assert "  not at bar 7 pos 4  0:12.50  -" in lines


def test_one_note_lists_every_repeat_without_it_once(listed):
    merged = [(0, 60, 4), (4, 62, 8), *PHRASE[3:]]
    struck = [(0, 60, 4), (4, 62, 2), (6, 62, 6), *PHRASE[3:]]
    lines = listed([(1, struck), (5, struck), (9, merged), (13, merged)])
    assert lines[1:] == [
        "bar 1 pos 6  0:00.75  D4 (6)",
        "bar 5 pos 6  0:08.75  D4 (6)",
        "  not at bar 9 pos 6  0:16.75  D4 from bar 9 pos 4",
        "  not at bar 13 pos 6  0:24.75  D4 from bar 13 pos 4",
        "repeats: 1 notes in some repeats only",
    ]


def test_a_note_every_repeat_lacks_is_not_found(listed):
    assert listed([(1, without(1)), (9, without(1))])[-1] == "repeats: 0 notes in some repeats only"


def test_three_notes_are_too_few(listed):
    assert listed([(1, PHRASE[:3]), (9, PHRASE[:3])])[0] == "compared: bars none"


@pytest.fixture
def files(tmp_path, tick_midi):
    melody, cover = tmp_path / "melody.mid", tmp_path / "cover.mid"
    sung(tick_midi, [(1, PHRASE), (9, without(1, hold=True))]).save(melody)
    tick_midi([(0, 1920 * 16, 60, 80)]).save(cover)
    return melody, cover


def test_the_command_prints_the_report_and_exits_0(files):
    melody, cover = files
    args = ["compare-repeats", str(melody), "--cover", str(cover)]
    result = CliRunner().invoke(app, args)
    assert result.exit_code == 0
    assert result.output.splitlines()[-1] == "repeats: 1 notes in some repeats only"
    assert CliRunner().invoke(app, args).output == result.output


def test_the_command_names_a_table_it_cannot_read(files, tmp_path):
    melody, cover = files
    table = tmp_path / "stems.npz"
    table.write_bytes(b"no table")
    result = CliRunner().invoke(
        app, ["compare-repeats", str(melody), "--cover", str(cover), "--stems", str(table)]
    )
    assert result.exit_code == 1
    assert "stems.npz: not an npz file" in " ".join(result.output.split())
