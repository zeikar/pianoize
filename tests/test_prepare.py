import os
import re
import signal
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import DEFAULT, Mock

import mido
import numpy as np
import pytest
import soundfile
from conftest import SAMPLE_RATE
from test_steady import bent_transcription, random_transcription
from typer.testing import CliRunner

from pianoize import notes, prepare_cli, tsumugi
from pianoize.cli import app
from pianoize.prepare_cli import _stereo

OUTPUTS = ("song.wav", "transcription.mid", "source.mid", "melody.mid", "cover.mid", "stems.npz")
# What a run reuses with every output there: a source.mid already made needs no transcription.mid.
REUSED = ("song.wav", "source.mid", "melody.mid", "cover.mid", "stems.npz")
# Not stem_splitter's 44.1 kHz, so a resample would show.
RATE = 48000


@pytest.fixture
def flac(tmp_path, synth) -> Path:
    """The `synth` tone in stereo at 48 kHz as a FLAC, so the decode is a real conversion."""
    path = tmp_path / "in" / "song.flac"
    path.parent.mkdir()
    soundfile.write(path, np.stack([synth, -synth], axis=1), RATE)
    return path


def prepare(*args: str | Path):
    """`prepare` with --cover, so every step runs; `prepare_mit` runs the default."""
    return CliRunner().invoke(app, ["prepare", *map(str, args), "--cover"])


def prepare_mit(*args: str | Path):
    return CliRunner().invoke(app, ["prepare", *map(str, args)])


def listing(out: Path) -> list[str]:
    """The directory's entries, hidden ones too, so a leftover scratch directory shows."""
    return sorted(p.name for p in out.iterdir())


def option(argv: list[str], name: str) -> str:
    return argv[argv.index(name) + 1]


@pytest.fixture
def busy_scratch(monkeypatch):
    # Exercise the Windows branch on either host without affecting other temporary directories.
    monkeypatch.setattr(prepare_cli, "sys", SimpleNamespace(platform="win32"))
    monkeypatch.setattr(prepare_cli, "shutil", Mock(wraps=prepare_cli.shutil))
    delays = []
    monkeypatch.setattr(prepare_cli, "time", Mock(wraps=prepare_cli.time, sleep=delays.append))
    return prepare_cli.shutil.rmtree, delays


def test_prepare_retries_scratch_cleanup(busy_scratch, fake_install, flac, tmp_path):
    remove, delays = busy_scratch
    remove.side_effect = [PermissionError("busy"), DEFAULT]
    out = tmp_path / "out"
    result = prepare(flac, "-o", out)

    assert result.exit_code == 0, result.output
    assert remove.call_count == 2 and delays == [0.5]
    assert not list(out.glob(".prepare-*"))
    assert ".prepare-" not in result.stderr


@pytest.mark.parametrize("filename_type", [Path, str])
def test_prepare_scratch_already_gone(busy_scratch, tmp_path, capsys, filename_type):
    remove, delays = busy_scratch
    with prepare_cli._scratch(tmp_path) as scratch:
        scratch.rmdir()
        remove.side_effect = FileNotFoundError(2, "gone", filename_type(scratch))
    assert remove.call_count == 1 and not delays
    assert not capsys.readouterr().err


def test_prepare_retries_inaccessible_scratch(busy_scratch, tmp_path, capsys, monkeypatch):
    remove, delays = busy_scratch
    with monkeypatch.context() as patch, prepare_cli._scratch(tmp_path) as scratch:
        remove.side_effect = PermissionError(13, "denied", scratch)
        # Python 3.14 also returns False for inaccessible paths.
        patch.setattr(Path, "exists", lambda self: False)
    assert remove.call_count == 7 and delays == [0.5] * 6
    assert scratch.is_dir() and str(scratch) in capsys.readouterr().err


@pytest.mark.parametrize(
    ("error", "code"),
    [(None, 0), (tsumugi.TsumugiError("step failed"), 1), (KeyboardInterrupt(), 130)],
)
def test_prepare_reports_leftover_scratch(
    busy_scratch, fake_install, flac, tmp_path, monkeypatch, error, code
):
    remove, delays = busy_scratch
    remove.side_effect = PermissionError("busy")
    if error:
        monkeypatch.setattr(tsumugi, "transcribe", Mock(side_effect=error))
    out = tmp_path / "out"
    result = prepare(flac, "-o", out)

    assert result.exit_code == code, result.output
    assert remove.call_count == 7 and delays == [0.5] * 6
    [scratch] = out.glob(".prepare-*")
    assert scratch.is_dir() and str(scratch) in result.stderr
    if code == 0:
        assert (out / "stems.npz").is_file()
    elif code == 1:
        assert "error: step failed" in result.stderr


def test_prepare_writes_the_six_files_and_a_summary(fake_install, flac, tmp_path):
    out = tmp_path / "out"

    result = prepare(flac, "-o", out)

    assert result.exit_code == 0, result.output
    assert listing(out) == sorted([*OUTPUTS, "transcribe.log", "generate.log", "stems.log"])
    info = soundfile.info(out / "song.wav")
    assert (info.format, info.subtype) == ("WAV", "PCM_16")
    assert (info.samplerate, info.channels, info.frames) == (RATE, 2, SAMPLE_RATE)
    log = (out / "transcribe.log").read_text(encoding="utf-8").splitlines()
    assert "Loading AMT model on cpu" in log
    assert not any(line.startswith("@@") for line in log)
    assert (out / "generate.log").read_text(encoding="utf-8").endswith(": 1 note\n")
    worker, generator, splitter, measurer = (r["argv"] for r in fake_install.records())
    assert option(worker, "--audio") == str(out / "song.wav")
    assert option(generator, "--source") == str(out / "source.mid")
    assert splitter[splitter.index("stem_splitter.cli") + 1] == str(out / "song.wav")
    assert Path(option(measurer, "--out")).name == "stems.npz"
    assert (out / "stems.log").read_text(encoding="utf-8").splitlines()[-1].endswith(": 100 frames")
    melody = mido.MidiFile(out / "melody.mid")
    assert [t.name for t in melody.tracks] == ["", "melody"]
    assert {m.type for m in melody.tracks[0]} == {"set_tempo", "time_signature", "end_of_track"}
    lines = result.output.splitlines()
    for step, log_name in (
        ("transcribing", "transcribe.log"),
        ("generating", "generate.log"),
        ("separating", "stems.log"),
    ):
        assert any(
            line.startswith(step) and line.endswith(f"; log: {out / log_name}") for line in lines
        )
    assert any(re.fullmatch(r"transcribe: \d+ s", line) for line in lines)
    assert any(re.fullmatch(r"generate: \d+ s", line) for line in lines)
    # The step is last: its line follows the generation's, and the summary follows it.
    assert re.fullmatch(r"stems: \d+ s", lines[lines.index("song.wav: 0.9 s") - 1])
    # The fake's transcription strikes its three notes at once.
    assert "tempo grid: keeping tsumugi's tempo map: 1 distinct attacks, fewer than 300" in lines
    assert (out / "source.mid").read_bytes() == (out / "transcription.mid").read_bytes()
    assert lines[-5:] == [
        "song.wav: 0.9 s",
        "source.mid: 6 tracks: Predicted Tempo Map 0, Predicted Chords 0, (unnamed) 0, piano 1, "
        "melody 1, drums 1",
        "melody.mid: 1 notes",
        "cover.mid: 1 notes, 0.5 s",
        "stems.npz: 1.2 s, guitar, other, piano, vocals",
    ]


def test_prepare_resolves_relative_paths(fake_install, flac, monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)

    result = prepare("in/song.flac", "-o", "out")

    assert result.exit_code == 0, result.output
    for name in OUTPUTS:
        assert (tmp_path / "out" / name).is_file()
    worker = fake_install.records()[0]["argv"]
    assert option(worker, "--audio") == str(tmp_path / "out" / "song.wav")


def test_a_second_run_reuses_every_file(fake_install, flac, tmp_path):
    out = tmp_path / "out"
    assert prepare(flac, "-o", out).exit_code == 0
    calls = len(fake_install.records())

    result = prepare(flac, "-o", out)

    assert result.exit_code == 0, result.output
    assert len(fake_install.records()) == calls
    reused = [line for line in result.output.splitlines() if line.startswith("reusing ")]
    assert reused == [f"reusing {out / name}" for name in REUSED]


def test_prepare_publishes_no_source_when_a_transcription_stage_failed(
    fake_install, flac, tmp_path
):
    fake_install.log.with_name("warns").touch()
    out = tmp_path / "out"

    result = prepare(flac, "-o", out)

    assert result.exit_code == 1
    assert "error: tsumugi transcribe: a stage failed: Warning: Velocity" in result.output
    assert listing(out) == ["song.wav", "transcribe.log"]


def test_by_default_prepare_runs_tsumugi_s_own_trackers_and_no_cover(fake_install, flac, tmp_path):
    out = tmp_path / "out"

    result = prepare_mit(flac, "-o", out)

    assert result.exit_code == 0, result.output
    assert listing(out) == sorted(
        [*(n for n in OUTPUTS if n != "cover.mid"), "transcribe.log", "stems.log"]
    )
    worker = fake_install.records()[0]["argv"]
    assert worker[3:5] == ["-c", tsumugi.MIT_WORKER_CODE]
    assert not any("piano_cover.generate" in r["argv"] for r in fake_install.records())
    assert "with its own trackers" in result.output
    assert not any(line.startswith("cover.mid") for line in result.output.splitlines())
    assert not tsumugi.used_sheetsage((out / "transcribe.log").read_text().splitlines())


def test_sheetsage_runs_the_worker_as_it_is(fake_install, flac, tmp_path):
    out = tmp_path / "out"

    result = prepare_mit(flac, "-o", out, "--sheetsage")

    assert result.exit_code == 0, result.output
    assert fake_install.records()[0]["argv"][3] == str(fake_install.install.worker)
    assert tsumugi.used_sheetsage((out / "transcribe.log").read_text().splitlines())


def test_a_log_that_disagrees_with_the_option_fails_the_transcription(fake_install, flac, tmp_path):
    fake_install.log.with_name("sheetsage-anyway").touch()
    out = tmp_path / "out"

    result = prepare_mit(flac, "-o", out)

    assert result.exit_code == 1
    assert "SheetSage2-Refined ran although not asked for" in result.output
    assert "transcription.mid" not in listing(out)


def test_a_transcription_made_the_other_way_is_not_reused(fake_install, flac, tmp_path):
    out = tmp_path / "out"
    assert prepare_mit(flac, "-o", out).exit_code == 0
    calls = len(fake_install.records())

    result = prepare_mit(flac, "-o", out, "--sheetsage")

    assert result.exit_code == 1
    assert "made without SheetSage2-Refined; drop --sheetsage" in result.output
    assert len(fake_install.records()) == calls


def test_options_ask_only_for_what_they_use(fake_install, flac, tmp_path):
    install = fake_install.install
    (install.sheetsage / "heads" / "melody-m4.safetensors").unlink()
    (install.weights / "piano_ar" / "config.json").unlink()

    assert prepare_mit(flac, "-o", tmp_path / "a").exit_code == 0
    for option_, hint in (("--sheetsage", "setup --sheetsage"), ("--cover", "setup --cover")):
        result = prepare_mit(flac, "-o", tmp_path / "b", option_)
        assert result.exit_code == 1
        assert hint in result.output


def test_a_reused_song_wav_that_cannot_be_read_is_an_error(fake_install, flac, tmp_path):
    out = tmp_path / "out"
    assert prepare(flac, "-o", out).exit_code == 0
    (out / "song.wav").write_bytes(b"not audio")

    result = prepare(flac, "-o", out)

    assert result.exit_code == 1
    assert result.output.splitlines()[-1].startswith(
        f"error: {out / 'song.wav'}: cannot read audio: "
    )


def test_a_run_with_the_transcription_kept_decodes_and_generates_again(
    fake_install, flac, tmp_path
):
    out = tmp_path / "out"
    assert prepare(flac, "-o", out).exit_code == 0
    for name in ("song.wav", "source.mid", "melody.mid", "cover.mid"):
        (out / name).unlink()
    calls = len(fake_install.calls())

    result = prepare(flac, "-o", out)

    assert result.exit_code == 0, result.output
    assert [call[1:3] for call in fake_install.calls()[calls:]] == [["-m", "piano_cover.generate"]]
    lines = result.output.splitlines()
    assert lines[0] == f"reusing {out / 'transcription.mid'}"
    assert any(line.startswith("tempo grid: ") for line in lines)
    assert soundfile.info(out / "song.wav").samplerate == RATE
    assert listing(out) == sorted([*OUTPUTS, "transcribe.log", "generate.log", "stems.log"])


def test_a_directory_from_before_the_grid_is_reused_as_it_is(fake_install, flac, tmp_path):
    out = tmp_path / "out"
    assert prepare(flac, "-o", out).exit_code == 0
    (out / "transcription.mid").unlink()
    calls = len(fake_install.records())

    result = prepare(flac, "-o", out)

    assert result.exit_code == 0, result.output
    assert len(fake_install.records()) == calls
    reused = [line for line in result.output.splitlines() if line.startswith("reusing ")]
    assert reused == [f"reusing {out / name}" for name in REUSED]
    assert "transcription.mid" not in listing(out)


def test_a_steady_transcription_is_gridded(fake_install, flac, tmp_path):
    fixture = fake_install.log.with_name("transcription.mid")
    bent_transcription().save(fixture)
    out = tmp_path / "out"

    result = prepare(flac, "-o", out)

    assert result.exit_code == 0, result.output
    assert (out / "transcription.mid").read_bytes() == fixture.read_bytes()
    segments = notes.tempo_map(mido.MidiFile(out / "source.mid"))
    assert len(segments) == 2
    assert segments[1][1] == pytest.approx(0.5)
    # The melody is taken from the gridded file, not from tsumugi's.
    assert notes.tempo_map(mido.MidiFile(out / "melody.mid")) == segments
    assert "tempo grid: 120.00 bpm, first downbeat at 0.500 s, " in result.output
    # The bent map runs 8 of its 48 bars at half speed.
    assert (
        "tempo grid: tsumugi also ran 17% of its seconds at 60.00 bpm; the grid takes 120.00, "
        "the octave it held longer; check the bars by ear"
    ) in result.output
    _, generator, *_ = (r["argv"] for r in fake_install.records())
    assert option(generator, "--source") == str(out / "source.mid")


def test_double_tempo_grids_at_twice_tsumugis_tempo_with_a_line(fake_install, flac, tmp_path):
    bent_transcription(0.0, map_bpm=60).save(fake_install.log.with_name("transcription.mid"))
    out = tmp_path / "out"

    result = prepare(flac, "-o", out, "--double-tempo")

    assert result.exit_code == 0, result.output
    assert "tempo grid: 120.00 bpm, first downbeat at 0.000 s, " in result.output
    assert (
        "tempo grid: twice tsumugi's tempo, as --double-tempo asks; check the downbeats and the "
        "meter by ear"
    ) in result.output
    assert "the octave it held longer" not in result.output
    segments = notes.tempo_map(mido.MidiFile(out / "source.mid"))
    assert [round(mido.tempo2bpm(tempo), 2) for _, _, tempo in segments] == [120.0]

    again = prepare(flac, "-o", out, "--double-tempo")

    assert again.exit_code == 0, again.output
    assert (
        "tempo grid: --double-tempo changes nothing on a source.mid already made; delete "
        "source.mid, melody.mid and cover.mid to grid it again"
    ) in again.output


def test_a_change_of_meter_is_gridded_on_the_longest_held_with_a_line(fake_install, flac, tmp_path):
    midi = bent_transcription()
    midi.tracks[0].insert(-1, mido.MetaMessage("time_signature", numerator=1, denominator=2))
    at = sum(message.time for message in midi.tracks[0])
    midi.save(fake_install.log.with_name("transcription.mid"))
    out = tmp_path / "out"

    result = prepare(flac, "-o", out)

    assert result.exit_code == 0, result.output
    assert (
        f"tempo grid: tsumugi changes meter at tick {at}, 2/2 to 1/2; the grid keeps 2/2, "
        "the meter it held longest, through the song; check the bars by ear"
    ) in result.output
    signatures = [
        m for m in mido.MidiFile(out / "source.mid").tracks[0] if m.type == "time_signature"
    ]
    assert [(m.numerator, m.denominator) for m in signatures] == [(2, 2)]


def test_a_transcription_with_no_steady_tempo_keeps_its_map(fake_install, flac, tmp_path):
    midi = random_transcription()
    # The fixture's one track is the piano; prepare takes the melody from a track of that name.
    midi.tracks.append(mido.MidiTrack([mido.MetaMessage("track_name", name="melody")]))
    midi.save(fake_install.log.with_name("transcription.mid"))
    out = tmp_path / "out"

    result = prepare(flac, "-o", out)

    assert result.exit_code == 0, result.output
    assert (out / "cover.mid").is_file()
    assert (out / "source.mid").read_bytes() == (out / "transcription.mid").read_bytes()
    assert "tempo grid: keeping tsumugi's tempo map: best fit " in result.output


def test_the_same_transcription_grids_to_the_same_bytes(fake_install, flac, tmp_path):
    bent_transcription().save(fake_install.log.with_name("transcription.mid"))
    out = tmp_path / "out"
    assert prepare(flac, "-o", out).exit_code == 0
    first = (out / "source.mid").read_bytes()
    for name in ("source.mid", "melody.mid", "cover.mid"):
        (out / name).unlink()

    result = prepare(flac, "-o", out)

    assert result.exit_code == 0, result.output
    assert (out / "source.mid").read_bytes() == first


def test_prepare_refuses_to_overwrite_its_input(fake_install, synth, tmp_path):
    wav = tmp_path / "in" / "song.wav"
    wav.parent.mkdir()
    soundfile.write(wav, synth, SAMPLE_RATE)
    before = wav.read_bytes()

    result = prepare(wav, "-o", wav.parent)

    assert result.exit_code == 2
    assert "would overwrite an input" in " ".join(result.output.split())
    assert wav.read_bytes() == before
    assert fake_install.records() == []


def test_a_failing_transcription_keeps_the_decoded_song(fake_install, flac, tmp_path):
    fake_install.log.with_name("fail").touch()
    out = tmp_path / "out"

    result = prepare(flac, "-o", out)

    assert result.exit_code == 1
    log = out / "transcribe.log"
    assert f"error: tsumugi transcribe failed (1): RuntimeError: boom; log: {log}" in result.output
    assert listing(out) == ["song.wav", "transcribe.log"]


def test_a_stopped_run_stops_the_worker_and_leaves_no_scratch(
    fake_install, flac, interrupt_after_started, tmp_path
):
    fake_install.log.with_name("hang").touch()
    out = tmp_path / "out"

    result = prepare(flac, "-o", out)

    # Typer's KeyboardInterrupt path: exit 130, as a shell reports a SIGINT.
    assert result.exit_code == 130, result.output
    [proc] = interrupt_after_started
    # Popen.terminate() uses TerminateProcess with exit code 1 on Windows.
    assert proc.returncode == (1 if os.name == "nt" else -signal.SIGTERM)
    assert listing(out) == ["song.wav", "transcribe.log"]


def test_prepare_needs_the_tools_installed(monkeypatch, flac, tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("PIANOIZE_HOME", str(home))
    monkeypatch.setenv("HF_HUB_CACHE", str(tmp_path / "hub"))

    result = prepare_mit(flac, "-o", tmp_path / "out")

    assert result.exit_code == 1
    assert result.output.startswith(f"error: not installed under {home}: tsumugi at ")
    assert result.output.endswith("; run `pianoize setup`\n")
    result = prepare(flac, "-o", tmp_path / "out")
    assert result.output.endswith("; run `pianoize setup --cover`\n")


def test_prepare_names_audio_it_cannot_decode(fake_install, tmp_path):
    text = tmp_path / "song.txt"
    text.write_text("not audio", encoding="utf-8")
    out = tmp_path / "out"

    result = prepare(text, "-o", out)

    assert result.exit_code == 1
    assert result.output == (
        f"error: decode: cannot read {text}: Format not recognised; "
        "the decoder reads wav, flac, ogg and mp3\n"
    )
    assert listing(out) == []
    assert fake_install.records() == []


def test_prepare_names_a_song_it_cannot_write(fake_install, flac, monkeypatch, tmp_path):
    def fail(*args, **kwargs):
        raise soundfile.LibsndfileError(2, prefix="Error opening 'song.wav': ")

    monkeypatch.setattr(soundfile, "write", fail)
    out = tmp_path / "out"

    result = prepare(flac, "-o", out)

    assert result.exit_code == 1
    assert result.output == f"error: decode: cannot write {out / 'song.wav'}: System error\n"
    assert listing(out) == []


def test_an_instrumental_prepares_without_a_melody(fake_install, flac, tmp_path):
    fake_install.log.with_name("no-melody").touch()
    out = tmp_path / "out"

    result = prepare(flac, "-o", out)

    assert result.exit_code == 0, result.output
    assert listing(out) == sorted(
        [
            "song.wav",
            "transcription.mid",
            "source.mid",
            "cover.mid",
            "transcribe.log",
            "generate.log",
            "stems.npz",
            "stems.log",
        ]
    )
    assert fake_install.records()[-3]["argv"][1:3] == ["-m", "piano_cover.generate"]
    assert (
        "melody.mid: none: no track named 'melody'; --melody-track NAME takes a track as the melody"
        in result.output.splitlines()
    )


def test_melody_track_takes_the_named_track(fake_install, flac, tmp_path):
    out = tmp_path / "out"

    result = prepare(flac, "-o", out, "--melody-track", "piano")

    assert result.exit_code == 0, result.output
    assert [t.name for t in mido.MidiFile(out / "melody.mid").tracks] == ["", "piano"]
    assert "melody.mid: 1 notes" in result.output.splitlines()


def unboxed(output: str) -> str:
    """Typer's usage-error box with its borders removed and its wrapped lines joined."""
    return " ".join(output.translate(str.maketrans("", "", "│╭╮╰╯─")).split())


UNKNOWN_TRACK = (
    "no track named 'nope'; tracks named: 'Predicted Tempo Map', 'Predicted Chords', 'piano', "
    "'melody', 'drums'"
)


def test_an_unknown_melody_track_is_a_usage_error(fake_install, flac, tmp_path):
    out = tmp_path / "out"

    result = prepare(flac, "-o", out, "--melody-track", "nope")

    assert result.exit_code == 2
    assert UNKNOWN_TRACK in unboxed(result.output)
    assert "--melody-track" in result.output
    assert listing(out) == ["song.wav", "source.mid", "transcribe.log", "transcription.mid"]
    calls = len(fake_install.records())

    result = prepare(flac, "-o", out, "--melody-track", "piano")

    assert result.exit_code == 0, result.output
    assert f"reusing {out / 'source.mid'}" in result.output.splitlines()
    # The cover, then the stems: their two calls.
    assert len(fake_install.records()) == calls + 3


def test_an_unknown_melody_track_is_refused_on_a_finished_directory(fake_install, flac, tmp_path):
    out = tmp_path / "out"
    assert prepare(flac, "-o", out).exit_code == 0
    calls = len(fake_install.records())
    before = {p.name: p.read_bytes() for p in out.iterdir()}

    result = prepare(flac, "-o", out, "--melody-track", "nope")

    assert result.exit_code == 2
    assert UNKNOWN_TRACK in unboxed(result.output)
    assert len(fake_install.records()) == calls
    assert {p.name: p.read_bytes() for p in out.iterdir()} == before

    result = prepare(flac, "-o", out, "--melody-track", "melody")

    assert result.exit_code == 0, result.output
    assert f"reusing {out / 'melody.mid'}" in result.output.splitlines()


def splitter_wav(fake_install) -> Path:
    argv = next(r["argv"] for r in fake_install.records() if "stem_splitter.cli" in r["argv"])
    return Path(argv[argv.index("stem_splitter.cli") + 1])


def test_a_mono_recording_reaches_the_splitter_with_two_channels(fake_install, tmp_path, synth):
    mono = tmp_path / "in" / "song.flac"
    mono.parent.mkdir()
    soundfile.write(mono, synth, RATE)
    out = tmp_path / "out"

    # The fake splitter refuses a file of any other channel count.
    result = prepare(mono, "-o", out)

    assert result.exit_code == 0, result.output
    assert splitter_wav(fake_install).parent != out
    assert soundfile.info(out / "song.wav").channels == 1
    assert listing(out) == sorted([*OUTPUTS, "transcribe.log", "generate.log", "stems.log"])


def test_stereo_doubles_a_mono_file_and_cuts_a_wider_one(tmp_path):
    wide = np.arange(12, dtype=np.float32).reshape(4, 3) / 16
    for data, expected in ((wide[:, :1], wide[:, [0, 0]]), (wide, wide[:, :2])):
        wav = tmp_path / "song.wav"
        soundfile.write(wav, data, 8000, subtype="FLOAT")
        scratch = tmp_path / "scratch"
        scratch.mkdir(exist_ok=True)

        copy = _stereo(wav, scratch)

        assert copy == scratch / "song.wav"
        np.testing.assert_array_equal(soundfile.read(copy, dtype="float32")[0], expected)
    stereo = tmp_path / "stereo.wav"
    soundfile.write(stereo, wide[:, :2], 8000)
    assert _stereo(stereo, scratch) == stereo


def test_a_failing_splitter_keeps_the_other_outputs(fake_install, flac, tmp_path):
    fake_install.log.with_name("stems-fail").touch()
    out = tmp_path / "out"

    result = prepare(flac, "-o", out)

    assert result.exit_code == 1
    assert f"error: stem-splitter separate failed (1): [ERROR] boom; log: {out / 'stems.log'}" in (
        result.output
    )
    # No scratch directory, stem WAV or partial table.
    assert listing(out) == sorted(
        [*(name for name in OUTPUTS if name != "stems.npz"), "transcribe.log", "generate.log"]
        + ["stems.log"]
    )


def test_a_table_that_was_never_made_is_made_by_the_stem_calls_alone(fake_install, flac, tmp_path):
    out = tmp_path / "out"
    assert prepare(flac, "-o", out).exit_code == 0
    (out / "stems.npz").unlink()
    calls = len(fake_install.calls())

    result = prepare(flac, "-o", out)

    assert result.exit_code == 0, result.output
    splitter, measurer = fake_install.calls()[calls:]
    assert "stem_splitter.cli" in splitter
    assert measurer[3] == str(tsumugi.STEM_WORKER)
    assert (out / "stems.npz").is_file()


def test_a_reused_table_that_cannot_be_read_is_an_error(fake_install, flac, tmp_path):
    out = tmp_path / "out"
    assert prepare(flac, "-o", out).exit_code == 0
    (out / "stems.npz").write_bytes(b"not a table")

    result = prepare(flac, "-o", out)

    assert result.exit_code == 1
    assert result.output.splitlines()[-1] == f"error: {out / 'stems.npz'}: not an npz file"
