"""Measures a song's separated stems into pianoize's stem table, `stems.npz`, which
`pianoize.stems.load` reads: `python stem_worker.py --stems DIR --out FILE`, DIR holding the stem
splitter's `<name>_<stem>.wav` at 44.1 kHz.

tsumugi's interpreter runs it, after tsumugi's stem splitter, so it imports only what that
environment holds (numpy, scipy, soundfile, librosa) and nothing of pianoize, which is not installed
there. It sits alone in its directory because the interpreter puts a script's directory first on
sys.path, where pianoize's module names (`notes`, `files`, `cli`) would shadow the libraries'."""

import argparse
import sys
from pathlib import Path

import librosa
import numpy as np
import soundfile
from scipy.ndimage import uniform_filter

VERSION = 1
SAMPLE_RATE = 44100  # the splitter's
HOP = 512
LOW_PITCH = 36  # C2, the levels' first row
SEMITONES = 72  # C2 to B7
BINS_PER_SEMITONE = 3
LEVEL_STEMS = ("guitar", "other", "piano")
# pyin's rate and hop, a frame of the same length as HOP at SAMPLE_RATE.
PITCH_RATE = 22050
PITCH_HOP = 256
PITCH_FRAME = 2048
VOCALS_LOW, VOCALS_HIGH = 45, 84  # A2 to C6, the range pyin tracks
# D3, over a rhythm guitar's low roots, to A6, the 24th fret's E6 with room for a bend.
CENTRE_LOW, CENTRE_HIGH = 50, 93
CENTRE_FFT = 4096
CENTRE_HOP = 1024
CENTRE_SMOOTH = (3, 7)  # bins by frames the channels' likeness is averaged over


def find(directory: Path, stem: str) -> Path:
    found = sorted(directory.glob(f"*_{stem}.wav"))
    if len(found) != 1:
        sys.exit(f"stem worker: expected one *_{stem}.wav in {directory}, found {len(found)}")
    return found[0]


def read(path: Path) -> np.ndarray:
    """The WAV at `path`, samples by channels."""
    signal, rate = soundfile.read(path, dtype="float32", always_2d=True)
    if rate != SAMPLE_RATE:
        sys.exit(f"stem worker: {path} is at {rate} Hz, not the splitter's {SAMPLE_RATE}")
    return signal


def centre(signal: np.ndarray) -> np.ndarray:
    """What the two channels share: each cell of their average's spectrum times the square of the
    channels' likeness around it, 1 where they are the same and 0 where unrelated. Rhythm guitars
    doubled left and right drop out, and a lead panned to the middle stays."""
    left, right = (
        librosa.stft(channel, n_fft=CENTRE_FFT, hop_length=CENTRE_HOP)
        for channel in (signal[:, 0], signal[:, -1])
    )
    shared = uniform_filter((left * right.conj()).real, CENTRE_SMOOTH)
    power = uniform_filter(np.abs(left) ** 2 + np.abs(right) ** 2, CENTRE_SMOOTH)
    likeness = np.clip(2 * shared / np.maximum(power, 1e-12), 0, 1)
    middle = (left + right) / 2 * likeness**2
    return librosa.istft(middle, hop_length=CENTRE_HOP, length=len(signal))


def semitones(signal: np.ndarray) -> np.ndarray:
    """Each semitone's amplitude per frame, the loudest of its three constant-Q bins, the first
    bin a third of a semitone under C2 so each semitone's middle bin is centred on it."""
    bins = librosa.cqt(
        signal,
        sr=SAMPLE_RATE,
        hop_length=HOP,
        fmin=librosa.midi_to_hz(LOW_PITCH - 1 / BINS_PER_SEMITONE),
        n_bins=SEMITONES * BINS_PER_SEMITONE,
        bins_per_octave=12 * BINS_PER_SEMITONE,
    )
    return np.abs(bins).reshape(SEMITONES, BINS_PER_SEMITONE, -1).max(axis=1)


def voice(signal: np.ndarray, low: int, high: int) -> tuple[np.ndarray, np.ndarray]:
    """One voice's pitch per frame as a fractional MIDI number from `low` to `high`, NaN where
    unvoiced, and its RMS."""
    signal = librosa.resample(signal, orig_sr=SAMPLE_RATE, target_sr=PITCH_RATE)
    f0, _, _ = librosa.pyin(
        signal,
        fmin=librosa.midi_to_hz(low),
        fmax=librosa.midi_to_hz(high),
        sr=PITCH_RATE,
        frame_length=PITCH_FRAME,
        hop_length=PITCH_HOP,
    )
    rms = librosa.feature.rms(y=signal, frame_length=PITCH_FRAME, hop_length=PITCH_HOP)[0]
    return librosa.hz_to_midi(f0).astype(np.float32), rms


def scaled(amplitude: np.ndarray) -> np.ndarray:
    """Amplitudes as the table's bytes, half-dB steps under the loudest: 255 is 0 dB, 0 is
    -127.5 dB or less. A silent stem is all zeros."""
    loudest = amplitude.max()
    if loudest == 0:
        return np.zeros(amplitude.shape, np.uint8)
    with np.errstate(divide="ignore"):  # a silent cell is -inf dB, clipped to 0
        decibels = 20 * np.log10(amplitude / loudest)
    return np.clip(np.round(255 + 2 * decibels), 0, 255).astype(np.uint8)


def main() -> None:
    parser = argparse.ArgumentParser(description="Measure separated stems into stems.npz.")
    parser.add_argument("--stems", type=Path, required=True, metavar="DIR")
    parser.add_argument("--out", type=Path, required=True, metavar="FILE")
    args = parser.parse_args()
    # Found first, so a missing stem fails before the minutes of measuring.
    paths = {stem: find(args.stems, stem) for stem in (*LEVEL_STEMS, "vocals")}
    levels = {stem: semitones(read(paths[stem]).mean(axis=1)) for stem in LEVEL_STEMS}
    pitch, rms = voice(read(paths["vocals"]).mean(axis=1), VOCALS_LOW, VOCALS_HIGH)
    lead, lead_rms = voice(centre(read(paths["guitar"])), CENTRE_LOW, CENTRE_HIGH)
    # The readings' frame counts differ by the last frame or so; cut before scaling, so each
    # stem's loudest is in the table.
    tracks = (pitch, rms, lead, lead_rms)
    frames = min(*map(len, tracks), *(rows.shape[1] for rows in levels.values()))
    # Written to the file object, as savez_compressed adds `.npz` to a name without it.
    with args.out.open("wb") as out:
        np.savez_compressed(
            out,
            version=VERSION,
            frame_seconds=HOP / SAMPLE_RATE,
            low_pitch=LOW_PITCH,
            **{stem: scaled(rows[:, :frames]) for stem, rows in levels.items()},
            vocals_pitch=pitch[:frames],
            vocals_low=VOCALS_LOW,
            vocals_high=VOCALS_HIGH,
            vocals_level=scaled(rms[:frames]),
            guitar_centre_pitch=lead[:frames],
            guitar_centre_level=scaled(lead_rms[:frames]),
        )
    print(f"{args.out}: {frames} frames")


if __name__ == "__main__":
    main()
