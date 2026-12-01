"""Órgano Costeño: an original model of a 1970s transistor combo organ as heard on coastal dance records.

What makes it sound like one:
- divider tone generation: every key's oscillator is free-running and phase-locked to wall-clock time, so
  repeated notes never restart their waveform, and octave footages are phase-aligned (as on a divider organ);
- footage stops (16', 8', 4', 2 2/3', 2') with flute (soft square), reed (narrow pulse) and string (bright saw)
  voices, summed into one band-limited wavetable per key (no aliasing at any pitch);
- one shared vibrato LFO for the whole instrument: a slightly asymmetric, slightly drifting analog sine around
  6.4 Hz whose depth the player rides (held notes lean into heavier vibrato);
- keying: 1-2 ms contact with bounce, a short key click and a fast release, so staccato chucks are crisp;
- a small per-key tuning error of the twelve top-octave oscillators;
- a volume (swell) pedal before a little tube amp, so playing harder also means a hotter, more saturated amp.
"""
from __future__ import annotations

import math

import numpy as np

from .. import dsp
from . import Ev

SR = dsp.SR
TABLE = 4096

REGISTRATIONS = {
    # (footage multiplier relative to 8', voice, level)
    'lead': [(0.5, 'flute', 0.20), (1, 'reed', 1.0), (1, 'flute', 0.35), (2, 'flute', 0.50), (4, 'flute', 0.12)],
    'lead_bright': [(0.5, 'flute', 0.18), (1, 'reed', 1.0), (2, 'reed', 0.45), (2, 'flute', 0.4), (4, 'flute', 0.22)],
    'warm': [(0.5, 'flute', 0.55), (1, 'flute', 1.0), (1, 'string', 0.28), (2, 'flute', 0.22)],
    'airy': [(1, 'flute', 0.9), (1, 'string', 0.45), (2, 'flute', 0.55), (4, 'flute', 0.30)],
    'comp': [(1, 'reed', 0.75), (1, 'flute', 0.45), (2, 'flute', 0.40)],
    'thread': [(2, 'flute', 1.0), (4, 'flute', 0.15)],
}


def _voice(h: np.ndarray, voice: str) -> np.ndarray:
    if voice == 'flute':
        a = np.where(h % 2 == 1, 1.0 / h ** 1.55, 0.04 / h ** 2)
        return a / (1 + (h / 9.0) ** 2)
    if voice == 'reed':
        d = 0.21
        a = 2.0 / (math.pi * h) * np.sin(math.pi * h * d) / d * 0.5
        return a / (1 + (h / 26.0) ** 2)
    if voice == 'string':
        a = 1.0 / h
        return a * (1 + 0.8 * np.exp(-((h - 7) / 3.0) ** 2)) / (1 + (h / 22.0) ** 2)
    raise ValueError(voice)


def _table(f0: float, reg: list) -> tuple[np.ndarray, float]:
    base = min(m for m, _, _ in reg)
    fb = f0 * base
    nmax = int(min(0.44 * SR, 14500.0) / (fb * 1.03))
    spec = np.zeros(TABLE // 2 + 1, dtype=complex)
    for m, voice, level in reg:
        step = int(round(m / base))
        hs = np.arange(1, nmax // step + 1, dtype=float)
        idx = (hs * step).astype(int)
        idx = idx[idx < TABLE // 2]
        hs = hs[: idx.size]
        amps = _voice(hs, voice) * level
        phase = 0.0 if voice != 'reed' else 0.3
        spec[idx] += amps * np.exp(1j * (phase - math.pi / 2))
    tab = np.fft.irfft(spec, TABLE) * (TABLE / 2)
    return tab, fb


def _lfo(n: int, rate: float, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    knots = rng.standard_normal(n // 4800 + 3)
    drift = np.interp(np.arange(n) / 4800.0, np.arange(knots.size), knots)
    ph = 2 * math.pi * np.cumsum(rate * (1 + 0.018 * drift)) / SR
    return np.sin(ph) + 0.12 * np.sin(2 * ph + 0.6)


def curve(points: list, n: int, default: float) -> np.ndarray:
    """Piecewise-linear automation from [(seconds, value), ...]."""
    if not points:
        return np.full(n, float(default))
    t = np.arange(n) / SR
    xs = [p[0] for p in points]; ys = [p[1] for p in points]
    return np.interp(t, xs, ys)


def organ(events: list[Ev], n_total: int, *, registration='lead', vib_rate=6.4, vib_cents=11.0, vib_heavy=21.0,
          swell=None, drive=1.0, seed=303, tuning_seed=1971) -> np.ndarray:
    """Render the organ (mono, after amp and cabinet).

    events: per-key events; vel is the player's tiny pedal/attack variation (an organ is not touch sensitive).
    p['reg'] overrides the registration for one note; p['vib'] (0..1) sets how far a held note leans into the
    heavy vibrato; art 'stab' = very short keying with extra click.
    swell: [(seconds, gain), ...] expression pedal automation (linear gain, ~0.3 .. 1.0).
    """
    rng = np.random.default_rng(seed)
    trng = np.random.default_rng(tuning_seed)
    pc_detune = trng.normal(0, 1.6, 12)  # cents, top-octave generator tolerance
    lfo = _lfo(n_total, vib_rate, seed + 1)
    out = np.zeros(n_total)
    depth = np.full(n_total, vib_cents)
    tables: dict = {}
    for e in events:
        if e.dur >= 0.36:
            s = int((e.t + 0.16) * SR); z = int((e.t + e.dur) * SR)
            if s < z:
                k = np.arange(z - s)
                lean = e.p.get('vib', 0.8) * (1 - np.exp(-k / (0.22 * SR)))
                seg = vib_cents + (vib_heavy - vib_cents) * lean
                depth[s:min(z, n_total)] = np.maximum(depth[s:min(z, n_total)], seg[: max(0, min(z, n_total) - s)])
    depth = dsp.onepole_lp(depth, 6.0)
    ratio = 2 ** (depth * lfo / 1200)
    for e in events:
        start = int(round(e.t * SR))
        if start >= n_total:
            continue
        rel = int(0.007 * SR)
        nlen = int(round(e.dur * SR))
        n = min(n_total - start, nlen + rel)
        if n <= 8:
            continue
        reg = REGISTRATIONS[e.p.get('reg', registration)]
        key = (round(e.midi, 3), e.p.get('reg', registration))
        f0 = float(dsp.midi_hz(e.midi)) * 2 ** (pc_detune[int(round(e.midi)) % 12] / 1200)
        if key not in tables:
            tables[key] = _table(f0, reg)
        tab, fb = tables[key]
        inc = fb * ratio[start:start + n] / SR
        ph = (fb * e.t) % 1.0 + np.cumsum(inc)
        pos = (ph % 1.0) * TABLE
        i0 = pos.astype(int); fr = pos - i0
        y = tab[i0] * (1 - fr) + tab[(i0 + 1) % TABLE] * fr
        # keying envelope: contact with a little bounce, release when the key comes up
        env = np.ones(n)
        a = max(2, int((0.0011 + 0.0006 * rng.random()) * SR))
        env[:a] = 0.5 - 0.5 * np.cos(np.linspace(0, math.pi, a))
        b0 = a + int(0.0009 * SR); b1 = b0 + int(0.0007 * SR)
        if b1 < n:
            env[b0:b1] *= 0.55 + 0.25 * rng.random()
        if nlen < n:
            r = n - nlen
            env[nlen:] *= 0.5 + 0.5 * np.cos(np.linspace(0, math.pi, r))
        y = y * env * (0.92 + 0.16 * e.vel)
        # key click
        cl = int(0.0035 * SR)
        click = rng.standard_normal(cl) * np.exp(-np.arange(cl) / (0.0008 * SR))
        lvl = 0.05 if e.art != 'stab' else 0.08
        y[:cl] += dsp.filt(click, dsp.bandpass(2900, 0.8)) * lvl
        out[start:start + n] += y
    sw = curve(swell or [], n_total, 0.85)
    sw = dsp.onepole_lp(sw, 12.0)
    x = out * sw * 0.32
    # little tube amp: drive rises with the pedal
    x = dsp.tube(x * (1.0 + 0.6 * drive), drive=1.25 * drive, bias=0.1) / (1.0 + 0.6 * drive)
    x = dsp.filt(x, dsp.highpass(105, 0.6), dsp.peaking(420, -1.5, 0.8), dsp.peaking(1650, 2.5, 0.9),
                 dsp.peaking(3300, 1.0, 1.5), dsp.lowpass(8200, 0.6), dsp.lowpass(12500, 0.7))
    return x
