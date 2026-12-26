import numpy as np
import pytest

from pianoize import reverb

RATE = 44100


def _click(seconds: float = 3.0) -> np.ndarray:
    audio = np.zeros((round(seconds * RATE), 2))
    audio[0] = 0.5
    return audio


def _db(audio: np.ndarray) -> float:
    return 10 * np.log10((audio**2).sum())


def test_the_sound_itself_and_the_length_stay():
    out = reverb.add(_click(), RATE)

    assert out.shape == _click().shape
    assert out[0] == pytest.approx([0.5, 0.5])
    assert abs(out[1 : round(reverb.GAP * RATE)]).max() < 1e-9


def test_the_room_answers_at_its_level_and_dies_away():
    out = reverb.add(_click(), RATE)
    room = out - _click()

    assert _db(room) - _db(_click()) == pytest.approx(reverb.LEVEL_DB, abs=0.1)
    tenth = RATE // 10
    early, late = room[tenth : 2 * tenth], room[10 * tenth : 11 * tenth]
    assert _db(late) < _db(early) - 25
    assert abs(room[round((reverb.GAP + reverb.SECONDS) * RATE) + 1 :]).max() < 1e-9


def test_the_two_channels_answer_differently_and_a_rerun_the_same():
    out = reverb.add(_click(), RATE)

    assert abs(np.corrcoef(out[1:, 0], out[1:, 1])[0, 1]) < 0.1
    assert np.array_equal(out, reverb.add(_click(), RATE))


def test_a_sound_at_the_end_does_not_wrap_to_the_start():
    audio = _click()[::-1].copy()

    assert abs(reverb.add(audio, RATE)[:RATE]).max() < 1e-9
