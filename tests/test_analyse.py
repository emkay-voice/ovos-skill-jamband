"""Listening to music: made-up music where the answer is known."""
import numpy as np
import pytest

from ovos_skill_jamband.analyse import analyse

SR = 16000


def _music(tempo, meter, tonic_hz, third, seconds=12.0, swing=False, rng=1):
    """Clicks on the beats (the first of the bar loudest), off-beats (late if
    it swings), and the key's chord ringing under it."""
    r = np.random.default_rng(rng)
    n = int(SR * seconds)
    x = np.zeros(n)
    beat = 60.0 / tempo
    t = np.arange(n) / SR
    click = np.exp(-np.arange(int(0.05 * SR)) / (0.008 * SR)) * r.standard_normal(int(0.05 * SR))
    k = 0
    while k * beat < seconds:
        i = int(k * beat * SR)
        amp = 1.0 if k % meter == 0 else 0.35
        x[i:i + len(click)] += amp * click[:max(0, min(len(click), n - i))]
        off = int((k + (2 / 3 if swing else 0.5)) * beat * SR)
        if off < n:
            x[off:off + len(click)] += 0.3 * click[:max(0, min(len(click), n - off))]
        k += 1
    for f in (tonic_hz / 2, tonic_hz, tonic_hz * third, tonic_hz * 1.5):
        x += 0.08 * np.sin(2 * np.pi * f * t)
    return x


@pytest.mark.parametrize("tempo,meter,hz,third,key,style", [
    (90, 3, 293.66, 2 ** (4 / 12), "D", "waltz"),
    (120, 4, 261.63, 2 ** (4 / 12), "C", None),
    (100, 4, 220.0, 2 ** (3 / 12), "Am", None),
])
def test_tempo_meter_and_key(tempo, meter, hz, third, key, style):
    a = analyse(_music(tempo, meter, hz, third), SR)
    assert abs(a["tempo"] - tempo) <= 3, a
    assert a["beats_per_bar"] == meter, a
    assert a["key"] == key, a
    if style:
        assert a["style"] == style


def test_it_hears_swing():
    a = analyse(_music(140, 4, 196.0, 2 ** (4 / 12), swing=True), SR)
    assert a["swing"] > 0.12 and a["style"] == "swing", a
    straight = analyse(_music(140, 4, 196.0, 2 ** (4 / 12), swing=False), SR)
    assert straight["swing"] < 0.12, straight


def test_quiet_is_quiet():
    assert analyse(np.zeros(SR * 5), SR) == {"error": "quiet"}


@pytest.mark.parametrize("tempo,meter", [(84, 3), (92, 3), (110, 3), (140, 3), (170, 3), (100, 4), (126, 4), (170, 4)])
@pytest.mark.parametrize("rng", [1, 2])
def test_neither_a_beat_and_a_half_nor_a_drifting_beat(tempo, meter, rng):
    """The tempo to a fraction (a little off and the beats drift apart in a
    few bars), and a beat - not a beat and a half, which lands on beat,
    off-beat, beat ... and in three on every other downbeat."""
    a = analyse(_music(tempo, meter, 293.66, 2 ** (4 / 12), rng=rng), SR)
    assert abs(a["tempo"] - tempo) <= 3 and a["beats_per_bar"] == meter, a
