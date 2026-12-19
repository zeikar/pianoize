import json
import re
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

import mido
import pytest
from typer.testing import CliRunner

from pianoize import arrangement, bars, notes, roll, sheet
from pianoize.cli import app

ROOT = Path(__file__).resolve().parents[1]
NS = "{http://www.music-encoding.org/ns/mei}"
ID = "{http://www.w3.org/XML/1998/namespace}id"

# A score with a bit of everything: accidentals in two voices, two spellings of one position, an
# 8va run and an 8vb run, ties over a bar and a page, a merged bar, a key change, a thirty-second.
EVERYTHING = [
    "bar 1 | N.C.",
    "M 0:F#5:4 4:G5:6 10:F5:2 12:F5:8",
    "R 0:A4+C#5:4 4:C5:4 8:C#5:4",
    "L 0:D3+A3:8 8:D3:6.5 14.5:A2:1.5",
    "bar 2 | N.C.",
    "M 4:E5:4 8:D5:8",
    "R 4:G4+Cb5:4 8:A4+C5+Cb5:4 12:C5:4",
    "L 0:E1+E2:8 8:F1+F2:8",
    "bar 3 | N.C.",
    "M 0:A6:4 4:G#6:4 8:G6:8",
    "R 0:C6+E6:8 8:C6:8",
    "L 0:D1+D2:16",
    "bar 4 | N.C.",
    "M 0:A6:4 4:B6:4 8:C7:24",
    "R 0:E6:4 4:G6:4 8:G6:24",
    "L 0:D3:4 8:A3:20",
    "bar 5 | N.C.",
    "L 8:Eb3:4 12:E3:4",
    "bar 6 | N.C.",
    "M 0:Eb5:3 3:Db5:1 4:E5:4 8:Ab4:8",
    "L 0:Ab2:16",
]
EVERYTHING_KEYS = "D 6:Ab"


@pytest.fixture
def notated(made):
    def notate(*lines, keys="C", **kwargs):
        return sheet.notate(*made(*lines, **kwargs), sheet.parse_keys(keys))

    return notate


def one(line, *more):
    return ["bar 1 | N.C.", line, *more]


def root(notation):
    return ET.fromstring(notation.mei)


def measures(notation):
    return list(root(notation).iter(f"{NS}measure"))


def layers(measure, staff):
    return measure.findall(f"{NS}staff")[staff - 1].findall(f"{NS}layer")


def value(element):
    """A printed element's length in thirty-seconds."""
    plain = 32 // int(element.get("dur"))
    return plain * 3 // 2 if element.get("dots") else plain


def kinds(layer):
    """(tag, length) of the notes, chords and silences of a layer, its beams opened."""
    found = []
    for element in layer:
        tag = element.tag.removeprefix(NS)
        found += kinds(element) if tag == "beam" else [(tag, value(element))]
    return found


# --- the keys


@pytest.mark.parametrize(
    "text, keys",
    [
        ("C", [(1, 0)]),
        ("Db 42:D 60:Db", [(1, -5), (42, 2), (60, -5)]),
        ("Am", [(1, 0)]),
        ("F#m 9:Ebm", [(1, 3), (9, -6)]),
        ("C# 2:Cb", [(1, 7), (2, -7)]),
    ],
)
def test_keys(text, keys):
    assert sheet.parse_keys(text) == keys


@pytest.mark.parametrize(
    "text, named",
    [
        ("", "no key"),
        ("H", "'H'"),
        ("Cmaj", "'Cmaj'"),
        ("G#", "'G#'"),
        ("Fbm", "'Fbm'"),
        ("1:C", "'1:C'"),
        ("C D", "'D'"),
        ("C 1:D", "'1:D'"),
        ("C x:D", "'x:D'"),
        ("C 9:D 9:E", "'9:E'"),
        ("C 9:D 5:E", "'5:E'"),
    ],
)
def test_a_bad_key_is_refused_by_name(text, named):
    with pytest.raises(sheet.SheetError, match=re.escape(named)):
        sheet.parse_keys(text)


# --- the grid

METER = bars.Meter(480, 4, 4)


def strikes(*lines):
    score = arrangement.parse("\n".join(["format 1", *lines]), 16)
    return sheet._strikes(score, METER)


def events(role, *lines):
    return [(e.on, e.off, len(e.strikes)) for e in sheet._events(strikes(*lines)[0][role])]


# 16 tokens on the grid, so that one off it is no more than a tenth.
GRID = "R " + " ".join(f"{place}:C5:1" for place in range(16))


def test_a_thirty_second_is_exact_and_finer_goes_to_the_nearest():
    assert events("L", *one(GRID, "L 6.5:C3:1.5")) == [(13, 16, 1)]
    # Halfway between two thirty-seconds goes later, as bars.halves has it.
    assert events("L", *one(GRID, "L 6.25:C3:2")) == [(13, 17, 1)]


def test_strikes_on_one_thirty_second_are_one_chord_of_their_own_strikes():
    found = strikes(*one(GRID, "L 4:C3:2 4.1:E3~:4"))[0]["L"]

    assert [(s.pitch, s.tick, s.place) for s in found] == [(48, 480, 8), (52, 492, 8)]
    assert events("L", *one(GRID, "L 4:C3:2 4.1:E3~:4")) == [(8, 16, 2)]


def test_the_marks_are_left_off_the_spelling():
    found = strikes(*one(GRID, "L 0:G3^:4 4:E3~^:4"))[0]["L"]
    assert [(s.letter, s.alter, s.octave, s.pitch) for s in found] == [
        ("G", 0, 3, 55),
        ("E", 0, 3, 52),
    ]


def test_an_overlap_is_cut_and_a_small_gap_closed():
    assert events("L", *one("L 0:C3:8 4:D3:3 8:E3:2 12:F3:4")) == [
        (0, 8, 1), (8, 16, 1), (16, 20, 1), (24, 32, 1),
    ]  # fmt: skip


def test_an_event_is_never_shorter_than_a_thirty_second():
    assert events("L", *one(GRID, "L 0:C3:.1")) == [(0, 1, 1)]


@pytest.mark.parametrize(
    "lines",
    [
        ["R 10:C5:1 10.1:C5:1", "L 0:C3:16"],
        ["M 10:C5:1", "R 10.1:C5:1"],
        ["M 10.1:C5:.05", "L 10.2:C5:.05"],
        ["M 10:B#4:1", "R 10.1:C5:1"],
    ],
)
def test_two_strikes_of_one_key_on_a_thirty_second_are_refused(lines):
    fill = [f"bar {n} | N.C.\n{GRID}" for n in (1, 2)]

    with pytest.raises(sheet.SheetError, match="bar 3: C5 is struck twice"):
        strikes(*fill, "bar 3 | N.C.", *lines)


def test_an_octave_apart_is_no_one_key():
    strikes(*one(GRID, "L 10:C3:1 10.1:C4:1"))


def test_the_printed_bars_reach_the_last_note(notated):
    fill = [f"bar 1 | N.C.\n{GRID}", "bar 2 | N.C."]

    assert len(measures(notated(*fill, "L 0:C3:16"))) == 2
    assert len(measures(notated(*fill, "L 8:C3:40"))) == 4
    late = notated(*fill, "L 15.9:C3:1")
    assert len(measures(late)) == 3
    assert kinds(layers(measures(late)[2], 2)[0])[0] == ("note", 2)


def test_many_tokens_off_the_sixteenth_grid_are_refused():
    on = " ".join(f"{place}:C3:1" for place in range(9))

    assert strikes(*one(f"L {on} 12.5:C3:1"))[1:] == (1, 10)
    with pytest.raises(sheet.SheetError, match="2 of 10 tokens are off the sixteenth grid"):
        strikes(*one(f"L {on.removesuffix('8:C3:1')} 12.5:C3:1 14:C3:1.5"))


# --- the spans


@pytest.mark.parametrize(
    "span, printed",
    [
        ((0, 32), [(0, 32)]),
        ((0, 24), [(0, 24)]),
        ((8, 16), [(8, 16)]),  # a half from beat 2
        ((4, 8), [(4, 8)]),  # a quarter from the second eighth
        ((4, 12), [(4, 12)]),
        ((20, 8), [(20, 8)]),
        ((12, 8), [(12, 4), (16, 4)]),  # over the middle
        ((8, 12), [(8, 8), (16, 4)]),
        ((2, 4), [(2, 2), (4, 2)]),
        ((0, 20), [(0, 16), (16, 4)]),
        ((13, 3), [(13, 1), (14, 2)]),
        ((0, 5), [(0, 4), (4, 1)]),
        ((1, 31), [(1, 1), (2, 2), (4, 4), (8, 8), (16, 16)]),
    ],
)
def test_a_note_splits_at_the_beats_it_would_hide(span, printed):
    assert sheet._split(*span) == printed


@pytest.mark.parametrize(
    "span, printed",
    [
        ((0, 24), [(0, 16), (16, 8)]),
        ((4, 8), [(4, 4), (8, 4)]),
        ((8, 16), [(8, 8), (16, 8)]),
        ((0, 3), [(0, 2), (2, 1)]),
    ],
)
def test_a_rest_is_never_dotted_or_syncopated(span, printed):
    assert sheet._split(*span, rest=True) == printed


@pytest.mark.parametrize(
    "span, printed",
    [
        ((0, 24), [(0, 24)]),  # the whole bar
        ((8, 16), [(8, 16)]),  # a half from beat 2
        ((0, 16), [(0, 16)]),
        ((16, 8), [(16, 8)]),
        ((4, 8), [(4, 8)]),  # a quarter from the second eighth
        ((4, 16), [(4, 4), (8, 12)]),
        ((12, 8), [(12, 8)]),  # a quarter across beat 3, as across beat 2
        ((12, 12), [(12, 4), (16, 8)]),
        ((1, 23), [(1, 1), (2, 2), (4, 4), (8, 16)]),
    ],
)
def test_a_three_four_note_splits_at_its_beats(span, printed):
    assert sheet._split(*span, units=24) == printed


@pytest.mark.parametrize(
    "span, printed",
    [
        ((0, 24), [(0, 16), (16, 8)]),
        ((0, 16), [(0, 16)]),  # beats 1 and 2
        ((8, 16), [(8, 8), (16, 8)]),  # beats 2 and 3 are counted apart
        ((12, 12), [(12, 4), (16, 8)]),
    ],
)
def test_a_three_four_rest_shows_its_beats(span, printed):
    assert sheet._split(*span, rest=True, units=24) == printed


@pytest.mark.parametrize("units", [32, 24])
def test_every_span_is_covered_by_values_that_exist(units):
    for rest in (False, True):
        for place in range(units):
            for length in range(1, units + 1 - place):
                found = sheet._split(place, length, rest, units)
                assert found[0][0] == place
                assert all(a + d == b for (a, d), (b, _) in zip(found, found[1:], strict=False))
                assert sum(found[-1]) == place + length
                assert all(d in sheet._VALUES for _, d in found)


def test_pieces_fill_each_bar_an_event_reaches():
    held = sheet._events(strikes(*one("L 12:C3:24"))[0]["L"])

    bars_ = [[(p, d, bool(e)) for p, d, e in sheet._pieces(held, bar)] for bar in range(4)]
    assert bars_[0] == [(0, 16, False), (16, 8, False), (24, 8, True)]
    assert bars_[1] == [(0, 32, True)]
    assert bars_[2] == [(0, 8, True), (8, 8, False), (16, 16, False)]
    assert bars_[3] == [(0, 32, False)]


# --- the accidentals


def signs(keys, *lines, bar=0):
    """(sixteenth, name of the letter and octave, alter) of the right hand's printed signs."""
    found = strikes(*lines)[0]
    voices = [sheet._events(found.get(role, [])) for role in "MR"]
    fifths = sheet._key_at(sheet.parse_keys(keys), bar + 1)
    printed = sheet._accidentals(voices, bar, fifths)
    return sorted(((p - 32 * bar) / 2, f"{ll}{o}", a) for p, ll, o, a in printed)


def test_a_sign_holds_for_its_line_to_the_bars_end():
    line = "M 0:F#5:2 2:F#5:2 4:F#4:2 6:F5:2 8:F5:2"

    assert signs("C", *one(line)) == [(0, "F5", 1), (4, "F4", 1), (6, "F5", 0)]
    assert signs("C", *one(line), "bar 2 | N.C.", "M 0:F5:2 2:F#5:2", bar=1) == [(2, "F5", 1)]


def test_a_signature_needs_no_sign_and_a_change_is_read_from_its_bar():
    line = "M 0:F#4:4 4:F4:4 8:F#4:4"

    assert signs("D", *one(line)) == [(4, "F4", 0), (8, "F4", 1)]
    second = ["bar 2 | N.C.", "M 0:F#4:4 4:Bb4:4"]
    assert signs("D 2:F", *one(line), *second, bar=1) == [(0, "F4", 1)]


def test_the_voices_of_a_staff_share_their_signs():
    assert signs("C", *one("M 0:C#5:4", "R 4:C#5:4 8:C5:4")) == [(0, "C5", 1), (8, "C5", 0)]
    assert signs("C", *one("R 0:C#5:4", "M 4:C#5:4")) == [(0, "C5", 1)]


@pytest.mark.parametrize(
    "chord, alters", [("C5+Cb5", [-1, 0]), ("Cb5+C5+C#5", [-1, 0, 1]), ("C5+C#5", [0, 1])]
)
def test_spellings_that_share_a_position_all_print_and_so_does_the_next(chord, alters):
    for following, alter in (("C5", 0), ("C#5", 1)):
        assert signs("C", *one(f"R 0:{chord}:4 8:{following}:4")) == [
            *((0, "C5", a) for a in alters),
            (8, "C5", alter),
        ]


def test_a_note_tied_in_prints_no_sign_and_leaves_the_signature():
    lines = [*one("M 12:C#5:8"), "bar 2 | N.C.", "M 8:C#5:4"]

    assert signs("C", *lines, bar=1) == [(8, "C5", 1)]


# --- the octave lines


def runs(hand, *lines):
    score = arrangement.parse("\n".join(["format 1", *lines]), 16)
    found = sheet._strikes(score, METER)[0]
    staff = [e for role in sheet._ROLES[hand] for e in sheet._events(found.get(role, []))]
    return sheet._octave_runs(staff, hand, len(score.bars))


def piece(*lines):
    """The lines, a bar each; an empty one is a rest."""
    return [f"bar {n} | N.C.\n{line}" for n, line in enumerate(lines, 1)]


def test_high_bars_run_together():
    assert runs("right", *piece("M 0:G6:16", "M 0:C5:8 8:A6:8", "M 0:C5:16")) == [(0, 1)]
    assert runs("right", *piece("M 0:B4:8 8:A6:8")) == []
    assert runs("right", *piece("M 0:F6:16")) == []
    assert runs("right", *piece("M 0:G6:16", "", "M 0:G6:16")) == [(0, 0), (2, 2)]


def test_the_voices_count_together():
    assert runs("right", "bar 1 | N.C.", "M 0:G6:16", "R 0:B4:16") == []


def test_low_bars_run_by_the_mirror():
    assert runs("left", *piece("L 0:F1:8 8:C3:8", "L 0:E1:16")) == [(0, 1)]
    assert runs("left", *piece("L 0:F1:8 8:D3:8")) == []
    assert runs("left", *piece("L 0:G1:16")) == []


def test_a_note_tied_in_counts_in_its_bar():
    assert runs("right", *piece("M 0:G6:32", "")) == [(0, 1)]


def test_a_run_never_parts_the_ends_of_a_tie():
    # Bar 2 is tied out to bar 3, whose low note keeps it off the run.
    tied = piece("M 0:G6:16", "M 0:G6:20", "M 8:C4:8")
    assert runs("right", *tied) == [(0, 0)]
    assert runs("right", *piece("M 0:C4:4 4:G6:20", "M 8:G6:8")) == []


# --- the score and the MIDI


@pytest.mark.parametrize(
    "change",
    [("C3:8", "D3:8"), ("8:E3:8", "9:E3:7"), ("8:E3:8", "8:E3+G3:8"), ("L 0", "R 0")],
)
def test_a_score_that_is_not_the_midis_is_refused(made, change):
    lines = one("L 0:C3:8 8:E3:8")
    _, midi = made(*lines)
    score, _ = made(*(line.replace(*change) for line in lines))

    with pytest.raises(sheet.SheetError, match="run build-arrangement again"):
        sheet.notate(score, midi, [(1, 0)])


def test_a_score_with_other_lengths_than_the_midis_is_refused(made):
    # Same hand, pitch and onset, but this MIDI fails the playability check for crossed hands.
    _, midi = made(*one("R 0:C4:12", "L 8:E4:2"))
    score, _ = made(*one("R 0:C4:4", "L 8:E4:2"))

    with pytest.raises(sheet.SheetError, match="run build-arrangement again"):
        sheet.notate(score, midi, [(1, 0)])


def test_a_midi_with_one_key_struck_twice_at_once_is_refused(made):
    # The build ends the strikes of such a key at its first tick and a sliver later; the second is
    # the note of a score with that sliver alone.
    _, midi = made(*one(GRID.replace("0:C5:1", "0:C5:8 0:C5:8", 1), "L 0:C3:16"))
    sliver = next(n for n in notes.read(midi, tracks=[0]) if n.off_tick > n.on_tick)
    length = (sliver.off_tick - sliver.on_tick) / 120
    score, own = made(*one(GRID.replace("0:C5:1", f"0:C5:{length:g}", 1), "L 0:C3:16"))

    with pytest.raises(sheet.SheetError, match="run build-arrangement again"):
        sheet.notate(score, midi, [(1, 0)])
    sheet.notate(score, own, [(1, 0)])


def test_a_midi_without_the_hands_tracks_keeps_the_rolls_message(made, tick_midi):
    score, _ = made(*one("L 0:C3:8"))

    with pytest.raises(roll.RollError, match="no 'Right Hand' track"):
        sheet.notate(score, tick_midi([(0, 960, 48, 80)]), [(1, 0)])


def test_another_meter_is_refused(made):
    meta = [(0, mido.MetaMessage("time_signature", numerator=6, denominator=8))]

    with pytest.raises(sheet.SheetError, match="4/4 or 3/4 only; the MIDI is 6/8"):
        sheet.notate(*made(*one("L 0:C3:8"), meta=meta), [(1, 0)])


def test_a_meter_of_a_bar_as_long_is_printed_as_four_four(made):
    meta = [(0, mido.MetaMessage("time_signature", numerator=2, denominator=2))]
    lines = one("M 0:C5:16", "L 0:C3:8 8:E3:8")

    cut = sheet.notate(*made(*lines, meta=meta), [(1, 0)])

    assert cut == sheet.notate(*made(*lines), [(1, 0)])


# --- the document


def test_voices_that_move_together_are_one_layer_of_chords(notated):
    [bar] = measures(notated(*one("M 0:E5:8 8:F5:8", "R 0:C5:8 8:D5:8")))

    [layer] = layers(bar, 1)
    assert kinds(layer) == [("chord", 16), ("chord", 16)]
    assert [child.tag for child in layers(bar, 2)[0]] == [f"{NS}mRest"]


def test_voices_that_move_apart_are_two_layers(notated):
    [bar] = measures(notated(*one("M 4:E5:4 8:F5:8", "R 0:C5:8")))

    upper, lower = layers(bar, 1)
    assert kinds(upper) == [("rest", 8), ("note", 8), ("note", 16)]
    assert kinds(lower) == [("note", 16), ("space", 16)]
    assert {n.get("stem.dir") for n in upper.iter(f"{NS}note")} == {"up"}
    assert {n.get("stem.dir") for n in lower.iter(f"{NS}note")} == {"down"}


def test_one_voice_alone_is_one_layer_with_rests(notated):
    [bar] = measures(notated(*one("R 0:C5:8")))

    [layer] = layers(bar, 1)
    assert kinds(layer) == [("note", 16), ("rest", 16)]


def test_beams(notated):
    def beams(line):
        [bar] = measures(notated(*one(line)))
        return [len(beam) for beam in layers(bar, 2)[0].iter(f"{NS}beam")]

    eighths = " ".join(f"{place}:C3:2" for place in range(0, 8, 2))
    assert beams(f"L {eighths} 8:C3:8") == [4]
    assert beams("L 0:C3:2 2:C3:1 3:C3:1 4:C3:2 6:C3:2 8:C3:8") == [3, 2]
    assert beams("L 0:C3:2 4:C3:4 8:C3:8") == []


def test_three_four_beams_its_eighths_by_bar_and_the_rest_by_beat(notated):
    meta = [(0, mido.MetaMessage("time_signature", numerator=3, denominator=4))]

    def beams(line):
        [bar] = measures(notated(*one(line), meta=meta))
        return [len(beam) for beam in layers(bar, 2)[0].iter(f"{NS}beam")]

    assert beams("L " + " ".join(f"{place}:C3:2" for place in range(0, 12, 2))) == [6]
    assert beams("L 0:C3:2 2:C3:1 3:C3:1 4:C3:2 6:C3:2 8:C3:2 10:C3:2") == [3, 2, 2]


def test_a_chords_notes_come_in_one_order(notated):
    for chord in ("C#5+Cb5+E5", "E5+C#5+Cb5"):
        notation = notated(*one(f"R 0:{chord}:16"))
        found = [(n.get(ID), n.get("accid")) for n in root(notation).iter(f"{NS}note")]
        assert found == [("n1", "f"), ("n2", "s"), ("n3", None)]


@pytest.mark.parametrize(
    "lines",
    [["R 0:Cb5+C5+C#5:16"], ["M 0:Cb5+C5:16", "R 0:C#5:16"], ["M 0:C5+C#5:16", "R 0:Cb5:16"]],
)
def test_three_spellings_of_one_position_in_a_chord_are_refused(notated, lines):
    with pytest.raises(sheet.SheetError, match="bar 1: C5 is written three ways"):
        notated(*one(*lines))


def test_two_spellings_of_a_position_are_printed(notated):
    notated(*one("R 0:Cb5+C#5:16", "M 4:C5:4"))


def test_the_document(notated):
    notation = notated(*piece(*["L 0:C3:16"] * 9), keys="Eb")

    [first] = list(root(notation).iter(f"{NS}scoreDef"))
    assert (first.get("keysig"), first.get("meter.count")) == ("3f", "4")
    section = next(root(notation).iter(f"{NS}section"))
    tags = [child.tag.removeprefix(NS) for child in section]
    page = ["pb", *["measure"] * 4]
    assert tags == [*page, *page, "pb", "measure"]
    ids = [note.get(ID) for note in root(notation).iter(f"{NS}note")]
    assert ids == [f"n{i}" for i in range(1, 10)]
    assert len(notation.pages) == 3


def test_the_times_are_the_midis(notated, made):
    lines = [*one("L 0:C3:4 0:E3:8 8:C3:4 12:C3:4")]
    notation = notated(*lines)
    played = {(n["pitch"], n["on"]): n["off"] for n in roll.export(made(*lines)[1])["notes"]}

    assert len(notation.notes) == 4
    for note, pitch in zip(notation.notes, (48, 52, 48, 48), strict=True):
        assert played[pitch, note["on"]] == note["off"]
    # The chord's two heads go out each at its own end.
    assert notation.notes[0]["off"] < notation.notes[1]["off"]


def test_the_pages_follow_the_tempo_map(notated):
    notation = notated(*piece(*["L 0:C3:16"] * 5), tempos=[(0, 120), (1920 * 2, 60)])

    assert notation.pages == [(0.0, 12.0), (12.0, 16.0)]


# --- ties, key changes and octave lines


def ties(measure):
    return [(t.get("startid"), t.get("endid")) for t in measure.findall(f"{NS}tie")]


def test_ties_sit_in_the_measure_of_their_start(notated):
    lines = piece("", "", "", "L 0:C3:10 12:E3+G3:8", "")
    found = measures(notated(*lines))

    # n1-n2 inside the bar, and both notes of the chord over the page break.
    assert ties(found[3]) == [("#n1", "#n2"), ("#n3", "#n5"), ("#n4", "#n6")]
    assert ties(found[4]) == []


def test_a_note_held_past_the_last_bar_is_tied_into_the_added_one(notated):
    notation = notated(*piece("L 8:C3:16"))
    found = measures(notation)

    assert ties(found[0]) == [("#n1", "#n2")]
    assert [n["at"] for n in notation.notes] == [1.0, 2.0]
    assert [n["on"] for n in notation.notes] == [1.0, 1.0]


def test_a_key_change_is_printed_at_its_bar(notated):
    lines = piece(*["M 0:F#5:16"] * 6)
    notation = notated(*lines, keys="C 3:D 5:C")

    section = next(root(notation).iter(f"{NS}section"))
    tags = [c.tag.removeprefix(NS) + (c.get("keysig") or "") for c in section]
    assert tags == ["pb", "measure", "measure", "scoreDef2s", "measure", "measure",
                    "pb", "scoreDef0", "measure", "measure"]  # fmt: skip
    signs_ = [note.get("accid") for note in root(notation).iter(f"{NS}note")]
    assert signs_ == ["s", "s", None, None, "s", "s"]


def test_a_key_change_past_the_last_bar_is_refused(notated):
    with pytest.raises(sheet.SheetError, match="key at bar 3; the sheet has 2 bars"):
        notated(*piece("M 0:F5:16", "M 0:F5:16"), keys="C 3:D")


def test_an_octave_line_is_written_an_octave_away(notated):
    lines = [
        *("bar 1 | N.C.", "M 0:C5:16", "L 0:C3:16"),
        *("bar 2 | N.C.", "M 0:G6:8 8:A6:8", "R 0:E6:16", "L 0:E1:16"),
        *("bar 3 | N.C.", "M 0:A6:16", "L 0:C3:16"),
    ]
    notation = notated(*lines)
    found = measures(notation)

    [up, down] = found[1].findall(f"{NS}octave")
    assert [up.get(a) for a in ("staff", "dis", "dis.place")] == ["1", "8", "above"]
    assert [down.get(a) for a in ("staff", "dis", "dis.place")] == ["2", "8", "below"]
    octaves = [n.get("oct") for m in found for staff in m for n in staff.iter(f"{NS}note")]
    assert octaves == ["5", "3", "5", "5", "5", "2", "5", "3"]
    ids = [n.get(ID) for n in found[1].iter(f"{NS}note")]
    last = [n.get(ID) for n in found[2].iter(f"{NS}note")][0]
    assert (up.get("startid"), up.get("endid")) == (f"#{ids[0]}", f"#{last}")
    assert (down.get("startid"), down.get("endid")) == (f"#{ids[-1]}", f"#{ids[-1]}")
    assert sum(len(m.findall(f"{NS}octave")) for m in found) == 2


# --- the printed page read back


def read_back(mei):
    """(hand, pitch, place in thirty-seconds) of every attack, and each note's place by its id,
    from the page as a reader sees it: the values in each layer, the ties, the key signatures, the
    signs in time order across a staff, and the octave lines."""
    tree = ET.fromstring(mei)
    letters = dict(zip("cdefgab", (0, 2, 4, 5, 7, 9, 11), strict=True))
    tied_in = {t.get("endid")[1:] for t in tree.iter(f"{NS}tie")}
    places, staff_of, staves = {}, {}, []
    bar, fifths, units = -1, 0, 32
    for element in tree.iter():
        if element.tag == f"{NS}scoreDef" and element.get("meter.count"):
            units = 8 * int(element.get("meter.count"))
        if element.tag == f"{NS}scoreDef":
            sign = element.get("keysig")
            fifths = 0 if sign == "0" else int(sign[:-1]) * (1 if sign[-1] == "s" else -1)
        if element.tag != f"{NS}measure":
            continue
        bar += 1
        for number, staff in enumerate(element.findall(f"{NS}staff"), 1):
            heads = []
            for layer in staff.findall(f"{NS}layer"):
                at = bar * units
                for child in [c for b in layer for c in (b if b.tag == f"{NS}beam" else [b])]:
                    if child.tag == f"{NS}mRest":
                        at += units
                        continue
                    inside = [child] if child.tag == f"{NS}note" else child.findall(f"{NS}note")
                    for note in inside:
                        places[note.get(ID)] = at
                        staff_of[note.get(ID)] = number
                        heads.append((at, note))
                    at += value(child)
                assert at == (bar + 1) * units, f"bar {bar + 1}: a layer doesn't fill it"
            staves.append((number, fifths, heads))
    lines = [
        (int(o.get("staff")), places[o.get("startid")[1:]], places[o.get("endid")[1:]],
         1 if o.get("dis.place") == "above" else -1)
        for o in tree.iter(f"{NS}octave")
    ]  # fmt: skip
    attacks = []
    for number, fifths, heads in staves:
        signature = {p: 1 for p in "fcgdaeb"[: max(fifths, 0)]}
        signature |= {p: -1 for p in "beadgcf"[: max(-fifths, 0)]}
        state = {}
        for at in sorted({at for at, _ in heads}):
            here = [n for a, n in heads if a == at and n.get(ID) not in tied_in]
            for note in here:
                if note.get("accid"):
                    line = note.get("pname"), note.get("oct")
                    state[line] = {"s": 1, "f": -1, "n": 0}[note.get("accid")]
            for note in here:
                line = letter, octave = note.get("pname"), note.get("oct")
                own = {"s": 1, "f": -1, "n": 0, None: None}[note.get("accid")]
                alter = own if own is not None else state.get(line, signature.get(letter, 0))
                shift = sum(d for s, a, z, d in lines if s == number and a <= at <= z)
                pitch = letters[letter] + 12 * (int(octave) + 1 + shift) + alter
                attacks.append(({1: "right", 2: "left"}[number], pitch, at))
    return Counter(attacks), places


def played(midi):
    meter = bars.meter(midi)
    return Counter(
        (roll.HANDS[hand], note.pitch, bars.halves(meter, note.on_tick))
        for hand, index in roll.hand_tracks(midi).items()
        for note in notes.read(midi, tracks=[index])
    )


def test_the_printed_page_reads_back_as_the_midi(made):
    score, midi = made(*EVERYTHING)
    notation = sheet.notate(score, midi, sheet.parse_keys(EVERYTHING_KEYS))

    attacks, places = read_back(notation.mei)
    assert attacks == played(midi)
    dis = {o.get("dis.place") for o in root(notation).iter(f"{NS}octave")}
    assert dis == {"above", "below"}
    beat = 0.5 / 8  # a thirty-second at 120 bpm
    assert {n["id"]: n["at"] for n in notation.notes} == {
        ident: pytest.approx(place * beat) for ident, place in places.items()
    }


# A waltz: a bass on 1 and chords on 2 and 3 under a tune with a tie over the bar, a dotted half,
# an eighth run, an 8va bar and a rest from beat 2.
WALTZ = [
    "bar 1 | N.C.",
    "M 0:C#5:4 4:E5:4 8:F#5:8",
    "L 0:F#2:4 4:A3+C#4:4 8:A3+C#4:4",
    "bar 2 | N.C.",
    "M 4:E5:8",
    "L 0:C#3:4 4:A3+C#4:4 8:A3+C#4:4",
    "bar 3 | N.C.",
    "M 0:G#5:2 2:A5:2 4:B5:2 6:C#6:2 8:D6:2 10:E6:2",
    "L 0:B2:12",
    "bar 4 | N.C.",
    "M 0:A6:4 4:G#6:8",
    "R 0:E6:4",
    "L 0:F#2:4",
]


def test_a_waltz_reads_back_as_the_midi(made):
    meta = [(0, mido.MetaMessage("time_signature", numerator=3, denominator=4))]
    score, midi = made(*WALTZ, meta=meta)
    notation = sheet.notate(score, midi, sheet.parse_keys("F#m"))

    first = next(root(notation).iter(f"{NS}scoreDef"))
    assert (first.get("meter.count"), first.get("meter.unit")) == ("3", "4")
    attacks, places = read_back(notation.mei)
    assert attacks == played(midi)
    beat = 0.5 / 8  # a thirty-second at 120 bpm
    assert {n["id"]: n["at"] for n in notation.notes} == {
        ident: pytest.approx(place * beat) for ident, place in places.items()
    }
    assert [(a, b) for a, b in notation.pages] == [(0, pytest.approx(4 * 24 * beat))]
    assert {o.get("dis.place") for o in root(notation).iter(f"{NS}octave")} == {"above"}
    bass = [kinds(layers(m, 2)[0]) for m in measures(notation)]
    assert bass[3] == [("note", 8), ("rest", 8), ("rest", 8)]


def test_a_waltz_is_engraved(made, capfd):
    meta = [(0, mido.MetaMessage("time_signature", numerator=3, denominator=4))]
    score, midi = made(*WALTZ, meta=meta)

    svgs, _ = sheet.engrave(sheet.notate(score, midi, sheet.parse_keys("F#m")))

    assert len(svgs) == 1
    assert capfd.readouterr().err == ""


def test_strikes_finer_than_a_thirty_second_read_back(made):
    lines = [*piece(GRID, GRID), "bar 3 | N.C.", "L 3.1:C3:1 7.4:D3:1 15.9:E3:1"]
    score, midi = made(*lines)

    attacks, _ = read_back(sheet.notate(score, midi, [(1, 0)]).mei)
    assert attacks == played(midi)
    assert ("left", 52, 96) in attacks


def test_the_reader_sees_a_fault(made):
    score, midi = made(*EVERYTHING)
    mei = sheet.notate(score, midi, sheet.parse_keys(EVERYTHING_KEYS)).mei

    untied = re.sub(r"<tie [^>]*/>", "", mei, count=1)
    assert read_back(untied)[0] != played(midi)
    with pytest.raises(AssertionError, match="doesn't fill"):
        read_back(re.sub(r'<rest dur="4"', '<rest dur="8"', mei, count=1))


# --- the engraving


def test_the_engraved_pages_show_every_head_sign_and_octave_line(made):
    score, midi = made(*EVERYTHING)
    notation = sheet.notate(score, midi, sheet.parse_keys(EVERYTHING_KEYS))
    svgs, _ = sheet.engrave(notation)

    def named(element, name):
        return [e for e in element.iter() if e.get("class") == name]

    heads, signs, lines = {}, {}, []
    for svg in svgs:
        page = ET.fromstring(svg)
        for note in named(page, "note"):
            [head] = named(note, "notehead")
            [glyph] = head.iter("{http://www.w3.org/2000/svg}use")
            heads[note.get("id")] = re.match(r"translate\(([^)]*)\)", glyph.get("transform"))[1]
            signs[note.get("id")] = [
                glyph.get("{http://www.w3.org/1999/xlink}href")[1:5]
                for accid in named(note, "accid")
                for glyph in accid.iter("{http://www.w3.org/2000/svg}use")
            ]
        lines += [
            list(group.iter("{http://www.w3.org/2000/svg}use")) for group in named(page, "octave")
        ]
    printed = [(n.get(ID), n.get("accid")) for n in root(notation).iter(f"{NS}note")]
    assert set(heads) == {ident for ident, _ in printed}
    assert len(set(heads.values())) == len(heads), "two noteheads are drawn at one spot"
    # SMuFL's flat, natural and sharp.
    glyphs = {"f": "E260", "n": "E261", "s": "E262"}
    for ident, accid in printed:
        assert signs[ident] == ([glyphs[accid]] if accid else []), ident
    assert len(lines) == len(list(root(notation).iter(f"{NS}octave")))
    assert all(lines)


def sizes(svgs):
    return [sheet._size(svg) for svg in svgs]


# Verovio warns on the file descriptor, and a warning names something wrong with the document.
def test_the_engraver_has_nothing_to_warn_about(made, capfd):
    for lines, keys in ((EVERYTHING, EVERYTHING_KEYS), (piece("L 0:C3:16", "L 0:E1:16"), "C")):
        sheet.engrave(sheet.notate(*made(*lines), sheet.parse_keys(keys)))

    assert capfd.readouterr().err == ""


def test_the_same_inputs_give_the_same_bytes(made):
    found = []
    for _ in range(2):
        notation = sheet.notate(*made(*EVERYTHING), sheet.parse_keys(EVERYTHING_KEYS))
        found.append(sheet.dump(notation))

    assert found[0] == found[1]


def test_a_plain_score_is_engraved_at_the_largest_scale(notated):
    eighths = " ".join(f"{place}:C3:2" for place in range(0, 16, 2))
    sixteenths = " ".join(f"{place}:C5:1" for place in range(16))
    for right in (f"M {eighths.replace('C3', 'C5')}", f"M {sixteenths}"):
        svgs, scale = sheet.engrave(notated(*piece(*[f"{right}\nL {eighths}"] * 4)))
        assert scale == sheet.SCALE_MAX
        assert all(height <= sheet.HEIGHT - 2 * sheet.MARGIN for _, height in sizes(svgs))
        assert {width for width, _ in sizes(svgs)} == {sheet.WIDTH}


def test_a_tall_page_makes_every_page_smaller(notated):
    tall = "M 0:C4:8 8:E7:8\nL 0:B0:8 8:C5:8"
    svgs, scale = sheet.engrave(notated(*piece("M 0:C5:16", "", "", "", tall)))

    assert scale < sheet.SCALE_MAX
    assert len(svgs) == 2
    assert all(height <= sheet.HEIGHT - 2 * sheet.MARGIN for _, height in sizes(svgs))


def test_a_dense_page_is_engraved_smaller_rather_than_squeezed(notated, capfd):
    names = ["C#5", "D5", "C5", "D#5"]
    right = "M " + " ".join(f"{p}:{names[p % 4]}:1" for p in range(16))
    sharps = "L " + " ".join(f"{p}:{names[p % 4].replace('5', '3')}:1" for p in range(16))
    chords = "L " + " ".join(f"{p}:C3+E3:1" for p in range(16))
    for left in (sharps, chords):
        notation = notated(*piece(*[f"{right}\n{left}"] * 4))
        _, scale = sheet.engrave(notation)
        assert sheet.SCALE_MIN <= scale < sheet.SCALE_MAX
        loose = sheet._render(notation.mei, scale, noJustification=True, adjustPageWidth=True)
        assert all(sheet.WIDTH / width >= sheet.COMPRESSION_MIN for width, _ in sizes(loose))

    assert capfd.readouterr().err == ""


def test_a_page_too_dense_to_read_is_refused(notated, monkeypatch):
    names = ["C#{}", "D{}", "C{}", "D#{}"]
    line = [f"{p / 2:g}:{names[p % 4]}:.5" for p in range(32)]
    bar = f"M {' '.join(line).replace('{}', '5')}\nL {' '.join(line).replace('{}', '3')}"
    monkeypatch.setattr(sheet, "OFF_GRID_MAX", 1)

    with pytest.raises(sheet.SheetError, match="bars 5-8 is too dense to read"):
        sheet.engrave(notated(*piece("M 0:C5:16", "", "", "", bar, bar, bar, bar)))


def test_the_sheet_prints_exactly_the_notes_the_viewer_plays(made):
    # The viewer refuses a sheet whose notes are not the arrangement JSON's, in run mode too.
    score, midi = made(*EVERYTHING)
    data = json.loads(sheet.dump(sheet.notate(score, midi, sheet.parse_keys(EVERYTHING_KEYS))))

    def key(note):
        return note["hand"], note["pitch"], note["on"], note["off"]

    assert {key(n) for n in data["notes"]} == {key(n) for n in roll.export(midi)["notes"]}


def test_the_dump_holds_the_pages_and_the_notes(notated):
    notation = notated(*piece(*["L 0:C3:16"] * 5))

    data = json.loads(sheet.dump(notation))

    assert data["format_version"] == sheet.FORMAT_VERSION
    assert [(page["start"], page["end"]) for page in data["pages"]] == [(0.0, 8.0), (8.0, 10.0)]
    assert [page["svg"] for page in data["pages"]] == sheet.engrave(notation)[0]
    assert data["notes"] == notation.notes
    assert set(data["notes"][0]) == {"id", "hand", "pitch", "on", "off", "at"}
    groups = [re.findall(r'<g id="(n\d+)" class="note"', page["svg"]) for page in data["pages"]]
    assert sorted(sum(groups, [])) == sorted(note["id"] for note in data["notes"])


def test_the_viewer_gives_the_pages_the_room_they_are_engraved_for():
    look = (ROOT / "viewer" / "js" / "style.js").read_text(encoding="utf-8")
    band = re.search(r"^  sheet: \{\n(.*?)^  \},", look, re.M | re.S)[1]

    def number(name, text):
        return int(re.search(rf"^ +{name}: (\d+),", text, re.M)[1])

    assert number("width", look) == sheet.WIDTH
    assert number("height", band) == sheet.HEIGHT
    assert number("margin", band) == sheet.MARGIN
    script = (ROOT / "viewer" / "js" / "sheet.js").read_text(encoding="utf-8")
    declared = re.search(r"^export const FORMAT_VERSION = (\d+);", script, re.M)
    assert int(declared[1]) == sheet.FORMAT_VERSION


# --- export-sheet


@pytest.fixture
def export(tmp_path, made, write_score):
    """Runs export-sheet on the MIDI of `lines` and the score of `edited`, or of `lines`."""

    def run(*lines, edited=None, out=None):
        midi = tmp_path / "arranged.mid"
        made(*lines)[1].save(midi)
        score = write_score(*(edited or lines))
        out = out or tmp_path / "sheet.json"
        args = ["export-sheet", str(midi), "--sheet", str(score), "--keys", "C", "-o", str(out)]
        return CliRunner().invoke(app, args)

    return run


def test_export_sheet_writes_the_dump(export, made, tmp_path):
    lines = ["bar 1 | C", "M 0:C5:16", "L 0:C3:16"]

    result = export(*lines)

    assert result.exit_code == 0, result.output
    assert result.output == "sheet: 1 pages, 0 of 2 tokens off the sixteenth grid\n"
    score, midi = made(*lines)
    expected = sheet.dump(sheet.notate(score, midi, [(1, 0)]))
    assert (tmp_path / "sheet.json").read_text(encoding="utf-8") == expected


def test_export_sheet_refuses_a_score_that_is_not_playable(export, tmp_path):
    wide = "L " + " ".join(f"{place}:C2+C4:2" for place in range(0, 14, 2))

    result = export("bar 1 | C", "M 0:C5:16", wide)

    assert result.exit_code == 1
    assert "the sheet needs a playable score" in result.output
    assert not (tmp_path / "sheet.json").exists()


def test_export_sheet_refuses_to_overwrite_the_score(export, tmp_path):
    result = export("bar 1 | C", "M 0:C5:16", out=tmp_path / "score.txt")

    assert result.exit_code == 2
    assert "would overwrite an input" in " ".join(result.output.split())
