"""Listening to music: what it is.

From a few seconds of audio (the microphone, while music plays in the
room): the tempo in beats a minute, whether it counts in three or in four,
the key, whether it swings - and from those a guess at the style. A guess,
and said as one: the jam band can then play along in that style, key and
tempo ("shall we play along?").

All of it from the sound, with numpy alone (it runs in Emkay's browser):

- the onsets: how much louder each short slice gets than the one before,
  band by band (spectral flux);
- the tempo: the beat length the onsets repeat at most (autocorrelation),
  leaning towards the tempos music is usually played at;
- three or four: whether the strong beats come every third or every fourth
  beat;
- swing: whether the off-beats come late (a triplet's two-thirds) rather
  than halfway;
- the key: how much of each of the twelve notes sounds (a chroma), held up
  against the major and minor key profiles (Krumhansl), as for a hummed tune.
"""
from __future__ import annotations

import math

import numpy as np

from .melody import _MAJOR, _MINOR
from .music import Key

HOP = 256
FRAME = 2048
MIN_TEMPO, MAX_TEMPO = 50, 210


def _mono(x) -> np.ndarray:
    x = np.asarray(x, dtype=np.float64)
    if x.ndim > 1:
        x = x.mean(axis=1)
    peak = np.max(np.abs(x)) if x.size else 0.0
    return x / peak if peak > 0 else x


def _spectrogram(x: np.ndarray) -> np.ndarray:
    if len(x) < FRAME:
        x = np.pad(x, (0, FRAME - len(x)))
    n = 1 + (len(x) - FRAME) // HOP
    idx = np.arange(FRAME)[None, :] + HOP * np.arange(n)[:, None]
    frames = x[idx] * np.hanning(FRAME)[None, :]
    return np.abs(np.fft.rfft(frames, axis=1))


def onsets(spec: np.ndarray) -> np.ndarray:
    """How much louder each slice gets, summed over the frequencies (spectral flux)."""
    logmag = np.log1p(10 * spec)
    flux = np.maximum(0.0, np.diff(logmag, axis=0)).sum(axis=1)
    flux = np.concatenate([[0.0], flux])
    flux -= np.convolve(flux, np.ones(16) / 16, mode="same")     # take away the slow swell
    return np.maximum(flux, 0.0)


def loudness_onsets(spec: np.ndarray) -> np.ndarray:
    """As onsets, but without squeezing loud and soft together: how hard
    each beat is hit - what tells the bar's first beat from the others."""
    flux = np.maximum(0.0, np.diff(spec, axis=0)).sum(axis=1)
    flux = np.concatenate([[0.0], flux])
    flux -= np.convolve(flux, np.ones(16) / 16, mode="same")
    return np.maximum(flux, 0.0)


def _autocorr(env: np.ndarray) -> np.ndarray:
    env = env - env.mean()
    n = len(env)
    spec = np.fft.rfft(env, 2 * n)
    ac = np.fft.irfft(spec * np.conj(spec))[:n]
    return ac / ac[0] if ac[0] > 0 else ac


def tempo_of(env: np.ndarray, fps: float) -> tuple[float, float]:
    """(beats a minute, how sure: 0-1)."""
    ac = _autocorr(env)
    best, best_score, scores = 100.0, -1.0, []
    for bpm in np.arange(MIN_TEMPO, MAX_TEMPO + 0.5, 0.5):
        lag = 60.0 * fps / bpm
        i = int(lag)
        if i + 1 >= len(ac):
            continue
        f = lag - i
        val = ac[i] * (1 - f) + ac[i + 1] * f
        # its double counts too (a beat is also half a bar), and music leans towards ~110
        lag2 = 2 * lag
        j = int(lag2)
        val2 = ac[j] * (1 - (lag2 - j)) + ac[j + 1] * (lag2 - j) if j + 1 < len(ac) else 0.0
        prior = math.exp(-0.5 * (math.log2(bpm / 110.0) / 0.9) ** 2)
        score = (val + 0.5 * val2) * prior
        scores.append(score)
        if score > best_score:
            best, best_score = float(bpm), score
    spread = float(np.std(scores)) if scores else 0.0
    sure = max(0.0, min(1.0, (best_score - float(np.mean(scores))) / (3 * spread))) if spread > 0 else 0.0
    return best, sure


def _beat_phase(env: np.ndarray, period: float) -> float:
    """Where the beats fall (frames, 0..period): the phase with the most onsets on it."""
    best, best_sum = 0.0, -1.0
    n = len(env)
    for k in range(int(period)):
        idx = np.round(np.arange(k, n, period)).astype(int)
        idx = idx[idx < n]
        s = float(env[idx].sum())
        if s > best_sum:
            best, best_sum = float(k), s
    return best


def _refine(env: np.ndarray, period: float) -> tuple[float, float]:
    """The beat's length and place, to a fraction of a frame: the comb that
    catches the most onsets, within 3% of the tempo found. (A tempo a little
    off drifts away from the beats in a few bars, and then the strong beats
    can't be told from the weak.)"""
    n = len(env)
    best = (period, _beat_phase(env, period), -1.0)
    for p in np.linspace(period * 0.97, period * 1.03, 61):
        for k in np.arange(0.0, p, 0.5):
            idx = np.round(k + p * np.arange(int((n - k) / p) + 1)).astype(int)
            idx = idx[idx < n]
            s = float(env[idx].sum()) / max(1, len(idx))
            if s > best[2]:
                best = (float(p), float(k), s)
    return best[0], best[1]


def _strength_at(env: np.ndarray, period: float, phase: float, offset: float) -> np.ndarray:
    """The onsets at each beat (+ `offset` beats), beat after beat."""
    n = len(env)
    w = max(1, int(period * 0.08))
    pos = np.round(phase + offset * period + period * np.arange(int(n / period) + 1)).astype(int)
    pos = pos[(pos >= 0) & (pos < n - w)]           # not a beat cut off at the end
    # the strongest in a small window round each place
    return np.array([env[max(0, p - w):p + w + 1].max() for p in pos]) if len(pos) else np.zeros(1)


def meter_of(env: np.ndarray, period: float, phase: float) -> tuple[int, float]:
    """3 or 4 beats a bar (and how sure): which grouping puts the strong beats together."""
    beats = _strength_at(env, period, phase, 0.0)
    if len(beats) < 8:
        return 4, 0.0
    beats = beats / (beats.mean() + 1e-9)
    score = {}
    for m in (3, 4):
        best = 0.0
        for start in range(m):
            down = beats[start::m]
            other = np.delete(beats, np.arange(start, len(beats), m))
            if len(down) and len(other):
                best = max(best, float(down.mean() - other.mean()))
        score[m] = best
    m = 3 if score[3] > score[4] * 1.15 else 4
    sure = abs(score[3] - score[4]) / (abs(score[3]) + abs(score[4]) + 1e-9)
    return m, float(min(1.0, sure * 2))


def swing_of(env: np.ndarray, period: float, phase: float) -> float:
    """How much it swings: > 0 when the off-beats come a triplet late rather than halfway."""
    half = _strength_at(env, period, phase, 0.5).mean()
    late = _strength_at(env, period, phase, 2 / 3).mean()
    total = half + late + 1e-9
    return float((late - half) / total)


def chroma(spec: np.ndarray, sr: int) -> np.ndarray:
    """How much of each of the twelve notes sounds (C, C#, ... B)."""
    freqs = np.fft.rfftfreq(FRAME, 1.0 / sr)
    keep = (freqs > 60) & (freqs < 2000)
    midi = 69 + 12 * np.log2(freqs[keep] / 440.0)
    pc = np.mod(np.round(midi), 12).astype(int)
    energy = (spec[:, keep] ** 2).sum(axis=0)
    out = np.zeros(12)
    np.add.at(out, pc, energy)
    return out / (out.sum() + 1e-12)


def key_of_chroma(c: np.ndarray) -> tuple[Key, float]:
    best, best_r, rs = Key(0), -2.0, []
    for tonic in range(12):
        for minor, profile in ((False, _MAJOR), (True, _MINOR)):
            prof = np.roll(profile, tonic)
            r = float(np.corrcoef(c, prof)[0, 1])
            if minor:
                r -= 0.02
            rs.append(r)
            if r > best_r:
                best, best_r = Key(tonic, minor), r
    rs.sort(reverse=True)
    return best, float(max(0.0, min(1.0, (rs[0] - rs[1]) * 8)))


def style_of(tempo: float, meter: int, swing: float, minor: bool, four_on_floor: float) -> str:
    """A guess at the style from what was heard - one of the jam band's styles."""
    if meter == 3:
        return "viennese_waltz" if tempo >= 140 else "waltz"
    if swing > 0.12:
        return "blues" if tempo < 100 else "swing"
    if tempo < 85:
        return "reggae" if four_on_floor < 0.5 else "bossa"
    if minor and 100 <= tempo < 130 and four_on_floor < 0.6:
        return "tango"
    if 110 <= tempo < 135 and four_on_floor > 0.75:
        return "disco"
    if tempo < 105:
        return "funk" if four_on_floor < 0.6 else "pop"
    if tempo < 135:
        return "pop"
    if tempo < 160:
        return "rock"
    return "polka" if four_on_floor > 0.7 else "rock"


def analyse(x, sr: int) -> dict:
    """What the music is: {"tempo", "beats_per_bar", "key", "minor", "swing",
    "style", "sure": {"tempo", "meter", "key"}} - or {"error": "quiet"} for
    too little sound to tell."""
    x = _mono(x)
    if len(x) < sr * 3 or float(np.sqrt(np.mean(x ** 2))) < 0.01:
        return {"error": "quiet"}
    spec = _spectrogram(x)
    fps = sr / HOP
    env = onsets(spec)
    tempo, tempo_sure = tempo_of(env, fps)
    hits = loudness_onsets(spec)
    # a beat and a half is the other easy mistake (it lands on beat, off-beat, beat ...):
    # the real beat is the comb that catches the most of the music's hits in the time
    best = None
    for t in (tempo, tempo * 1.5, tempo / 1.5):
        if not 50 <= t <= 220:
            continue
        p, ph = _refine(hits, 60.0 * fps / t)
        strength = float(_strength_at(hits, p, ph, 0.0).mean()) / p
        if best is None or strength > best[0] * (1.0 if t == tempo else 1.1):
            best = (strength, p, ph)
    _, period, phase = best
    tempo = 60.0 * fps / period
    env = hits
    meter, meter_sure = meter_of(env, period, phase)
    swing = swing_of(env, period, phase)
    key, key_sure = key_of_chroma(chroma(spec, sr))
    beats = _strength_at(env, period, phase, 0.0)
    four = float(np.mean(beats > 0.5 * beats.max())) if beats.size else 0.0      # every beat as strong: four on the floor
    style = style_of(tempo, meter, swing, key.minor, four)
    return {"tempo": int(round(tempo)), "beats_per_bar": meter, "key": key.name, "minor": key.minor,
            "swing": round(swing, 2), "style": style,
            "sure": {"tempo": round(tempo_sure, 2), "meter": round(meter_sure, 2), "key": round(key_sure, 2)}}
