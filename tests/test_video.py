import json
import math
import os
import shlex
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import zlib
from pathlib import Path

import mido
import numpy as np
import pytest
import soundfile
from conftest import SAMPLE_RATE
from typer.testing import CliRunner

from pianoize import serve, sheet, video
from pianoize.cli import app

# Looked up at import, before fake_fluidsynth makes shutil.which answer every name.
NODE = shutil.which("node")
FFMPEG = shutil.which("ffmpeg")
FFPROBE = shutil.which("ffprobe")

needs_video_tools = pytest.mark.skipif(
    None in (NODE, FFMPEG, FFPROBE)
    or not Path("/Applications/Google Chrome.app").is_dir()
    or not (video.VIEWER / "node_modules" / "playwright-core").is_dir(),
    reason="needs node, ffmpeg and ffprobe on PATH, Google Chrome and the viewer's playwright-core",
)
real_fluidsynth = pytest.mark.skipif(
    shutil.which("fluidsynth") is None or not os.environ.get("PIANOIZE_SOUNDFONT"),
    reason="needs fluidsynth on PATH and PIANOIZE_SOUNDFONT",
)


def test_the_title_card_ends_at_the_dashes_and_trims_blank_lines():
    text = "\n\nTitle  \n\nSub\n\n---\n\nCredits\nMore\n\n\n"

    assert video.cards(text) == {"title": ["Title", "", "Sub"]}


def test_a_file_without_dashes_is_all_title():
    assert video.cards("Title\nSub\n") == {"title": ["Title", "Sub"]}


def test_cards_refuse_an_empty_title_card():
    with pytest.raises(video.VideoError, match="title card is empty"):
        video.cards("\n---\nCredits\n")


def test_the_thumbnail_shows_the_moment_with_the_most_notes_on_screen():
    notes = [
        {"pitch": 60, "hand": "right", "on": 0.0, "off": 0.5},
        *({"pitch": p, "hand": "left", "on": 5.0, "off": 5.5} for p in (40, 44, 47)),
    ]

    # The three notes at 5 s come on screen one fall time, 3 s, before it: the earliest step
    # past 2 s shows them, and their middle pitch centres it.
    assert video.thumbnail_moment(notes, 10.0) == {"music_seconds": 2.25, "pitch": 44}


def test_a_thumbnail_without_notes_shows_the_start_at_middle_c():
    assert video.thumbnail_moment([], 1.0) == {"music_seconds": 0.0, "pitch": 60}


def test_timeline_rounds_the_music_up_to_a_frame():
    moments = video.timeline(1.3, 1.0)

    assert moments.music_start == moments.title_end == 2.0
    assert moments.music_end == pytest.approx(2.0 + 78 / 60)
    assert moments.end == moments.music_end
    assert moments.frames == round(moments.end * 60)


def test_timeline_takes_the_midi_when_it_is_longer():
    assert video.timeline(1.0, 2.0).music_end == pytest.approx(2.0 + 2.0)


def test_timeline_rounds_a_partial_frame_up():
    assert video.timeline(1.31, 0.0).music_end == pytest.approx(2.0 + 79 / 60)


def test_timeline_sounds_the_first_note_at_the_intro():
    moments = video.timeline(10.0, 10.0, 1.25)

    assert moments.music_start == pytest.approx(0.75)
    assert moments.title_end == 2.0
    assert moments.music_end == pytest.approx(10.75)


def test_pad_cuts_a_music_that_waits_longer_than_the_intro(tmp_path, synth):
    wav = tmp_path / "in.wav"
    soundfile.write(wav, np.tile(synth, 4), SAMPLE_RATE)
    moments = video.timeline(4.0, 4.0, 2.5)

    video.pad(wav, tmp_path / "out.wav", moments)

    clip, _ = soundfile.read(wav, dtype="float32")
    padded, _ = soundfile.read(tmp_path / "out.wav", dtype="float32")
    cut = round(0.5 * SAMPLE_RATE)
    assert moments.music_start == -0.5
    assert len(padded) == round(moments.end * SAMPLE_RATE) == len(clip) - cut
    assert np.array_equal(padded, clip[cut:])


def test_prepare_places_the_first_note_at_the_intro(tmp_path, fake_fluidsynth, hands_midi):
    run = tmp_path / "run"
    run.mkdir()
    midi = hands_midi([(1200, 1680, 72, 80)], [(1440, 1680, 48, 80)])

    moments, _ = video.prepare(midi, "Title\n", tmp_path / "font.sf2", run, 0.5)

    manifest = json.loads((run / "manifest.json").read_text())
    assert manifest["timeline"] == {
        "music_start": pytest.approx(0.75),
        "title_end": 2.0,
        "music_end": moments.music_end,
        "end": moments.end,
    }
    clip, _ = soundfile.read(run / "audio.wav", dtype="float32")
    assert not np.any(clip[: round(0.75 * SAMPLE_RATE)])


def test_pad_puts_silence_around_the_clip(tmp_path, synth):
    wav = tmp_path / "in.wav"
    soundfile.write(wav, synth, SAMPLE_RATE)
    moments = video.timeline(1.0, 1.0)

    video.pad(wav, tmp_path / "out.wav", moments)

    clip, _ = soundfile.read(wav, dtype="float32")  # the file's 16-bit values, not the float
    padded, rate = soundfile.read(tmp_path / "out.wav", dtype="float32")
    front = round(moments.music_start * SAMPLE_RATE)
    assert rate == SAMPLE_RATE
    assert len(padded) == round(moments.end * SAMPLE_RATE)
    assert not np.any(padded[:front])
    assert np.array_equal(padded[front : front + len(clip)], clip)
    assert not np.any(padded[front + len(clip) :])


def test_shortened_constants_are_read_at_call_time(monkeypatch, tmp_path, synth):
    monkeypatch.setattr(video, "INTRO_SECONDS", 0.5)
    wav = tmp_path / "in.wav"
    soundfile.write(wav, synth, SAMPLE_RATE)

    moments = video.timeline(1.0, 0.5)
    video.pad(wav, tmp_path / "out.wav", moments)

    assert (moments.music_start, moments.music_end, moments.end) == (0.5, 1.5, 1.5)
    assert moments.frames == 90
    assert soundfile.info(tmp_path / "out.wav").frames == round(1.5 * SAMPLE_RATE)


def test_prepare_fills_the_run_directory(tmp_path, fake_fluidsynth, hands_midi):
    run = tmp_path / "run"
    run.mkdir()

    moments, peak = video.prepare(
        hands_midi([(0, 480, 72, 80)], [(0, 480, 48, 80)]),
        "Title\n---\nCredits\n",
        tmp_path / "font.sf2",
        run,
        0.25,
    )

    assert sorted(p.name for p in run.iterdir()) == [
        "arrangement.json",
        "audio.wav",
        "manifest.json",
    ]
    audio, _ = soundfile.read(run / "audio.wav")
    assert peak == pytest.approx(float(abs(audio).max()), abs=1e-3)
    assert fake_fluidsynth.calls[0]["gain"] == 0.25
    assert soundfile.info(run / "audio.wav").frames == round(moments.end * SAMPLE_RATE)
    manifest = json.loads((run / "manifest.json").read_text())
    assert manifest["background"] is None
    assert manifest["sheet"] is None


def test_prepare_writes_the_sheet_and_names_it(tmp_path, fake_fluidsynth, made):
    score, midi = made("bar 1 | N.C.", "M 0:C5:16", "L 0:C3:16")
    manifests = []
    for name, notation in (("without", None), ("with", sheet.notate(score, midi, [(1, 0)]))):
        run = tmp_path / name
        run.mkdir()
        video.prepare(midi, "Title\n", tmp_path / "font.sf2", run, 0.5, None, notation)
        manifests.append(json.loads((run / "manifest.json").read_text()))

    without, written = (
        sorted(p.name for p in (tmp_path / d).iterdir()) for d in ("without", "with")
    )
    assert set(written) - set(without) == {"sheet.json"}
    assert [m.pop("sheet") for m in manifests] == [None, "sheet.json"]
    assert manifests[0] == manifests[1]


def test_prepare_engraves_before_it_renders(tmp_path, fake_fluidsynth, made, monkeypatch):
    score, midi = made("bar 1 | N.C.", "M 0:C5:16", "L 0:C3:16")
    notation = sheet.notate(score, midi, [(1, 0)])

    def engrave(notation):
        raise sheet.SheetError("too tall")

    monkeypatch.setattr(sheet, "engrave", engrave)
    with pytest.raises(sheet.SheetError, match="too tall"):
        video.prepare(midi, "Title\n", tmp_path / "font.sf2", tmp_path, 0.5, None, notation)
    assert fake_fluidsynth.calls == []


def test_prepare_copies_the_background_and_names_it(tmp_path, fake_fluidsynth, hands_midi):
    run = tmp_path / "run"
    run.mkdir()
    picture = tmp_path / "Key Visual.PNG"
    picture.write_bytes(b"png")

    video.prepare(
        hands_midi([(0, 480, 72, 80)], [(0, 480, 48, 80)]),
        "Title\n",
        tmp_path / "font.sf2",
        run,
        0.5,
        picture,
    )

    assert (run / "background.png").read_bytes() == b"png"
    manifest = json.loads((run / "manifest.json").read_text())
    assert manifest["background"] == "background.png"


def test_prepare_refuses_a_background_that_is_not_a_picture(tmp_path, hands_midi):
    run = tmp_path / "run"
    run.mkdir()
    notes = tmp_path / "notes.txt"
    notes.write_text("not a picture", encoding="utf-8")

    with pytest.raises(video.VideoError, match="JPEG, PNG or WebP"):
        video.prepare(
            hands_midi([(0, 480, 72, 80)], [(0, 480, 48, 80)]),
            "Title\n",
            tmp_path / "font.sf2",
            run,
            0.5,
            notes,
        )
    assert list(run.iterdir()) == []


@pytest.fixture
def inputs(tmp_path, hands_midi) -> dict[str, Path]:
    midi = tmp_path / "arranged.mid"
    hands_midi([(0, 480, 72, 80)], [(0, 480, 48, 80)]).save(midi)
    cards = tmp_path / "cards.txt"
    cards.write_text("Title\n---\nCredits\n", encoding="utf-8")
    font = tmp_path / "font.sf2"
    font.write_bytes(b"sf2")
    return {"midi": midi, "cards": cards, "soundfont": font}


@pytest.fixture
def fake_tools(monkeypatch, tmp_path) -> None:
    """Paths no tool is at, so a test that reaches node or ffmpeg fails."""
    tools = video.Tools(str(tmp_path / "bin" / "node"), str(tmp_path / "bin" / "ffmpeg"))
    monkeypatch.setattr(video, "tools", lambda: tools)


def _script(path: Path, body: str) -> str:
    """A fake tool: a Python script with this body, written to `path` and made executable."""
    path.write_text(f"#!{sys.executable}\n{body}", encoding="utf-8")
    path.chmod(0o755)
    return str(path)


# What ffmpeg's ebur128 filter prints last, with peak=true.
EBU_SUMMARY = """[Parsed_ebur128_0 @ 0x1] Summary:

  Integrated loudness:
    I:         -24.2 LUFS
    Threshold: -34.3 LUFS

  Loudness range:
    LRA:         2.6 LU

  True peak:
    Peak:       -8.9 dBFS
"""


def test_ebur128_reads_the_summary():
    assert video.ebur128("I: -1.0 LUFS (momentary)\n" + EBU_SUMMARY) == (-24.2, -8.9)


def test_ebur128_refuses_output_without_a_summary():
    with pytest.raises(video.VideoError, match="no loudness summary"):
        video.ebur128("Input #0, wav\n")


def test_loudness_gain_reaches_the_target_where_the_peak_allows():
    assert video.loudness_gain(-24.2, -12.0) == (pytest.approx(8.2), False)
    assert video.loudness_gain(-10.0, -0.5) == (pytest.approx(-6.0), False)


def test_loudness_gain_stops_at_the_true_peak_ceiling():
    assert video.loudness_gain(-24.2, -8.9) == (pytest.approx(7.9), True)


@pytest.mark.usefixtures("fake_scripts")
def test_match_loudness_scales_the_audio(tmp_path, synth):
    wav = tmp_path / "audio.wav"
    soundfile.write(wav, synth, SAMPLE_RATE, subtype="FLOAT")
    before, _ = soundfile.read(wav)
    ffmpeg = _script(tmp_path / "ffmpeg", f"import sys\nsys.stderr.write({EBU_SUMMARY!r})\n")

    loudness = video.match_loudness(ffmpeg, wav)

    assert loudness == video.Loudness(-24.2, pytest.approx(7.9), True)
    after, _ = soundfile.read(wav)
    assert after == pytest.approx(before * 10 ** (7.9 / 20), abs=1e-6)


def _encoders(monkeypatch, tmp_path: Path, ffmpeg_exit: int) -> None:
    """Make video.tools give a node that writes a few bytes and an ffmpeg that reads them, writes
    b"encoded" to its output and exits with `ffmpeg_exit`; asked to measure the loudness, it
    prints EBU_SUMMARY."""
    (tmp_path / "bin").mkdir()
    node = _script(tmp_path / "bin" / "node", "import sys\nsys.stdout.buffer.write(b'frames')\n")
    ffmpeg = _script(
        tmp_path / "bin" / "ffmpeg",
        "import sys\n"
        "if any('ebur128' in a for a in sys.argv):\n"
        f"    sys.stderr.write({EBU_SUMMARY!r})\n"
        "    sys.exit(0)\n"
        "sys.stdin.buffer.read()\n"
        f"open(sys.argv[-1], 'wb').write(b'encoded')\nsys.exit({ffmpeg_exit})\n",
    )
    monkeypatch.setattr(video, "tools", lambda: video.Tools(node, ffmpeg))


@pytest.fixture
def stopped(monkeypatch) -> list:
    """The servers serve.stop has stopped."""
    servers = []
    stop = serve.stop

    def spy(server):
        stop(server)
        servers.append(server)

    monkeypatch.setattr(serve, "stop", spy)
    return servers


def _png(width: int, height: int) -> bytes:
    """An RGB PNG of a diagonal gradient, so scaling it has edges to smooth."""
    rows = b"".join(
        b"\x00"  # each row's filter byte: none
        + b"".join(
            bytes((x * 255 // width, y * 255 // height, (x + y) % 256)) for x in range(width)
        )
        for y in range(height)
    )

    def chunk(kind: bytes, data: bytes) -> bytes:
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body))

    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + chunk(b"IDAT", zlib.compress(rows))
        + chunk(b"IEND", b"")
    )


def _render(inputs: dict[str, Path], out: Path):
    args = ["render-video", str(inputs["midi"]), "--cards", str(inputs["cards"])]
    return CliRunner().invoke(app, [*args, "--soundfont", str(inputs["soundfont"]), "-o", str(out)])


@pytest.mark.usefixtures("fake_scripts")
def test_render_video_replaces_the_output(inputs, tmp_path, monkeypatch, fake_fluidsynth, stopped):
    _encoders(monkeypatch, tmp_path, 0)
    out = tmp_path / "out.mp4"
    out.write_bytes(b"old")

    result = _render(inputs, out)

    assert result.exit_code == 0, result.output
    # The one-second clip outlasts the half-second MIDI: 2 + 1 seconds at 60 frames.
    assert "loudness: -24.2 LUFS, +7.9 dB to -16.3 LUFS, held by the -1 dBTP ceiling\n" in (
        result.output
    )
    assert "frames: 180\nlength: 3.0 s\n" in result.output
    assert f"thumbnail: {tmp_path / 'out.jpg'}\n" in result.output
    assert out.read_bytes() == b"encoded"
    assert (tmp_path / "out.jpg").read_bytes() == b"encoded"
    assert len(stopped) == 1
    assert not list(tmp_path.glob(".video-*"))


@pytest.mark.usefixtures("fake_scripts")
def test_render_video_keeps_the_output_when_ffmpeg_fails(
    inputs, tmp_path, monkeypatch, fake_fluidsynth, stopped
):
    _encoders(monkeypatch, tmp_path, 1)
    out = tmp_path / "out.mp4"
    out.write_bytes(b"old")

    result = _render(inputs, out)

    assert result.exit_code == 1
    assert "error: ffmpeg failed (1)" in result.output
    assert out.read_bytes() == b"old"
    assert len(stopped) == 1
    assert not list(tmp_path.glob(".video-*"))


def test_render_video_refuses_a_directory_before_rendering(
    inputs, tmp_path, fake_fluidsynth, fake_tools
):
    out = tmp_path / "out.mp4"
    out.mkdir()

    result = _render(inputs, out)

    assert result.exit_code == 1
    assert f"error: {out} is a directory" in result.output
    assert fake_fluidsynth.calls == []


@pytest.mark.parametrize("target", ["midi", "cards", "soundfont"])
def test_render_video_refuses_to_overwrite_an_input(inputs, fake_fluidsynth, fake_tools, target):
    before = inputs[target].read_bytes()

    result = _render(inputs, inputs[target])

    assert result.exit_code == 2
    assert "would overwrite an input" in " ".join(result.output.split())
    assert inputs[target].read_bytes() == before


def test_render_video_passes_the_background_on(inputs, fake_fluidsynth, fake_tools, monkeypatch):
    picture = inputs["midi"].parent / "picture.jpg"
    picture.write_bytes(b"jpg")
    seen = []

    def prepare(*args):
        seen.append(args[5])
        raise video.VideoError("stop here")

    monkeypatch.setattr(video, "prepare", prepare)
    args = ["render-video", str(inputs["midi"]), "--cards", str(inputs["cards"])]
    args += ["--soundfont", str(inputs["soundfont"]), "-o", str(picture.with_name("out.mp4"))]

    for background in ([], ["--background", str(picture)]):
        assert CliRunner().invoke(app, [*args, *background]).exit_code == 1

    assert seen == [None, picture]


@pytest.fixture
def scored(inputs, made, write_score, fake_fluidsynth, fake_tools):
    """Runs render-video on the MIDI of `lines`, with the score of `edited` (`lines` without it)
    as the sheet, and asserts that nothing of a failed run is left."""

    def run(*lines, keys="C", edited=None, midi=None):
        (midi or made(*lines)[1]).save(inputs["midi"])
        score = write_score(*(edited or lines))
        folder = inputs["midi"].parent
        args = ["render-video", str(inputs["midi"]), "--cards", str(inputs["cards"])]
        args += ["--soundfont", str(inputs["soundfont"]), "-o", str(folder / "out.mp4")]
        args += ["--sheet", str(score), "--keys", keys]
        result = CliRunner().invoke(app, args)
        assert fake_fluidsynth.calls == []
        assert not list(folder.glob(".video-*"))
        return result

    return run


PLAYABLE = ["bar 1 | C", "M 0:C5:16", "L 0:C3:16"]


def test_render_video_hands_the_sheet_on(scored, monkeypatch):
    seen = []

    def prepare(*args):
        seen.append(args)
        raise video.VideoError("stop here")

    monkeypatch.setattr(video, "prepare", prepare)
    opened, notated = [], []
    read, notate = mido.MidiFile, sheet.notate

    def counted(*args, **kwargs):
        opened.append(args)
        return read(*args, **kwargs)

    monkeypatch.setattr(sheet, "notate", lambda *a: notated.append(a[1]) or notate(*a))
    monkeypatch.setattr(mido, "MidiFile", counted)

    result = scored("bar 1 | C", "M 0:C5:16", "L " + " ".join(f"{p}:C3:1" for p in range(15)))
    assert result.output == (
        "sheet: 1 pages, 0 of 16 tokens off the sixteenth grid\nerror: stop here\n"
    )
    assert isinstance(seen[0][6], sheet.Notation)
    assert seen[0][0] is notated[0]
    # The fixture's own build opens no file; the command opens the MIDI once.
    assert sum(str(args[0]).endswith("arranged.mid") for args in opened if args) == 1


def test_render_video_without_a_sheet_notates_nothing(inputs, fake_tools, monkeypatch):
    seen = []

    def prepare(*args):
        seen.append(args[6])
        raise video.VideoError("stop here")

    monkeypatch.setattr(video, "prepare", prepare)

    _render(inputs, inputs["midi"].parent / "out.mp4")

    assert seen == [None]


@pytest.mark.parametrize(
    "extra, said",
    [
        (["--keys", "C"], "needs --sheet"),
        (["--sheet", "SCORE"], "needs --keys"),
        (["--sheet", "SCORE", "--keys", "C 9:Hb"], "'9:Hb'"),
    ],
)
def test_render_video_wants_a_sheet_and_its_keys(
    inputs, write_score, fake_fluidsynth, fake_tools, extra, said
):
    score = str(write_score(*PLAYABLE))
    args = ["render-video", str(inputs["midi"]), "--cards", str(inputs["cards"])]
    args += ["--soundfont", str(inputs["soundfont"])]
    args += ["-o", str(inputs["midi"].parent / "out.mp4")]
    args += [score if argument == "SCORE" else argument for argument in extra]

    result = CliRunner().invoke(app, args)

    assert result.exit_code == 2
    assert said in result.output
    assert fake_fluidsynth.calls == []


def test_render_video_refuses_to_overwrite_the_score(inputs, write_score, fake_tools):
    score = write_score(*PLAYABLE)
    before = score.read_bytes()
    args = ["render-video", str(inputs["midi"]), "--cards", str(inputs["cards"])]
    args += ["--soundfont", str(inputs["soundfont"]), "-o", str(score)]

    result = CliRunner().invoke(app, [*args, "--sheet", str(score), "--keys", "C"])

    assert result.exit_code == 2
    assert "would overwrite an input" in " ".join(result.output.split())
    assert score.read_bytes() == before


def test_render_video_refuses_a_score_that_is_not_playable(scored, inputs):
    wide = "L " + " ".join(f"{place}:C2+C4:2" for place in range(0, 14, 2))

    result = scored("bar 1 | C", "M 0:C5:16", wide)

    assert result.exit_code == 1
    [error, *shown] = result.output.splitlines()
    score = inputs["midi"].parent / "score.txt"
    assert error == (
        f"error: {score}: the sheet needs a playable score, and the check finds 7 problems; "
        f"see pianoize check-arrangement {shlex.quote(str(score))} "
        f"--cover {shlex.quote(str(inputs['midi']))}"
    )
    assert len(shown) == 5
    # As the check prints it.
    check = CliRunner().invoke(
        app, ["check-arrangement", str(score), "--cover", str(inputs["midi"])]
    )
    assert shown[0] in check.output.splitlines()


def test_render_video_names_a_score_without_notes(scored, inputs, hands_midi):
    result = scored(midi=hands_midi([(0, 480, 72, 80)], []), edited=["bar 1 | C"])

    assert result.exit_code == 1
    assert "score.txt: the score has no notes" in result.output


FILL = "R " + " ".join(f"{place}:C5:1" for place in range(16))


@pytest.mark.parametrize(
    "lines, keys, said",
    [
        ([*PLAYABLE[:2], "L 0:C3:8.5"], "C", "1 of 2 tokens are off the sixteenth grid"),
        (PLAYABLE, "C 2:D", "--keys changes key at bar 2; the sheet has 1 bars"),
        (
            ["bar 1 | C", FILL, "bar 2 | C", "R 0:C5:1 0.2:C5:1"],
            "C",
            "bar 2: C5 is struck twice within a thirty-second",
        ),
    ],
)
def test_render_video_refuses_what_the_sheet_cannot_show(scored, lines, keys, said):
    result = scored(*lines, keys=keys)

    assert result.exit_code == 1
    assert said in result.output


def test_render_video_refuses_a_score_edited_after_the_build(scored):
    result = scored(*PLAYABLE, edited=[*PLAYABLE[:2], "L 0:E3:16"])

    assert result.exit_code == 1
    assert "run build-arrangement again" in result.output


def test_render_video_refuses_a_sheet_in_six_eight(scored, made):
    lines = ["bar 1 | C", "M 0:C5:12", "L 0:C3:12"]
    meta = [(0, mido.MetaMessage("time_signature", numerator=6, denominator=8))]

    result = scored(midi=made(*lines, meta=meta)[1], edited=lines)

    assert result.exit_code == 1
    assert "4/4 or 3/4 only" in result.output


def test_render_video_reports_a_sheet_that_cannot_be_engraved(scored, monkeypatch):
    def dump(*args):
        raise sheet.SheetError("too tall")

    monkeypatch.setattr(sheet, "dump", dump)

    result = scored(*PLAYABLE)

    assert result.exit_code == 1
    assert "error: too tall" in result.output


def test_render_video_refuses_to_overwrite_the_background(inputs, fake_fluidsynth, fake_tools):
    picture = inputs["midi"].parent / "picture.jpg"
    picture.write_bytes(b"jpg")
    args = ["render-video", str(inputs["midi"]), "--cards", str(inputs["cards"])]
    args += ["--soundfont", str(inputs["soundfont"]), "--background", str(picture)]

    for out in (picture, picture.with_suffix(".mp4")):  # the video, then its thumbnail
        result = CliRunner().invoke(app, [*args, "-o", str(out)])

        assert result.exit_code == 2
        assert "would overwrite an input" in " ".join(result.output.split())
        assert picture.read_bytes() == b"jpg"


def test_render_video_refuses_a_thumbnail_over_an_input(
    inputs, tmp_path, fake_fluidsynth, fake_tools
):
    # A video named like the cards file but .mp4 would put its thumbnail on a .jpg input.
    picture = tmp_path / "cards.jpg"
    picture.write_bytes(b"input")
    inputs = {**inputs, "cards": picture}

    result = _render(inputs, tmp_path / "cards.mp4")

    assert result.exit_code == 2
    assert "would overwrite an input" in " ".join(result.output.split())
    assert picture.read_bytes() == b"input"


def test_render_video_refuses_a_video_named_like_its_thumbnail(
    inputs, tmp_path, fake_fluidsynth, fake_tools
):
    result = _render(inputs, tmp_path / "out.jpg")

    assert result.exit_code == 1
    assert "must not end in .jpg" in result.output


def test_render_video_refuses_a_midi_without_hand_tracks(
    inputs, tmp_path, tick_midi, fake_fluidsynth, fake_tools
):
    tick_midi([(0, 480, 60, 80)]).save(inputs["midi"])
    out = tmp_path / "out.mp4"

    result = _render(inputs, out)

    assert result.exit_code == 1
    assert "error: no 'Right Hand' track" in result.output
    assert fake_fluidsynth.calls == []
    assert not out.exists()
    assert not list(tmp_path.glob(".video-*"))


def test_render_video_names_a_missing_ffmpeg(inputs, tmp_path, monkeypatch):
    # Every other name gets a path, so no real tool is consulted.
    monkeypatch.setattr(
        shutil, "which", lambda name: None if name == "ffmpeg" else f"/fake/bin/{name}"
    )
    before = sorted(tmp_path.iterdir())

    result = _render(inputs, tmp_path / "out.mp4")

    assert result.exit_code == 1
    assert "error: ffmpeg not found on PATH; install ffmpeg" in result.output
    assert sorted(tmp_path.iterdir()) == before  # no MP4 and no .video-* scratch


def _encode(tmp_path: Path, node: str, ffmpeg: str) -> None:
    """encode with node and ffmpeg replaced by Python scripts with these bodies."""
    tools = video.Tools(_script(tmp_path / "node", node), _script(tmp_path / "ffmpeg", ffmpeg))
    moments = video.timeline(1.0, 1.0)
    video.encode(tools, "http://127.0.0.1:1/", moments, tmp_path / "a.wav", tmp_path / "o.mp4")


@pytest.mark.usefixtures("fake_scripts")
def test_encode_names_an_ffmpeg_that_dies_without_hanging(tmp_path):
    node = """
import os, signal, sys, time
signal.signal(signal.SIGTERM, signal.SIG_IGN)  # as under Playwright: only a failed write ends it
import threading
watchdog = threading.Timer(10, os._exit, args=(124,))
watchdog.daemon = True
watchdog.start()
try:
    sys.stdout.buffer.write(bytes(1_000_000))
    sys.stdout.flush()
except BrokenPipeError:
    time.sleep(1)  # closing Chrome takes a moment
    os._exit(1)
"""
    # ffmpeg fails on node's first byte, by when node ignores SIGTERM, so only the closed pipe
    # can end node.
    ffmpeg = """
import sys
sys.stdin.buffer.read(1)
sys.exit("pipe:: Invalid data found when processing input")
"""
    start = time.monotonic()

    with pytest.raises(video.VideoError, match=r"^ffmpeg failed \(1\): pipe:: Invalid data"):
        _encode(tmp_path, node, ffmpeg)

    assert time.monotonic() - start < 5


@pytest.mark.usefixtures("fake_scripts")
def test_encode_names_a_node_that_fails_after_ffmpeg_succeeds(tmp_path):
    node = "import sys\nsys.stdout.buffer.write(b'frame')\nsys.exit(3)\n"
    ffmpeg = "import sys\nsys.stdin.buffer.read()\n"

    with pytest.raises(video.VideoError, match=r"^node failed \(3\)"):
        _encode(tmp_path, node, ffmpeg)


@pytest.mark.usefixtures("fake_scripts")
def test_encode_names_node_when_ffmpeg_fails_on_an_empty_input(tmp_path):
    node = "import sys\nsys.exit(1)\n"
    ffmpeg = """
import sys
if not sys.stdin.buffer.read():
    sys.exit("Output file does not contain any stream")
"""

    with pytest.raises(video.VideoError, match=r"^node failed \(1\)") as caught:
        _encode(tmp_path, node, ffmpeg)

    assert "ffmpeg" not in str(caught.value)


@pytest.mark.usefixtures("fake_scripts")
def test_encode_stops_node_when_ffmpeg_cannot_start(tmp_path, monkeypatch):
    started = []
    popen = subprocess.Popen

    def record(*args, **kwargs):
        process = popen(*args, **kwargs)
        started.append(process)
        return process

    monkeypatch.setattr(subprocess, "Popen", record)
    tools = video.Tools(
        _script(tmp_path / "node", "import time\ntime.sleep(10)\n"), str(tmp_path / "no-ffmpeg")
    )
    moments = video.timeline(1.0, 1.0)

    with pytest.raises(FileNotFoundError):
        video.encode(tools, "http://127.0.0.1:1/", moments, tmp_path / "a.wav", tmp_path / "o.mp4")

    [node] = started  # ffmpeg never started
    assert node.poll() is not None


@pytest.fixture
def short_cards(monkeypatch) -> None:
    """A half-second title, so a real render takes seconds."""
    monkeypatch.setattr(video, "INTRO_SECONDS", 0.5)


@pytest.fixture
def real_tools(monkeypatch) -> None:
    """The real node and ffmpeg, which video.tools cannot find once fake_fluidsynth makes
    shutil.which answer /fake/bin/<name> for every name."""
    monkeypatch.setattr(video, "tools", lambda: video.Tools(NODE, FFMPEG))


def _probe(mp4: Path) -> dict:
    argv = [FFPROBE, "-v", "error", "-show_streams", "-show_format", "-of", "json", str(mp4)]
    return json.loads(subprocess.run(argv, check=True, capture_output=True).stdout)


def _decode(mp4: Path, *args: str) -> bytes:
    """What ffmpeg writes to stdout when it decodes `mp4` with these output options."""
    argv = [FFMPEG, "-loglevel", "error", "-i", str(mp4), *args, "-"]
    return subprocess.run(argv, check=True, capture_output=True).stdout


def _framemd5(mp4: Path) -> list[str]:
    """A line per decoded video frame, with its timestamps and the MD5 of its pixels."""
    lines = _decode(mp4, "-map", "0:v", "-f", "framemd5").decode().splitlines()
    return [line for line in lines if not line.startswith("#")]


def _audio(mp4: Path) -> np.ndarray:
    raw = _decode(mp4, "-map", "0:a", "-ac", "1", "-ar", str(SAMPLE_RATE), "-f", "f32le")
    return np.frombuffer(raw, dtype="<f4")


def _bottoms(mp4: Path, first: int, last: int, rows: int) -> np.ndarray:
    """The bottom `rows` rows of frames `first` to `last`, both included, as RGB in an
    (n, rows, 1920, 3) array."""
    raw = _decode(
        mp4, "-map", "0:v", "-vf", f"select='between(n,{first},{last})',crop=iw:{rows}:0:ih-{rows}",
        # Each selected frame once, rather than resampled to a constant rate.
        "-fps_mode", "passthrough",
        "-f", "rawvideo", "-pix_fmt", "rgb24",
    )  # fmt: skip
    return np.frombuffer(raw, dtype=np.uint8).reshape(-1, rows, 1920, 3)


def _profiles() -> set[Path]:
    """Chrome profiles Playwright has left in the temp directory, which is node's os.tmpdir()."""
    return set(Path(tempfile.gettempdir()).glob("playwright_chromiumdev_profile-*"))


@pytest.mark.video
@needs_video_tools
def test_render_video_is_repeatable_and_in_format(
    tmp_path, hands_midi, fake_fluidsynth, real_tools, short_cards
):
    midi = hands_midi([(0, 480, 72, 80)], [(0, 480, 48, 80)])
    # A background, so the frames' sameness covers its decode and scaling too.
    picture = tmp_path / "picture.png"
    picture.write_bytes(_png(640, 480))
    profiles = _profiles()

    for name in ("a.mp4", "b.mp4"):
        moments, _, loudness = video.render_video(
            midi, "Title\n---\nCredits\n", tmp_path / "font.sf2", tmp_path / name, 0.5, picture
        )

    # If these ever differ, run once with ffmpeg's -threads 1 to tell the capture from the
    # encoder before changing anything.
    assert _framemd5(tmp_path / "a.mp4") == _framemd5(tmp_path / "b.mp4")
    probe = _probe(tmp_path / "a.mp4")
    [picture] = [s for s in probe["streams"] if s["codec_type"] == "video"]
    [sound] = [s for s in probe["streams"] if s["codec_type"] == "audio"]
    assert (picture["width"], picture["height"], picture["r_frame_rate"]) == (1920, 1080, "60/1")
    assert (picture["codec_name"], picture["pix_fmt"]) == ("h264", "yuv420p")
    assert sound["codec_name"] == "aac"
    assert int(picture["nb_frames"]) == moments.frames
    # The encoded audio is at the loudness the match aimed for, give or take the AAC encode.
    measured = subprocess.run(
        [FFMPEG, "-nostats", "-i", str(tmp_path / "a.mp4"), "-vn", "-af", "ebur128=peak=true"]
        + ["-f", "null", "-"],
        capture_output=True,
        text=True,
    )
    after, _ = video.ebur128(measured.stderr)
    assert after == pytest.approx(loudness.before + loudness.gain, abs=0.5)
    assert float(probe["format"]["duration"]) == pytest.approx(moments.end, abs=1 / video.FPS)
    [still] = _probe(tmp_path / "a.jpg")["streams"]
    assert (still["codec_name"], still["width"], still["height"]) == (
        "mjpeg",
        *video.THUMBNAIL_SIZE,
    )
    assert not list(tmp_path.glob(".video-*"))
    assert not _profiles() - profiles


@pytest.mark.video
@needs_video_tools
def test_render_video_draws_the_sheet(tmp_path, made, fake_fluidsynth, real_tools, short_cards):
    score, midi = made("bar 1 | C", "M 0:C5:8", "L 8:C3:4")
    mp4 = tmp_path / "sheet.mp4"
    notation = sheet.notate(score, midi, [(1, 0)])

    video.render_video(midi, "Title\n", tmp_path / "font.sf2", mp4, 0.5, None, notation)

    # The music starts half a second in, at frame 30, and its C5 sounds to frame 90.
    raw = _decode(
        mp4, "-map", "0:v", "-vf", f"select='eq(n,15)+eq(n,60)',crop=iw:{sheet.HEIGHT}:0:0",
        "-fps_mode", "passthrough", "-f", "rawvideo", "-pix_fmt", "rgb24",
    )  # fmt: skip
    before, during = np.frombuffer(raw, np.uint8).reshape(2, sheet.HEIGHT, 1920, 3).astype(int)

    def near(band, colour, tolerance):
        return (np.abs(band - colour).max(axis=-1) <= tolerance).sum()

    paper, ink, right = (0xF2, 0xF2, 0xF0), (0x15, 0x17, 0x1B), (0x0B, 0x9A, 0x5C)
    assert near(before[:40, :40], paper, 8) == 40 * 40
    assert near(before, ink, 24) > 500
    assert near(before, right, 24) == 0
    assert near(during, right, 24) > 50


@pytest.mark.video
@pytest.mark.fluidsynth
@needs_video_tools
@real_fluidsynth
def test_a_key_lights_on_the_frame_its_sound_starts(tmp_path, hands_midi, short_cards):
    # A right-hand C4 at 1.0 s of music, whose rest is cut to the short intro: it sounds at 0.5 s
    # of video, about frame 30, so the window below starts after frame 0.
    midi = hands_midi([(960, 1440, 60, 80)], [])
    mp4 = tmp_path / "sync.mp4"
    soundfont = Path(os.environ["PIANOIZE_SOUNDFONT"])

    video.render_video(midi, "Title\n---\nCredits\n", soundfont, mp4, 0.5)

    # Salamander's C4 passes 0.01 about 20 ms after its note-on (0.520 s, frame 31), while
    # the page lights the key from the note-on's own frame (30).
    onset = np.argmax(np.abs(_audio(mp4)) > 0.01) / SAMPLE_RATE
    f_audio = math.floor(onset * video.FPS)
    first = f_audio - 10
    # The bottom 40 rows hold only white keys and the gaps between them, all grey until a key
    # lights in its hand's colour.
    bottom = _bottoms(mp4, first, f_audio + 10, 40)
    lit = (np.ptp(bottom, axis=-1) > 60).any(axis=(1, 2))
    assert lit.any() and not lit[0], lit
    f_video = first + int(np.argmax(lit))
    assert abs(f_video - f_audio) <= 1, (onset, f_audio, f_video)
