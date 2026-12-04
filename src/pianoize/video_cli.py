"""The video commands. They register on the same Typer app as the rest of the CLI."""

from __future__ import annotations

import shlex
import tempfile
from pathlib import Path
from typing import Annotated

import mido
import typer

from . import arrangement, files, notes, playability, roll, serve, sheet, video
from .arrange_cli import _load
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


_SHEET = typer.Option(
    "--sheet",
    metavar="SCORE.txt",
    help="The playable score the MIDI was built from, drawn as sheet music above the falling "
    "notes. Needs --keys.",
    exists=True,
    dir_okay=False,
)
_KEYS = typer.Option(
    "--keys",
    metavar="KEYS",
    help="With --sheet, the key from bar 1, then each change with its bar, as in "
    "'Db 42:D 60:Db'. A minor key is Am or F#m.",
)

# The findings a score that is not playable is refused with; the check prints the rest.
_FINDINGS_SHOWN = 5


def _read(
    midi_path: Path, sheet_path: Path | None, keys: str | None
) -> tuple[mido.MidiFile, sheet.Notation | None]:
    """The MIDI, and with --sheet its score checked and notated on it. One read of the MIDI
    serves both, so what is notated is what is rendered."""
    if sheet_path is None:
        if keys is not None:
            raise typer.BadParameter("needs --sheet, whose keys it gives", param_hint="--keys")
        return _read_midi(midi_path), None
    if keys is None:
        raise typer.BadParameter("needs --keys, its key signatures", param_hint="--sheet")
    try:
        signatures = sheet.parse_keys(keys)
    except sheet.SheetError as exc:
        raise typer.BadParameter(str(exc), param_hint="--keys") from exc
    midi, meter, score = _load(sheet_path, midi_path)
    try:
        findings = playability.check(score, meter, notes.tempo_map(midi))
    except arrangement.ArrangementError as exc:
        raise _fail(f"{sheet_path}: {exc}") from exc
    flagged = [finding for finding in findings if finding.flagged]
    if flagged:
        shown = [f"  {playability.line(finding, meter)}" for finding in flagged[:_FINDINGS_SHOWN]]
        message = (
            f"{sheet_path}: the sheet needs a playable score, and the check finds "
            f"{len(flagged)} problems; see pianoize check-arrangement "
            f"{shlex.quote(str(sheet_path))} --cover {shlex.quote(str(midi_path))}"
        )
        raise _fail("\n".join([message, *shown]))
    try:
        notation = sheet.notate(score, midi, signatures)
    except sheet.SheetError as exc:
        raise _fail(f"{sheet_path}: {exc}") from exc
    except roll.RollError as exc:
        raise _fail(f"{midi_path}: {exc}") from exc
    typer.echo(
        f"sheet: {len(notation.pages)} pages, {notation.off_grid} of {notation.tokens} tokens "
        "off the sixteenth grid"
    )
    return midi, notation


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
        files.write(out, lambda path: path.write_text(roll.dump(data), encoding="utf-8"))
    except roll.RollError as exc:
        raise _fail(f"{midi_path}: {exc}") from exc
    except OSError as exc:
        raise _fail(str(exc)) from exc
    hands = [n["hand"] for n in data["notes"]]
    typer.echo(f"notes: {hands.count('right')} right hand, {hands.count('left')} left hand")
    typer.echo(f"length: {roll.length(midi):.1f} s")


@app.command("export-sheet")
def export_sheet(
    midi_path: Annotated[Path, typer.Argument(metavar="ARRANGED.mid", exists=True, dir_okay=False)],
    sheet_path: Annotated[Path, _SHEET],
    keys: Annotated[str, _KEYS],
    out: Annotated[Path, typer.Option("-o", "--out", help="The JSON file to write.")],
) -> None:
    """Export a playable arrangement's sheet music as the JSON the falling-notes viewer draws
    above the notes."""
    _refuse_input(out, [midi_path, sheet_path], "--out")
    _, notation = _read(midi_path, sheet_path, keys)
    try:
        text = sheet.dump(notation)
        files.write(out, lambda path: path.write_text(text, encoding="utf-8"))
    except sheet.SheetError as exc:
        raise _fail(f"{sheet_path}: {exc}") from exc
    except OSError as exc:
        raise _fail(str(exc)) from exc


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
    sheet_path: Annotated[Path | None, _SHEET] = None,
    keys: Annotated[str | None, _KEYS] = None,
    gain: Annotated[float, typer.Option(help="FluidSynth's master gain.")] = 0.5,
) -> None:
    """Serve the falling-notes video as a page to watch in a browser."""
    _stop_on_signals()
    soundfont = _soundfont_path(soundfont)
    midi, notation = _read(midi_path, sheet_path, keys)
    cards_text = _read_cards(cards)
    try:
        # Beside the MIDI, as render's scratch sits beside its WAV, so the song's files stay
        # in work/.
        with tempfile.TemporaryDirectory(dir=midi_path.parent, prefix=".preview-") as tmp:
            run_dir = Path(tmp)
            _, peak = video.prepare(
                midi, cards_text, soundfont, run_dir, gain, background, notation
            )
            _report_peak(peak)
            server = serve.start(video.VIEWER, run_dir)
            typer.echo(f"preview: {serve.url(server)}")
            typer.echo("press Ctrl-C to stop")
            serve.wait(server)
    except (roll.RollError, sheet.SheetError, video.VideoError, RenderError, OSError) as exc:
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
            help="A JPEG, PNG or WebP picture: dimmed behind the notes, and the thumbnail's cover.",
            exists=True,
            dir_okay=False,
        ),
    ] = None,
    sheet_path: Annotated[Path | None, _SHEET] = None,
    keys: Annotated[str | None, _KEYS] = None,
    gain: Annotated[float, typer.Option(help="FluidSynth's master gain.")] = 0.5,
) -> None:
    """Render the falling-notes video to an MP4, captured in Chrome and encoded with ffmpeg,
    with its thumbnail (.jpg) beside it."""
    _stop_on_signals()
    soundfont = _soundfont_path(soundfont)
    inputs = [p for p in (midi_path, cards, soundfont, background, sheet_path) if p is not None]
    for path in (out, video.thumbnail_path(out)):
        _refuse_input(path, inputs, "--out")
    midi, notation = _read(midi_path, sheet_path, keys)
    cards_text = _read_cards(cards)
    try:
        moments, peak, loudness = video.render_video(
            midi, cards_text, soundfont, out, gain, background, notation
        )
    except (roll.RollError, sheet.SheetError, video.VideoError, RenderError, OSError) as exc:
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
