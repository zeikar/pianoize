import hashlib
import json
import os
import shutil
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

import mido
import numpy as np
import pytest
import soundfile

from pianoize import arrange, arrangement, bars, tsumugi
from pianoize.arrange import TRACKS

# Typer colours its errors under GITHUB_ACTIONS or FORCE_COLOR, and wraps them in a box, at a point
# that moves with the length of a path in one; either splits the text the tests look for. It reads
# these when it first prints one, which no import above does.
os.environ["_TYPER_FORCE_DISABLE_TERMINAL"] = "1"
os.environ["TERMINAL_WIDTH"] = "1000"

SAMPLE_RATE = 44100


@pytest.fixture
def tick_midi() -> Callable[..., mido.MidiFile]:
    """A one-track MIDI from (on_tick, off_tick, pitch, velocity) tuples, a list of (tick, bpm)
    tempo changes (120 bpm from tick 0 when empty) and extra (tick, message) pairs, any mido
    message, which sort before a note on the same tick."""

    def build(
        notes: list[tuple[int, int, int, int]],
        tempos: list[tuple[int, float]] | None = None,
        meta: list[tuple[int, mido.Message | mido.MetaMessage]] | None = None,
        ticks_per_beat: int = 480,
    ) -> mido.MidiFile:
        events = [(tick, 1, mido.MetaMessage("set_tempo", tempo=mido.bpm2tempo(bpm)))
                  for tick, bpm in tempos or []]  # fmt: skip
        events += [(tick, 0, message) for tick, message in meta or []]
        for on, off, pitch, velocity in notes:
            events.append((on, 3, mido.Message("note_on", note=pitch, velocity=velocity)))
            events.append((off, 2, mido.Message("note_off", note=pitch)))
        track = mido.MidiTrack()
        now = 0
        for tick, _, message in sorted(events, key=lambda e: e[:2]):
            track.append(message.copy(time=tick - now))
            now = tick
        midi = mido.MidiFile(ticks_per_beat=ticks_per_beat)
        midi.tracks.append(track)
        return midi

    return build


@pytest.fixture
def hands_midi(tick_midi) -> Callable[..., mido.MidiFile]:
    """A type 1 MIDI as build-arrangement writes it: a Right Hand track on channel 0 with the
    tempos, then a Left Hand track on channel 1, each from (on_tick, off_tick, pitch, velocity)
    tuples."""

    def build(
        right: list[tuple[int, int, int, int]],
        left: list[tuple[int, int, int, int]],
        tempos: list[tuple[int, float]] | None = None,
        ticks_per_beat: int = 480,
    ) -> mido.MidiFile:
        def named(hand: str) -> mido.MetaMessage:
            return mido.MetaMessage("track_name", name=TRACKS[hand][0])

        first = tick_midi(right, tempos, [(0, named("RH"))], ticks_per_beat).tracks[0]
        second = tick_midi(left, None, [(0, named("LH"))], ticks_per_beat).tracks[0]
        midi = mido.MidiFile(type=1, ticks_per_beat=ticks_per_beat)
        midi.tracks.append(first)
        # tick_midi writes channel 0 only.
        midi.tracks.append(
            mido.MidiTrack(m if m.is_meta else m.copy(channel=TRACKS["LH"][1]) for m in second)
        )
        return midi

    return build


@pytest.fixture
def write_score(tmp_path: Path) -> Callable[..., Path]:
    """Writes `format 1` and the lines given to score.txt and returns its path."""

    def write(*lines: str) -> Path:
        path = tmp_path / "score.txt"
        path.write_text("\n".join(["format 1", *lines]) + "\n", encoding="utf-8")
        return path

    return write


@pytest.fixture
def made(tick_midi):
    """A score of these lines, and the MIDI build-arrangement makes of it."""

    def make(*lines, tempos=None, meta=None, ticks_per_beat=480):
        cover = tick_midi([], tempos, meta, ticks_per_beat)
        meter = bars.meter(cover)
        score = arrangement.parse("\n".join(["format 1", *lines]), meter.sixteenths_per_bar)
        return score, arrange.build(score, cover)

    return make


@pytest.fixture
def synth() -> np.ndarray:
    """One second of a 440 Hz sine at amplitude 0.5: a clip with a known, nonzero peak."""
    t = np.arange(SAMPLE_RATE) / SAMPLE_RATE
    return (0.5 * np.sin(2 * np.pi * 440 * t)).astype(np.float32)


def write_stem_table(
    path: Path,
    frames: int,
    levels: dict[str, np.ndarray] | None = None,
    pitch: np.ndarray | None = None,
    level: np.ndarray | None = None,
    centre: tuple[np.ndarray, np.ndarray] | None = None,
) -> Path:
    """Writes a stem table of `frames` frames to `path` as prepare's worker does and returns the
    path: `levels` maps a levels stem to its 72 semitone rows from C2 by frames, `pitch` is the
    vocals' fractional MIDI pitch per frame, NaN where unvoiced, and `level` their level per frame.
    `centre` is the same pair for guitar-centre; without it the table is one from before it.
    Levels are in dB, scaled to the table's bytes; a stem left out is at the scale's floor, and
    the vocals unvoiced."""

    def scaled(decibels, shape: tuple[int, ...]) -> np.ndarray:
        """dB as the table's bytes, the half-dB steps under 0 dB, broadcast to `shape`."""
        steps = np.clip(np.round(255 + 2 * np.asarray(decibels)), 0, 255)
        return np.broadcast_to(steps, shape).astype(np.uint8)

    floor = -127.5
    levels = levels or {}
    unvoiced = np.float32(np.nan)
    np.savez_compressed(
        path,
        version=1,
        frame_seconds=512 / SAMPLE_RATE,
        low_pitch=36,
        **{
            stem: scaled(levels.get(stem, floor), (72, frames))
            for stem in ("guitar", "other", "piano")
        },
        vocals_pitch=np.asarray(unvoiced if pitch is None else pitch, np.float32)
        + np.zeros(frames, np.float32),
        vocals_low=45,
        vocals_high=84,
        vocals_level=scaled(floor if level is None else level, (frames,)),
        **(
            {}
            if centre is None
            else {
                "guitar_centre_pitch": np.asarray(centre[0], np.float32),
                "guitar_centre_level": scaled(centre[1], (frames,)),
            }
        ),
    )
    return path


@pytest.fixture
def stem_table(tmp_path: Path) -> Callable[..., Path]:
    """write_stem_table to tmp_path/stems.npz."""

    def write(frames: int, levels=None, pitch=None, level=None, centre=None) -> Path:
        return write_stem_table(tmp_path / "stems.npz", frames, levels, pitch, level, centre)

    return write


class FakeFluidSynth:
    def __init__(self) -> None:
        self.calls: list[dict] = []
        self.fail: str | None = None  # stderr to fail with
        self.clip = np.zeros(0, dtype=np.float32)


@pytest.fixture
def fake_fluidsynth(monkeypatch, synth) -> FakeFluidSynth:
    """Stands in for the fluidsynth binary: checks the argv shape, records the call and writes
    `fake.clip` (the `synth` tone by default) to the -F path."""
    fake = FakeFluidSynth()
    fake.clip = synth
    monkeypatch.setattr(shutil, "which", lambda name: f"/fake/bin/{name}")
    real_run = subprocess.run

    def run(argv, **kwargs):
        if argv[0] != "/fake/bin/fluidsynth":  # e.g. a fake ffmpeg in the same test
            return real_run(argv, **kwargs)
        assert kwargs.get("check") is True
        assert argv[1:7] == ["-ni", "-q", "-R", "0", "-C", "0"]
        assert argv[7] == "-g"
        assert argv[9:13] == ["-r", "44100", "-T", "wav"]
        assert argv[13] == "-F"
        wav, soundfont, mid = argv[14:]
        assert Path(mid).exists()
        fake.calls.append(
            {
                "gain": float(argv[8]),
                "wav": Path(wav),
                "soundfont": Path(soundfont),
                "mid": Path(mid),
            }
        )
        soundfile.write(wav, fake.clip, SAMPLE_RATE)
        if fake.fail is not None:  # after the write: a failed run can leave a partial file
            raise subprocess.CalledProcessError(1, argv, stderr=fake.fail)
        return subprocess.CompletedProcess(argv, 0)

    monkeypatch.setattr(subprocess, "run", run)
    return fake


# The fake programs' shared start: append the call to the log, as a JSON line, so calls from
# every fake stay in one order. `env` holds the variables the model runs set.
_LOG_CALL = """import json, os, shutil, sys
from pathlib import Path
with open({log!r}, "a") as f:
    names = ("PYTHONUNBUFFERED", "STEM_SPLITTER_CACHE", "DYLD_FALLBACK_LIBRARY_PATH",
             "HF_HUB_CACHE", "HF_HUB_OFFLINE")
    env = {{name: os.environ.get(name) for name in names}}
    f.write(json.dumps({{"argv": sys.argv, "cwd": os.getcwd(), "env": env}}) + "\\n")
args = sys.argv[1:]
"""


FAKE_CHECKPOINT = "checkpoint"
FAKE_TABLE_FRAMES = 100


class FakePython:
    def __init__(self, path: Path, log: Path) -> None:
        self.path = path
        self.log = log

    def records(self) -> list[dict]:
        """Every fake program's calls in order, each its raw argv, its cwd and its env."""
        if not self.log.exists():
            return []
        return [json.loads(line) for line in self.log.read_text().splitlines()]

    def calls(self) -> list[list[str]]:
        """Every fake program's argv in order, the program named by its file name."""
        return [
            [Path(argv[0]).name.removesuffix(".exe"), *argv[1:]]
            for argv in (r["argv"] for r in self.records())
        ]


@pytest.fixture
def fake_scripts(tmp_path, monkeypatch):
    # Run the generated scripts with the test interpreter, including on Windows where
    # CreateProcess cannot execute a shebang. Never dispatch an unexpected real tool.
    popen = subprocess.Popen

    def run_script(argv, *args, **kwargs):
        script = Path(argv[0])
        if not script.is_absolute() or not script.resolve().is_relative_to(tmp_path.resolve()):
            raise AssertionError(f"refusing to launch {script}")
        if not script.exists():  # Exercise CreateProcess/exec's missing-file error.
            return popen(argv, *args, **kwargs)
        return popen([sys.executable, "-I", *argv], *args, **kwargs)

    monkeypatch.setattr(subprocess, "Popen", run_script)


@pytest.fixture
def fake_python(tmp_path, monkeypatch, fake_scripts) -> FakePython:
    """An interpreter script that logs its calls. As `-c CODE REPO REVISION CACHE` it stands in
    for setup's snapshot download: it writes the weights files into CACHE's snapshot of REPO at
    REVISION, leaving out $FAKE_PYTHON_LEAVE_OUT, and prints the snapshot. HF_HUB_CACHE is set to
    tmp_path/hub. As `-c FETCH_CODE` alone it stands in for setup's checkpoint fetch: it writes
    FAKE_CHECKPOINT to each of tsumugi's checkpoints, relative to its cwd and to
    $STEM_SPLITTER_CACHE, leaving out the one whose file name is $FAKE_PYTHON_LEAVE_OUT; as
    another `-c CODE` alone, for SheetSage2-Refined's, it writes its files into the snapshot of
    the pinned revision under $HF_HUB_CACHE, with `refs/main` naming it.

    Given the cover worker, it prints a "Loading" line, SheetSage2-Refined's line unless run
    through `-c` (pianoize's wrapper for tsumugi's own trackers) without a file `sheetsage-anyway`
    beside the calls log, two `@@` lines and writes a MIDI
    shaped like tsumugi's transcription to --out; with a file `fail` beside the calls log it
    prints "RuntimeError: boom" and exits 1 instead, with a file `hang` there it first prints
    "started" and sleeps 10 s, with a file `warns` there it prints tsumugi's
    velocity-failure warning and still writes the MIDI, with a file `no-output`
    there it exits 0 without writing it, with a file `transcription.mid` there it copies that
    file to --out instead, and with a file
    `no-melody` there it leaves out the melody track.
    As `-m piano_cover.generate` it checks the checkpoint holds the cover model and writes a
    one-track cover to OUT_DIR/SOURCE_STEM_ch0_0.mid.
    As `-m stem_splitter.cli WAV --out-dir DIR` it checks WAV has two channels and writes the six
    stems, a hundredth of a second each, to DIR/NAME/NAME_STEM.wav, printing a line for each; with
    a file `stems-fail` beside the calls log it prints `[ERROR] boom` and exits 1 instead. Given
    the stem worker, it checks the four stems it reads are in --stems and copies a table of
    FAKE_TABLE_FRAMES frames, written with write_stem_table, to --out; with a file `no-table`
    beside the calls log it exits 0 without writing it."""
    monkeypatch.setenv("HF_HUB_CACHE", str(tmp_path / "hub"))
    log = tmp_path / "calls.jsonl"
    table = write_stem_table(tmp_path / "fake-stems.npz", FAKE_TABLE_FRAMES)
    script = tmp_path / "fake-python"
    script.write_text(
        f"#!{sys.executable}\n"
        + _LOG_CALL.format(log=str(log))
        + f"""import time
import mido

here = Path({str(log)!r}).parent


def option(name):
    return args[args.index(name) + 1]


def track(name, *messages):
    return mido.MidiTrack([mido.MetaMessage("track_name", name=name), *messages])


def notes(channel, pitch):
    return [
        mido.Message("note_on", channel=channel, note=pitch, velocity=80),
        mido.Message("note_off", channel=channel, note=pitch, time=480),
    ]


rest = args[args.index("-c") + 2:] if "-c" in args else []
if len(rest) == 3:
    repo, revision, cache = rest
    snapshot = Path(cache) / ("models--" + repo.replace("/", "--")) / "snapshots" / revision
    for name in {tsumugi.WEIGHTS_FILES!r}:
        if name != os.environ.get("FAKE_PYTHON_LEAVE_OUT"):
            (snapshot / name).parent.mkdir(parents=True, exist_ok=True)
            (snapshot / name).write_text("weights")
    print(snapshot)
elif "-c" in args and not rest and args[args.index("-c") + 1] == {tsumugi.FETCH_CODE!r}:
    # As tsumugi's fetchers do: relative to the cwd, the stem splitter's under its cache.
    stem_cache = Path(os.environ["STEM_SPLITTER_CACHE"])
    paths = [Path(name) for name in {list(tsumugi.TSUMUGI_CHECKPOINTS)!r}]
    paths += [stem_cache / name for name in {list(tsumugi.STEM_SPLITTER_CHECKPOINTS)!r}]
    for path in paths:
        if path.name != os.environ.get("FAKE_PYTHON_LEAVE_OUT"):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text({FAKE_CHECKPOINT!r})
elif "-c" in args and not rest:
    # SheetSage2-Refined's into the hub cache, as huggingface_hub lays out a snapshot of `main`.
    paths = []
    repo = {"models--" + tsumugi.SHEETSAGE_REPO.replace("/", "--")!r}
    repo = Path(os.environ["HF_HUB_CACHE"]) / repo
    (repo / "refs").mkdir(parents=True, exist_ok=True)
    (repo / "refs" / "main").write_text({tsumugi.SHEETSAGE_REVISION!r})
    snapshot = repo / "snapshots" / {tsumugi.SHEETSAGE_REVISION!r}
    paths += [snapshot / name for name in {list(tsumugi.SHEETSAGE_CHECKPOINTS)!r}]
    for path in paths:
        if path.name != os.environ.get("FAKE_PYTHON_LEAVE_OUT"):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text({FAKE_CHECKPOINT!r})
elif any(Path(arg).name == "tsumugi_worker.py" for arg in args):
    assert Path(option("--audio")).exists(), args
    if (here / "hang").exists():
        # Flushed, so the line arrives while it sleeps whatever the buffering.
        print("started", flush=True)
        time.sleep(10)
    print("Loading AMT model on cpu")
    # As tsumugi prints it, unless run through pianoize's wrapper for its own trackers.
    if "-c" not in args or (here / "sheetsage-anyway").exists():
        print("Predicting vocal melody and beats with SheetSage2-Refined...")
    print("@@progress {{}}")
    print("@@notes {{}}")
    if (here / "fail").exists():
        print("RuntimeError: boom")
        sys.exit(1)
    if (here / "no-output").exists():
        sys.exit(0)
    if (here / "warns").exists():
        print("Warning: Velocity prediction skipped due to error: boom")
    if (here / "transcription.mid").exists():
        shutil.copyfile(here / "transcription.mid", option("--out"))
        sys.exit(0)
    midi = mido.MidiFile(type=1)
    midi.tracks += [
        track(
            "Predicted Tempo Map",
            mido.MetaMessage("set_tempo", tempo=500000),
            mido.MetaMessage("time_signature"),
        ),
        track("Predicted Chords", mido.MetaMessage("marker", text="C")),
        mido.MidiTrack(),
        track("piano", *notes(0, 60)),
        track("melody", *notes(1, 72)),
        track("drums", *notes(9, 36)),
    ]
    if (here / "no-melody").exists():
        midi.tracks = [t for t in midi.tracks if t.name != "melody"]
    midi.save(option("--out"))
elif args[:2] == ["-m", "piano_cover.generate"]:
    assert (Path(option("--checkpoint")) / "piano_cover" / "model.safetensors").exists(), args
    cover = Path(option("--out-dir")) / (Path(option("--source")).stem + "_ch0_0.mid")
    cover.parent.mkdir(parents=True, exist_ok=True)
    midi = mido.MidiFile(type=1)
    midi.tracks.append(track("Piano", mido.MetaMessage("set_tempo", tempo=500000), *notes(0, 60)))
    midi.save(cover)
    print(f"{{cover}}: 1 note")
elif "stem_splitter.cli" in args:
    import numpy as np
    import soundfile
    wav = Path(args[args.index("stem_splitter.cli") + 1])
    assert wav.is_file() and soundfile.info(wav).channels == 2, args
    if (here / "stems-fail").exists():
        print("[ERROR] boom", file=sys.stderr)
        sys.exit(1)
    for stem in ("bass", "drums", "other", "vocals", "guitar", "piano"):
        path = Path(option("--out-dir")) / wav.stem / f"{{wav.stem}}_{{stem}}.wav"
        path.parent.mkdir(parents=True, exist_ok=True)
        soundfile.write(path, np.zeros((441, 2), np.float32), 44100)
        print(f"{{stem}}: {{path}}")
elif any(Path(arg).name == "stem_worker.py" for arg in args):
    stems = Path(option("--stems"))
    for stem in ("guitar", "other", "piano", "vocals"):
        assert (stems / f"{{stems.name}}_{{stem}}.wav").is_file(), (stem, args)
    if (here / "no-table").exists():
        sys.exit(0)
    shutil.copyfile({str(table)!r}, option("--out"))
    print(f"{{option('--out')}}: {FAKE_TABLE_FRAMES} frames")
else:
    sys.exit(f"fake python: unexpected arguments {{args}}")
""",
        encoding="utf-8",
    )
    script.chmod(0o755)
    return FakePython(script, log)


@pytest.fixture
def interrupt_after_started(monkeypatch) -> list[subprocess.Popen]:
    """Wraps subprocess.Popen so that reading a child's stdout raises KeyboardInterrupt right
    after its "started" line: the interrupt lands where a Ctrl-C does, in the copy loop with the
    child running, and no timing is assumed. Returns the processes started, in order."""
    real_popen = subprocess.Popen
    started = []

    def popen(*args, **kwargs):
        proc = real_popen(*args, **kwargs)
        pipe = proc.stdout

        def lines():
            with pipe:
                for line in pipe:
                    yield line
                    if line == "started\n":
                        raise KeyboardInterrupt

        proc.stdout = lines()
        started.append(proc)
        return proc

    monkeypatch.setattr(subprocess, "Popen", popen)
    return started


class FakeInstallers(FakePython):
    def __init__(self, python: FakePython, home: Path) -> None:
        super().__init__(python.path, python.log)
        self.home = home


@pytest.fixture
def fake_installers(tmp_path, monkeypatch, fake_python) -> FakeInstallers:
    """`git` and `uv` scripts on an isolated PATH that log their calls with the fake interpreter's,
    PIANOIZE_HOME set to tmp_path/home and the test run from tmp_path. `git clone URL DIR` makes
    DIR, with the cover worker when URL is the cover's, then fails if $FAKE_GIT_CLONE_FAILS is
    set; `git checkout` only logs. `uv sync` and `uv venv DIR` put the fake interpreter where the
    env's python goes; `uv pip install` only logs. The checkpoints' recorded SHA-256s are those
    of the files the fake fetch writes."""
    # A fake handed the wrong cwd then writes into tmp_path, never into the repo's .venv.
    monkeypatch.chdir(tmp_path)
    fake_sha = hashlib.sha256(FAKE_CHECKPOINT.encode()).hexdigest()
    for name in ("TSUMUGI_CHECKPOINTS", "STEM_SPLITTER_CHECKPOINTS", "SHEETSAGE_CHECKPOINTS"):
        monkeypatch.setattr(tsumugi, name, dict.fromkeys(getattr(tsumugi, name), fake_sha))
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir(exist_ok=True)
    log_call = _LOG_CALL.format(log=str(fake_python.log))
    git = f"""
if args[0] == "clone":
    url, directory = args[-2:]
    Path(directory).mkdir()
    if url == {tsumugi.COVER_URL!r}:
        worker = Path(directory) / "cover_studio" / "tsumugi_worker.py"
        worker.parent.mkdir()
        worker.write_text("")
    if os.environ.get("FAKE_GIT_CLONE_FAILS"):
        sys.exit("fatal: fake git: clone failed")
elif args[0] != "checkout":
    sys.exit(f"fake git: unexpected arguments {{args}}")
"""
    interpreter = "Scripts/python.exe" if os.name == "nt" else "bin/python"
    uv = f"""
# Real uv's project commands, such as `uv sync`, warn about a VIRTUAL_ENV that is not the
# project's env; setup drops it, and this checks it does.
if "VIRTUAL_ENV" in os.environ:
    sys.exit("fake uv: VIRTUAL_ENV is set")
if args[0] == "sync":
    python = Path.cwd() / ".venv" / {interpreter!r}
elif args[0] == "venv":
    python = Path(args[-1]) / {interpreter!r}
elif args[:2] == ["pip", "install"]:
    python = None
else:
    sys.exit(f"fake uv: unexpected arguments {{args}}")
if python is not None:
    python.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy({str(fake_python.path)!r}, python)
"""
    for name, body in (("git", git), ("uv", uv)):
        script = bin_dir / (name + ".exe" if os.name == "nt" else name)
        script.write_text(f"#!{sys.executable}\n" + log_call + body, encoding="utf-8")
        script.chmod(0o755)
    monkeypatch.setenv("PATH", str(bin_dir))
    if os.name == "nt":
        monkeypatch.setenv("PATHEXT", ".exe")
    monkeypatch.setenv("PIANOIZE_HOME", str(tmp_path / "home"))
    # As `uv run pianoize` leaves it: pianoize's own venv.
    monkeypatch.setenv("VIRTUAL_ENV", str(tmp_path / "pianoize-venv"))
    return FakeInstallers(fake_python, tmp_path / "home")


class FakeInstall(FakePython):
    def __init__(self, python: FakePython, install: tsumugi.Install) -> None:
        super().__init__(python.path, python.log)
        self.install = install


@pytest.fixture
def fake_install(tmp_path, monkeypatch, fake_python) -> FakeInstall:
    """A complete pianoize home in tmp_path/home, PIANOIZE_HOME set to it: the commit files at
    the pins, the fake interpreter as both envs' python, an empty cover worker, tsumugi's
    checkpoints and the weights in the fake hub."""
    monkeypatch.setenv("PIANOIZE_HOME", str(tmp_path / "home"))
    install = tsumugi.Install.from_env()
    install.home.mkdir()
    install.tsumugi_commit.write_text(tsumugi.TSUMUGI_COMMIT + "\n")
    install.cover_commit.write_text(tsumugi.COVER_COMMIT + "\n")
    for python in (install.tsumugi_python, install.cover_python):
        python.parent.mkdir(parents=True)
        shutil.copy(fake_python.path, python)
    install.worker.parent.mkdir(parents=True)
    install.worker.write_text("")
    for path in [*install.checkpoints, *install.sheetsage_checkpoints]:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(FAKE_CHECKPOINT)
    (install.sheetsage.parents[1] / "refs").mkdir()
    (install.sheetsage.parents[1] / "refs" / "main").write_text(tsumugi.SHEETSAGE_REVISION)
    for name in tsumugi.WEIGHTS_FILES:
        (install.weights / name).parent.mkdir(parents=True, exist_ok=True)
        (install.weights / name).write_text("weights")
    assert install.missing(sheetsage=True, cover=True) == []
    return FakeInstall(fake_python, install)
