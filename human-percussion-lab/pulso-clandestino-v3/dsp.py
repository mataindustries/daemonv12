"""Signal processing for PULSO CLANDESTINO V3. 44.1 kHz float64; stereo is (n, 2). Everything is deterministic."""
import numpy as np
from numba import njit
from scipy.signal import butter, sosfilt, sosfiltfilt, oaconvolve, resample_poly
SR = 44100
BPM = 122
BEAT = 60 / BPM
db = lambda d: 10 ** (np.asarray(d, float) / 20)
todb = lambda x: 20 * np.log10(np.maximum(np.abs(x), 1e-12))
at = lambda bar, beat=0.: (bar - 1) * 4 + beat          # bars count from 1, beats from 0
sec = lambda beat: beat * BEAT


# ---------------------------------------------------------------- sources
@njit(cache=True, fastmath=True)
def _sinc(x, rate, n, cut):
    out = np.zeros(n); half = int(np.ceil(16 / cut)); L = len(x)
    for i in range(n):
        p = i * rate; k = int(np.floor(p)); f = p - k; s = 0.
        for j in range(-half + 1, half + 1):
            m = k + j
            if 0 <= m < L:
                d = j - f; w = .5 + .5 * np.cos(np.pi * d / half); a = np.pi * d * cut
                s += x[m] * (cut if abs(a) < 1e-9 else cut * np.sin(a) / a) * w
        out[i] = s
    return out
def repitch(x, rate):
    """Playback rate, like tape: pitch and length move together."""
    return x.copy() if abs(rate - 1) < 1e-9 else _sinc(np.ascontiguousarray(x), rate, int(len(x) / rate), min(1., 1 / rate))
def fade(x, a=.0005, r=.01):
    y = np.array(x, float); na, nr = max(1, int(a * SR)), max(1, int(r * SR)); na, nr = min(na, len(y)), min(nr, len(y))
    y[:na] = (y[:na].T * np.linspace(0, 1, na)).T; y[-nr:] = (y[-nr:].T * (.5 + .5 * np.cos(np.linspace(0, np.pi, nr)))).T
    return y


# ---------------------------------------------------------------- filters
def _run(sos, x, zero): return (sosfiltfilt if zero else sosfilt)(sos, x, axis=0)
def hp(x, f, n=2, zero=False): return _run(butter(n, f, 'high', fs=SR, output='sos'), x, zero)
def lp(x, f, n=2, zero=False): return _run(butter(n, min(f, 20000), 'low', fs=SR, output='sos'), x, zero)
def bp(x, a, b, n=2): return _run(butter(n, [a, b], 'band', fs=SR, output='sos'), x, False)
def _biquad(b, a, x): b, a = np.array(b) / a[0], np.array(a) / a[0]; return sosfilt(np.r_[b, a][None], x, axis=0)
def bell(x, f, g, q=1.):
    A = 10 ** (g / 40); w = 2 * np.pi * f / SR; al = np.sin(w) / 2 / q; c = np.cos(w)
    return _biquad([1 + al * A, -2 * c, 1 - al * A], [1 + al / A, -2 * c, 1 - al / A], x)
def shelf(x, f, g, high=True, s=.8):
    A = 10 ** (g / 40); w = 2 * np.pi * f / SR; c = np.cos(w); al = np.sin(w) / 2 * np.sqrt((A + 1 / A) * (1 / s - 1) + 2); r = 2 * np.sqrt(A) * al; k = 1 if high else -1
    return _biquad([A * ((A + 1) + k * (A - 1) * c + r), -2 * k * A * ((A - 1) + k * (A + 1) * c), A * ((A + 1) + k * (A - 1) * c - r)],
                   [(A + 1) - k * (A - 1) * c + r, 2 * k * ((A - 1) - k * (A + 1) * c), (A + 1) - k * (A - 1) * c - r], x)
@njit(cache=True, nogil=True)
def svf(x, fc, q, mode):
    """Zero-delay state-variable filter with a per-sample cutoff. mode 0 low, 1 band (unity peak), 2 high."""
    y = np.zeros_like(x); a = 0.; b = 0.; k = 1 / q
    for i in range(len(x)):
        g = np.tan(np.pi * min(fc[i], 20000.) / 44100); h = 1 / (1 + g * (g + k)); v1 = h * (a + g * (x[i] - b)); v2 = b + g * v1
        a = 2 * v1 - a; b = 2 * v2 - b; y[i] = v2 if mode == 0 else (k * v1 if mode == 1 else x[i] - k * v1 - v2)
    return y
def drive(x, g, mix=1., bias=0.):
    """tanh at 4x, level-compensated for small signals above unity."""
    u = resample_poly(x, 4, 1, axis=0) * db(g); w = (np.tanh(u + bias) - np.tanh(bias)) / max(1e-9, db(g) ** .6)
    return x * (1 - mix) + mix * resample_poly(w, 1, 4, axis=0)[:len(x)]


# ---------------------------------------------------------------- dynamics
@njit(cache=True, nogil=True)
def _follow(d, a, r):
    y = np.zeros_like(d); s = 0.
    for i in range(len(d)):
        s = d[i] + (s - d[i]) * (a if d[i] > s else r); y[i] = s
    return y
def comp_gain(key, thr, ratio, att=.01, rel=.12, knee=6.):
    k = np.abs(key).max(1) if key.ndim > 1 else np.abs(key)
    e = todb(k) - thr; over = np.where(e <= -knee / 2, 0, np.where(e >= knee / 2, e, (e + knee / 2) ** 2 / 2 / knee))
    return db(-_follow(over * (1 - 1 / ratio), np.exp(-1 / att / SR), np.exp(-1 / rel / SR)))
def comp(x, thr, ratio, att=.01, rel=.12, makeup=0.): return (x.T * comp_gain(x, thr, ratio, att, rel)).T * db(makeup)
def crush(x, amt=.35, thr=-32, ratio=8, makeup=14, lo=120):
    """Parallel compression: the quiet half of the hand comes forward, the strokes keep their peaks."""
    return x + amt * comp(hp(x, lo), thr, ratio, .001, .07, makeup)
def transient(x, amt, fast=.0008, slow=.025):
    """Positive amt sharpens attacks (dB at most), negative softens them."""
    k = np.abs(x).max(1) if x.ndim > 1 else np.abs(x); f = _follow(k, 0., np.exp(-1 / .03 / SR)); s = _follow(k, np.exp(-1 / slow / SR), np.exp(-1 / .06 / SR))
    g = db(amt * np.clip(todb(f + 1e-5) - todb(s + 1e-5), 0, 12) / 12); return (x.T * lp(g, 400)).T


# ---------------------------------------------------------------- space
def place(buf, x, beat, gain=1., pan=0., offset=0):
    """Add a one-shot at a beat. offset: samples from the start of x to its transient. Equal-power pan, unity at centre."""
    i = int(round(sec(beat) * SR)) - offset; a = max(0, -i); n = min(len(x) - a, len(buf) - i - a)
    if n <= 0: return
    if x.ndim == 1: th = (pan + 1) * np.pi / 4; y = np.outer(x[a:a + n], [np.cos(th) * 2 ** .5, np.sin(th) * 2 ** .5])
    else: y = x[a:a + n] * [min(1, 1 - pan), min(1, 1 + pan)]
    buf[i + a:i + a + n] += y * gain
def width(x, w):
    m, s = x.mean(1), (x[:, 0] - x[:, 1]) / 2; return np.stack([m + s * w, m - s * w], 1)
def monolow(x, f=150):
    """Nothing below f leaves the centre."""
    m, s = x.mean(1), (x[:, 0] - x[:, 1]) / 2; s = hp(s, f, 4, True); return np.stack([m + s, m - s], 1)
def hall(rt=2., pre=.02, lo=250, hi=7000, damp=.45, early=0., seed=1, width_=1.):
    """Synthetic room: decaying noise whose top dies first, optional early reflections. Decorrelated sides, unit energy."""
    r = np.random.default_rng(seed); n = int((pre + rt * 1.15) * SR); t = np.arange(n) / SR; out = np.zeros((n, 2)); k = int(pre * SR)
    for c in range(2):
        z = r.standard_normal(n); a = lp(z, 1500) * 10 ** (-3 * t / rt); b = hp(z, 1500) * 10 ** (-3 * t / (rt * damp)); y = (a + b) * np.minimum(1, t / .004)
        out[k:, c] = hi_lo(y, lo, hi)[:n - k]
        for _ in range(int(early * 14)): out[int((.003 + .035 * r.random() ** 1.3) * SR), c] += early * r.choice([-1, 1]) * (.5 + r.random()) * np.abs(y[:4000]).max() * 2.2
    out = width(out, width_); return out / np.sqrt((out ** 2).sum() / 2)
def hi_lo(x, lo, hi): return lp(hp(x, lo), hi)
def conv(x, ir):
    x2 = x if x.ndim == 2 else np.stack([x, x], 1); return np.stack([oaconvolve(x2[:, c], ir[:, c])[:len(x2)] for c in (0, 1)], 1)
def echo(x, beats, fb=0., n=1, cross=False, tone=(300, 6000)):
    """Tempo echo; n repeats, optionally bouncing side to side, each one duller."""
    d = int(round(sec(beats) * SR)); out = np.zeros_like(x); y = x
    for i in range(n):
        y = hi_lo(y, *tone) if tone else y; z = np.zeros_like(x); z[d:] = y[:-d]
        if cross: z = z[:, ::-1]
        out += z; y = z * fb
    return out
def ducker(n, beats, depth=.8, hold=.02, rel=.16):
    """Gain curve that ducks under each kick: 1 everywhere, down to 1-depth at each beat."""
    g = np.ones(n); L = int((hold + rel) * SR); u = np.clip((np.arange(L) / SR - hold) / rel, 0, 1); d = 1 - depth * (1 - u ** 1.5 * (2.5 - 1.5 * u)); a = int(.003 * SR)
    for b in beats:
        i = int(round(sec(b) * SR))
        if i >= n: continue
        m = min(L, n - i); g[i:i + m] = np.minimum(g[i:i + m], d[:m]); p = max(0, i - a); g[p:i] = np.minimum(g[p:i], np.linspace(1, 1 - depth, a)[-(i - p):] if i > p else 1)
    return g


# ---------------------------------------------------------------- automation and master
def curve(n, pts, log=False):
    """Breakpoints (beat, value) to one value per sample. Two points on one beat make a step."""
    b, v = np.array(pts, float).T; t = np.arange(n) / SR / BEAT; return np.exp(np.interp(t, b, np.log(v))) if log else np.interp(t, b, v)
def gate(n, beats): g = np.zeros(n); [g.__setitem__(slice(int(sec(a) * SR), int(sec(b) * SR)), 1.) for a, b in beats]; return lp(np.pad(g, 2000, 'edge'), 60, 1, True)[2000:-2000]
def softclip_gain(x, ceil, knee=.72):
    """Clipping written as a gain, so it can be applied to every stem and the stems still add up to the master."""
    a = np.abs(x) / ceil; k = knee; y = np.where(a < k, a, k + (1 - k) * np.tanh((a - k) / (1 - k))); return np.where(a < k, 1., y / np.maximum(a, 1e-9))
@njit(cache=True, nogil=True)
def _lookahead(need, la, rel):
    n = len(need); m = np.ones(n); g = np.ones(n)
    for i in range(n):                      # sliding minimum over the look-ahead
        v = 1.
        for j in range(i, min(n, i + la)): v = min(v, need[j])
        m[i] = v
    s = 1.
    for i in range(n):
        s = m[i] if m[i] < s else m[i] + (s - m[i]) * rel; g[i] = s
    return g
def limiter_gain(peak, ceil, la=.0015, rel=.06):
    L = int(la * SR); g = _lookahead(np.minimum(1, ceil / np.maximum(peak, 1e-9)), L, np.exp(-1 / rel / SR)); k = np.hanning(L + 2)[1:-1]; k /= k.sum(); return np.minimum(1, np.convolve(np.pad(g, (L - 1, 0), 'edge'), k, 'valid')[:len(g)])
def truepeak(x): return np.abs(resample_poly(x, 4, 1, axis=0)).max(1).reshape(-1, 4).max(1)
