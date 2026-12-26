"""`extract-nds`, on ROMs built here byte by byte: no game data is read."""

import struct

import mido
import numpy as np
import pytest
from typer.testing import CliRunner

from pianoize import nds
from pianoize.cli import app

RATE = 16384
ROOT = 69  # the key every sample here is mapped to
# The bank's programs.
AT_PITCH, OCTAVE_DOWN, DRUMS, SQUARE, TORN, HALF_CLEAR, MOSTLY_CLEAR, HALF_MISSING = range(8)


def _varlen(value: int) -> bytes:
    out = [value & 0x7F]
    while value := value >> 7:
        out.insert(0, value & 0x7F | 0x80)
    return bytes(out)


def note(key: int, length: int, velocity: int = 100) -> bytes:
    return bytes([key, velocity]) + _varlen(length)


def rest(length: int) -> bytes:
    return b"\x80" + _varlen(length)


def program(number: int) -> bytes:
    return b"\x81" + _varlen(number)


def tempo(bpm: int) -> bytes:
    return b"\xe1" + struct.pack("<H", bpm)


def jump(at: int) -> bytes:
    return b"\x94" + struct.pack("<I", at)[:3]


END = b"\xff"


def tracks(*bodies) -> bytes:
    """The sequence's data: a first track that opens the others, each body bytes or a function of
    where it starts."""
    head = 3 + 5 * (len(bodies) - 1)
    # Each body's size doesn't depend on its start, so a dry run at 0 gives them.
    sizes = [len(body(0) if callable(body) else body) for body in bodies]
    starts = [head + sum(sizes[:n]) for n in range(len(bodies))]
    out = b"\xfe\xff\xff"
    for number, start in list(enumerate(starts))[1:]:
        out += bytes([0x93, number]) + struct.pack("<I", start)[:3]
    for body, start in zip(bodies, starts, strict=True):
        out += body(start) if callable(body) else body
    return out


def _sequence(data: bytes) -> bytes:
    return b"SSEQ" + bytes(12) + b"DATA" + struct.pack("<II", 12 + len(data), 0x1C) + data


def _sine(key: float) -> bytes:
    seconds = np.arange(8192) / RATE
    wave = np.sin(2 * np.pi * 440 * 2 ** ((key - 69) / 12) * seconds)
    return (wave * 20000).astype("<i2").tobytes()


def _waves() -> bytes:
    samples = [
        struct.pack("<BBHHHI", 1, 1, RATE, 0, 0, len(data) // 4) + data
        for data in map(_sine, (ROOT, ROOT - 12, ROOT + 12, ROOT + 5, ROOT - 12))
    ]
    out, at = b"", 0x3C + 4 * len(samples)
    for sample in samples:
        out += struct.pack("<I", at)
        at += len(sample)
    return b"SWAR" + bytes(0x34) + struct.pack("<I", len(samples)) + out + b"".join(samples)


def _bank() -> bytes:
    def plays(wave: int) -> bytes:
        return struct.pack("<HH", wave, 0) + bytes([ROOT, 127, 127, 127, 127, 64])

    drums = bytes([36, 38]) + b"".join(struct.pack("<H", 1) + plays(0) for _ in range(3))

    def split(*waves: int) -> bytes:  # a sample up to B4, one up to B5 and one above it
        ends = bytes([71, 83, 127][: len(waves) - 1]) + b"\x7f"
        return ends.ljust(8, b"\0") + b"".join(struct.pack("<H", 1) + plays(w) for w in waves)

    entries = [(1, plays(0)), (1, plays(1)), (16, drums), (2, plays(0))]
    entries += [(17, split(1, 0)), (17, split(1, 3)), (17, split(1, 4, 3)), (17, split(0, 60000))]
    table, body, at = b"", b"", 0x3C + 4 * len(entries)
    for kind, data in entries:
        table += struct.pack("<I", kind | (at + len(body)) << 8)
        body += data
    return b"SBNK" + bytes(0x34) + struct.pack("<I", len(entries)) + table + body


def _table(records: list[bytes], start: int) -> bytes:
    """A count, an offset per record from the block's start, then the records."""
    at = start + 4 + 4 * len(records)
    out = struct.pack("<I", len(records))
    for record in records:
        out += struct.pack("<I", at)
        at += len(record)
    return out + b"".join(records)


def _archive(songs: dict[str, bytes], named: bool) -> bytes:
    contents = [_sequence(data) for data in songs.values()] + [_bank(), _waves()]
    count = len(songs)
    info_tables = {
        0: [struct.pack("<HHHBBBBH", n, 0, 0, 127, 0, 0, 0, 0) for n in range(count)],
        2: [struct.pack("<HHHHHH", count, 0, 0, 0xFFFF, 0xFFFF, 0xFFFF)],
        3: [struct.pack("<HH", count + 1, 0)],
    }

    def block(magic: bytes, tables: dict[int, list[bytes]]) -> bytes:
        body, offsets = b"", []
        for kind in range(8):
            offsets.append(0x40 + len(body))
            body += _table(tables.get(kind, []), offsets[-1])
        return magic + bytes(4) + struct.pack("<8I", *offsets) + bytes(0x18) + body

    symbols = block(b"SYMB", {0: [name.encode() + b"\0" for name in songs]}) if named else b""
    info = block(b"INFO", info_tables)
    symbols_at = 0x40
    info_at = symbols_at + len(symbols)
    table_at = info_at + len(info)
    at = table_at + 12 + 16 * len(contents)
    table = b"FAT " + struct.pack("<II", 0, len(contents))
    for data in contents:
        table += struct.pack("<IIII", at, len(data), 0, 0)
        at += len(data)
    header = b"SDAT" + bytes(12)
    header += struct.pack("<6I", symbols_at if named else 0, 0, info_at, 0, table_at, 0)
    return header.ljust(0x40, b"\0") + symbols + info + table + b"".join(contents)


@pytest.fixture
def rom(tmp_path):
    def build(songs: dict[str, bytes], named: bool = True):
        other, archive = b"another file", _archive(songs, named)
        header = bytearray(0x200)
        start = 0x200 + 16
        files = struct.pack(
            "<IIII", start, start + len(other), start + len(other), start + len(other + archive)
        )
        struct.pack_into("<II", header, 0x48, 0x200, len(files))
        path = tmp_path / "game.nds"
        path.write_bytes(bytes(header) + files + other + archive)
        return path

    return build


def _run(*args):
    return CliRunner().invoke(app, ["extract-nds", *map(str, args)])


def _notes(track: mido.MidiTrack) -> list[tuple[int, int, int]]:
    """(tick at 48 to a beat, length, pitch) of each note."""
    now, sounding, found = 0, {}, []
    for message in track:
        now += message.time
        if message.type == "note_on":
            sounding[message.note] = now
        elif message.type == "note_off":
            start = sounding.pop(message.note)
            found.append((start // 10, (now - start) // 10, message.note))
    return sorted(found)


def _extract(path, out, *options) -> dict[str, mido.MidiTrack]:
    result = _run(path, "--song", "SEQ_A", "-o", out, *options)
    assert result.exit_code == 0, result.output
    return {track.name: track for track in mido.MidiFile(out / "source.mid").tracks}


def test_each_track_and_program_is_a_voice_at_the_pitch_it_sounds(rom, tmp_path):
    lead = tempo(150) + program(AT_PITCH) + note(72, 24) + note(74, 24)
    lead += program(OCTAVE_DOWN) + note(76, 48) + END
    drums = program(DRUMS) + note(36, 48) + note(38, 48) + END
    square = program(SQUARE) + note(60, 96) + END
    path = rom({"SEQ_A": tracks(lead, drums, square)})
    found = _extract(path, tmp_path / "song", "--meter", "3/4")
    assert list(found) == ["tempo", "t00-p000", "t00-p001", "t02-p003", "drums"]
    assert _notes(found["t00-p000"]) == [(0, 24, 72), (24, 24, 74)]
    assert _notes(found["t00-p001"]) == [(48, 48, 64)]  # written E5, its sample an octave lower
    assert _notes(found["t02-p003"]) == [(0, 96, 60)]
    assert _notes(found["drums"]) == [(0, 48, 36), (48, 48, 38)]
    assert {m.channel for m in found["drums"] if m.type == "note_on"} == {9}
    [change] = [m for m in found["tempo"] if m.type == "set_tempo"]
    [meter] = [m for m in found["tempo"] if m.type == "time_signature"]
    assert change.tempo == 400000 and (meter.numerator, meter.denominator) == (3, 4)


@pytest.mark.parametrize(
    ("instrument", "keys"),
    [
        (TORN, (67, 76)),  # one sample an octave down and one at pitch: the measuring is wrong
        (HALF_CLEAR, (67, 76)),  # one clear sample of two could be a misreading
        (MOSTLY_CLEAR, (55, 64)),  # two of three, so the unclear one goes with them
    ],
)
def test_an_instrument_moves_whole_or_not_at_all(rom, tmp_path, instrument, keys):
    line = program(instrument) + note(67, 48) + note(76, 48) + END  # each side of the split
    found = _extract(rom({"SEQ_A": tracks(line)}), tmp_path / "song")
    assert _notes(found[f"t00-p{instrument:03d}"]) == [(0, 48, keys[0]), (48, 48, keys[1])]


def test_a_sample_that_cannot_be_read_stops_nothing(rom, tmp_path):
    path = rom({"SEQ_A": tracks(program(HALF_MISSING) + note(67, 48) + END)})
    assert _notes(_extract(path, tmp_path / "song")["t00-p007"]) == [(0, 48, 67)]


def test_the_loop_plays_once_and_a_shorter_one_goes_round(rom, tmp_path):
    def looped(intro: bytes, body: bytes):
        return lambda start: intro + body + jump(start + len(intro))

    long = looped(program(AT_PITCH) + note(60, 48), note(62, 96) + note(64, 96))
    short = looped(program(SQUARE) + rest(48), note(48, 96))
    path = rom({"SEQ_A": tracks(long, short)})
    result = _run(path, "--song", "SEQ_A", "-o", tmp_path / "song", "--meter", "2/4")
    assert "loop: 2 bars, from 0.5 bars in to 2.5; played once" in result.stdout
    found = {track.name: track for track in mido.MidiFile(tmp_path / "song/source.mid").tracks}
    assert _notes(found["t00-p000"]) == [(0, 48, 60), (48, 96, 62), (144, 96, 64)]
    assert _notes(found["t01-p003"]) == [(48, 96, 48), (144, 96, 48)]


def test_calls_repeats_transposes_and_chords_play_as_the_driver_plays_them(rom, tmp_path):
    def body(start: int) -> bytes:
        repeated = b"\xd4\x02" + note(60, 12) + b"\xfc"
        chord = b"\xc7\x00" + note(64, 24) + note(67, 24) + rest(24) + b"\xc7\x01"
        called = b"\xc3\x02" + note(60, 12) + b"\xfd"  # up two semitones, then back
        head = program(AT_PITCH) + repeated + chord
        return head + b"\x95" + struct.pack("<I", start + len(head) + 5)[:3] + END + called

    found = _extract(rom({"SEQ_A": tracks(body)}), tmp_path / "song")
    assert _notes(found["t00-p000"]) == [
        (0, 12, 60), (12, 12, 60), (24, 24, 64), (24, 24, 67), (48, 12, 62),
    ]  # fmt: skip


def test_an_echo_is_left_out_and_a_harmony_kept(rom, tmp_path):
    tune = [60, 62, 64, 65, 67, 69, 71, 72]
    line = b"".join(note(key, 24) for key in tune)
    third = b"".join(note(key - 3, 24) for key in tune)
    quiet = b"".join(note(key, 24, 60) for key in tune)
    path = rom(
        {
            "SEQ_A": tracks(
                program(AT_PITCH) + line + END,
                program(AT_PITCH) + third + END,
                program(AT_PITCH) + rest(12) + quiet + END,
            )
        }
    )
    result = _run(path, "--song", "SEQ_A", "-o", tmp_path / "song")
    assert "left out: t02-p000, an echo of t00-p000 0.25 beats late" in result.stdout
    names = [track.name for track in mido.MidiFile(tmp_path / "song" / "source.mid").tracks]
    assert names == ["tempo", "t00-p000", "t01-p000"]


def test_an_echo_of_a_track_that_changes_instrument_is_left_out(rom, tmp_path):
    first = b"".join(note(key, 24) for key in (60, 62, 64, 65))
    second = b"".join(note(key, 24) for key in (67, 69, 71, 72))
    quiet = b"".join(note(key, 24, 60) for key in (60, 62, 64, 65, 67, 69, 71, 72))
    path = rom(
        {
            "SEQ_A": tracks(
                program(AT_PITCH) + first + program(SQUARE) + second + END,
                program(AT_PITCH) + rest(12) + quiet + END,
            )
        }
    )
    result = _run(path, "--song", "SEQ_A", "-o", tmp_path / "song")
    assert "left out: t01-p000, an echo of t00 0.25 beats late" in result.stdout
    names = [track.name for track in mido.MidiFile(tmp_path / "song" / "source.mid").tracks]
    assert names == ["tempo", "t00-p000", "t00-p003"]


def test_a_louder_repeat_is_no_echo_whatever_else_the_track_plays(rom, tmp_path):
    keys = (60, 62, 64, 65, 67, 69, 71, 72)
    soft = b"".join(note(key, 24, 60) for key in keys)
    loud = b"".join(note(key, 24, 120) for key in keys)
    answer = b"".join(note(key, 24, 80) for key in keys)
    path = rom(
        {
            "SEQ_A": tracks(
                program(AT_PITCH) + soft + program(SQUARE) + loud + END,
                program(AT_PITCH) + rest(12) + answer + END,
            )
        }
    )
    result = _run(path, "--song", "SEQ_A", "-o", tmp_path / "song")
    assert result.exit_code == 0 and "left out" not in result.stdout


def test_a_doubled_repeated_note_is_no_echo(rom, tmp_path):
    line = program(AT_PITCH) + note(60, 24) * 16 + END
    result = _run(rom({"SEQ_A": tracks(line, line)}), "--song", "SEQ_A", "-o", tmp_path / "song")
    assert result.exit_code == 0 and "left out" not in result.stdout


def test_a_pickup_puts_the_first_downbeat_on_a_bar_line(rom, tmp_path):
    body = program(AT_PITCH) + note(67, 48) + tempo(90) + note(60, 192) + note(62, 192) + END
    path = rom({"SEQ_A": tracks(body)})
    plain = _run(path, "--song", "SEQ_A", "-o", tmp_path / "plain")
    assert "weight by beat: 1 11%, 2 89%, 3 0%, 4 0%" in plain.stdout
    out = tmp_path / "song"
    result = _run(path, "--song", "SEQ_A", "-o", out, "--pickup", 1)
    assert "weight by beat: 1 89%, 2 0%, 3 0%, 4 11%" in result.stdout
    found = {track.name: track for track in mido.MidiFile(out / "source.mid").tracks}
    assert _notes(found["t00-p000"]) == [(144, 48, 67), (192, 192, 60), (384, 192, 62)]
    assert [(m.time, m.tempo) for m in found["tempo"] if m.type == "set_tempo"] == [
        (0, 500000), (1920, mido.bpm2tempo(90)),
    ]  # fmt: skip


def test_of_two_tempos_on_one_tick_the_later_command_holds(rom):
    result = _run(rom({"SEQ_A": tracks(tempo(240) + tempo(60) + note(60, 96) + END)}))
    assert result.stdout.startswith("SEQ_A  0:02  60 bpm")


def test_a_track_opens_others_at_its_own_time(rom, tmp_path):
    def first(start: int) -> bytes:
        second = start + len(rest(96)) + 5 + 1
        return rest(96) + b"\x93\x01" + struct.pack("<I", second)[:3] + END + note(60, 48) + END

    found = _extract(rom({"SEQ_A": tracks(first)}), tmp_path / "song")
    assert _notes(found["t01-p000"]) == [(96, 48, 60)]


def test_a_key_struck_while_it_sounds_ends_there_and_ties_join(rom, tmp_path):
    overlap = b"\xc7\x00" + note(60, 96) + rest(48) + note(60, 96) + rest(96) + b"\xc7\x01"
    tied = b"\xc8\x01" + note(64, 24) + note(64, 24) + END
    path = rom({"SEQ_A": tracks(program(AT_PITCH) + overlap + tied)})
    found = _extract(path, tmp_path / "song")
    assert _notes(found["t00-p000"]) == [(0, 48, 60), (48, 96, 60), (144, 48, 64)]


def test_of_two_strikes_of_a_key_at_once_the_longer_is_kept(rom, tmp_path):
    both = b"\xc7\x00" + note(60, 24) + note(60, 96) + note(60, 48) + END
    found = _extract(rom({"SEQ_A": tracks(program(AT_PITCH) + both)}), tmp_path / "song")
    assert _notes(found["t00-p000"]) == [(0, 96, 60)]


def test_tracks_keep_channels_of_their_own(rom, tmp_path):
    line = program(AT_PITCH) + note(60, 48) + END
    found = _extract(rom({"SEQ_A": tracks(*[line] * 12)}), tmp_path / "song")
    channels = [m.channel for track in found.values() for m in track if m.type == "note_on"]
    assert len(channels) == len(set(channels)) == 12 and 9 not in channels


def test_the_same_rom_gives_the_same_bytes(rom, tmp_path):
    path = rom({"SEQ_A": tracks(program(OCTAVE_DOWN) + note(60, 48) + END)})
    for name in ("one", "two"):
        _extract(path, tmp_path / name)
    one, two = (tmp_path / name / "source.mid" for name in ("one", "two"))
    assert one.read_bytes() == two.read_bytes()


def test_the_extract_feeds_the_grid_and_the_dump(rom, tmp_path):
    path = rom({"SEQ_A": tracks(program(AT_PITCH) + note(60, 96) + note(64, 96) + END)})
    out = tmp_path / "song"
    _extract(path, out)
    source, grid = str(out / "source.mid"), str(out / "grid.mid")
    runner = CliRunner()
    built = runner.invoke(app, ["build-grid", source, "-o", grid, "--track", "t00-p000"])
    assert built.exit_code == 0, built.output
    dumped = runner.invoke(app, ["dump-bars", grid, "--source", source, "--every-bar"])
    assert dumped.exit_code == 0, dumped.output
    assert "I t00-p000" in dumped.stdout and "C4" in dumped.stdout


def test_the_list_names_every_sequence_and_says_which_cannot_be_read(rom):
    songs = {
        "SEQ_A": tracks(tempo(60) + program(AT_PITCH) + note(60, 96) + END),
        "SEQ_RANDOM": tracks(b"\xa0" + note(60, 0) + END),
        "SEQ_CUT": tracks(note(60, 48)),
        "SEQ_SLOW": tracks(tempo(1) + note(60, 48) + END),
    }
    result = _run(rom(songs))
    assert result.exit_code == 0
    first, random, cut, slow = result.stdout.splitlines()
    assert slow == "SEQ_SLOW  cannot be read: a tempo of 1 bpm"
    assert first == "SEQ_A  0:02  60 bpm  1 tracks  1 notes  ends"
    assert random.startswith("SEQ_RANDOM  cannot be read: it plays by random numbers")
    assert cut.startswith("SEQ_CUT  cannot be read: ")
    unnamed = _run(rom({"SEQ_A": songs["SEQ_A"]}, named=False))
    assert unnamed.stdout.startswith("seq0000  0:02")


def test_what_it_refuses(rom, tmp_path):
    path = rom({"SEQ_A": tracks(program(AT_PITCH) + note(60, 48) + END)})
    out = tmp_path / "song"
    assert _run(path, "--song", "SEQ_A").exit_code == 2
    assert _run(path, "--song", "SEQ_B", "-o", out).exit_code == 2
    for wrong in (["--meter", "waltz"], ["--meter", "300/4"], ["--pickup", 4], ["--pickup", 0.3]):
        assert _run(path, "--song", "SEQ_A", "-o", out, *wrong).exit_code == 2, wrong
    assert not out.exists()
    _extract(path, out)
    again = _run(path, "--song", "SEQ_A", "-o", out)
    assert again.exit_code == 1 and "source.mid exists" in again.output
    junk = tmp_path / "junk.nds"
    for data in (b"", b"no ROM" * 200):
        junk.write_bytes(data)
        refused = _run(junk)
        assert refused.exit_code == 1 and refused.output.startswith(f"error: {junk}: ")


def test_each_sample_format_decodes_to_its_wave():
    def waves(form: int, data: bytes) -> bytes:
        header = struct.pack("<BBHHHI", form, 0, RATE, 0, 0, len(data) // 4)
        return bytes(0x3C) + struct.pack("<I", 0x40) + header + data

    eight, rate = nds._wave(waves(0, bytes([0, 100, 156, 0])), 0)
    assert rate == RATE and eight.tolist() == [0, 100, -100, 0]
    sixteen, _ = nds._wave(waves(1, struct.pack("<2h", -300, 300)), 0)
    assert sixteen.tolist() == [-300, 300]
    # ADPCM from 0 at step 7: code 7 adds 0 + 1 + 3 + 7, then code 8, at step 16, takes 2 away.
    packed, _ = nds._wave(waves(2, struct.pack("<hBB", 0, 0, 0) + bytes([0x87, 0, 0, 0])), 0)
    assert packed[:2].tolist() == [11, 9]


@pytest.mark.parametrize(("sounds", "octaves"), [(69, 0), (57, -1), (45, -2), (81, 1), (62, None)])
def test_octaves_off_is_clear_only_for_whole_octaves(sounds, octaves):
    samples = np.frombuffer(_sine(sounds), "<i2").astype(float)
    assert nds.octaves_off(samples, RATE, ROOT) == octaves


def test_a_little_of_the_octave_below_is_not_clear():
    written = np.frombuffer(_sine(69), "<i2").astype(float)
    below = np.frombuffer(_sine(57), "<i2").astype(float)
    assert nds.octaves_off(written + 0.3 * below, RATE, ROOT) is None
