"""Shared DSP for CUMBIA DEL AIRE: filters, saturation, dynamics, reverbs, loudness and WAV I/O.

Everything is deterministic: there is no wall-clock or unseeded randomness anywhere in this module.
Audio is float64, shape (n,) for mono or (2, n) for stereo, at SR = 48 kHz.
"""
from __future__ import annotations

import math
import struct

import numpy as np
from numba import njit
from scipy import signal

SR = 48000


def db2a(db):
    return 10.0 ** (np.asarray(db, dtype=float) / 20.0)


def a2db(a):
    return 20.0 * np.log10(np.maximum(np.abs(a), 1e-12))


def midi_hz(m):
    return 440.0 * 2.0 ** ((np.asarray(m, dtype=float) - 69.0) / 12.0)


# ─────────────────────────── RBJ biquads (second-order sections) ───────────────────────────

def _sos(b0, b1, b2, a0, a1, a2):
    return np.array([[b0 / a0, b1 / a0, b2 / a0, 1.0, a1 / a0, a2 / a0]])


def lowpass(f, q=0.7071, sr=SR):
    w = 2 * math.pi * f / sr; al = math.sin(w) / (2 * q); c = math.cos(w)
    return _sos((1 - c) / 2, 1 - c, (1 - c) / 2, 1 + al, -2 * c, 1 - al)


def highpass(f, q=0.7071, sr=SR):
    w = 2 * math.pi * f / sr; al = math.sin(w) / (2 * q); c = math.cos(w)
    return _sos((1 + c) / 2, -(1 + c), (1 + c) / 2, 1 + al, -2 * c, 1 - al)


def bandpass(f, q=1.0, sr=SR):
    """Constant 0 dB peak gain band-pass."""
    w = 2 * math.pi * f / sr; al = math.sin(w) / (2 * q); c = math.cos(w)
    return _sos(al, 0.0, -al, 1 + al, -2 * c, 1 - al)


def peaking(f, gain_db, q=1.0, sr=SR):
    A = 10 ** (gain_db / 40); w = 2 * math.pi * f / sr; al = math.sin(w) / (2 * q); c = math.cos(w)
    return _sos(1 + al * A, -2 * c, 1 - al * A, 1 + al / A, -2 * c, 1 - al / A)


def lowshelf(f, gain_db, s=1.0, sr=SR):
    A = 10 ** (gain_db / 40); w = 2 * math.pi * f / sr; c = math.cos(w)
    al = math.sin(w) / 2 * math.sqrt((A + 1 / A) * (1 / s - 1) + 2); sa = 2 * math.sqrt(A) * al
    return _sos(A * ((A + 1) - (A - 1) * c + sa), 2 * A * ((A - 1) - (A + 1) * c), A * ((A + 1) - (A - 1) * c - sa),
                (A + 1) + (A - 1) * c + sa, -2 * ((A - 1) + (A + 1) * c), (A + 1) + (A - 1) * c - sa)


def highshelf(f, gain_db, s=1.0, sr=SR):
    A = 10 ** (gain_db / 40); w = 2 * math.pi * f / sr; c = math.cos(w)
    al = math.sin(w) / 2 * math.sqrt((A + 1 / A) * (1 / s - 1) + 2); sa = 2 * math.sqrt(A) * al
    return _sos(A * ((A + 1) + (A - 1) * c + sa), -2 * A * ((A - 1) + (A + 1) * c), A * ((A + 1) + (A - 1) * c - sa),
                (A + 1) - (A - 1) * c + sa, 2 * ((A - 1) - (A + 1) * c), (A + 1) - (A - 1) * c - sa)


def filt(x, *sections):
    """Apply a chain of SOS sections along the last axis."""
    if not sections:
        return x
    return signal.sosfilt(np.vstack(sections), x, axis=-1)


def onepole_lp(x, f, sr=SR):
    a = math.exp(-2 * math.pi * f / sr)
    return signal.lfilter([1 - a], [1, -a], x, axis=-1)


def dc_block(x, f=8.0):
    return filt(x, highpass(f, 0.5))


# ─────────────────────────── saturation ───────────────────────────

def tube(x, drive=1.0, bias=0.08):
    """Asymmetric soft saturation with unity small-signal gain and no DC (adds even and odd harmonics)."""
    if drive <= 0:
        return x
    t0 = math.tanh(drive * bias)
    slope = drive * (1 - t0 * t0)
    y = (np.tanh(drive * (x + bias)) - t0) / slope
    return dc_block(y, 5.0)


def tape(x, drive=0.4):
    """Gentle symmetric tape-style saturation (odd harmonics, soft knee), unity small-signal gain."""
    if drive <= 0:
        return x
    k = drive * 2.0
    return np.tanh(k * x) / k


# ─────────────────────────── dynamics ───────────────────────────

@njit(cache=True)
def _gr_curve(det_db, thr, ratio, knee, att, rel):
    n = det_db.shape[0]
    g = np.empty(n)
    env = 0.0
    slope = 1.0 - 1.0 / ratio
    for i in range(n):
        over = det_db[i] - thr
        if knee > 0.0 and over > -knee / 2 and over < knee / 2:
            want = slope * (over + knee / 2) ** 2 / (2 * knee)
        elif over >= knee / 2:
            want = slope * over
        else:
            want = 0.0
        c = att if want > env else rel
        env = c * env + (1.0 - c) * want
        g[i] = env
    return g


def compress(x, thr_db=-18.0, ratio=3.0, attack_ms=10.0, release_ms=120.0, knee_db=6.0, rms_ms=3.0,
             makeup_db=0.0, sidechain=None, sr=SR):
    """Feed-forward compressor, stereo-linked, RMS detector. Returns (y, gain_reduction_db)."""
    xs = x if sidechain is None else sidechain
    sq = xs ** 2 if xs.ndim == 1 else np.max(xs ** 2, axis=0)
    w = max(1, int(rms_ms * 1e-3 * sr))
    ms = signal.lfilter(np.ones(w) / w, [1.0], sq)
    det = 10 * np.log10(np.maximum(ms, 1e-14))
    att = math.exp(-1.0 / (attack_ms * 1e-3 * sr)); rel = math.exp(-1.0 / (release_ms * 1e-3 * sr))
    gr = _gr_curve(det, thr_db, ratio, knee_db, att, rel)
    return x * db2a(makeup_db - gr), gr


def upsample4(x):
    return signal.resample_poly(x, 4, 1, axis=-1, window=('kaiser', 10.0))


def true_peak_db(x):
    """True peak in dBTP: 4x polyphase oversampling (ITU-R BS.1770-4 annex 2 method)."""
    return float(a2db(np.max(np.abs(upsample4(x)))))


@njit(cache=True)
def _release(g, rel):
    out = np.empty_like(g)
    r = 1.0
    for i in range(g.shape[0]):
        if g[i] < r:
            r = g[i]
        else:
            r = r + (g[i] - r) * (1.0 - rel)
            if r > g[i]:
                r = g[i]
        out[i] = r
    return out


def tp_limiter(x, ceiling_db=-1.2, lookahead_ms=1.5, release_ms=80.0, sr=SR):
    """Offline look-ahead true-peak limiter. The gain never exceeds the 4x-oversampled requirement at any sample."""
    up = np.abs(upsample4(x))
    if up.ndim == 2:
        up = up.max(axis=0)
    n = x.shape[-1]
    pk = up[: 4 * n].reshape(n, 4).max(axis=1)
    pk = np.maximum(pk, np.concatenate([pk[1:], pk[-1:]]))  # include the next sample's inter-sample region
    ceil = 10 ** (ceiling_db / 20)
    req = np.minimum(1.0, ceil / np.maximum(pk, 1e-12))
    L = max(1, int(lookahead_ms * 1e-3 * sr))
    # forward-looking min over [i, i+L]
    pad = np.concatenate([req, np.ones(L)])
    h = np.lib.stride_tricks.sliding_window_view(pad, L + 1).min(axis=1)[:n]
    # backward moving average of length L+1 keeps every gain <= requirement
    hp = np.concatenate([np.ones(L), h])
    s = np.convolve(hp, np.ones(L + 1) / (L + 1), mode='valid')[:n]
    s = np.minimum(s, h)
    rel = math.exp(-1.0 / (release_ms * 1e-3 * sr))
    g = _release(s, rel)
    return x * g, g


# ─────────────────────────── loudness (ITU-R BS.1770-4 / EBU R128) ───────────────────────────

def _k_weight(x, sr=SR):
    if sr != 48000:
        raise ValueError('K-weighting coefficients here are the 48 kHz ones from BS.1770')
    b1 = [1.53512485958697, -2.69169618940638, 1.19839281085285]; a1 = [1.0, -1.69065929318241, 0.73248077421585]
    b2 = [1.0, -2.0, 1.0]; a2 = [1.0, -1.99004745483398, 0.99007225036621]
    return signal.lfilter(b2, a2, signal.lfilter(b1, a1, x, axis=-1), axis=-1)


def _block_ms(x, win_s, hop_s, sr=SR):
    y = _k_weight(np.atleast_2d(x), sr)
    w, h = int(win_s * sr), int(hop_s * sr)
    n = y.shape[-1]
    if n < w:
        return np.array([])
    cs = np.concatenate([np.zeros((y.shape[0], 1)), np.cumsum(y ** 2, axis=-1)], axis=-1)
    starts = np.arange(0, n - w + 1, h)
    ms = (cs[:, starts + w] - cs[:, starts]) / w
    return ms.sum(axis=0)  # channel weights are 1.0 for L and R


def integrated_lufs(x, sr=SR):
    z = _block_ms(x, 0.4, 0.1, sr)
    l = -0.691 + 10 * np.log10(np.maximum(z, 1e-20))
    z1 = z[l > -70]
    if z1.size == 0:
        return float('-inf')
    rel = -0.691 + 10 * np.log10(z1.mean()) - 10
    z2 = z[(l > -70) & (l > rel)]
    return float(-0.691 + 10 * np.log10(z2.mean()))


def short_term_lufs(x, sr=SR):
    z = _block_ms(x, 3.0, 0.1, sr)
    return -0.691 + 10 * np.log10(np.maximum(z, 1e-20))


def momentary_lufs(x, sr=SR):
    z = _block_ms(x, 0.4, 0.1, sr)
    return -0.691 + 10 * np.log10(np.maximum(z, 1e-20))


def loudness_range(x, sr=SR):
    st = short_term_lufs(x, sr)
    st = st[st > -70]
    if st.size == 0:
        return 0.0
    rel = 10 * np.log10(np.mean(10 ** (st / 10))) - 20
    st = st[st > rel]
    return float(np.percentile(st, 95) - np.percentile(st, 10))


# ─────────────────────────── stereo ───────────────────────────

def pan(mono, p):
    """Constant-power pan, p in [-1, 1]."""
    th = (p + 1) * math.pi / 4
    return np.vstack([mono * math.cos(th), mono * math.sin(th)]) * math.sqrt(2)


def stereo(x):
    return x if x.ndim == 2 else np.vstack([x, x])


def fit(x, n):
    """Trim or zero-pad (last axis) to exactly n samples."""
    if x.shape[-1] >= n:
        return x[..., :n]
    pad = [(0, 0)] * (x.ndim - 1) + [(0, n - x.shape[-1])]
    return np.pad(x, pad)


# ─────────────────────────── reverbs and delays ───────────────────────────

@njit(cache=True)
def _plate(inp, sr, predelay, bandwidth, decay, damping, diff1, diff2, ddiff1, ddiff2, mod_depth, mod_rate):
    # Dattorro (1997) plate topology, delay lengths scaled from 29761 Hz.
    sc = sr / 29761.0
    n = inp.shape[0]
    outL = np.zeros(n); outR = np.zeros(n)
    pd = max(1, int(predelay * sr))
    pdbuf = np.zeros(pd + 1); pdw = 0
    ilen = np.array([142, 107, 379, 277]) * sc
    ib = [np.zeros(int(L) + 2) for L in ilen]
    iw = np.zeros(4, np.int64)
    # tank
    t_ap1 = np.array([672, 908]) * sc
    t_d1 = np.array([4453, 4217]) * sc
    t_ap2 = np.array([1800, 2656]) * sc
    t_d2 = np.array([3720, 3163]) * sc
    ap1b = [np.zeros(int(t_ap1[k] + 40 * sc) + 4) for k in range(2)]
    d1b = [np.zeros(int(t_d1[k]) + 2) for k in range(2)]
    ap2b = [np.zeros(int(t_ap2[k]) + 2) for k in range(2)]
    d2b = [np.zeros(int(t_d2[k]) + 2) for k in range(2)]
    ap1w = np.zeros(2, np.int64); d1w = np.zeros(2, np.int64); ap2w = np.zeros(2, np.int64); d2w = np.zeros(2, np.int64)
    lpst = 0.0
    damp = np.zeros(2)
    fb = np.zeros(2)
    tapsL = np.array([266, 2974, 1913, 1996, 1990, 187, 1066]) * sc
    tapsR = np.array([353, 3627, 1228, 2673, 2111, 335, 121]) * sc
    for i in range(n):
        pdbuf[pdw] = inp[i]
        x = pdbuf[(pdw + 1) % (pd + 1)]
        pdw = (pdw + 1) % (pd + 1)
        lpst = lpst + bandwidth * (x - lpst)
        x = lpst
        for k in range(4):
            L = int(ilen[k]); b = ib[k]; w = iw[k]
            rd = b[(w - L) % b.shape[0]]
            c = diff1 if k < 2 else diff2
            v = x - c * rd
            b[w % b.shape[0]] = v
            x = rd + c * v
            iw[k] = (w + 1) % b.shape[0]
        for side in range(2):
            u = x + decay * fb[1 - side]
            # modulated decay-diffusion allpass 1
            b = ap1b[side]; w = ap1w[side]
            mlen = t_ap1[side] + mod_depth * sc * math.sin(2 * math.pi * mod_rate * i / sr + side * 1.7)
            pos = w - mlen
            i0 = int(math.floor(pos)); fr = pos - i0
            rd = (1 - fr) * b[i0 % b.shape[0]] + fr * b[(i0 + 1) % b.shape[0]]
            v = u + ddiff1 * rd
            b[w % b.shape[0]] = v
            u = rd - ddiff1 * v
            ap1w[side] = (w + 1) % b.shape[0]
            # delay 1
            b = d1b[side]; w = d1w[side]; L = int(t_d1[side])
            rd = b[(w - L) % b.shape[0]]
            b[w % b.shape[0]] = u
            d1w[side] = (w + 1) % b.shape[0]
            u = rd
            damp[side] = (1 - damping) * u + damping * damp[side]
            u = damp[side] * decay
            # allpass 2
            b = ap2b[side]; w = ap2w[side]; L = int(t_ap2[side])
            rd = b[(w - L) % b.shape[0]]
            v = u - ddiff2 * rd
            b[w % b.shape[0]] = v
            u = rd + ddiff2 * v
            ap2w[side] = (w + 1) % b.shape[0]
            # delay 2
            b = d2b[side]; w = d2w[side]; L = int(t_d2[side])
            rd = b[(w - L) % b.shape[0]]
            b[w % b.shape[0]] = u
            d2w[side] = (w + 1) % b.shape[0]
            fb[side] = rd
        # output taps (simplified Dattorro tapping)
        yl = 0.0; yr = 0.0
        b = d1b[1]; yl += b[(d1w[1] - int(tapsL[0])) % b.shape[0]] + b[(d1w[1] - int(tapsL[1])) % b.shape[0]]
        b = ap2b[1]; yl -= b[(ap2w[1] - int(tapsL[2])) % b.shape[0]]
        b = d2b[1]; yl += b[(d2w[1] - int(tapsL[3])) % b.shape[0]]
        b = d1b[0]; yl -= b[(d1w[0] - int(tapsL[4])) % b.shape[0]]
        b = ap2b[0]; yl -= b[(ap2w[0] - int(tapsL[5])) % b.shape[0]]
        b = d2b[0]; yl -= b[(d2w[0] - int(tapsL[6])) % b.shape[0]]
        b = d1b[0]; yr += b[(d1w[0] - int(tapsR[0])) % b.shape[0]] + b[(d1w[0] - int(tapsR[1])) % b.shape[0]]
        b = ap2b[0]; yr -= b[(ap2w[0] - int(tapsR[2])) % b.shape[0]]
        b = d2b[0]; yr += b[(d2w[0] - int(tapsR[3])) % b.shape[0]]
        b = d1b[1]; yr -= b[(d1w[1] - int(tapsR[4])) % b.shape[0]]
        b = ap2b[1]; yr -= b[(ap2w[1] - int(tapsR[5])) % b.shape[0]]
        b = d2b[1]; yr -= b[(d2w[1] - int(tapsR[6])) % b.shape[0]]
        outL[i] = 0.6 * yl; outR[i] = 0.6 * yr
    return outL, outR


def plate(x, predelay=0.012, decay=0.55, damping=0.35, bandwidth=0.75, sr=SR):
    """Stereo plate return (wet only) from a mono or stereo send."""
    m = x if x.ndim == 1 else x.mean(axis=0)
    l, r = _plate(np.ascontiguousarray(m, dtype=np.float64), float(sr), predelay, bandwidth, decay, damping,
                  0.75, 0.625, 0.7, 0.5, 8.0, 0.9)
    return np.vstack([l, r])


@njit(cache=True)
def _spring(inp, sr, n_ap, ap_g, ap_len, loop_s, fb, lp_a, chirp_mod, seed):
    n = inp.shape[0]
    out = np.zeros(n)
    L = int(loop_s * sr)
    dl = np.zeros(L + 8); dw = 0
    apb = np.zeros((n_ap, ap_len + 2)); apw = 0
    lp = 0.0
    state = seed
    for i in range(n):
        # tiny drifting delay (spring wobble) with a deterministic LCG noise
        state = (state * 1103515245 + 12345) & 0x7fffffff
        jit = ((state / 2147483647.0) - 0.5) * chirp_mod
        rpos = dw - (L + jit)
        i0 = int(math.floor(rpos)); fr = rpos - i0
        rd = (1 - fr) * dl[i0 % dl.shape[0]] + fr * dl[(i0 + 1) % dl.shape[0]]
        lp = (1 - lp_a) * rd + lp_a * lp
        u = inp[i] + fb * lp
        # dispersive allpass chain: the spring's chirp
        for k in range(n_ap):
            r2 = apb[k, (apw - ap_len) % (ap_len + 2)]
            v = u - ap_g * r2
            apb[k, apw % (ap_len + 2)] = v
            u = r2 + ap_g * v
        apw = (apw + 1) % (ap_len + 2)
        dl[dw % dl.shape[0]] = u
        dw = (dw + 1) % dl.shape[0]
        out[i] = u
    return out


def spring(x, decay=0.72, tone=0.45, sr=SR):
    """Two-spring reverb tank (wet only, stereo): dispersive allpass chains in damped feedback loops."""
    m = x if x.ndim == 1 else x.mean(axis=0)
    m = np.ascontiguousarray(filt(m, highpass(250), lowpass(4500)), dtype=np.float64)
    l = _spring(m, float(sr), 14, 0.62, 3, 0.0337, decay, tone, 1.6, 12345)
    r = _spring(m, float(sr), 14, 0.6, 4, 0.0411, decay, tone, 1.6, 54321)
    y = np.vstack([l, r])
    return filt(y, highpass(300), lowpass(5200), peaking(1800, 3.0, 1.2))


def tape_echo(x, time_s=0.118, feedback=0.22, lp_hz=3200.0, sr=SR):
    """Single-head tape echo (wet only): delay with filtered, softly saturated feedback."""
    m = x if x.ndim == 1 else x.mean(axis=0)
    d = int(round(time_s * sr))
    out = np.zeros(m.shape[0] + 0)
    a = math.exp(-2 * math.pi * lp_hz / sr)
    buf = m.copy()
    acc = np.zeros_like(m)
    cur = m
    for k in range(6):
        cur = np.concatenate([np.zeros(d), cur[:-d]])
        cur = signal.lfilter([1 - a], [1, -a], cur)
        cur = np.tanh(cur * 1.5) / 1.5
        acc += cur * (feedback ** k)
    del buf, out
    return acc


def room(x, rt60=0.45, sr=SR, seed=3):
    """Small 8-line FDN room (wet only, stereo) for ensemble glue."""
    m = x if x.ndim == 1 else x.mean(axis=0)
    return np.vstack(_fdn(np.ascontiguousarray(m, dtype=np.float64), float(sr), rt60, seed))


@njit(cache=True)
def _fdn(inp, sr, rt60, seed):
    n = inp.shape[0]
    lens = np.array([523, 631, 743, 863, 997, 1129, 1291, 1453])
    for k in range(8):
        lens[k] = int(lens[k] * sr / 44100.0)
    bufs = np.zeros((8, 2048)); w = 0
    g = np.empty(8)
    for k in range(8):
        g[k] = 10 ** (-3.0 * lens[k] / sr / rt60)
    lp = np.zeros(8)
    outL = np.zeros(n); outR = np.zeros(n)
    v = np.zeros(8)
    for i in range(n):
        for k in range(8):
            v[k] = bufs[k, (w - lens[k]) % 2048]
            lp[k] = 0.62 * v[k] + 0.38 * lp[k]
            v[k] = lp[k] * g[k]
        # Hadamard mix (8x8, normalised)
        a0 = v[0] + v[1]; a1 = v[0] - v[1]; a2 = v[2] + v[3]; a3 = v[2] - v[3]
        a4 = v[4] + v[5]; a5 = v[4] - v[5]; a6 = v[6] + v[7]; a7 = v[6] - v[7]
        b0 = a0 + a2; b1 = a1 + a3; b2 = a0 - a2; b3 = a1 - a3
        b4 = a4 + a6; b5 = a5 + a7; b6 = a4 - a6; b7 = a5 - a7
        m0 = (b0 + b4) * 0.35355339; m1 = (b1 + b5) * 0.35355339; m2 = (b2 + b6) * 0.35355339; m3 = (b3 + b7) * 0.35355339
        m4 = (b0 - b4) * 0.35355339; m5 = (b1 - b5) * 0.35355339; m6 = (b2 - b6) * 0.35355339; m7 = (b3 - b7) * 0.35355339
        x = inp[i]
        bufs[0, w] = m0 + x; bufs[1, w] = m1 + x; bufs[2, w] = m2 - x; bufs[3, w] = m3 + x
        bufs[4, w] = m4 - x; bufs[5, w] = m5 + x; bufs[6, w] = m6 - x; bufs[7, w] = m7 - x
        outL[i] = 0.25 * (v[0] - v[2] + v[4] + v[6])
        outR[i] = 0.25 * (v[1] + v[3] - v[5] + v[7])
        w = (w + 1) % 2048
    return outL, outR


# ─────────────────────────── WAV I/O ───────────────────────────

def write_wav24(path, x, sr=SR, dither_seed=None):
    """24-bit PCM WAV. Optional seeded TPDF dither at 1 LSB. Returns the number of clipped samples (should be 0)."""
    x = stereo(np.asarray(x, dtype=np.float64))
    scale = 8388607.0
    y = x * scale
    if dither_seed is not None:
        rng = np.random.default_rng(dither_seed)
        y = y + (rng.random(y.shape) - rng.random(y.shape)) * (x != 0.0)  # digital silence stays silent
    q = np.round(y)
    clipped = int(np.sum((q > 8388607) | (q < -8388608)))
    q = np.clip(q, -8388608, 8388607).astype(np.int32)
    inter = q.T.reshape(-1)
    b = np.empty(inter.size * 3, dtype=np.uint8)
    u = inter.astype(np.int64) & 0xFFFFFF
    b[0::3] = u & 0xFF; b[1::3] = (u >> 8) & 0xFF; b[2::3] = (u >> 16) & 0xFF
    ch = 2
    data = b.tobytes()
    hdr = b'RIFF' + struct.pack('<I', 36 + len(data)) + b'WAVE' + b'fmt ' + struct.pack('<IHHIIHH', 16, 1, ch, sr, sr * ch * 3, ch * 3, 24)
    hdr += b'data' + struct.pack('<I', len(data))
    with open(path, 'wb') as f:
        f.write(hdr + data)
    return clipped


def read_wav(path):
    """Read PCM16/PCM24/float32 WAV -> (float64 array (ch, n), sr)."""
    with open(path, 'rb') as f:
        d = f.read()
    assert d[:4] == b'RIFF' and d[8:12] == b'WAVE'
    pos = 12; fmt = None; data = None
    while pos < len(d) - 8:
        cid = d[pos:pos + 4]; size = struct.unpack('<I', d[pos + 4:pos + 8])[0]
        body = d[pos + 8:pos + 8 + size]
        if cid == b'fmt ':
            fmt = struct.unpack('<HHIIHH', body[:16])
        elif cid == b'data':
            data = body
        pos += 8 + size + (size & 1)
    tag, ch, sr, _, _, bits = fmt
    if tag == 3 and bits == 32:
        x = np.frombuffer(data, dtype='<f4').astype(np.float64)
    elif bits == 16:
        x = np.frombuffer(data, dtype='<i2').astype(np.float64) / 32768.0
    elif bits == 24:
        b = np.frombuffer(data, dtype=np.uint8).reshape(-1, 3).astype(np.int32)
        v = b[:, 0] | (b[:, 1] << 8) | (b[:, 2] << 16)
        v = np.where(v >= 1 << 23, v - (1 << 24), v)
        x = v.astype(np.float64) / 8388608.0
    else:
        raise ValueError(f'unsupported WAV format tag={tag} bits={bits}')
    return x.reshape(-1, ch).T.copy(), sr
