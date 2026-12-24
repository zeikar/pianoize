"""Where the tsumugi tools live, which versions pianoize pins, what is missing, the setup that
installs them, and the transcription, the stem measuring and the generation that run them."""

import hashlib
import os
import re
import shlex
import shutil
import subprocess
import sys
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path

from .stems import LEVEL_STEMS, PITCH_STEM

HOME_ENV = "PIANOIZE_HOME"

# Measures the separated stems into the stem table, run by tsumugi's interpreter.
STEM_WORKER = Path(__file__).parent / "workers" / "stem_worker.py"

# The pins and the weights' license are the rows for tsumugi and tsumugi-piano-cover in
# docs/decisions.md; change them together.
TSUMUGI_URL = "https://github.com/anime-song/tsumugi"
TSUMUGI_COMMIT = "f97690a37ee22d6bad0074bd0723cf6587758002"
COVER_URL = "https://github.com/anime-song/tsumugi-piano-cover"
COVER_COMMIT = "36f50c1d76ac36b11c7c9de701d231649ba17680"
WEIGHTS_REPO = "anime-song/tsumugi-piano-cover"
WEIGHTS_REVISION = "12c81996ec0c7c5cb77d9d8c0a2a25234a7620fe"
WEIGHTS_FILES = (
    "piano_cover/model.safetensors",
    "piano_cover/config.json",
    "piano_ar/model.safetensors",
    "piano_ar/config.json",
    "README.md",
)

# tsumugi's own checkpoints and their SHA-256s, as docs/decisions.md records them: tsumugi's code
# fetches them from each Hugging Face repo's `main`, unpinned, so setup checks what it got. Paths
# are relative to the clone, the stem splitter's to $STEM_SPLITTER_CACHE.
TSUMUGI_CHECKPOINTS = {
    "beat_chord_checkpoints/best_beat_chord_key.pth": (
        "7a7e138d65bc574dfaa76a8c9a80b59ce867ce9b7fbba0fb4959728a1bdad105"
    ),
    "checkpoints/best_instrument_refinement.pth": (
        "75b2846c492fbb7e6e36336c4eb0fa6ac48a9ec8f6de1c6a85f1c57b8e9639b9"
    ),
    "checkpoints/best_model_bass_v2.pth": (
        "807eedb409c77a710357d57c9e47d17821c4518db3b09c78d8dabd205a2b604a"
    ),
    "checkpoints/best_model_drums_v1_5.pth": (
        "65138ad1dd919f33fb0ce56e54c0c23c87deaad6511132d69137cf4901ee9319"
    ),
    "checkpoints/best_model_guitar_v1_5.pth": (
        "59c8335517d1faf7d735fef29e061181d87b96385f2e9a08332791e2b64affd4"
    ),
    "checkpoints/best_model_other_v1_5.pth": (
        "e836d5b30a29ad2301726aedb9ae348db927fbb4813359cdfb2e304ba3084501"
    ),
    "checkpoints/best_model_vocal_harmony_v1_5.pth": (
        "9f068d21313039810c82ede5f01e30bf8bc25fe2ba42f2cad16f57a2095b5e97"
    ),
    "checkpoints/best_model.pth": (
        "ef752daf323314b9c36d8f7a41089661734627d3437aefbee211e7d130c3c80d"
    ),
    "checkpoints/best_velocity_model.pth": (
        "df8b0877c8b71cb5c3c224d69d386d67520417ecbc03728f02a2951abc4d2ae1"
    ),
}
STEM_SPLITTER_CHECKPOINTS = {
    "stem_splitter.pt": "46e65bdd7cc404580b63676cfbb15049dc31aa4cb69e7cb7f3ddd6d414cfd8d7",
}
# SheetSage2-Refined, which tsumugi runs for the beats and the vocal melody: the files of its
# Hugging Face repo that its beat and melody loaders fetch, from `main`, into the hub cache. They
# ask for no revision, and offline the hub resolves `main` through the cache's refs/main, so the
# install holds while that names the pinned revision. Paths are relative to its snapshot.
SHEETSAGE_REPO = "anime-song/SheetSage2-Refined"
SHEETSAGE_REVISION = "5e9c494941b8c0bb322d9f17f365a6f886d5e562"
SHEETSAGE_CHECKPOINTS = {
    "config.json": "4673b3055583e03d400a62247bddf31d550ebfc6816da548b7269d95cf12a082",
    "sheetsage2/model.safetensors": (
        "68ea331558421117c5cdffe7f26c80ed1296fca3780508b7262810915e90ff26"
    ),
    "heads/beat-v7u.safetensors": (
        "52e60b821924a3100ffd523c12d5851dd445f1f92356da4ed6c969daf5f3ab07"
    ),
    "heads/melody-m4.safetensors": (
        "0e5ddc07e8322a23667db266d35527a86ff28210d553503fe8cbcc71a9fa65ef"
    ),
}

# Only what piano_cover.generate imports; the repo's requirements.txt pins a torch with no macOS
# wheel.
GENERATOR_PACKAGES = ("torch==2.13.0", "numpy", "symusic", "safetensors", "huggingface_hub")

TERMS = f"""tsumugi-piano-cover weights (piano_cover, piano_ar) by anime-song
License: CC BY-NC 4.0 (https://creativecommons.org/licenses/by-nc/4.0/)
Stated in: https://huggingface.co/{WEIGHTS_REPO} (model card) and https://github.com/anime-song/tsumugi-piano-cover#license
Terms: attribution, non-commercial use only.
Code: MIT, https://github.com/anime-song/tsumugi-piano-cover"""

SHEETSAGE_TERMS = f"""SheetSage2-Refined weights by anime-song
License: CC BY-NC 4.0 (https://creativecommons.org/licenses/by-nc/4.0/), as SheetSage2 and MERT-v2's
Stated in: https://huggingface.co/{SHEETSAGE_REPO} (model card) and https://github.com/anime-song/SheetSage2-Refined#license
Terms: attribution, non-commercial use only. tsumugi runs it for the beats and the vocal melody.
Code: MIT, https://github.com/anime-song/SheetSage2-Refined"""

# Run by the generator env's interpreter rather than its `hf` script: pianoize runs nothing from
# the envs but their interpreters, and this API predates the script's rename.
SNAPSHOT_CODE = """import sys
from huggingface_hub import snapshot_download
print(snapshot_download(sys.argv[1], revision=sys.argv[2], cache_dir=sys.argv[3]))"""

# tsumugi's own fetchers, the ones its worker calls, so pianoize names none of its URLs: the six
# AMT models the worker picks per stem, velocity, instrument refinement, beat/chord and the stem
# splitter. tsumugi isn't installed into its env (its pyproject.toml has `package = false`), so
# the clone, the cwd the fetchers write relative to, goes on sys.path as the worker puts it. The
# fetchers announce each download on stdout; on stderr it streams in order with their progress.
FETCH_CODE = """import os, sys
sys.path.insert(0, os.getcwd())
sys.stdout = sys.stderr
from instrument_agnostic_amt.amt.cli.infer import _ensure_checkpoint
from instrument_agnostic_amt.beat_chord.cli.infer import ensure_beat_chord_checkpoint
from instrument_agnostic_amt.instrument_refinement.cli.infer import ensure_refinement_checkpoint
from instrument_agnostic_amt.velocity.cli.infer_velocity import ensure_velocity_checkpoint
from stem_splitter.inference import SeparationConfig, ensure_weight_file
for model_type in ("default", "bass_v2", "drums_v1_5", "guitar_v1_5", "other_v1_5",
                   "vocal_harmony_v1_5"):
    _ensure_checkpoint(None, model_type)
ensure_velocity_checkpoint()
ensure_refinement_checkpoint()
ensure_beat_chord_checkpoint()
ensure_weight_file(SeparationConfig())"""

# SheetSage2-Refined's own loader, for the files of its beat and melody trackers, as tsumugi
# calls it.
SHEETSAGE_FETCH_CODE = """import sys
sys.stdout = sys.stderr
from sheetsage2_refined.beats import beat_files
from sheetsage2_refined.melody import melody_files
from sheetsage2_refined.pipeline import DEFAULT_MODEL, model_folder
for files in (beat_files, melody_files):
    model_folder(DEFAULT_MODEL, None, files)"""

# Runs the cover's worker with tsumugi's own beat tracker and vocal melody, which are MIT, in
# place of SheetSage2-Refined, its default. The worker passes no source, so the function it
# calls is wrapped before it runs; the clone, the cwd, is where the worker imports it from.
# argv: the worker, then its arguments.
MIT_WORKER_CODE = """import functools, runpy, sys
sys.path.insert(0, "")
from instrument_agnostic_amt.cli import infer_stem
infer_stem.run_stem_separated_transcription = functools.partial(
    infer_stem.run_stem_separated_transcription, beat_source="tsumugi",
    vocal_melody_source="tsumugi")
sys.argv = sys.argv[1:]
runpy.run_path(sys.argv[0], run_name="__main__")"""

# A Python exception's line, the reason a failed run quotes.
_ERROR_LINE = re.compile(r"[\w.]+(Error|Exception)")
# The stage-failure prints of tsumugi's infer_stem, which go on without the stage.
_STAGE_FAILURE = re.compile(r"Warning: .+ skipped due to error")
# The lines tsumugi prints as it runs SheetSage2-Refined.
_SHEETSAGE_LINE = re.compile(r"(Predicting|Loading) .*SheetSage2-Refined")

_INSTALL_HINTS = {
    "git": "install the system's git",
    "uv": "install it from https://docs.astral.sh/uv/",
}

Echo = Callable[[str], None]


class TsumugiError(Exception):
    pass


def _cache_root() -> Path:
    xdg = os.environ.get("XDG_CACHE_HOME")
    return Path(xdg) if xdg else Path("~/.cache")


def home() -> Path:
    """The pianoize home: $PIANOIZE_HOME, else $XDG_CACHE_HOME/pianoize, else ~/.cache/pianoize."""
    env = os.environ.get(HOME_ENV)
    path = Path(env) if env else _cache_root() / "pianoize"
    # Absolute, because the tools run as subprocesses in other directories.
    return path.expanduser().resolve()


def hub_cache() -> Path:
    """The Hugging Face hub cache: $HF_HUB_CACHE, else $HF_HOME/hub, else the default under the
    XDG cache. Setup passes it to the download as `cache_dir`, so the two always agree."""
    if os.environ.get("HF_HUB_CACHE"):
        path = Path(os.environ["HF_HUB_CACHE"])
    elif os.environ.get("HF_HOME"):
        path = Path(os.environ["HF_HOME"]) / "hub"
    else:
        path = _cache_root() / "huggingface" / "hub"
    return path.expanduser().resolve()


def _venv_python(venv: Path) -> Path:
    return venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


@dataclass
class Install:
    home: Path

    @classmethod
    def from_env(cls) -> "Install":
        return cls(home())

    @property
    def tsumugi_dir(self) -> Path:
        return self.home / "tsumugi"

    @property
    def tsumugi_commit(self) -> Path:
        return self.home / "tsumugi.commit"

    @property
    def tsumugi_python(self) -> Path:
        return _venv_python(self.tsumugi_dir / ".venv")

    @property
    def cover_dir(self) -> Path:
        return self.home / "tsumugi-piano-cover"

    @property
    def cover_commit(self) -> Path:
        return self.home / "tsumugi-piano-cover.commit"

    @property
    def cover_python(self) -> Path:
        return _venv_python(self.home / "tsumugi-piano-cover.venv")

    @property
    def worker(self) -> Path:
        return self.cover_dir / "cover_studio" / "tsumugi_worker.py"

    @property
    def stem_cache(self) -> Path:
        return self.home / "stem-splitter"

    @property
    def weights(self) -> Path:
        name = "models--" + WEIGHTS_REPO.replace("/", "--")
        return hub_cache() / name / "snapshots" / WEIGHTS_REVISION

    @property
    def sheetsage(self) -> Path:
        """The snapshot of SheetSage2-Refined's repo at the pinned revision in the hub cache."""
        return hub_cache() / _sheetsage_repo() / "snapshots" / SHEETSAGE_REVISION

    @property
    def sheetsage_main(self) -> str | None:
        """The revision the hub cache's `main` of SheetSage2-Refined names, the one tsumugi's
        loaders read; None before it is fetched."""
        ref = hub_cache() / _sheetsage_repo() / "refs" / "main"
        return ref.read_text().strip() if ref.is_file() else None

    @property
    def checkpoints(self) -> dict[Path, str]:
        """tsumugi's checkpoints by absolute path, each with its recorded SHA-256."""
        return {
            **{self.tsumugi_dir / name: sha for name, sha in TSUMUGI_CHECKPOINTS.items()},
            **{self.stem_cache / name: sha for name, sha in STEM_SPLITTER_CHECKPOINTS.items()},
        }

    @property
    def sheetsage_checkpoints(self) -> dict[Path, str]:
        """SheetSage2-Refined's files by absolute path, each with its recorded SHA-256."""
        return {self.sheetsage / name: sha for name, sha in SHEETSAGE_CHECKPOINTS.items()}

    def missing(self, sheetsage: bool = False, cover: bool = False) -> list[str]:
        """One phrase per piece that is absent or not at its pin: SheetSage2-Refined's weights
        among them when `sheetsage`, and the cover's generator and weights when `cover`."""
        out = []
        for name, marker, pin in (
            ("tsumugi", self.tsumugi_commit, TSUMUGI_COMMIT),
            ("tsumugi-piano-cover", self.cover_commit, COVER_COMMIT),
        ):
            if not marker.is_file() or marker.read_text().strip() != pin:
                out.append(f"{name} at {pin[:7]} ({marker})")
        if not self.tsumugi_python.exists():
            out.append(f"tsumugi environment ({self.tsumugi_python})")
        if cover and not self.cover_python.exists():
            out.append(f"generator environment ({self.cover_python})")
        if not self.worker.is_file():
            out.append(f"the cover worker ({self.worker})")
        if not all(path.is_file() for path in self.checkpoints):
            out.append(f"the tsumugi checkpoints (in {self.tsumugi_dir} and {self.stem_cache})")
        if sheetsage:
            main = self.sheetsage_main
            if main is not None and main != SHEETSAGE_REVISION:
                out.append(
                    f"SheetSage2-Refined at {SHEETSAGE_REVISION[:7]} (the hub cache's `main` "
                    f"names {main[:7]}: it moved, and the pin in docs/decisions.md needs a "
                    "decision)"
                )
            elif main is None or not all(p.is_file() for p in self.sheetsage_checkpoints):
                out.append(f"SheetSage2-Refined's weights ({self.sheetsage.parents[1]})")
        if cover and not all((self.weights / f).is_file() for f in WEIGHTS_FILES):
            out.append(f"the tsumugi-piano-cover weights ({self.weights})")
        return out


def _sheetsage_repo() -> str:
    return "models--" + SHEETSAGE_REPO.replace("/", "--")


def _tool(name: str) -> str:
    found = shutil.which(name)
    if found is None:
        raise TsumugiError(f"{name} not found on PATH; {_INSTALL_HINTS[name]}")
    return found


def _call(argv: list[str], cwd: Path | None = None, extra: Mapping[str, str] | None = None) -> str:
    """Run a command, with `extra` added to the environment, and return its stdout. Its stderr
    goes straight to the terminal, so the progress of uv and of the downloads shows during the
    minutes a first install takes."""
    # Dropped from every call because only uv reads it: `uv run pianoize` sets it to pianoize's
    # own venv, and uv's project commands such as `uv sync` warn that it doesn't match.
    env = {key: value for key, value in os.environ.items() if key != "VIRTUAL_ENV"}
    env.update(extra or {})
    try:
        done = subprocess.run(argv, cwd=cwd, env=env, check=True, stdout=subprocess.PIPE, text=True)
    except subprocess.CalledProcessError as exc:
        raise TsumugiError(
            f"{shlex.join(argv[:2])} failed with exit code {exc.returncode}; see the output above"
        ) from exc
    except OSError as exc:
        raise TsumugiError(f"cannot run {shlex.join(argv[:2])}: {exc}") from exc
    return done.stdout


def _clone(git: str, url: str, commit: str, directory: Path, marker: Path, echo: Echo) -> None:
    found = marker.read_text().strip() if marker.is_file() else ""
    if found == commit and directory.is_dir():
        echo(f"{directory.name}: already at {commit[:7]}")
        return
    if directory.exists():
        raise TsumugiError(
            f"{directory} is at commit {found or 'unknown'}, not the pinned {commit}; "
            "remove it and run setup again"
        )
    # Cloned aside and renamed once checked out, so an interrupted clone never passes for one.
    part = directory.with_name(directory.name + ".part")
    if part.exists():
        shutil.rmtree(part)
    echo(f"cloning {url} at {commit[:7]} into {directory}")
    _call([git, "clone", "--quiet", url, str(part)])
    _call([git, "checkout", "--quiet", "--detach", commit], cwd=part)
    # The marker first: a clone counts only once its directory is there too, so a setup stopped
    # before the rename clones again rather than finding a directory of unknown commit.
    marker.write_text(commit + "\n")
    part.rename(directory)


def _envs(uv: str, install: Install, echo: Echo, cover: bool) -> None:
    # The sync and the install run every time: on an installed env they finish in under a
    # second without network, and they finish an env an earlier setup left half done.
    commands = [
        ([uv, "sync", "--locked", "--extra", "stem", "--extra", "sheetsage"], install.tsumugi_dir)
    ]
    # The generator's run in the home rather than the user's directory, whose pyproject.toml or
    # uv.toml uv would read.
    if cover and not install.cover_python.exists():
        # --allow-existing repairs a venv whose python link dangles instead of refusing it.
        venv = str(install.cover_python.parents[1])
        commands.append(([uv, "venv", "--allow-existing", "--python", "3.12", venv], install.home))
    if cover:
        python = str(install.cover_python)
        packages = [uv, "pip", "install", "--python", python, *GENERATOR_PACKAGES]
        commands.append((packages, install.home))
    for argv, cwd in commands:
        echo(f"{shlex.join(argv)} (in {cwd})")
        _call(argv, cwd)


def _sha256(path: Path) -> str:
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def _check_sums(files: Mapping[Path, str]) -> None:
    for path, recorded in files.items():
        if not path.is_file():
            raise TsumugiError(f"the checkpoint download left out {path}")
        found = _sha256(path)
        if found != recorded:
            raise TsumugiError(
                f"{path} has SHA-256 {found}, not the recorded {recorded}: the file on Hugging "
                "Face changed, and the pins recorded in docs/decisions.md need a "
                "decision"
            )


def _checkpoints(install: Install, echo: Echo) -> None:
    if all(path.is_file() for path in install.checkpoints):
        echo("tsumugi checkpoints: present")
    else:
        echo(
            "downloading tsumugi's checkpoints (about 850 MB, MIT) from "
            "anime-song/instrument_agnostic_amt and anime-song/stem-splitter"
        )
        _call(
            [str(install.tsumugi_python), "-I", "-c", FETCH_CODE],
            cwd=install.tsumugi_dir,
            extra={"STEM_SPLITTER_CACHE": str(install.stem_cache)},
        )
    # Checked on every run: what tsumugi fetches is whatever `main` holds.
    _check_sums(install.checkpoints)


def _sheetsage(install: Install, echo: Echo) -> None:
    if install.sheetsage_main is not None and all(
        path.is_file() for path in install.sheetsage_checkpoints
    ):
        echo(f"SheetSage2-Refined: present at {install.sheetsage}")
    else:
        echo(SHEETSAGE_TERMS)
        echo(f"downloading SheetSage2-Refined's weights (about 2.7 GB) from {SHEETSAGE_REPO}")
        _call(
            [str(install.tsumugi_python), "-I", "-c", SHEETSAGE_FETCH_CODE],
            cwd=install.tsumugi_dir,
            # The hub cache named, so the fetch writes where `sheetsage` looks.
            extra={"HF_HUB_CACHE": str(hub_cache())},
        )
    main = install.sheetsage_main
    if main != SHEETSAGE_REVISION:
        raise TsumugiError(
            f"SheetSage2-Refined's `main` in {hub_cache()} names {main or 'nothing'}, not the "
            f"pinned {SHEETSAGE_REVISION}: it moved on Hugging Face, and the pin recorded in "
            "docs/decisions.md needs a decision"
        )
    _check_sums(install.sheetsage_checkpoints)


def _weights(install: Install, echo: Echo) -> None:
    def absent() -> list[Path]:
        return [install.weights / f for f in WEIGHTS_FILES if not (install.weights / f).is_file()]

    if not absent():
        echo(f"weights: present at {install.weights}")
        return
    echo(TERMS)
    echo(f"downloading {WEIGHTS_REPO} revision {WEIGHTS_REVISION} into {hub_cache()}")
    # cache_dir puts the snapshot where `absent` looks, whatever HF variables are set.
    code = [SNAPSHOT_CODE, WEIGHTS_REPO, WEIGHTS_REVISION, str(hub_cache())]
    echo(_call([str(install.cover_python), "-I", "-c", *code]).rstrip("\n"))
    missing = absent()
    if missing:
        raise TsumugiError(f"the download left out {', '.join(map(str, missing))}")


def setup(install: Install, echo: Echo, sheetsage: bool = False, cover: bool = False) -> None:
    """Clone tsumugi and tsumugi-piano-cover at their pins, whose worker runs tsumugi, build
    tsumugi's env and download its checkpoints, all MIT; with `sheetsage` SheetSage2-Refined's
    weights, and with `cover` the cover's generator env and weights, both CC BY-NC 4.0. What is
    already in place is kept."""
    echo(f"pianoize home: {install.home}")
    # Both up front, so a machine without one fails before any clone.
    git, uv = _tool("git"), _tool("uv")
    install.home.mkdir(parents=True, exist_ok=True)
    install.stem_cache.mkdir(parents=True, exist_ok=True)
    _clone(git, TSUMUGI_URL, TSUMUGI_COMMIT, install.tsumugi_dir, install.tsumugi_commit, echo)
    _clone(git, COVER_URL, COVER_COMMIT, install.cover_dir, install.cover_commit, echo)
    _envs(uv, install, echo, cover)
    _checkpoints(install, echo)
    if sheetsage:
        _sheetsage(install, echo)
    if cover:
        _weights(install, echo)


def _run(
    tool: str,
    step: str,
    argv: list[str | Path],
    log: Path,
    cwd: Path,
    env: Mapping[str, str],
    append: bool = False,
) -> None:
    """Run a model step with its stdout and stderr, in order, copied into `log`, or appended to it
    with `append`, except the `@@` lines Cover Studio's worker streams for its UI. A failure
    quotes the output's last exception line, else its last line, and names the log."""
    error = last = ""
    # Line-buffered, so `tail -f` follows the run.
    with log.open("a" if append else "w", encoding="utf-8", buffering=1) as out:
        try:
            # Unbuffered, or a Python child's piped output reaches the log in blocks. Text mode
            # reads universal newlines, so a progress bar's carriage-return redraws come as lines.
            proc = subprocess.Popen(
                argv,
                cwd=cwd,
                env={**env, "PYTHONUNBUFFERED": "1"},
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
        except OSError as exc:
            raise TsumugiError(f"cannot run {argv[0]}: {exc}") from exc
        # The one pipe is read to its end before the wait, so the child never blocks on it.
        try:
            for line in proc.stdout:
                if line.startswith("@@"):
                    continue
                out.write(line)
                text = line.rstrip("\n")
                if text.strip():
                    last = text
                if _ERROR_LINE.match(text):
                    error = text
            code = proc.wait()
        except BaseException:
            # Waited for, so the caller removes its scratch directory, where the child writes,
            # only once the child is gone; a child that the Ctrl-C it also received has already
            # ended makes both calls no-ops.
            proc.terminate()
            proc.wait()
            raise
        finally:
            proc.stdout.close()
    if code != 0:
        raise TsumugiError(f"{tool} {step} failed ({code}): {(error or last)[:200]}; log: {log}")


def _shared_ffmpeg() -> str | None:
    """The first directory on PATH that holds a shared Windows build of FFmpeg, its DLLs beside
    ffmpeg.exe; None without one."""
    for directory in filter(None, os.get_exec_path()):
        path = Path(directory)
        if (path / "ffmpeg.exe").is_file() and any(path.glob("avcodec-*.dll")):
            return directory
    return None


def _tsumugi_env(install: Install) -> dict[str, str]:
    """The environment of a run in tsumugi's env: the stem splitter's weights where setup put
    them, the hub offline, and on macOS and Windows the FFmpeg its torchcodec loads."""
    env = {
        **os.environ,
        "STEM_SPLITTER_CACHE": str(install.stem_cache),
        # SheetSage2-Refined's loaders ask the hub for `main` on every run; offline they take the
        # snapshot setup fetched and checked.
        "HF_HUB_CACHE": str(hub_cache()),
        "HF_HUB_OFFLINE": "1",
    }
    if sys.platform == "darwin":
        # tsumugi's locked torchcodec 0.16 has no rpath to Homebrew's FFmpeg. The variable reaches
        # it because the env's interpreter is not a protected binary, whose DYLD_ variables macOS
        # strips.
        env.setdefault("DYLD_FALLBACK_LIBRARY_PATH", "/opt/homebrew/lib")
    elif sys.platform == "win32" and (ffmpeg := _shared_ffmpeg()):
        # torchcodec loads the DLLs beside the first ffmpeg on PATH, and a static build, which has
        # none, may come before the shared one.
        env["PATH"] = os.pathsep.join([ffmpeg, env["PATH"]])
    return env


def transcribe(install: Install, wav: Path, out: Path, log: Path, sheetsage: bool = False) -> None:
    """Transcribe `wav` into the multi-track MIDI `out` with tsumugi, through the cover's worker
    as Cover Studio runs it, the transcription the cover model was trained on: its beats and
    vocal melody from tsumugi's own trackers, or from SheetSage2-Refined when `sheetsage`. The
    worker's stems go to `work` beside `out`, which the worker deletes before and after it runs;
    both are the caller's scratch paths."""
    # Absolute, because the worker runs in the tsumugi clone.
    out = out.resolve()
    worker = [install.worker] if sheetsage else ["-c", MIT_WORKER_CODE, install.worker]
    argv = [
        install.tsumugi_python, "-X", "utf8", *worker,
        "--tsumugi-dir", install.tsumugi_dir,
        "--audio", wav.resolve(), "--out", out, "--work", out.parent / "work",
    ]  # fmt: skip
    _run("tsumugi", "transcribe", argv, log, install.tsumugi_dir, _tsumugi_env(install))
    # tsumugi and its worker only warn, and exit 0, when instrument refinement, velocity or
    # beat/chord estimation fails inside; the MIDI then lacks what the cover model was trained on.
    lines = log.read_text(encoding="utf-8", errors="replace").splitlines()
    for line in lines:
        if line.startswith("警告") or _STAGE_FAILURE.match(line):
            raise TsumugiError(f"tsumugi transcribe: a stage failed: {line}; log: {log}")
    # The terms of what was made follow the log; the two must agree.
    if used_sheetsage(lines) != sheetsage:
        raise TsumugiError(
            f"tsumugi transcribe: SheetSage2-Refined {'did not run' if sheetsage else 'ran'} "
            f"although {'asked for' if sheetsage else 'not asked for'}; log: {log}"
        )
    if not out.is_file():
        raise TsumugiError(f"tsumugi transcribe wrote no {out}; log: {log}")


def used_sheetsage(log_lines: list[str]) -> bool:
    """Whether a transcription's log shows SheetSage2-Refined ran, so its terms apply."""
    return any(_SHEETSAGE_LINE.search(line) for line in log_lines)


def measure(install: Install, wav: Path, out: Path, log: Path) -> None:
    """Separate the two-channel `wav` with tsumugi's stem splitter and measure its stems into the
    stem table `out`, both runs' output in `log`. The stems go to `stems` beside `out`; both are
    the caller's scratch paths, written in place, and left for the caller to remove."""
    # Absolute, because both run in the tsumugi clone.
    wav, out = wav.resolve(), out.resolve()
    work = out.parent / "stems"
    env = _tsumugi_env(install)
    argv = [
        install.tsumugi_python, "-X", "utf8", "-m", "stem_splitter.cli", wav,
        # tsumugi's own pipeline separates one chunk at a time.
        "--out-dir", work, "--batch-size", "1",
    ]  # fmt: skip
    _run("stem-splitter", "separate", argv, log, install.tsumugi_dir, env)
    # The splitter writes <out-dir>/<name>/<name>_<stem>.wav.
    stems = work / wav.stem
    for stem in (*LEVEL_STEMS, PITCH_STEM):
        path = stems / f"{wav.stem}_{stem}.wav"
        if not path.is_file():
            raise TsumugiError(f"stem-splitter separate wrote no {path}; log: {log}")
    argv = [
        install.tsumugi_python, "-X", "utf8", STEM_WORKER, "--stems", stems, "--out", out,
    ]  # fmt: skip
    _run("stem worker", "measure", argv, log, install.tsumugi_dir, env, append=True)
    if not out.is_file():
        raise TsumugiError(f"stem worker measure wrote no {out}; log: {log}")


def generate(install: Install, source: Path, out_dir: Path, log: Path) -> Path:
    """Generate a piano cover of the transcription `source`, seed 0, into `out_dir`; return the
    cover's path."""
    # Absolute, because the generator runs in the cover clone, whose root holds its packages.
    source, out_dir = source.resolve(), out_dir.resolve()
    argv = [
        install.cover_python, "-m", "piano_cover.generate",
        # The snapshot, laid out as the model repo, so generation needs no network.
        "--checkpoint", install.weights,
        "--source", source, "--seed", "0", "--out-dir", out_dir,
    ]  # fmt: skip
    _run("tsumugi-piano-cover", "generate", argv, log, install.cover_dir, os.environ)
    cover = out_dir / f"{source.stem}_ch0_0.mid"
    if not cover.is_file():
        raise TsumugiError(f"tsumugi-piano-cover generate wrote no {cover}; log: {log}")
    return cover
