"""MIDI to audio through the FluidSynth CLI, which pianoize runs as a separately installed tool."""

import shutil
import subprocess
import tempfile
from pathlib import Path

import mido
import numpy as np
import soundfile

from . import reverb

DRUM_CHANNEL = 9


class RenderError(Exception):
    pass


def without_drums(midi: mido.MidiFile) -> mido.MidiFile:
    """A copy with no note on the drum channel, which a piano would play as pitches."""
    out = mido.MidiFile(type=midi.type, ticks_per_beat=midi.ticks_per_beat)
    for track in midi.tracks:
        kept, waited = mido.MidiTrack(), 0
        for message in track:
            waited += message.time
            if getattr(message, "channel", None) != DRUM_CHANNEL:
                kept.append(message.copy(time=waited))
                waited = 0
        out.tracks.append(kept)
    return out


def normalize(midi: mido.MidiFile) -> mido.MidiFile:
    """Make a one-preset SoundFont play every note as its piano.

    Such a font is silent on other programs and plays drums on channel 10, so programs and
    banks are zeroed and the drum channel is moved. Channels are kept apart: overlapping
    same-pitch notes and each channel's sustain pedal only work if they stay on their own.
    """
    out = mido.MidiFile(type=midi.type, ticks_per_beat=midi.ticks_per_beat)
    used = {m.channel for track in midi.tracks for m in track if hasattr(m, "channel")}
    free = None
    if DRUM_CHANNEL in used:
        free = next((c for c in range(16) if c not in used), None)
        if free is None:
            raise RenderError("every MIDI channel is in use, so the drum channel cannot move")
    noted = set()
    for track in midi.tracks:
        copy = mido.MidiTrack()
        for message in track:
            message = message.copy()
            if hasattr(message, "channel"):
                if message.channel == DRUM_CHANNEL:
                    message.channel = free
                if message.type == "program_change":
                    message.program = 0
                elif message.type == "control_change" and message.control in (0, 32):
                    message.value = 0
                elif message.type == "note_on":
                    noted.add(message.channel)
            copy.append(message)
        out.tracks.append(copy)
    if out.tracks:
        for channel in sorted(noted, reverse=True):
            out.tracks[0].insert(0, mido.Message("program_change", channel=channel, program=0))
    return out


def render(
    midi: mido.MidiFile,
    wav: Path,
    soundfont: Path,
    fluidsynth: str = "fluidsynth",
    gain: float = 0.5,
    sample_rate: int = 44100,
) -> float:
    """Render `midi` to `wav`, in the reverb's room, and return the peak amplitude."""
    binary = shutil.which(fluidsynth)
    if binary is None:
        raise RenderError(f"{fluidsynth} not found on PATH; install FluidSynth")
    # The scratch directory sits beside the destination, so the final replace is atomic and a
    # failed render leaves any existing destination as it was.
    with tempfile.TemporaryDirectory(dir=wav.parent, prefix=".render-") as tmp:
        mid = Path(tmp) / "normalized.mid"
        partial = Path(tmp) / "out.wav"
        normalize(midi).save(mid)
        command = [
            binary, "-ni", "-q", "-R", "0", "-C", "0", "-g", str(gain), "-r", str(sample_rate),
            "-T", "wav", "-F", str(partial), str(soundfont), str(mid),
        ]  # fmt: skip
        try:
            subprocess.run(command, check=True, capture_output=True, text=True)
        except subprocess.CalledProcessError as exc:
            raise RenderError(
                f"{fluidsynth} failed ({exc.returncode}): {exc.stderr.strip()}"
            ) from exc
        except OSError as exc:
            raise RenderError(f"cannot run {fluidsynth}: {exc}") from exc
        dry, rate = _read(partial, fluidsynth)
        wet = reverb.add(dry, rate)
        # Either can clip: FluidSynth's own 16-bit file, or the sum with the room.
        peak = max(float(abs(dry).max()), float(abs(wet).max()))
        try:
            soundfile.write(partial, wet, rate, subtype=soundfile.info(partial).subtype)
        except RuntimeError as exc:  # soundfile's LibsndfileError, a full disk's for one
            raise RenderError(f"cannot write the audio beside {wav}: {exc}") from exc
        partial.replace(wav)
    return peak


def _read(wav: Path, fluidsynth: str) -> tuple[np.ndarray, int]:
    try:
        audio, rate = soundfile.read(wav, always_2d=True)
    except (OSError, RuntimeError) as exc:  # soundfile raises LibsndfileError, a RuntimeError
        raise RenderError(f"{fluidsynth} wrote no readable audio to {wav}: {exc}") from exc
    if audio.size == 0:
        raise RenderError(f"{fluidsynth} wrote no audio to {wav}")
    if not audio.any():
        raise RenderError(f"the render is silent; check the soundfont and its program: {wav}")
    return audio, rate
