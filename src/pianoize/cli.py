"""Typer CLI for pianoize."""

from __future__ import annotations

import os
import signal
from pathlib import Path
from typing import Annotated

import mido
import typer

from . import __version__
from . import render as render_module

app = typer.Typer(no_args_is_help=True, add_completion=False)


def _print_version(value: bool) -> None:
    if value:
        typer.echo(f"pianoize {__version__}")
        raise typer.Exit()


@app.callback()
def main(
    version: Annotated[
        bool,
        typer.Option("--version", callback=_print_version, is_eager=True, help="Show the version."),
    ] = False,
) -> None:
    """Turn a song recording into a piano arrangement."""


def _fail(message: str) -> typer.Exit:
    typer.echo(f"error: {message}", err=True)
    return typer.Exit(1)


def _stop_on_signals() -> None:
    """Make a plain `kill` and a closed terminal take the Ctrl-C path: a job started with `&`
    from a non-interactive shell ignores SIGINT, `uv run` forwards SIGTERM to its child, and
    SIGHUP would otherwise kill the process without running the cleanup."""
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    if hasattr(signal, "SIGHUP"):
        signal.signal(signal.SIGHUP, signal.default_int_handler)


def _is_one_of(path: Path, others: list[Path]) -> bool:
    """Whether a path names one of the files: the same resolved path, or the same existing file
    under another spelling, as on a case-insensitive disk."""
    if path.resolve() in {other.resolve() for other in others}:
        return True
    return path.exists() and any(other.exists() and path.samefile(other) for other in others)


def _refuse_input(out: Path, inputs: list[Path], hint: str) -> None:
    if _is_one_of(out, inputs):
        raise typer.BadParameter(f"would overwrite an input: {out}", param_hint=hint)


def _soundfont_path(value: Path | None) -> Path:
    if value is not None:
        return value
    env = os.environ.get("PIANOIZE_SOUNDFONT")
    if not env:
        raise typer.BadParameter(
            "give --soundfont or set PIANOIZE_SOUNDFONT", param_hint="--soundfont"
        )
    return Path(env)


def _read_midi(path: Path) -> mido.MidiFile:
    try:
        return mido.MidiFile(path)
    except (OSError, EOFError, ValueError) as exc:
        raise _fail(f"{path}: cannot read MIDI: {exc}") from exc


_CLIPPING = 0.99


def _report_peak(peak: float) -> None:
    typer.echo(f"peak {peak:.3f}")
    if peak >= _CLIPPING:
        typer.echo(f"warning: peak {peak:.3f} may clip; lower --gain", err=True)


@app.command()
def render(
    midi: Annotated[Path, typer.Argument(help="The MIDI file.", exists=True, dir_okay=False)],
    out: Annotated[Path, typer.Option("-o", "--out", help="The WAV file to write.")],
    soundfont: Annotated[
        Path | None,
        typer.Option(help="The SoundFont; defaults to $PIANOIZE_SOUNDFONT."),
    ] = None,
    gain: Annotated[float, typer.Option(help="FluidSynth's master gain.")] = 0.5,
    no_drums: Annotated[
        bool,
        typer.Option(
            "--no-drums", help="Leave out the drum channel, which the piano plays as notes."
        ),
    ] = False,
) -> None:
    """Render a MIDI file to a WAV with FluidSynth."""
    soundfont = _soundfont_path(soundfont)
    _refuse_input(out, [midi, soundfont], "--out")
    source = _read_midi(midi)
    if no_drums:
        source = render_module.without_drums(source)
    try:
        peak = render_module.render(source, out, soundfont, gain=gain)
    except (render_module.RenderError, OSError) as exc:
        raise _fail(str(exc)) from exc
    _report_peak(peak)


# Imported last: each module registers its commands on `app` and uses the helpers above.
from . import arrange_cli, nds_cli, prepare_cli, video_cli  # noqa: E402, F401
