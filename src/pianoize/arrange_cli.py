"""The arranging commands: the regridded copy of a cover, the per-bar dump an agent arranges
from, and the build and the playability check of the score it writes. They register on the same
Typer app as the rest of the CLI."""

from __future__ import annotations

import re
from enum import Enum
from pathlib import Path
from typing import Annotated

import mido
import typer

from . import (
    arrange,
    arrangement,
    backing,
    bars,
    copies,
    dump,
    evidence,
    files,
    grid,
    notes,
    piano_led,
    playability,
    regrid,
    repeats,
    stems,
)
from .cli import _fail, _read_midi, _refuse_input, app

# check-arrangement --level: the levels playability.LEVELS holds limits for.
Level = Enum("Level", {name: name for name in playability.LEVELS}, type=str)
_RANGE = re.compile(r"(\d+)-(\d+)")


def _parse_bars(bar_range: str | None) -> tuple[int, int] | None:
    """The bars A to B of a `--bars A-B`, or None without it."""
    if bar_range is None:
        return None
    match = _RANGE.fullmatch(bar_range)
    if not match:
        raise typer.BadParameter(f"{bar_range!r} is not A-B", param_hint="--bars")
    selected = int(match[1]), int(match[2])
    if not 1 <= selected[0] <= selected[1]:
        raise typer.BadParameter(
            f"{bar_range!r}: bars count from 1 and A is at most B", param_hint="--bars"
        )
    return selected


def _read_timed(path: Path) -> mido.MidiFile:
    """A melody or a source, whose notes are placed by their seconds on the cover's bars."""
    midi = _read_midi(path)
    if midi.type == 2:
        raise _fail(f"{path}: a type 2 MIDI file's tracks share no timeline to place notes on")
    return midi


def _load(
    score_path: Path, cover_path: Path
) -> tuple[mido.MidiFile, bars.Meter, arrangement.Score]:
    """The cover, its meter and the score read on that meter."""
    cover = _read_midi(cover_path)
    if cover.type == 2:
        raise _fail(f"{cover_path}: a type 2 MIDI file's tracks share no timeline to build on")
    try:
        meter = bars.meter(cover)
    except bars.MeterError as exc:
        raise _fail(f"{cover_path}: {exc}") from exc
    try:
        # utf-8-sig: an editor that saves with a byte order mark would hide the `format` line.
        text = score_path.read_text(encoding="utf-8-sig")
        score = arrangement.parse(text, meter.sixteenths_per_bar)
    except (arrangement.ArrangementError, UnicodeDecodeError, OSError) as exc:
        raise _fail(f"{score_path}: {exc}") from exc
    return cover, meter, score


_SCORE = typer.Argument(metavar="SCORE.txt", exists=True, dir_okay=False)
_COVER = typer.Option(
    "--cover",
    metavar="COVER.mid",
    help="The cover whose meter, tempo map and resolution the score is placed on.",
    exists=True,
    dir_okay=False,
)


@app.command("build-arrangement")
def build_arrangement(
    score_path: Annotated[Path, _SCORE],
    cover: Annotated[Path, _COVER],
    out: Annotated[Path, typer.Option("-o", "--out", help="The MIDI file to write.")],
) -> None:
    """Build a score into a two-hand MIDI on the cover's tempo map."""
    _refuse_input(out, [score_path, cover], "--out")
    midi, _, score = _load(score_path, cover)
    try:
        built = arrange.build(score, midi)
    except arrangement.ArrangementError as exc:
        raise _fail(f"{score_path}: {exc}") from exc
    try:
        files.write(out, built.save)
    except OSError as exc:
        raise _fail(str(exc)) from exc
    right, left = (sum(m.type == "note_on" for m in track) for track in built.tracks)
    # Both tracks carry the same pedal, each on its own channel: one track's presses count it.
    presses = sum(m.type == "control_change" and m.value == 127 for m in built.tracks[0])
    typer.echo(f"notes: {right} right hand, {left} left hand")
    typer.echo(f"pedal presses: {presses}")
    typer.echo(f"length: {built.length:.1f} s")


@app.command("check-arrangement")
def check_arrangement(
    score_path: Annotated[Path, _SCORE],
    cover: Annotated[Path, _COVER],
    melody_path: Annotated[
        Path | None,
        typer.Option(
            "--melody",
            metavar="MELODY.mid",
            help="tsumugi's melody: after the report, list each vocal note the top of the right "
            "hand leaves out.",
            exists=True,
            dir_okay=False,
        ),
    ] = None,
    source_path: Annotated[
        Path | None,
        typer.Option(
            "--source",
            metavar="SOURCE.mid",
            help="tsumugi's transcription: after the report, and after --melody's list, list each "
            "left-hand note the band's held piano and bass and its chord markers don't back, and "
            "each a minor second or ninth from a held band-piano note; then each copied bar "
            "whose band plays much more or less than in the bar it copies.",
            exists=True,
            dir_okay=False,
        ),
    ] = None,
    piano_track: Annotated[
        str | None,
        typer.Option(
            "--piano-track",
            metavar="NAME",
            help=f"With --source, the track of the band's piano. Default: {backing.PIANO_TRACK}, "
            "which reads none when the source has no such track. An empty name reads none.",
        ),
    ] = None,
    bass_track: Annotated[
        str | None,
        typer.Option(
            "--bass-track",
            metavar="NAME",
            help=f"With --source, the track of the band's bass. Default: {backing.BASS_TRACK}, "
            "which reads none when the source has no such track. An empty name reads none.",
        ),
    ] = None,
    full: Annotated[
        bool,
        typer.Option(
            "--full",
            help="A full arrangement, for listening: no limits on the keys a hand holds, its "
            "span, its jumps or crossed hands. A key struck twice or in both hands, the melody "
            "on top of both hands and the harmony are still checked.",
        ),
    ] = False,
    level: Annotated[
        Level | None,
        typer.Option(
            "--level",
            help="The pianist the hands are checked for. advanced, the default: at most 7 keys "
            "a hand and a span up to a twelfth. intermediate: at most 4 keys a hand, a span up "
            "to an octave, shorter jumps and no key restruck within 150 ms in one hand. "
            "Excludes --full.",
        ),
    ] = None,
) -> None:
    """Check a score is playable at its level, unless --full, and fits its own chords.

    The notes are checked as the build plays them: hand by hand for playability, unless --full,
    and the accompaniment against the score's chords. Exit 1 while any finding is flagged; a
    finding listed, not flagged, leaves it clean, as do the vocal notes --melody lists and the
    left-hand notes and the copied bars --source lists.
    """
    for option, track in (("--piano-track", piano_track), ("--bass-track", bass_track)):
        if track is not None and source_path is None:
            raise typer.BadParameter("needs --source, whose track it names", param_hint=option)
    if full and level is not None:
        raise typer.BadParameter("excludes --full", param_hint="--level")
    midi, meter, score = _load(score_path, cover)
    sung = None if melody_path is None else _read_timed(melody_path)
    source = None if source_path is None else _read_timed(source_path)
    tempo_map = notes.tempo_map(midi)
    try:
        findings = playability.check(score, meter, tempo_map, full, level and level.value)
    except arrangement.ArrangementError as exc:
        raise _fail(f"{score_path}: {exc}") from exc
    backing_items = None
    if source is not None:
        # Before the report, so a track name the source lacks prints the error alone.
        try:
            backing_items = backing.items(score, meter, tempo_map, source, piano_track, bass_track)
            copied_items = copies.items(score, meter, tempo_map, source)
        except evidence.EvidenceError as exc:
            raise _fail(f"{source_path}: {exc}") from exc
    typer.echo(playability.report(findings, meter))
    if sung is not None:
        missing = playability.missing(score, meter, tempo_map, sung)
        typer.echo(playability.missing_report(missing, meter, tempo_map))
    if backing_items is not None:
        typer.echo(backing.report(backing_items, meter))
        listed = copies.report(*copied_items)
        if listed is not None:
            typer.echo(listed)
    if any(finding.flagged for finding in findings):
        raise typer.Exit(1)


@app.command("dump-bars")
def dump_bars(
    cover: Annotated[Path, typer.Argument(metavar="COVER.mid", exists=True, dir_okay=False)],
    melody_path: Annotated[
        Path | None,
        typer.Option(
            "--melody",
            metavar="MELODY.mid",
            help="tsumugi's melody track, placed on the cover's bars by its seconds; without it, "
            "every V line is empty, as on an instrumental.",
            exists=True,
            dir_okay=False,
        ),
    ] = None,
    source_path: Annotated[
        Path | None,
        typer.Option(
            "--source",
            metavar="SOURCE.mid",
            help="tsumugi's transcription, a track per instrument: in a bar without vocal, each "
            "track's top line, placed by its seconds.",
            exists=True,
            dir_okay=False,
        ),
    ] = None,
    every_bar: Annotated[
        bool,
        typer.Option(
            "--every-bar",
            help="With --source, print the instrument lines in every bar, sung bars included.",
        ),
    ] = False,
    every_note: Annotated[
        bool,
        typer.Option(
            "--every-note",
            help="With --source, print every note of each instrument's attacks, not only its "
            "top line.",
        ),
    ] = False,
    velocity: Annotated[
        bool,
        typer.Option(
            "--velocity",
            help="With --source, print each instrument note's velocity after its duration, for a "
            "source whose velocities are the song's own, as extract-nds writes.",
        ),
    ] = False,
    drums: Annotated[
        bool,
        typer.Option(
            "--drums",
            help="With --source, print the drums' hits per bar: kick, snare, hihat, cymbal and "
            "other, in sixteenths",
        ),
    ] = False,
    bar_range: Annotated[
        str | None, typer.Option("--bars", metavar="A-B", help="Print only bars A to B.")
    ] = None,
) -> None:
    """Print the cover's attacks and the melody bar by bar, for an agent to arrange from."""
    if every_bar and source_path is None:
        raise typer.BadParameter(
            "needs --source, whose instrument lines it prints", param_hint="--every-bar"
        )
    if drums and source_path is None:
        raise typer.BadParameter("needs --source, whose drums it prints", param_hint="--drums")
    if every_note and source_path is None:
        raise typer.BadParameter(
            "needs --source, whose instrument lines it prints", param_hint="--every-note"
        )
    if velocity and source_path is None:
        raise typer.BadParameter(
            "needs --source, whose instrument lines it prints", param_hint="--velocity"
        )
    selected = _parse_bars(bar_range)
    midi = _read_midi(cover)
    melody = None if melody_path is None else _read_timed(melody_path)
    source = None if source_path is None else _read_timed(source_path)
    try:
        found = dump.lines(midi, melody, selected, source, every_bar, drums, every_note, velocity)
    except (bars.MeterError, evidence.EvidenceError) as exc:
        raise _fail(f"{cover}: {exc}") from exc
    for line in found:
        typer.echo(line)


def _line_stem(
    midi: mido.MidiFile, track: str | None, stem: str | None, table: stems.Table
) -> tuple[list[notes.Note], list[notes.Note], str]:
    """The line's notes, the notes of the other tracks reading against the same stem, and the
    stem the line is read against."""
    if track is None:
        with_notes = [
            (named.name, found)
            for i, named in enumerate(midi.tracks)
            if (found := notes.read(midi, [i]))
        ]
        if len(with_notes) != 1:
            names = ", ".join(
                repr(name) for name in dict.fromkeys(t.name for t in midi.tracks if t.name)
            )
            raise evidence.EvidenceError(
                f"{len(with_notes)} tracks have notes; name one with --track; "
                f"tracks named: {names or 'none'}"
            )
        track, line = with_notes[0]
    else:
        line = evidence.track_notes(midi, track)
    chosen = stem or stems.STEM_OF.get(track)
    if chosen is None:
        which = f"track {track!r}" if track else "an unnamed track"
        raise stems.StemsError(
            f"no stem for {which}; name one with --stem: {', '.join(table.stems)}"
        )
    table.measured(chosen)
    names = {
        other.name
        for other in midi.tracks
        if other.name != track and stems.STEM_OF.get(other.name) == chosen
    }
    others = [note for name in sorted(names) for note in evidence.track_notes(midi, name)]
    return line, others, chosen


@app.command("check-line")
def check_line(
    line_path: Annotated[Path, typer.Argument(metavar="LINE.mid", exists=True, dir_okay=False)],
    cover: Annotated[
        Path,
        typer.Option(
            "--cover",
            metavar="COVER.mid",
            help="The cover whose meter and tempo map place the report on bars.",
            exists=True,
            dir_okay=False,
        ),
    ],
    stems_path: Annotated[
        Path,
        typer.Option(
            "--stems",
            metavar="STEMS.npz",
            help="The stem table `prepare` wrote.",
            exists=True,
            dir_okay=False,
        ),
    ],
    track: Annotated[
        str | None,
        typer.Option(
            "--track",
            metavar="NAME",
            help="The track of LINE.mid to check. Default: its one track with notes.",
        ),
    ] = None,
    stem: Annotated[
        str | None,
        typer.Option(
            "--stem",
            metavar="STEM",
            help="The stem to read the line against. Default: the one the track's name reads "
            "against.",
        ),
    ] = None,
    bar_range: Annotated[
        str | None,
        typer.Option("--bars", metavar="A-B", help="List only what lies in bars A to B."),
    ] = None,
) -> None:
    """List where a transcribed line and the recording's stem disagree.

    The notes the stem doesn't support and the stretches it sounds with no note are listed, never
    flagged: the exit code is 0 whatever is listed.
    """
    selected = _parse_bars(bar_range)
    midi = _read_midi(cover)
    if midi.type == 2:
        raise _fail(f"{cover}: a type 2 MIDI file's tracks share no timeline to place notes on")
    try:
        meter = bars.meter(midi)
    except bars.MeterError as exc:
        raise _fail(f"{cover}: {exc}") from exc
    tempo_map = notes.tempo_map(midi)
    line_midi = _read_timed(line_path)
    try:
        table = stems.load(stems_path)
    except stems.StemsError as exc:
        raise _fail(f"{stems_path}: {exc}") from exc
    try:
        line, others, chosen = _line_stem(line_midi, track, stem, table)
    except (evidence.EvidenceError, stems.StemsError) as exc:
        raise _fail(f"{line_path}: {exc}") from exc

    def in_range(seconds: float) -> bool:
        if selected is None:
            return True
        tick = notes.tick_in(tempo_map, meter.ticks_per_beat, seconds)
        return selected[0] <= bars.nearest(meter, tick)[0] <= selected[1]

    found, read = stems.items(table, chosen, line, others, in_range)
    typer.echo(stems.report(found, read, chosen, meter, tempo_map))


@app.command("read-stem")
def read_stem(
    stems_path: Annotated[
        Path,
        typer.Argument(
            metavar="STEMS.npz", help="The stem table `prepare` wrote.", exists=True, dir_okay=False
        ),
    ],
    cover: Annotated[
        Path,
        typer.Option(
            "--cover",
            metavar="COVER.mid",
            help="The cover whose meter and tempo map place the readings on bars.",
            exists=True,
            dir_okay=False,
        ),
    ],
    stem: Annotated[
        str,
        typer.Option(
            "--stem",
            metavar="STEM",
            help="The stem to read, or guitar-centre: a lead guitar, without the rhythm guitars "
            "doubled left and right.",
        ),
    ],
    bar_range: Annotated[str, typer.Option("--bars", metavar="A-B", help="The bars to read.")],
) -> None:
    """Print what a stem of the recording sounds in bars A to B, sixteenth by sixteenth.

    The table's own reading, with no transcription beside it: evidence for a bar already in
    doubt, never the answer key.
    """
    selected = _parse_bars(bar_range)
    assert selected is not None
    midi = _read_midi(cover)
    if midi.type == 2:
        raise _fail(f"{cover}: a type 2 MIDI file's tracks share no timeline to place notes on")
    try:
        meter = bars.meter(midi)
    except bars.MeterError as exc:
        raise _fail(f"{cover}: {exc}") from exc
    try:
        table = stems.load(stems_path)
        table.readable(stem)
    except stems.StemsError as exc:
        raise _fail(f"{stems_path}: {exc}") from exc
    typer.echo(stems.reading(table, stem, meter, notes.tempo_map(midi), selected))


@app.command("compare-repeats")
def compare_repeats(
    melody_path: Annotated[Path, typer.Argument(metavar="MELODY.mid", exists=True, dir_okay=False)],
    cover: Annotated[
        Path,
        typer.Option(
            "--cover",
            metavar="COVER.mid",
            help="The cover whose meter and tempo map place the report on bars.",
            exists=True,
            dir_okay=False,
        ),
    ],
    stems_path: Annotated[
        Path | None,
        typer.Option(
            "--stems",
            metavar="STEMS.npz",
            help="The stem table `prepare` wrote: what the vocals sound at each place decides "
            "what is listed and is printed beside it.",
            exists=True,
            dir_okay=False,
        ),
    ] = None,
) -> None:
    """List the melody's notes that one repeat of a phrase has and another lacks.

    Listed, never flagged: the words differ between verses, so a listed note can be sung in one
    repeat only. The exit code is 0 whatever is listed.
    """
    midi = _read_midi(cover)
    if midi.type == 2:
        raise _fail(f"{cover}: a type 2 MIDI file's tracks share no timeline to place notes on")
    try:
        meter = bars.meter(midi)
    except bars.MeterError as exc:
        raise _fail(f"{cover}: {exc}") from exc
    tempo_map = notes.tempo_map(midi)
    sung = _read_timed(melody_path)
    try:
        table = None if stems_path is None else stems.load(stems_path)
    except stems.StemsError as exc:
        raise _fail(f"{stems_path}: {exc}") from exc
    line = repeats.read(sung, meter, tempo_map)
    found = repeats.stretches(line, meter)
    listed = repeats.items(line, found, meter, tempo_map, table)
    typer.echo(repeats.report(line, found, listed, meter, tempo_map, table))


@app.command("check-piano")
def check_piano(
    score_path: Annotated[Path, _SCORE],
    cover: Annotated[Path, _COVER],
    source_path: Annotated[
        Path,
        typer.Option(
            "--source",
            metavar="SOURCE.mid",
            help="tsumugi's transcription, whose piano the score is read against.",
            exists=True,
            dir_okay=False,
        ),
    ],
    bar_range: Annotated[
        str, typer.Option("--bars", metavar="A-B", help="The bars the piano leads.")
    ],
    piano_track: Annotated[
        str,
        typer.Option("--piano-track", metavar="NAME", help="The track of the band's piano."),
    ] = backing.PIANO_TRACK,
) -> None:
    """List the band piano's notes in bars A to B that neither hand plays.

    For a section where both hands are the piano's part. Listed, never flagged: the exit code is
    0 whatever is listed.
    """
    selected = _parse_bars(bar_range)
    assert selected is not None
    midi, meter, score = _load(score_path, cover)
    source = _read_timed(source_path)
    try:
        found, read = piano_led.items(
            score, meter, notes.tempo_map(midi), source, piano_track, selected
        )
    except arrangement.ArrangementError as exc:
        raise _fail(f"{score_path}: {exc}") from exc
    except evidence.EvidenceError as exc:
        raise _fail(f"{source_path}: {exc}") from exc
    typer.echo(piano_led.report(found, read, meter))


@app.command("regrid")
def regrid_cover(
    cover: Annotated[Path, typer.Argument(metavar="COVER.mid", exists=True, dir_okay=False)],
    out: Annotated[Path, typer.Option("-o", "--out", help="The regridded copy to write.")],
) -> None:
    """Find the cover's tempo hiccups and write a copy with the song's bars on the grid.

    Only the tempo map and the ticks change; every note keeps its time in seconds.
    """
    _refuse_input(out, [cover], "--out")
    midi = _read_midi(cover)
    if midi.type == 2:
        raise _fail(f"{cover}: a type 2 MIDI file's tracks share no timeline to regrid")
    try:
        meter = bars.meter(midi)
    except bars.MeterError as exc:
        raise _fail(f"{cover}: {exc}") from exc
    spans = regrid.hiccups(midi, meter)
    try:
        files.write(out, regrid.repair(midi, spans).save)
    except OSError as exc:
        raise _fail(str(exc)) from exc
    for span in spans:
        old = ", ".join(f"{mido.tempo2bpm(tempo):.2f}" for tempo in span.tempos)
        typer.echo(
            f"bars {span.start // meter.bar_ticks + 1}-{span.end // meter.bar_ticks}: {old} BPM "
            f"-> {span.bars} bars at {mido.tempo2bpm(span.tempo):.2f}"
        )
    if not spans:
        typer.echo("no tempo hiccups")


@app.command("build-grid")
def build_grid(
    source: Annotated[Path, typer.Argument(metavar="SOURCE.mid", exists=True, dir_okay=False)],
    out: Annotated[Path, typer.Option("-o", "--out", help="The grid MIDI to write.")],
    tracks: Annotated[
        list[str],
        typer.Option(
            "--track",
            metavar="NAME",
            default_factory=lambda: list(grid.DEFAULT_TRACKS),
            help="A track of the transcription to copy, by name; repeat it for several. "
            f"Default: {', '.join(grid.DEFAULT_TRACKS)}.",
        ),
    ],
) -> None:
    """Build the tempo-grid cover of a transcription: its tempo map, chord markers and band."""
    _refuse_input(out, [source], "--out")
    midi = _read_midi(source)
    try:
        built = grid.build(midi, tracks)
    except grid.GridError as exc:
        raise _fail(f"{source}: {exc}") from exc
    try:
        files.write(out, built.save)
    except OSError as exc:
        raise _fail(str(exc)) from exc
    conductor, *copied = built.tracks
    count = [sum(m.type == kind for m in conductor) for kind in grid.CONDUCTOR]
    typer.echo(
        f"conductor: {count[0]} tempo changes, {count[1]} time signatures, {count[2]} markers"
    )
    for track in copied:
        played = sum(m.type == "note_on" and m.velocity > 0 for m in track)
        typer.echo(f"{track.name}: {played} notes")
