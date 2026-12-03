"""The video commands. They register on the same Typer app as the rest of the CLI."""

from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Annotated

import typer

from . import files, roll, serve, video
from .cli import (
    _fail,
    _read_midi,
    _refuse_input,
    _report_peak,
    _soundfont_path,
    _stop_on_signals,
    app,
)
from .render import RenderError


def _read_cards(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise _fail(f"{path}: {exc}") from exc


@app.command("export-arrangement")
def export_arrangement(
    midi_path: Annotated[Path, typer.Argument(metavar="ARRANGED.mid", exists=True, dir_okay=False)],
    out: Annotated[Path, typer.Option("-o", "--out", help="The JSON file to write.")],
) -> None:
    """Export a two-hand arrangement's notes as the JSON the falling-notes viewer draws."""
    _refuse_input(out, [midi_path], "--out")
    midi = _read_midi(midi_path)
    try:
        data = roll.export(midi)
        files.write_all({out: lambda path: path.write_text(roll.dump(data), encoding="utf-8")})
    except roll.RollError as exc:
        raise _fail(f"{midi_path}: {exc}") from exc
    except OSError as exc:
        raise _fail(str(exc)) from exc
    hands = [n["hand"] for n in data["notes"]]
    typer.echo(f"notes: {hands.count('right')} right hand, {hands.count('left')} left hand")
    typer.echo(f"length: {roll.length(midi):.1f} s")


@app.command("preview-video")
def preview_video(
    midi_path: Annotated[Path, typer.Argument(metavar="ARRANGED.mid", exists=True, dir_okay=False)],
    cards: Annotated[
        Path,
        typer.Option(
            help="The title card's lines; a '---' line and what follows are not drawn.",
            exists=True,
        ),
    ],
    soundfont: Annotated[
        Path | None,
        typer.Option(help="The SoundFont; defaults to $PIANOIZE_SOUNDFONT."),
    ] = None,
    background: Annotated[
        Path | None,
        typer.Option(
            help="A JPEG, PNG or WebP picture drawn dimmed behind the falling notes.",
            exists=True,
            dir_okay=False,
        ),
    ] = None,
    gain: Annotated[float, typer.Option(help="FluidSynth's master gain.")] = 0.5,
) -> None:
    """Serve the falling-notes video as a page to watch in a browser."""
    _stop_on_signals()
    soundfont = _soundfont_path(soundfont)
    midi = _read_midi(midi_path)
    cards_text = _read_cards(cards)
    try:
        # Beside the MIDI, as render's scratch sits beside its WAV, so the song's files stay
        # in work/.
        with tempfile.TemporaryDirectory(dir=midi_path.parent, prefix=".preview-") as tmp:
            run_dir = Path(tmp)
            _, peak = video.prepare(midi, cards_text, soundfont, run_dir, gain, background)
            _report_peak(peak)
            server = serve.start(video.VIEWER, run_dir)
            typer.echo(f"preview: {serve.url(server)}")
            typer.echo("press Ctrl-C to stop")
            serve.wait(server)
    except (roll.RollError, video.VideoError, RenderError, OSError) as exc:
        raise _fail(str(exc)) from exc


@app.command("render-video")
def render_video(
    midi_path: Annotated[Path, typer.Argument(metavar="ARRANGED.mid", exists=True, dir_okay=False)],
    cards: Annotated[
        Path,
        typer.Option(
            help="The title card's lines; a '---' line and what follows are not drawn.",
            exists=True,
        ),
    ],
    out: Annotated[Path, typer.Option("-o", "--out", help="The MP4 file to write.")],
    soundfont: Annotated[
        Path | None,
        typer.Option(help="The SoundFont; defaults to $PIANOIZE_SOUNDFONT."),
    ] = None,
    background: Annotated[
        Path | None,
        typer.Option(
            help="A JPEG, PNG or WebP picture drawn dimmed behind the falling notes.",
            exists=True,
            dir_okay=False,
        ),
    ] = None,
    background_focus: Annotated[
        float,
        typer.Option(
            help="How far down the background its subject is, 0 (top) to 1, for the thumbnail.",
            min=0,
            max=1,
        ),
    ] = video.BACKGROUND_FOCUS,
    gain: Annotated[float, typer.Option(help="FluidSynth's master gain.")] = 0.5,
) -> None:
    """Render the falling-notes video to an MP4, captured in Chrome and encoded with ffmpeg,
    with its thumbnail (.jpg) beside it."""
    _stop_on_signals()
    soundfont = _soundfont_path(soundfont)
    inputs = [p for p in (midi_path, cards, soundfont, background) if p is not None]
    for path in (out, video.thumbnail_path(out)):
        _refuse_input(path, inputs, "--out")
    midi = _read_midi(midi_path)
    cards_text = _read_cards(cards)
    try:
        moments, peak, loudness = video.render_video(
            midi, cards_text, soundfont, out, gain, background, background_focus
        )
    except (roll.RollError, video.VideoError, RenderError, OSError) as exc:
        raise _fail(str(exc)) from exc
    _report_peak(peak)
    after = loudness.before + loudness.gain
    held = f", held by the {video.TRUE_PEAK_CEILING:g} dBTP ceiling" if loudness.held else ""
    typer.echo(
        f"loudness: {loudness.before:.1f} LUFS, {loudness.gain:+.1f} dB to {after:.1f} LUFS{held}"
    )
    typer.echo(f"frames: {moments.frames}")
    typer.echo(f"length: {moments.end:.1f} s")
    typer.echo(f"thumbnail: {video.thumbnail_path(out)}")
