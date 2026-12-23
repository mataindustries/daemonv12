"""The same recordings as V3 with the recorder's own noise taken out, and the tools V4 adds to V3's.

V3's kit, score, drum strokes and processing are imported, not copied: V4 cannot drift from the composition."""
import os, sys
import numpy as np
from scipy.signal import stft, istft
from scipy.ndimage import maximum_filter1d, uniform_filter
HERE = os.path.dirname(os.path.abspath(__file__)); V3DIR = os.path.join(HERE, '..', 'pulso-clandestino-v3'); sys.path.append(V3DIR)
from dsp import *
from kit import Kit

NF, HOP = 1024, 256
def _spec(x): return stft(np.pad(x, NF), SR, 'hann', NF, NF - HOP)[2]
def profile(x, share=.04):
    """The recorder's floor, bin by bin: the mean of the quietest frames, judged above 2 kHz."""
    P = np.abs(_spec(x)[:, 8:-8]) ** 2; e = P[int(2000 / SR * NF):].sum(0); return P[:, np.argsort(e)[:max(8, int(share * len(e)))]].mean(1)
def denoise(x, noise, floor=-26, over=4.):
    """Wiener gain against a measured floor. Attacks open it a frame early, and it has no phase: nothing moves in time."""
    X = _spec(x); P = uniform_filter(np.abs(X) ** 2, (5, 3)); G = np.sqrt(np.clip(1 - over * noise[:, None] / (P + 1e-20), db(floor) ** 2, 1)); G = uniform_filter(maximum_filter1d(G, 3, axis=1), (3, 1)); G[:int(150 / SR * NF)] = 1
    return istft(X * G, SR, 'hann', NF, NF - HOP)[1][NF:NF + len(x)]

class CleanKit(Kit):
    def __init__(self, human, drum):
        super().__init__(human, drum); self.dirty = {k: v for k, v in self.raw.items()}
        for k, x in self.raw.items(): self.raw[k] = denoise(x, profile(x))
        P = np.mean([profile(x[-int(.25 * SR):], .3) for n, (x, o) in self.drum.items() if len(x) > 1.1 * SR], 0)      # one session, one floor: read it where the long strokes have died
        self.drum = {n: (denoise(x, P), o) for n, (x, o) in self.drum.items()}

# ---------------------------------------------------------------- V4's tools
def _patches(on, pre, post, n, block=512):
    """Where something happens, in blocks: (start, stop) with run-in and run-out, merged."""
    q = np.flatnonzero(np.add.reduceat(on, np.arange(0, n, block)) > 0); out = []
    for i in q:
        a, b = max(0, i * block - pre), min(n, (i + 1) * block + post)
        if out and a <= out[-1][1]: out[-1][1] = b
        else: out.append([a, b])
    return out
def shave(x, pk, knee=.7):
    """A soft ceiling for one player, 4x oversampled: the stroke's own peak is rounded here, so it never reaches the clipper everybody shares.
    Only the difference is added, and only where the ceiling is near, so everything below it passes untouched."""
    x = x.copy()
    for a, b in _patches(np.abs(x).max(1) > .55 * db(pk), 256, 256, len(x)): u = resample_poly(x[a:b], 4, 1, axis=0); x[a:b] += resample_poly(u * (softclip_gain(np.abs(u).max(1), db(pk), knee) - 1)[:, None], 1, 4, axis=0)[:b - a]
    return x
def keyed(n, notes, hold=.055, rel=.09, att=.004):
    """0 to 1: open while a note speaks. notes: (beat, seconds held or None, depth)."""
    g = np.zeros(n)
    for b, h, d in notes:
        i = int(round(sec(b) * SR)); h = int((h or hold) * SR); r = int(rel * SR); a = int(att * SR); e = np.r_[np.linspace(0, 1, a), np.ones(h), .5 + .5 * np.cos(np.linspace(0, np.pi, r))] * d; s = max(0, i - a); m = min(len(e), n - s)
        if m > 0: g[s:s + m] = np.maximum(g[s:s + m], e[:m])
    return g
def yield_(x, key, *bells):
    """Make room: fade towards the same sound with those bands lowered, only while the key is open. bells: (Hz, dB, q)."""
    out = x.copy()
    for a, b in _patches(key > 0, 2048, 0, len(x)):
        y = x[a:b]
        for f, g, q in bells: y = bell(y, f, g, q)
        out[a:b] += (y - x[a:b]) * key[a:b, None]
    return out
