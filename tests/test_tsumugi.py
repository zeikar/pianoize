import json
import os
import re
import shlex
import shutil
import signal
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import mido
import numpy as np
import pytest
import soundfile
from conftest import FAKE_TABLE_FRAMES
from typer.testing import CliRunner

from pianoize import stems, tsumugi
from pianoize.cli import app
from pianoize.tsumugi import Install


@pytest.mark.parametrize("name, path", [("nt", "Scripts/python.exe"), ("posix", "bin/python")])
def test_venv_paths(tmp_path, monkeypatch, name, path):
    install = Install(tmp_path / "工具 home")
    monkeypatch.setattr(tsumugi, "os", SimpleNamespace(name=name))
    assert install.tsumugi_python == install.home / "tsumugi" / ".venv" / path
    assert install.cover_python == install.home / "tsumugi-piano-cover.venv" / path


@pytest.fixture(autouse=True)
def clean_env(monkeypatch, tmp_path):
    for name in (
        "PIANOIZE_HOME", "XDG_CACHE_HOME", "HF_HUB_CACHE", "HF_HOME",
        "STEM_SPLITTER_CACHE", "DYLD_FALLBACK_LIBRARY_PATH", "HF_HUB_OFFLINE",
    ):  # fmt: skip
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("USERPROFILE", str(tmp_path / "user"))
    monkeypatch.setenv("HOME", str(tmp_path / "user"))


def test_home_prefers_pianoize_home(monkeypatch, tmp_path):
    monkeypatch.setenv("PIANOIZE_HOME", str(tmp_path / "h"))
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "xdg"))
    assert tsumugi.home() == (tmp_path / "h").resolve()


def test_home_under_xdg_cache(monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "xdg"))
    assert tsumugi.home() == (tmp_path / "xdg" / "pianoize").resolve()


def test_home_default(tmp_path):
    assert tsumugi.home() == (tmp_path / "user" / ".cache" / "pianoize").resolve()


def test_relative_home_is_absolute(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("PIANOIZE_HOME", "rel/home")
    assert tsumugi.home() == (tmp_path / "rel" / "home").resolve()
    assert tsumugi.home().is_absolute()


def test_hub_cache_resolution(monkeypatch, tmp_path):
    assert tsumugi.hub_cache() == (tmp_path / "user" / ".cache" / "huggingface" / "hub").resolve()
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "xdg"))
    assert tsumugi.hub_cache() == (tmp_path / "xdg" / "huggingface" / "hub").resolve()
    monkeypatch.setenv("HF_HOME", str(tmp_path / "hf"))
    assert tsumugi.hub_cache() == (tmp_path / "hf" / "hub").resolve()
    monkeypatch.setenv("HF_HUB_CACHE", str(tmp_path / "hub"))
    assert tsumugi.hub_cache() == (tmp_path / "hub").resolve()


def test_missing_on_empty_home(tmp_path):
    install = Install(tmp_path / "home")
    missing = install.missing()
    assert len(missing) == 5
    assert not any("weights" in m or "generator" in m for m in missing)
    assert any("checkpoints" in m for m in missing)
    everything = install.missing(sheetsage=True, cover=True)
    assert len(everything) == 8
    assert any("SheetSage2-Refined's weights" in m for m in everything)
    assert any("generator environment" in m for m in everything)


def test_missing_is_empty_on_a_complete_layout(monkeypatch, tmp_path):
    monkeypatch.setenv("HF_HUB_CACHE", str(tmp_path / "hub"))
    install = Install(tmp_path / "home")
    install.tsumugi_commit.parent.mkdir(parents=True)
    install.tsumugi_commit.write_text(tsumugi.TSUMUGI_COMMIT + "\n")
    install.cover_commit.write_text(tsumugi.COVER_COMMIT + "\n")
    files = [install.tsumugi_python, install.cover_python, install.worker, *install.checkpoints]
    files += [*install.sheetsage_checkpoints, *(install.weights / f for f in tsumugi.WEIGHTS_FILES)]
    for path in files:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.touch()
    (install.sheetsage.parents[1] / "refs").mkdir()
    (install.sheetsage.parents[1] / "refs" / "main").write_text(tsumugi.SHEETSAGE_REVISION)
    assert install.missing() == []


def test_missing_names_the_checkpoints_when_one_is_absent(fake_install):
    install = fake_install.install
    (install.tsumugi_dir / "checkpoints" / "best_model_bass_v2.pth").unlink()

    [phrase] = install.missing()

    assert "tsumugi checkpoints" in phrase and str(install.tsumugi_dir) in phrase


def test_a_moved_sheetsage_main_is_missing_and_stops_setup(fake_installers):
    assert _setup("--sheetsage").exit_code == 0
    install = Install.from_env()
    (install.sheetsage.parents[1] / "refs" / "main").write_text("1" * 40)

    assert install.missing() == []
    assert any("1111111" in phrase for phrase in install.missing(sheetsage=True))
    result = _setup("--sheetsage")

    assert result.exit_code == 1
    assert "1" * 40 in result.output and tsumugi.SHEETSAGE_REVISION in result.output


def test_missing_names_a_commit_that_is_not_the_pin(tmp_path):
    install = Install(tmp_path)
    install.tsumugi_commit.write_text("0" * 40 + "\n")
    assert any(str(install.tsumugi_commit) in m for m in install.missing())


def test_from_env_uses_home(monkeypatch, tmp_path):
    monkeypatch.setenv("PIANOIZE_HOME", str(tmp_path))
    assert Install.from_env().home == Path(tmp_path).resolve()


def _setup(*options: str):
    return CliRunner().invoke(app, ["setup", *options])


def test_fake_tools_refuse_path_search_and_external_commands(fake_installers):
    for command in ("unlisted-fixture-tool", sys.executable):
        with pytest.raises(AssertionError, match="refusing to launch"):
            subprocess.run([command, "--version"], check=True)
    assert fake_installers.calls() == []


def test_setup_installs_only_what_is_mit_by_default(fake_installers, tmp_path):
    result = _setup()

    assert result.exit_code == 0, result.output
    install = Install.from_env()
    tsumugi_part, cover_part = f"{install.tsumugi_dir}.part", f"{install.cover_dir}.part"
    assert fake_installers.calls() == [
        ["git", "clone", "--quiet", tsumugi.TSUMUGI_URL, tsumugi_part],
        ["git", "checkout", "--quiet", "--detach", tsumugi.TSUMUGI_COMMIT],
        ["git", "clone", "--quiet", tsumugi.COVER_URL, cover_part],
        ["git", "checkout", "--quiet", "--detach", tsumugi.COVER_COMMIT],
        ["uv", "sync", "--locked", "--extra", "stem", "--extra", "sheetsage"],
        ["python", "-I", "-c", tsumugi.FETCH_CODE],
    ]  # fmt: skip
    for terms in (tsumugi.TERMS, tsumugi.SHEETSAGE_TERMS):
        assert terms not in result.output
    assert install.missing() == []
    assert install.missing(sheetsage=True) and install.missing(cover=True)


def test_setup_installs_into_a_fresh_home(fake_installers, tmp_path):
    result = _setup("--sheetsage", "--cover")

    assert result.exit_code == 0, result.output
    install = Install.from_env()
    tsumugi_part, cover_part = f"{install.tsumugi_dir}.part", f"{install.cover_dir}.part"
    assert fake_installers.calls() == [
        ["git", "clone", "--quiet", tsumugi.TSUMUGI_URL, tsumugi_part],
        ["git", "checkout", "--quiet", "--detach", tsumugi.TSUMUGI_COMMIT],
        ["git", "clone", "--quiet", tsumugi.COVER_URL, cover_part],
        ["git", "checkout", "--quiet", "--detach", tsumugi.COVER_COMMIT],
        ["uv", "sync", "--locked", "--extra", "stem", "--extra", "sheetsage"],
        ["uv", "venv", "--allow-existing", "--python", "3.12",
         str(install.cover_python.parents[1])],
        ["uv", "pip", "install", "--python", str(install.cover_python),
         *tsumugi.GENERATOR_PACKAGES],
        ["python", "-I", "-c", tsumugi.FETCH_CODE],
        ["python", "-I", "-c", tsumugi.SHEETSAGE_FETCH_CODE],
        ["python", "-I", "-c", tsumugi.SNAPSHOT_CODE, tsumugi.WEIGHTS_REPO,
         tsumugi.WEIGHTS_REVISION, str(tmp_path / "hub")],
    ]  # fmt: skip
    records = fake_installers.records()
    home, here, clone = str(install.home), str(tmp_path), str(install.tsumugi_dir)
    assert [r["cwd"] for r in records] == [
        here, tsumugi_part, here, cover_part, clone, home, home, clone, clone, here,
    ]  # fmt: skip
    fetch, sheetsage, download = records[-3:]
    assert fetch["argv"][0] == sheetsage["argv"][0] == str(install.tsumugi_python)
    assert fetch["env"]["STEM_SPLITTER_CACHE"] == str(install.stem_cache)
    sheetsage_line = "downloading SheetSage2-Refined's weights"
    assert result.output.index(tsumugi.SHEETSAGE_TERMS) < result.output.index(sheetsage_line)
    assert download["argv"][0] == str(install.cover_python)
    weights_line = f"downloading {tsumugi.WEIGHTS_REPO} "
    assert result.output.index(tsumugi.TERMS) < result.output.index(weights_line)
    # The download's stdout, the snapshot it resolved, is captured and echoed.
    assert f"\n{install.weights}\n" in result.output
    assert install.tsumugi_commit.read_text().strip() == tsumugi.TSUMUGI_COMMIT
    assert install.cover_commit.read_text().strip() == tsumugi.COVER_COMMIT
    assert install.missing(sheetsage=True, cover=True) == []


def test_setup_fetches_sheetsage_into_the_hub_cache_it_checks(
    fake_installers, monkeypatch, tmp_path
):
    # Not HF_HUB_CACHE, which the fakes set: setup must name the cache it resolves itself.
    monkeypatch.delenv("HF_HUB_CACHE")
    monkeypatch.setenv("HF_HOME", str(tmp_path / "hf"))

    result = _setup("--sheetsage")

    assert result.exit_code == 0, result.output
    fetch = next(
        r for r in fake_installers.records() if r["argv"][-1] == tsumugi.SHEETSAGE_FETCH_CODE
    )
    assert fetch["env"]["HF_HUB_CACHE"] == str(tmp_path / "hf" / "hub")
    assert Install.from_env().missing(sheetsage=True) == []


def test_setup_shows_sheetsage_terms_only_when_its_weights_download(fake_installers):
    assert _setup("--sheetsage").exit_code == 0
    install = Install.from_env()
    (install.stem_cache / "stem_splitter.pt").unlink()

    result = _setup("--sheetsage")

    assert result.exit_code == 0, result.output
    assert "downloading tsumugi's checkpoints" in result.output
    assert tsumugi.SHEETSAGE_TERMS not in result.output


def test_setup_downloads_into_hf_hub_cache(fake_installers, monkeypatch, tmp_path):
    monkeypatch.setenv("HUGGINGFACE_HUB_CACHE", str(tmp_path / "legacy-hub"))

    result = _setup("--cover")

    assert result.exit_code == 0, result.output
    assert fake_installers.calls()[-1][-1] == str(tmp_path / "hub")


def test_setup_again_only_audits_the_envs(fake_installers):
    assert _setup("--sheetsage", "--cover").exit_code == 0
    before = len(fake_installers.calls())

    result = _setup("--sheetsage", "--cover")

    assert result.exit_code == 0, result.output
    assert [call[:2] for call in fake_installers.calls()[before:]] == [
        ["uv", "sync"],
        ["uv", "pip"],
    ]
    assert tsumugi.TERMS not in result.output
    assert tsumugi.SHEETSAGE_TERMS not in result.output
    install = Install.from_env()
    for line in (
        f"tsumugi: already at {tsumugi.TSUMUGI_COMMIT[:7]}",
        f"tsumugi-piano-cover: already at {tsumugi.COVER_COMMIT[:7]}",
        "tsumugi checkpoints: present",
        f"SheetSage2-Refined: present at {install.sheetsage}",
        f"weights: present at {install.weights}",
    ):
        assert line in result.output.splitlines()


def test_setup_refuses_a_checkpoint_whose_hash_changed(fake_installers, monkeypatch):
    name = "checkpoints/best_velocity_model.pth"
    monkeypatch.setitem(tsumugi.TSUMUGI_CHECKPOINTS, name, "0" * 64)

    result = _setup()

    assert result.exit_code == 1
    found = tsumugi._sha256(Install.from_env().tsumugi_dir / name)
    for text in ("error:", str(Install.from_env().tsumugi_dir / name), "0" * 64, found):
        assert text in result.output
    assert "docs/decisions.md" in result.output
    # Stopped before the cover's weights.
    assert fake_installers.calls()[-1] == ["python", "-I", "-c", tsumugi.FETCH_CODE]


def test_setup_names_a_checkpoint_the_fetch_left_out(fake_installers, monkeypatch):
    monkeypatch.setenv("FAKE_PYTHON_LEAVE_OUT", "stem_splitter.pt")

    result = _setup()

    assert result.exit_code == 1
    assert str(Install.from_env().stem_cache / "stem_splitter.pt") in result.output


def test_setup_refuses_a_clone_at_another_commit(fake_installers):
    install = Install.from_env()
    install.tsumugi_dir.mkdir(parents=True)
    install.tsumugi_commit.write_text("0" * 40 + "\n")

    result = _setup()

    assert result.exit_code == 1
    assert "error:" in result.output
    for text in (str(install.tsumugi_dir), "0" * 40, tsumugi.TSUMUGI_COMMIT):
        assert text in result.output
    assert fake_installers.calls() == []


@pytest.mark.parametrize("tool", ["git", "uv"])
def test_setup_names_a_missing_tool(fake_installers, monkeypatch, tool):
    which = shutil.which
    monkeypatch.setattr(shutil, "which", lambda name: None if name == tool else which(name))

    result = _setup()

    assert result.exit_code == 1
    assert f"error: {tool} not found on PATH" in result.output
    assert fake_installers.calls() == []


def test_setup_stops_at_a_failed_clone_and_clones_again(fake_installers, monkeypatch, capfd):
    monkeypatch.setenv("FAKE_GIT_CLONE_FAILS", "1")
    install = Install.from_env()
    part = install.home / "tsumugi.part"

    result = _setup()

    assert result.exit_code == 1
    name = "git.exe" if os.name == "nt" else "git"
    git = shlex.quote(str(fake_installers.home.parent / "bin" / name))
    assert f"{git} clone failed with exit code 1; see the output above" in result.output
    # Streamed, not captured: git's own message reached the terminal.
    assert "fatal: fake git: clone failed" in capfd.readouterr().err
    assert not install.tsumugi_dir.exists()
    assert not install.tsumugi_commit.exists()
    assert part.is_dir()

    monkeypatch.delenv("FAKE_GIT_CLONE_FAILS")
    result = _setup()

    assert result.exit_code == 0, result.output
    assert install.tsumugi_dir.is_dir()
    assert not part.exists()


def test_setup_names_a_file_the_download_left_out(fake_installers, monkeypatch):
    monkeypatch.setenv("FAKE_PYTHON_LEAVE_OUT", "piano_ar/config.json")

    result = _setup("--cover")

    assert result.exit_code == 1
    assert "error:" in result.output
    assert str(Install.from_env().weights / "piano_ar" / "config.json") in result.output


def _wav(tmp_path: Path) -> Path:
    wav = tmp_path / "song.wav"
    wav.touch()  # the fake worker only checks it is there
    return wav


def test_transcribe_writes_the_midi_and_logs_without_streamed_lines(fake_install, tmp_path):
    install = fake_install.install
    wav, out, log = _wav(tmp_path), tmp_path / "scratch" / "source.mid", tmp_path / "t.log"
    out.parent.mkdir()

    tsumugi.transcribe(install, wav, out, log)

    assert [t.name for t in mido.MidiFile(out).tracks] == [
        "Predicted Tempo Map", "Predicted Chords", "", "piano", "melody", "drums",
    ]  # fmt: skip
    lines = log.read_text(encoding="utf-8").splitlines()
    assert "Loading AMT model on cpu" in lines
    assert not any(line.startswith("@@") for line in lines)
    [record] = fake_install.records()
    assert record["argv"] == [
        str(install.tsumugi_python), "-X", "utf8", "-c", tsumugi.MIT_WORKER_CODE,
        str(install.worker), "--tsumugi-dir", str(install.tsumugi_dir),
        "--audio", str(wav), "--out", str(out), "--work", str(tmp_path / "scratch" / "work"),
    ]  # fmt: skip
    assert record["cwd"] == str(install.tsumugi_dir)
    assert record["env"]["STEM_SPLITTER_CACHE"] == str(install.home / "stem-splitter")
    # Else the log would take a Python child's output in blocks.
    assert record["env"]["PYTHONUNBUFFERED"] == "1"


def test_transcribe_passes_absolute_paths(fake_install, monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    _wav(tmp_path)

    tsumugi.transcribe(fake_install.install, Path("song.wav"), Path("source.mid"), Path("t.log"))

    argv = fake_install.records()[-1]["argv"]
    for flag, path in (
        ("--audio", tmp_path / "song.wav"),
        ("--out", tmp_path / "source.mid"),
        ("--work", tmp_path / "work"),
    ):
        assert argv[argv.index(flag) + 1] == str(path)
    assert (tmp_path / "source.mid").is_file()


def test_transcribe_points_torchcodec_at_homebrew_on_macos(fake_install, monkeypatch, tmp_path):
    monkeypatch.delenv("DYLD_FALLBACK_LIBRARY_PATH", raising=False)
    wav = _wav(tmp_path)

    def seen() -> str | None:
        tsumugi.transcribe(fake_install.install, wav, tmp_path / "source.mid", tmp_path / "t.log")
        return fake_install.records()[-1]["env"]["DYLD_FALLBACK_LIBRARY_PATH"]

    monkeypatch.setattr(sys, "platform", "darwin")
    assert seen() == "/opt/homebrew/lib"
    monkeypatch.setenv("DYLD_FALLBACK_LIBRARY_PATH", "/elsewhere/lib")
    assert seen() == "/elsewhere/lib"
    monkeypatch.delenv("DYLD_FALLBACK_LIBRARY_PATH")
    monkeypatch.setattr(sys, "platform", "linux")
    assert seen() is None


def test_tsumugi_env_puts_a_shared_ffmpeg_first_on_windows(monkeypatch, tmp_path):
    static, shared = tmp_path / "static", tmp_path / "shared"
    for directory in (static, shared):
        directory.mkdir()
        (directory / "ffmpeg.exe").write_text("")
    path = os.pathsep.join(["", str(tmp_path / "absent"), str(static), str(shared)])
    monkeypatch.setenv("PATH", path)
    monkeypatch.setattr(sys, "platform", "win32")

    def seen() -> str:
        return tsumugi._tsumugi_env(Install(tmp_path / "home"))["PATH"]

    assert seen() == path
    (shared / "avcodec-62.dll").write_text("")
    assert seen() == os.pathsep.join([str(shared), path])
    monkeypatch.setattr(sys, "platform", "linux")
    assert seen() == path


def test_transcribe_runs_offline_on_the_checked_snapshot(fake_install, monkeypatch, tmp_path):
    monkeypatch.delenv("HF_HUB_CACHE")
    monkeypatch.setenv("HF_HOME", str(tmp_path / "hf"))
    tsumugi.transcribe(fake_install.install, _wav(tmp_path), tmp_path / "s.mid", tmp_path / "t.log")

    env = fake_install.records()[-1]["env"]
    assert env["HF_HUB_OFFLINE"] == "1"
    assert env["HF_HUB_CACHE"] == str(tmp_path / "hf" / "hub")


def test_missing_names_a_sheetsage_file_when_one_is_absent(fake_install):
    install = fake_install.install
    (install.sheetsage / "heads" / "melody-m4.safetensors").unlink()

    assert install.missing() == []
    [phrase] = install.missing(sheetsage=True)

    assert "SheetSage2-Refined's weights" in phrase and str(install.sheetsage.parents[1]) in phrase


# A worker shaped like Cover Studio's: it imports tsumugi from the clone, after putting it on
# sys.path itself, and calls the transcription with no source of its own.
_STUB_WORKER = """import json, os, sys
sys.path.insert(0, os.getcwd())
from instrument_agnostic_amt.cli import infer_stem
def main():
    print(json.dumps(infer_stem.run_stem_separated_transcription("song.wav", amp=True)))
    print(json.dumps(sys.argv[1:]))
if __name__ == "__main__":
    main()
"""
_STUB_INFER_STEM = """def run_stem_separated_transcription(
        audio, *, amp=False, beat_source="sheetsage2", vocal_melody_source="sheetsage2"):
    return [audio, amp, beat_source, vocal_melody_source]
"""


def test_the_mit_wrapper_makes_the_worker_use_tsumugi_s_own_trackers(tmp_path):
    clone = tmp_path / "clone"
    package = clone / "instrument_agnostic_amt" / "cli"
    package.mkdir(parents=True)
    for init in (package / "__init__.py", package.parent / "__init__.py"):
        init.touch()
    (package / "infer_stem.py").write_text(_STUB_INFER_STEM)
    worker = tmp_path / "worker.py"
    worker.write_text(_STUB_WORKER)

    def run(*argv: str) -> list[str]:
        done = subprocess.run(
            [sys.executable, "-I", *argv, str(worker), "--audio", "x"],
            cwd=clone, capture_output=True, text=True, check=True,
        )  # fmt: skip
        return done.stdout.splitlines()

    wrapped = run("-c", tsumugi.MIT_WORKER_CODE)
    assert json.loads(wrapped[0]) == ["song.wav", True, "tsumugi", "tsumugi"]
    assert json.loads(wrapped[1]) == ["--audio", "x"]
    assert json.loads(run()[0]) == ["song.wav", True, "sheetsage2", "sheetsage2"]


def test_a_failing_worker_names_its_error_and_its_log(fake_install, tmp_path):
    fake_install.log.with_name("fail").touch()
    out, log = tmp_path / "source.mid", tmp_path / "t.log"

    with pytest.raises(
        tsumugi.TsumugiError, match=r"tsumugi transcribe failed \(1\): RuntimeError: boom; log: "
    ) as info:
        tsumugi.transcribe(fake_install.install, _wav(tmp_path), out, log)

    assert str(info.value).endswith(f"; log: {log}")
    assert not out.exists()


def test_transcribe_names_the_midi_it_did_not_write(fake_install, tmp_path):
    fake_install.log.with_name("no-output").touch()
    out, log = tmp_path / "source.mid", tmp_path / "t.log"

    with pytest.raises(tsumugi.TsumugiError) as info:
        tsumugi.transcribe(fake_install.install, _wav(tmp_path), out, log)

    assert str(info.value) == f"tsumugi transcribe wrote no {out}; log: {log}"


def test_transcribe_fails_on_the_workers_stage_warning(fake_install, tmp_path):
    fake_install.log.with_name("warns").touch()
    out, log = tmp_path / "source.mid", tmp_path / "t.log"

    with pytest.raises(tsumugi.TsumugiError) as info:
        tsumugi.transcribe(fake_install.install, _wav(tmp_path), out, log)

    assert str(info.value) == (
        "tsumugi transcribe: a stage failed: "
        f"Warning: Velocity prediction skipped due to error: boom; log: {log}"
    )


@pytest.mark.parametrize(
    ("output", "reason"),
    [
        # The last of a chained traceback's error lines, not the first.
        ("KeyError: 'a'\nloading\nValueError: bad input\nexiting\n\n", "ValueError: bad input"),
        ("loading\n" + "x" * 300 + "\n\n", "x" * 200),
    ],
)
def test_a_failed_run_quotes_the_error_else_the_last_line(tmp_path, output, reason):
    # On stderr, which the log takes too, as a traceback goes.
    code = f"import sys; sys.stderr.write({output!r}); sys.exit(3)"
    log = tmp_path / "step.log"

    with pytest.raises(tsumugi.TsumugiError) as info:
        tsumugi._run("tool", "step", [sys.executable, "-c", code], log, tmp_path, os.environ)

    assert str(info.value) == f"tool step failed (3): {reason}; log: {log}"
    assert log.read_text(encoding="utf-8") == output


def test_generate_returns_the_cover(fake_install, monkeypatch, tmp_path):
    install = fake_install.install
    monkeypatch.chdir(tmp_path)

    cover = tsumugi.generate(install, Path("source.mid"), Path("cover"), Path("g.log"))

    assert cover == tmp_path / "cover" / "source_ch0_0.mid"
    assert [t.name for t in mido.MidiFile(cover).tracks] == ["Piano"]
    assert (tmp_path / "g.log").read_text(encoding="utf-8") == f"{cover}: 1 note\n"
    [record] = fake_install.records()
    assert record["argv"] == [
        str(install.cover_python), "-m", "piano_cover.generate",
        "--checkpoint", str(install.weights),
        "--source", str(tmp_path / "source.mid"), "--seed", "0",
        "--out-dir", str(tmp_path / "cover"),
    ]  # fmt: skip
    assert record["cwd"] == str(install.cover_dir)
    assert record["env"]["STEM_SPLITTER_CACHE"] is None


def test_generate_names_the_cover_it_did_not_write(fake_install, tmp_path):
    fake_install.install.cover_python.write_text("print('no cover')\n")
    expected = tmp_path / "cover" / "source_ch0_0.mid"

    with pytest.raises(tsumugi.TsumugiError, match=re.escape(f"wrote no {expected}")):
        tsumugi.generate(
            fake_install.install, tmp_path / "source.mid", tmp_path / "cover", tmp_path / "g.log"
        )


def test_generate_names_an_interpreter_it_cannot_run(fake_install, tmp_path):
    python = fake_install.install.cover_python
    python.unlink()

    with pytest.raises(tsumugi.TsumugiError, match=re.escape(f"cannot run {python}: ")):
        tsumugi.generate(
            fake_install.install, tmp_path / "source.mid", tmp_path / "cover", tmp_path / "g.log"
        )


def _stereo_wav(tmp_path: Path) -> Path:
    wav = tmp_path / "song.wav"
    soundfile.write(wav, np.zeros((4410, 2), np.float32), 44100)
    return wav


def test_measure_separates_then_measures_into_one_log(fake_install, monkeypatch, tmp_path):
    install = fake_install.install
    monkeypatch.setattr(sys, "platform", "darwin")
    monkeypatch.chdir(tmp_path)
    _stereo_wav(tmp_path)
    (tmp_path / "scratch").mkdir()

    tsumugi.measure(install, Path("song.wav"), Path("scratch/stems.npz"), Path("stems.log"))

    out, work = tmp_path / "scratch" / "stems.npz", tmp_path / "scratch" / "stems"
    assert stems.load(out).stems == ("guitar", "other", "piano", "vocals")
    splitter, worker = fake_install.records()
    assert splitter["argv"] == [
        str(install.tsumugi_python), "-X", "utf8", "-m", "stem_splitter.cli",
        str(tmp_path / "song.wav"), "--out-dir", str(work), "--batch-size", "1",
    ]  # fmt: skip
    assert worker["argv"] == [
        str(install.tsumugi_python), "-X", "utf8", str(tsumugi.STEM_WORKER),
        "--stems", str(work / "song"), "--out", str(out),
    ]  # fmt: skip
    for record in (splitter, worker):
        assert record["cwd"] == str(install.tsumugi_dir)
        assert record["env"] == {
            "PYTHONUNBUFFERED": "1",
            "STEM_SPLITTER_CACHE": str(install.stem_cache),
            "HF_HUB_CACHE": str(tmp_path / "hub"),
            "HF_HUB_OFFLINE": "1",
            "DYLD_FALLBACK_LIBRARY_PATH": "/opt/homebrew/lib",
        }
    stem_names = ("bass", "drums", "other", "vocals", "guitar", "piano")
    assert (tmp_path / "stems.log").read_text(encoding="utf-8").splitlines() == [
        *(f"{stem}: {work / 'song' / f'song_{stem}.wav'}" for stem in stem_names),
        f"{out}: {FAKE_TABLE_FRAMES} frames",
    ]


def test_a_failing_splitter_names_its_error_and_its_log(fake_install, tmp_path):
    fake_install.log.with_name("stems-fail").touch()
    out, log = tmp_path / "stems.npz", tmp_path / "stems.log"

    with pytest.raises(tsumugi.TsumugiError) as info:
        tsumugi.measure(fake_install.install, _stereo_wav(tmp_path), out, log)

    assert str(info.value) == f"stem-splitter separate failed (1): [ERROR] boom; log: {log}"
    assert len(fake_install.records()) == 1  # the worker never ran
    assert not out.exists()


def test_measure_names_a_stem_the_splitter_did_not_write(fake_install, tmp_path):
    fake_install.install.tsumugi_python.write_text("print('separated')\n")
    log = tmp_path / "stems.log"

    with pytest.raises(tsumugi.TsumugiError) as info:
        tsumugi.measure(fake_install.install, _stereo_wav(tmp_path), tmp_path / "stems.npz", log)

    expected = tmp_path / "stems" / "song" / "song_guitar.wav"
    assert str(info.value) == f"stem-splitter separate wrote no {expected}; log: {log}"


def test_measure_names_the_table_the_worker_did_not_write(fake_install, tmp_path):
    fake_install.log.with_name("no-table").touch()
    out, log = tmp_path / "stems.npz", tmp_path / "stems.log"

    with pytest.raises(tsumugi.TsumugiError) as info:
        tsumugi.measure(fake_install.install, _stereo_wav(tmp_path), out, log)

    assert str(info.value) == f"stem worker measure wrote no {out}; log: {log}"
    assert len(fake_install.records()) == 2  # the splitter, then the worker


def test_the_stem_worker_is_in_the_package():
    assert tsumugi.STEM_WORKER.is_file()


def test_an_interrupted_transcribe_stops_the_worker(
    fake_install, interrupt_after_started, tmp_path
):
    fake_install.log.with_name("hang").touch()
    log = tmp_path / "t.log"

    with pytest.raises(KeyboardInterrupt):
        tsumugi.transcribe(fake_install.install, _wav(tmp_path), tmp_path / "source.mid", log)

    [proc] = interrupt_after_started
    # Popen.terminate() uses TerminateProcess with exit code 1 on Windows.
    assert proc.returncode == (1 if os.name == "nt" else -signal.SIGTERM)
    assert log.read_text(encoding="utf-8").splitlines() == ["started"]
