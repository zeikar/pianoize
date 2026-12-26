"""The `extract-nds` command: a Nintendo DS game's own music data as a song's `source.mid`."""

from __future__ import annotations

from itertools import groupby
from pathlib import Path
from typing import Annotated

import typer

from . import bars, files, nds
from .cli import _fail, app
from .melody import pitch_name


def _meter(text: str) -> tuple[int, int]:
    try:
        numerator, denominator = (int(part) for part in text.split("/"))
        if not 1 <= numerator <= 32 or denominator not in (1, 2, 4, 8, 16):
            raise ValueError
        bars.checked(nds.TICKS, numerator, denominator)
    except ValueError as exc:
        raise typer.BadParameter(
            f"{text!r} is no meter, such as 4/4", param_hint="--meter"
        ) from exc
    return numerator, denominator


def _clock(seconds: float) -> str:
    return f"{int(seconds) // 60}:{int(seconds) % 60:02d}"


def _list(songs: list[nds.Song]) -> None:
    for song in songs:
        try:
            sequence = nds.read(song)
        except nds.NdsError as exc:
            typer.echo(f"{song.name}  cannot be read: {exc}")
            continue
        count = sum(map(len, sequence.tracks.values()))
        typer.echo(
            f"{song.name}  {_clock(sequence.seconds)}  {sequence.tempos[0][1]} bpm  "
            f"{len(sequence.tracks)} tracks  {count} notes  "
            f"{'loops' if sequence.loop else 'ends'}"
        )


def _bars(tick: int, meter: tuple[int, int]) -> float:
    return tick / (nds.TICKS * 4 * meter[0] / meter[1])


@app.command()
def extract_nds(
    rom: Annotated[
        Path,
        typer.Argument(metavar="ROM", help="The game's .nds file.", exists=True, dir_okay=False),
    ],
    song: Annotated[
        str | None,
        typer.Option(
            "--song", metavar="NAME", help="The sequence to extract, as the list names it."
        ),
    ] = None,
    out_dir: Annotated[
        Path | None, typer.Option("-o", "--out-dir", help="Where source.mid goes, with --song.")
    ] = None,
    meter: Annotated[
        str,
        typer.Option(help="The song's meter, which the game's data doesn't hold: 4/4, 3/4, 6/8."),
    ] = "4/4",
    pickup: Annotated[
        float,
        typer.Option(
            help="Quarter notes before the first downbeat, for a song that starts inside a bar."
        ),
    ] = 0,
) -> None:
    """Read a song's notes out of a Nintendo DS ROM into source.mid, for the arranging commands;
    without --song, list the game's sequences."""
    signature = _meter(meter)
    bar = nds.TICKS * 4 * signature[0] // signature[1]
    if not 0 <= pickup * nds.TICKS < bar or pickup * 4 % 1:
        raise typer.BadParameter(
            f"{pickup:g} is not a whole number of sixteenths shorter than a bar of {meter}",
            param_hint="--pickup",
        )
    if (song is None) != (out_dir is None):
        raise typer.BadParameter("--song and --out-dir go together", param_hint="--song")
    try:
        found = nds.songs(rom.read_bytes())
        if song is None or out_dir is None:
            _list(found)
            return
        named = [each for each in found if each.name == song]
        if len(named) != 1:
            raise typer.BadParameter(
                f"{len(named) or 'no'} sequences named {song!r}; run without --song for the list",
                param_hint="--song",
            )
        source = out_dir / "source.mid"
        if source.exists():
            raise _fail(f"{source} exists; extract into another --out-dir, or delete it first")
        sequence = nds.read(named[0])
        if pickup:
            sequence = nds.after_rest(sequence, bar - round(pickup * nds.TICKS))
        played = nds.band(sequence, nds.bank_of(named[0]))
        if not played.voices and not played.drums:
            raise _fail(f"{song} plays no notes")
        built = nds.midi(sequence, played, signature)
        out_dir.mkdir(parents=True, exist_ok=True)
        files.write(source, built.save)
    except (nds.NdsError, OSError) as exc:
        raise _fail(f"{rom}: {exc}") from exc

    tempos = ", ".join(str(bpm) for bpm, _ in groupby(bpm for _, bpm in sequence.tempos))
    typer.echo(
        f"source.mid: {_clock(sequence.seconds)}, {_bars(sequence.end, signature):g} bars of "
        f"{meter}, tempo {tempos}"
    )
    if sequence.loop is None:
        typer.echo("loop: none, it ends")
    else:
        first, last = (_bars(tick, signature) for tick in sequence.loop)
        typer.echo(f"loop: {last - first:g} bars, from {first:g} bars in to {last:g}; played once")
    weights = nds.beat_weights(played, signature)
    typer.echo(
        "weight by beat: " + ", ".join(f"{n} {weight:.0%}" for n, weight in enumerate(weights, 1))
    )
    for name, notes in played.voices.items():
        keys = [note.key for note in notes]
        moved = played.octaves.get(name)
        shift = f"  sounds {', '.join(f'{n:+d}' for n in moved)} octaves" if moved else ""
        typer.echo(
            f"{name}  {len(notes)} notes  {pitch_name(min(keys))}-{pitch_name(max(keys))}{shift}"
        )
    if played.drums:
        typer.echo(f"drums  {len(played.drums)} hits")
    if played.silent:
        typer.echo(f"left out: {played.silent} notes on keys their instrument has no sound for")
    for name, other, late in played.echoes:
        typer.echo(f"left out: {name}, an echo of {other} {late / nds.TICKS:.2f} beats late")
