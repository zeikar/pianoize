"""The room the piano is heard in. The SoundFont is recorded close and dry, and it sends almost
nothing to FluidSynth's own reverb, so the render is convolved with a small hall made here."""

import numpy as np

SECONDS = 1.7  # the tail's fall by 60 dB
HIGHS_SECONDS = 0.45 * SECONDS  # highs die sooner, as air and walls take them
GAP = 0.017  # seconds before the room answers, which keeps the attacks clear
LEVEL_DB = -12.5  # the room against the piano itself; about -10 dB once heard on a song
_CROSSOVER = 2500.0  # Hz, where the highs begin
_LOW_CUT = 180.0  # Hz; bass in the tail muddies the left hand
_SWELL = 0.008  # seconds the tail takes to rise


def impulse(rate: int, channels: int) -> np.ndarray:
    """The room's answer to one click: noise falling away, its own in each channel for width.
    The seed is fixed, so the same render sounds the same."""
    n = round(SECONDS * rate)
    t = np.arange(n)[:, None] / rate
    noise = np.random.default_rng(0).standard_normal((n, channels))
    spectrum = np.fft.rfft(noise, axis=0)
    hz = np.fft.rfftfreq(n, 1 / rate)[:, None]
    spectrum *= hz**2 / np.sqrt(hz**4 + _LOW_CUT**4)
    low = 1 / np.sqrt(1 + (hz / _CROSSOVER) ** 4)
    lows = np.fft.irfft(spectrum * low, n, axis=0)
    highs = np.fft.irfft(spectrum * (1 - low), n, axis=0)
    tail = lows * 10 ** (-3 * t / SECONDS) + highs * 10 ** (-3 * t / HIGHS_SECONDS)
    tail *= np.minimum(1, t / _SWELL)
    tail *= 10 ** (LEVEL_DB / 20) / np.sqrt((tail**2).sum(axis=0))
    return np.concatenate([np.zeros((round(GAP * rate), channels)), tail])


def add(audio: np.ndarray, rate: int) -> np.ndarray:
    """`audio`, frames by channels, with the room's sound added. The length stays: FluidSynth
    leaves about 3 s after the MIDI's end, where the tail runs out."""
    room = impulse(rate, audio.shape[1])
    # A power of two, which the FFT is quick on, long enough that the tail doesn't wrap around.
    size = 1 << (len(audio) + len(room) - 2).bit_length()
    out = audio.astype(np.float64)
    for c in range(audio.shape[1]):
        product = np.fft.rfft(audio[:, c], size) * np.fft.rfft(room[:, c], size)
        out[:, c] += np.fft.irfft(product, size)[: len(audio)]
    return out
