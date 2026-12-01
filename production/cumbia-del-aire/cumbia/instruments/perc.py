"""Original percussion models for CUMBIA DEL AIRE: güiro, timbales (with cáscara), cowbell and a felt pedal kick.

All are physical-ish modal/impulse models driven per stroke, seeded per part for determinism. No recordings.
"""
from __future__ import annotations

import math

import numpy as np

from .. import dsp
from . import Ev

SR = dsp.SR


# ─────────────────────────── Güiro: a stick across the ridges of a dry gourd ───────────────────────────

GOURD = [(540, 4.5, 0.55), (1200, 7.0, 0.85), (2300, 8.0, 1.0), (3500, 9.0, 0.8), (4900, 8.0, 0.55), (7100, 6.0, 0.32)]


def guiro(events: list[Ev], n_total: int, seed: int = 404) -> np.ndarray:
    """art: 'long' (full down stroke), 'short' (flick), 'up' (short up stroke, brighter). dur = stroke length (s)."""
    rng = np.random.default_rng(seed)
    exc_down = np.zeros(n_total + SR)
    exc_up = np.zeros(n_total + SR)
    fric = np.zeros(n_total + SR)
    for e in events:
        L = max(0.03, e.dur)
        long = e.art == 'long'
        rate = 128.0 if long else 150.0
        nr = max(4, int(round(L * rate * (0.92 + 0.16 * rng.random()))))
        tau = np.linspace(0, 1, 2048)
        v = np.sin(math.pi * np.clip(tau * 0.96 + 0.02, 0, 1)) ** 0.6 if long else (1 - tau) ** 0.45 * (1 - np.exp(-tau * 30))
        cum = np.cumsum(v); cum /= cum[-1]
        marks = (np.arange(nr) + 0.5 + 0.18 * rng.standard_normal(nr)) / nr
        tk = np.interp(np.clip(marks, 0, 1), cum, tau) * L
        vk = np.interp(tk / L, tau, v)
        amps = e.vel * vk ** 0.8 * (1 + 0.28 * rng.standard_normal(nr))
        amps[rng.random(nr) < 0.04] *= 0.2  # the stick skips a ridge now and then
        target = exc_up if e.art == 'up' else exc_down
        for t_, a_ in zip(tk, amps):
            pos = (e.t + t_) * SR
            i = int(pos); fr = pos - i
            if 0 <= i < n_total:
                target[i] += a_ * (1 - fr); target[i + 1] += a_ * fr
                target[i + 2] -= 0.35 * a_
        s0 = int(e.t * SR); s1 = int((e.t + L) * SR)
        if s0 < n_total:
            seg = np.interp(np.linspace(0, 1, s1 - s0), tau, v)
            fric[s0:s1] += rng.standard_normal(s1 - s0) * seg * e.vel * 0.05
    def body(x, shift):
        y = np.zeros_like(x)
        for f, q, g in GOURD:
            y += dsp.filt(x, dsp.bandpass(f * shift, q)) * g
        return y
    y = body(exc_down, 1.0) + body(exc_up, 1.12) * 0.9
    y += dsp.filt(exc_down + exc_up, dsp.highpass(3200), dsp.lowpass(8000)) * 0.10
    y += dsp.filt(fric, dsp.highpass(1800), dsp.lowpass(6500)) * 0.6
    y = dsp.filt(y, dsp.highpass(380, 0.7), dsp.highshelf(8000, -3.0), dsp.lowpass(14000, 0.7))
    return y[:n_total]


# ─────────────────────────── Timbales: metal-shell drums, high-tuned ───────────────────────────

MEMBRANE = np.array([1.0, 1.594, 2.136, 2.296, 2.653, 2.918, 3.156, 3.501, 3.6, 4.059, 4.231, 4.601])
SHELL = np.array([1.0, 1.47, 2.09, 2.56, 3.21, 3.89, 4.62, 5.33])


def _modes(N, freqs, amps, t60s, rng, glide=0.0, glide_tau=0.018):
    t = np.arange(N) / SR
    y = np.zeros(N)
    gl = 1 + glide * np.exp(-t / glide_tau)
    cg = np.cumsum(gl) / SR
    for f, a, d in zip(freqs, amps, t60s):
        if f >= 0.45 * SR or a <= 0:
            continue
        y += a * np.sin(2 * math.pi * f * cg + rng.uniform(0, 2 * math.pi)) * np.exp(-6.9078 * t / d)
    return y


def timbal_hit(f0, vel, art, rng, shell_f=2050.0):
    N = int(1.4 * SR)
    pos_amp = np.array([1.0, 0.75, 0.5, 0.45, 0.4, 0.33, 0.28, 0.22, 0.2, 0.14, 0.12, 0.1])
    t60m = 0.78 / (1 + 0.55 * np.arange(MEMBRANE.size))
    shell_amp = np.array([1.0, 0.8, 0.7, 0.55, 0.5, 0.35, 0.3, 0.2])
    shell_t60 = np.array([0.55, 0.45, 0.38, 0.3, 0.26, 0.2, 0.16, 0.12])
    sf = shell_f * (1 + 0.004 * rng.standard_normal())
    y = np.zeros(N)
    v = vel
    stick_len = int(0.0012 * SR)
    if art in ('open', 'rim', 'muffled', 'flam'):
        damp = 0.22 if art == 'muffled' else 1.0
        y += _modes(N, f0 * MEMBRANE, pos_amp * v, t60m * damp, rng, glide=0.035 * v, glide_tau=0.02)
        sh = 0.12 if art != 'rim' else 0.85
        y += _modes(N, sf * SHELL, shell_amp * sh * v, shell_t60 * (1.0 if art == 'rim' else 0.6), rng)
    if art == 'rim':
        nb = int(0.02 * SR)
        crack = rng.standard_normal(nb) * np.exp(-np.arange(nb) / (0.0032 * SR))
        y[:nb] += dsp.filt(crack, dsp.bandpass(3800, 0.7), dsp.highpass(1500)) * 1.4 * v
        stick_len = int(0.0018 * SR)
    if art == 'cascara':
        y += _modes(N, sf * 1.08 * SHELL, shell_amp * 0.75 * v, shell_t60 * 0.34, rng)
        nb = int(0.006 * SR)
        y[:nb] += dsp.filt(rng.standard_normal(nb) * np.exp(-np.arange(nb) / (0.0009 * SR)), dsp.bandpass(5200, 1.2)) * 0.5 * v
    st = rng.standard_normal(stick_len) * np.hanning(stick_len)
    y[:stick_len] += dsp.filt(st, dsp.highpass(1800)) * 0.6 * v
    y += _modes(N, [2950.0], [0.18 * v], [0.02], rng)  # the wooden stick's own tick
    return y


def timbales(events: list[Ev], n_total: int, seed: int = 505, macho=67, hembra=64) -> tuple[np.ndarray, np.ndarray]:
    """Returns (macho, hembra) mono tracks so the mix can place the two drums. art: open, rim, cascara, muffled.
    p['drum'] = 'macho' | 'hembra' (cáscara is the shell of the drum named, default hembra)."""
    rng = np.random.default_rng(seed)
    outs = {'macho': np.zeros(n_total + 2 * SR), 'hembra': np.zeros(n_total + 2 * SR)}
    for e in events:
        drum = e.p.get('drum', 'hembra' if e.art == 'cascara' else 'macho')
        f0 = float(dsp.midi_hz(macho if drum == 'macho' else hembra))
        y = timbal_hit(f0, e.vel, e.art, rng, shell_f=2150.0 if drum == 'macho' else 1880.0)
        if e.art in ('open', 'rim') and e.dur < 0.2:
            # the other stick or the hand chokes a short note
            k = int(e.dur * SR) + int(0.03 * SR)
            r = int(0.025 * SR)
            y[k:k + r] *= np.linspace(1, 0.15, r); y[k + r:] *= 0.15
        s = int(round(e.t * SR))
        if s < n_total:
            outs[drum][s:s + y.size] += y
    m = dsp.filt(outs['macho'][:n_total], dsp.highpass(160))
    h = dsp.filt(outs['hembra'][:n_total], dsp.highpass(140))
    return m, h


# ─────────────────────────── Cowbell (cencerro) ───────────────────────────

BELL = [(1.0, 1.0, 0.30), (1.006, 0.35, 0.34), (1.505, 0.6, 0.2), (2.17, 0.38, 0.11), (2.71, 0.42, 0.09),
        (3.47, 0.22, 0.06), (4.33, 0.16, 0.045), (5.2, 0.08, 0.03)]


def cowbell(events: list[Ev], n_total: int, seed: int = 606, f_base=659.26) -> np.ndarray:
    """art 'mouth' (stick on the open edge: bright, ringing) or 'body' (towards the closed end: darker clank)."""
    rng = np.random.default_rng(seed)
    out = np.zeros(n_total + SR)
    N = int(0.6 * SR)
    t = np.arange(N) / SR
    for e in events:
        mouth = e.art != 'body'
        y = np.zeros(N)
        for r, a, d in BELL:
            bright = 1.0 if mouth else max(0.15, 1.2 - 0.35 * r)
            y += a * bright * np.sin(2 * math.pi * f_base * r * t + rng.uniform(0, 6.283)) * np.exp(-6.9 * t / (d * (1 if mouth else 0.55)))
        nb = int(0.002 * SR)
        y[:nb] += dsp.filt(rng.standard_normal(nb) * np.hanning(nb), dsp.highpass(2500)) * 0.5
        y *= e.vel ** 1.2
        s = int(round(e.t * SR))
        if s < n_total:
            out[s:s + N] += y
    return dsp.filt(out[:n_total], dsp.highpass(380), dsp.peaking(900, 2.0, 1.0), dsp.lowpass(7500))


# ─────────────────────────── Felt pedal kick (bombo) ───────────────────────────

def kick(events: list[Ev], n_total: int, seed: int = 707) -> np.ndarray:
    rng = np.random.default_rng(seed)
    out = np.zeros(n_total + SR)
    N = int(0.5 * SR)
    t = np.arange(N) / SR
    for e in events:
        f = 54 + 46 * np.exp(-t / 0.022)
        ph = 2 * math.pi * np.cumsum(f) / SR
        env = (1 - np.exp(-t / 0.0015)) * np.exp(-t / 0.20)
        y = np.sin(ph) * env
        y += 0.25 * np.sin(2 * math.pi * 118 * t) * np.exp(-t / 0.05)
        nb = int(0.009 * SR)
        y[:nb] += dsp.filt(rng.standard_normal(nb) * np.hanning(nb), dsp.lowpass(1600)) * 0.35
        y *= e.vel ** 1.3
        s = int(round(e.t * SR))
        if s < n_total:
            out[s:s + N] += y
    return dsp.filt(out[:n_total], dsp.highpass(32, 0.6), dsp.lowpass(3500))
