"""Plucked-string waveguide shared by the electric bass ("Bajo Costeño") and the clean electric guitar
("Guitarra Costa"). Extended Karplus-Strong (Jaffe & Smith): a fractional (Lagrange-3) delay line, a one-pole
loss filter solved per note from two decay times, a dispersion all-pass, an injected pluck shaped by the plucking
position, and a pickup-position comb at the output. Releasing a note is a finger mute: both decay times collapse
over a few milliseconds while the string keeps sounding, so note ends are physical rather than gated.
"""
from __future__ import annotations

import math

import numpy as np
from numba import njit

from .. import dsp
from . import Ev

SR = dsp.SR


@njit(cache=True)
def _string(exc, f0, t60, a_arr, gnorm, disp, sr):
    n = exc.shape[0]
    M = 8192
    mask = M - 1
    buf = np.zeros(M)
    w = 0
    lp = 0.0
    apx = 0.0
    apy = 0.0
    y = np.zeros(n)
    for i in range(n):
        f = f0[i]
        a = a_arr[i]
        om = 2.0 * math.pi * f / sr
        dlp = math.atan2(a * math.sin(om), 1.0 - a * math.cos(om)) / om
        ph = math.atan2(-math.sin(om), disp + math.cos(om)) - math.atan2(-disp * math.sin(om), 1.0 + disp * math.cos(om))
        if ph > 0.0:
            ph -= 2.0 * math.pi
        dap = -ph / om
        D = sr / f - dlp - dap
        pos = w - D
        ip = int(math.floor(pos))
        d = pos - ip + 1.0
        h0 = -(d - 1.0) * (d - 2.0) * (d - 3.0) / 6.0
        h1 = d * (d - 2.0) * (d - 3.0) / 2.0
        h2 = -d * (d - 1.0) * (d - 3.0) / 2.0
        h3 = d * (d - 1.0) * (d - 2.0) / 6.0
        s = h0 * buf[(ip - 1) & mask] + h1 * buf[ip & mask] + h2 * buf[(ip + 1) & mask] + h3 * buf[(ip + 2) & mask]
        g = 10.0 ** (-3.0 / (t60[i] * f)) * gnorm[i]
        v = g * s
        lp = (1.0 - a) * v + a * lp
        ap = disp * lp + apx - disp * apy
        apx = lp
        apy = ap
        out = exc[i] + ap
        buf[w] = out
        y[i] = out
        w = (w + 1) & mask
    return y


def _hmag(a, om):
    return (1 - a) / math.sqrt(1 - 2 * a * math.cos(om) + a * a)


def solve_loss(f0, t60_fund, t60_hi, f_hi):
    """One-pole coefficient a so that the partial at f_hi decays in t60_hi while the fundamental decays in t60_fund."""
    target = 10 ** (-3.0 / f0 * (1.0 / t60_hi - 1.0 / t60_fund))
    o0, o1 = 2 * math.pi * f0 / SR, 2 * math.pi * min(f_hi, 0.45 * SR) / SR
    lo, hi = 0.0, 0.995
    for _ in range(60):
        m = (lo + hi) / 2
        r = _hmag(m, o1) / _hmag(m, o0)
        if r > target:
            lo = m
        else:
            hi = m
    return (lo + hi) / 2


def pluck(f0, n, *, amp, width_ms, beta, gamma, t60_fund, t60_hi, f_hi, off, mute_t60=0.09, mute_hi=0.02,
          mute_ms=18.0, disp=-0.08, noise=0.0, rng=None, glide=None, f0_from=None):
    """Render one plucked note of n samples; the finger mutes it at sample `off`."""
    w = max(4, int(width_ms * 1e-3 * SR))
    pulse = np.hanning(w + 2)[1:-1]
    if noise > 0 and rng is not None:
        pulse = pulse * (1 + noise * rng.standard_normal(w))
    P = SR / f0
    exc = np.zeros(n)
    exc[:w] += pulse
    k = int(round(beta * P))
    if 0 < k < n - w:
        exc[k:k + w] -= pulse
    exc *= amp
    f = np.full(n, float(f0))
    if f0_from is not None and glide:
        g = int(glide * SR)
        g = max(1, min(g, n))
        ramp = 0.5 - 0.5 * np.cos(np.linspace(0, math.pi, g))
        f[:g] = f0_from * (f0 / f0_from) ** ramp
    a_s = solve_loss(f0, t60_fund, t60_hi, f_hi)
    a_m = solve_loss(f0, mute_t60, mute_hi, f_hi)
    t60 = np.full(n, float(t60_fund))
    a = np.full(n, a_s)
    if off < n:
        m = max(1, int(mute_ms * 1e-3 * SR))
        r = np.clip((np.arange(n) - off) / m, 0, 1)
        r = r * r * (3 - 2 * r)
        t60 = t60_fund * (mute_t60 / t60_fund) ** r
        a = a_s + (a_m - a_s) * r
    om = 2 * math.pi * f / SR
    gnorm = (1 - 2 * a * np.cos(om) + a * a) ** 0.5 / (1 - a)
    y = _string(exc, f, t60, a, gnorm, disp, float(SR))
    kp = int(round(gamma * P))
    if kp > 0:
        y = y - np.concatenate([np.zeros(kp), y[:-kp]])
    return y


# ─────────────────────────── Bajo Costeño: warm finger-played electric bass ───────────────────────────

def bass(events: list[Ev], n_total: int, seed: int = 101, tone: float = 0.5, pluck_pos: float = 0.23,
         pickup: float = 0.12) -> np.ndarray:
    """Finger-style electric bass with flat-wound strings through a small tube bass amp (mono).

    Articulations: '' (finger), 'ghost' (light, short), 'thumb' (palm-muted thumb, round and short),
    'slide' (slides in from p['from'] semitones below/above over p['glide'] s, with a light re-pluck).
    """
    rng = np.random.default_rng(seed)
    out = np.zeros(n_total)
    # four strings E1 A1 D2 G2: a new note mutes only the note on its own string (octave double-stops ring together)
    def string_of(ev):
        if 'string' in ev.p:
            return int(ev.p['string'])
        return 0 if ev.midi < 33 else 1 if ev.midi < 38 else 2 if ev.midi < 43 else 3
    by_string: dict[int, list] = {}
    for e in events:
        by_string.setdefault(string_of(e), []).append(e)
    jobs = []
    for evs in by_string.values():
        evs.sort(key=lambda x: x.t)
        for i, e in enumerate(evs):
            jobs.append((e, evs[i + 1].t if i + 1 < len(evs) else None))
    jobs.sort(key=lambda j: (j[0].t, j[0].midi))
    for e, next_t in jobs:
        start = int(round(e.t * SR))
        if start >= n_total:
            continue
        end_t = e.t + e.dur
        if next_t is not None:
            end_t = min(end_t, next_t - 0.006)
        off = max(1, int(round((end_t - e.t) * SR)))
        n = min(n_total - start, off + int(0.35 * SR))
        f0 = float(dsp.midi_hz(e.midi))
        v = e.vel
        art = e.art
        width = 4.6 - 1.8 * v
        t60f, t60h, amp = 2.6, 0.32 + 0.25 * tone, v ** 1.25
        beta = pluck_pos
        if art == 'ghost':
            amp *= 0.42; width += 1.0; t60h *= 0.7
        elif art == 'thumb':
            width += 2.4; t60f, t60h = 0.55, 0.07; amp *= 1.1
        f_from = None; glide = None
        if art == 'slide':
            f_from = f0 * 2 ** (e.p.get('from', -2) / 12); glide = e.p.get('glide', 0.09); amp *= 0.55
        y = pluck(f0, n, amp=amp, width_ms=width, beta=beta, gamma=pickup, t60_fund=t60f, t60_hi=t60h, f_hi=1600.0,
                  off=off, mute_t60=0.07, mute_hi=0.015, mute_ms=22.0, disp=-0.12, noise=0.15, rng=rng,
                  glide=glide, f0_from=f_from)
        # finger noise: a short brush of the fingertip on the winding
        nb = int(0.006 * SR)
        brush = rng.standard_normal(nb) * np.hanning(nb) * 0.012 * v
        y[:nb] += dsp.filt(brush, dsp.bandpass(2400, 1.2))
        out[start:start + n] += y
    # amp: input pad, tube stage, warm tone stack, closed-back cabinet
    out = dsp.filt(out, dsp.highpass(31, 0.6))
    out = dsp.tube(out * 0.9, drive=1.35, bias=0.12) / 0.9
    out = dsp.filt(out, dsp.lowshelf(95, 1.5), dsp.peaking(720, 2.0 + 2 * tone, 0.9), dsp.peaking(240, -1.5, 1.0),
                   dsp.lowpass(2600 + 1500 * tone, 0.62), dsp.lowpass(6000, 0.7))
    return out


# ─────────────────────────── Guitarra Costa: clean single-coil electric guitar ───────────────────────────

TUNING = [40, 45, 50, 55, 59, 64]  # E2 A2 D3 G3 B3 E4


def guitar(events: list[Ev], n_total: int, seed: int = 202, pickup: float = 0.13) -> np.ndarray:
    """Clean electric guitar (mono amp out). Each event is one string pluck; chords and strums are expanded by the
    score into per-string events with p['string'] (0..5), so a new pluck on a string mutes the previous one.

    Articulations: '' (picked), 'mute' (palm/left-hand muted chuck), 'harm' (bell-like high note: soft, bright,
    long), 'slide' (slide from p['from'] semitones over p['glide'] s).
    """
    rng = np.random.default_rng(seed)
    out = np.zeros(n_total)
    by_string: dict[int, list[Ev]] = {}
    for e in events:
        by_string.setdefault(int(e.p.get('string', 5 if e.midi >= 64 else 4)), []).append(e)
    for s, evs in by_string.items():
        evs.sort(key=lambda e: e.t)
        for i, e in enumerate(evs):
            start = int(round(e.t * SR))
            if start >= n_total:
                continue
            end_t = e.t + e.dur
            if i + 1 < len(evs):
                end_t = min(end_t, evs[i + 1].t - 0.003)
            off = max(1, int(round((end_t - e.t) * SR)))
            f0 = float(dsp.midi_hz(e.midi))
            v = e.vel
            if e.art == 'mute':
                n = min(n_total - start, int(0.16 * SR))
                y = pluck(f0, n, amp=0.55 * v ** 1.2, width_ms=1.6, beta=0.11, gamma=pickup, t60_fund=0.085,
                          t60_hi=0.018, f_hi=2500.0, off=n, disp=-0.03, noise=0.3, rng=rng)
                nb = int(0.012 * SR)
                chk = rng.standard_normal(nb) * np.exp(-np.arange(nb) / (0.0025 * SR))
                y[:nb] += dsp.filt(chk, dsp.bandpass(3100, 0.9)) * 0.10 * v
            else:
                n = min(n_total - start, off + int(0.45 * SR))
                t60f = 3.6 - 0.025 * (e.midi - 40)
                f_from = None; glide = None
                amp = v ** 1.15
                width = 1.15 - 0.45 * v
                t60h, beta = 0.55, 0.12
                if e.art == 'harm':
                    width, t60h, beta, amp = 0.5, 1.4, 0.5, amp * 0.6
                if e.art == 'slide':
                    f_from = f0 * 2 ** (e.p.get('from', -2) / 12); glide = e.p.get('glide', 0.07)
                y = pluck(f0, n, amp=amp, width_ms=width, beta=beta, gamma=pickup, t60_fund=t60f, t60_hi=t60h,
                          f_hi=3000.0, off=off, mute_t60=0.11, mute_hi=0.025, mute_ms=14.0, disp=-0.04, noise=0.25,
                          rng=rng, glide=glide, f0_from=f_from)
                nb = int(0.004 * SR)
                y[:nb] += dsp.filt(rng.standard_normal(nb) * np.hanning(nb), dsp.highpass(2500)) * 0.03 * v
            out[start:start + n] += y
    # amp: bright clean channel, a little tube compression, open-back 2x12 cabinet
    out = dsp.filt(out, dsp.highpass(85, 0.7))
    out = dsp.tube(out * 0.8, drive=0.9, bias=0.05) / 0.8
    out = dsp.filt(out, dsp.peaking(310, -2.0, 0.9), dsp.peaking(2600, 3.0, 0.9), dsp.highshelf(5200, -2.5),
                   dsp.lowpass(9500, 0.65))
    return out
