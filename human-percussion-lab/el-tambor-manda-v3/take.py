"""The title, sung by the owner. El-tambor-manda.wav is one recording: a whisper, eleven sung phrases, three shouts, every
syllable alone, one long "da". He sang V1's melody (0, -2, -3, -5) from about D#3, and take t6 is already at 104 BPM.

These are his performances, not syllables glued together. A phrase keeps its own voice, breath and inflection; pitch-
synchronous overlap-add (Praat PSOLA, waveform editing, no vocoder and no voice model) moves each syllable onto the beat
and each note onto the key. Every voice in the crowd is a different take.
"""
import hashlib, os
import numpy as np
import parselmouth
from parselmouth.praat import call
import pyworld as pw
import soundfile as sf
from scipy.signal import resample_poly
from voice import midi

SR = 44100
SHA = 'c1382b9db89424c6518d8d0e0186045952757913c4e713b6ad7ded0fc34a61bf'
# where each syllable speaks (the consonant's release), and where the phrase has died away
S5 = ('el', 'tam', 'bor', 'man', 'da')
TAKES = {
    't1': dict(zip(S5, (6.802, 7.199, 7.880, 8.306, 9.042)), end=9.376), 't2': dict(zip(S5, (11.928, 12.581, 13.509, 14.128, 15.146)), end=15.709),
    't3': dict(zip(S5, (19.945, 20.715, 21.985, 22.856, 23.993)), end=24.529), 't4': dict(zip(S5, (26.567, 27.026, 27.839, 28.625, 29.431)), end=29.690),
    't5': dict(zip(S5, (31.596, 32.262, 33.147, 33.654, 34.442)), end=34.756), 't6': dict(zip(S5, (36.422, 36.739, 37.330, 37.647, 38.428)), end=38.592),
    't7': dict(zip(S5[1:], (55.878, 56.502, 56.843, 57.746)), end=58.225), 't8': dict(zip(S5[1:], (59.679, 60.493, 61.011, 62.014)), end=63.097),
    't9': dict(zip(S5, (64.813, 65.329, 66.404, 66.935, 68.040)), end=69.210), 't10': dict(zip(S5, (70.133, 70.445, 71.068, 71.425, 72.216)), end=72.672),
    't11': dict(zip(S5, (74.977, 75.246, 75.850, 76.259, 77.050)), end=77.427),
    's1': dict(man=39.610, da=40.156, end=40.336), 's2': dict(man=73.346, da=73.954, end=74.169), 's3': dict(man=78.232, da=78.821, end=79.040),
    'i_el': dict(el=43.065, end=43.37), 'i_tam': dict(tam=44.873, end=45.30), 'i_bor': dict(bor=46.821, end=47.33), 'i_man': dict(man=48.864, end=49.31), 'i_da': dict(da=50.785, end=51.10),
    'long': dict(da=52.458, end=54.628), 'whisper': dict(zip(S5, (1.344, 1.701, 2.392, 2.751, 3.482)), end=3.740)}
PRE = {'el': .012, 'tam': .012, 'bor': .014, 'man': .05, 'da': .02}      # what sounds before the release: the m's hum, the d's murmur

_x = _f0 = None
def recording():
    """The one recording, refused unless it is the exact original; and its pitch every 5 ms, in MIDI (nan = unvoiced)."""
    global _x, _f0
    if _x is None:
        path = os.path.join(os.environ.get('MATARUIDO_HUMAN_SOURCES', 'human-sources'), 'El-tambor-manda.wav')
        if hashlib.sha256(open(path, 'rb').read()).hexdigest() != SHA: raise SystemExit('El-tambor-manda.wav: not the original recording')
        _x, sr = sf.read(path); assert sr == SR
    return _x
def pitch(a, b):
    f, t = pw.harvest(np.ascontiguousarray(recording()[int(a * SR):int(b * SR)]), SR, f0_floor=75, f0_ceil=420, frame_period=5)
    return t + a, np.where(f > 0, 69 + 12 * np.log2(np.maximum(f, 1) / 440), np.nan)


def bounds(take, syl):
    """(start, release, end) of one syllable in the recording."""
    T = TAKES[take]; names = [k for k in T if k != 'end']; i = names.index(syl)
    return T[syl] - PRE[syl], T[syl], (T[names[i + 1]] - PRE[names[i + 1]]) if i + 1 < len(names) else T['end']


def psola(a, b, tmap, notes, keep=.5, formant=1.0, cents=0.0, bend=None):
    """Recording [a, b] with its time moved by tmap [(source s, target s)...] and each note [(from, to, midi)...] put in tune.
    keep: how much of his own movement around the note survives. formant > 1 is a smaller body."""
    x = recording()[int(a * SR):int(b * SR)]; t, p = pitch(a, b); ok = ~np.isnan(p)
    if ok.sum() < 5: raise ValueError('nothing sung here')
    p = np.interp(t, t[ok], p[ok]); shift, mid = np.empty((2, len(notes)))
    for i, (s0, s1, m) in enumerate(notes):
        k = ok & (t >= s0 + .03) & (t < min(s1, s0 + .45)); k = k if k.sum() > 4 else (t >= s0) & (t < s1); mid[i] = np.median(p[k]); shift[i] = m - mid[i]
    idx = np.clip(np.searchsorted([n[0] for n in notes], t, 'right') - 1, 0, len(notes) - 1)
    ker = np.hanning(13); ker /= ker.sum(); sm = lambda v: np.convolve(np.pad(v, 6, 'edge'), ker, 'valid')
    when = np.interp(t, *np.array(tmap).T)
    for _ in range(4):                                               # center each note where it will be heard; his glides stay
        q = sm(mid[idx]) + sm(shift[idx]) + keep * np.clip(p - sm(mid[idx]), -3, 3)
        for i, (s0, s1, m) in enumerate(notes):
            w0 = np.interp(s0, *np.array(tmap).T); k = ok & (idx == i) & (when > w0 + .07) & (when < w0 + .47)
            if k.sum() > 3: shift[i] -= np.median(q[k]) - m
    q = q + cents / 100 - 12 * np.log2(formant)
    if bend is not None: q = q + np.interp(t, *bend)
    snd = parselmouth.Sound(x, SR); man = call(snd, 'To Manipulation', .005, 75, 420)
    pt = call('Create PitchTier', 'p', 0, snd.duration)
    for ti, qi in zip(t - a, q):
        if 0 < ti < snd.duration: call(pt, 'Add point', ti, 440 * 2 ** ((qi - 69) / 12))
    dt = call('Create DurationTier', 'd', 0, snd.duration); src, dst = np.array(tmap).T; e = 1e-5
    for s0, s1, d0, d1 in zip(src, src[1:], dst, dst[1:]):
        r = float(np.clip((d1 - d0) / (s1 - s0), .2, 6)) * formant
        call(dt, 'Add point', max(e, s0 - a + e), r); call(dt, 'Add point', min(snd.duration - e, s1 - a - e), r)
    call([man, pt], 'Replace pitch tier'); call([man, dt], 'Replace duration tier')
    y = call(man, 'Get resynthesis (overlap-add)').values[0]
    if formant != 1.0:
        n = int(round(1000 * formant)); y = resample_poly(y, 1000, n)
    return y


def edges(y, i=.004, o=.02):
    y = y.copy(); n, m = int(i * SR), int(o * SR); y[:n] *= np.linspace(0, 1, n); y[-m:] *= np.cos(np.linspace(0, np.pi / 2, m)) ** 2; return y


def level(y, marks, amount=.7, ref=-20.0):
    """Bring each syllable toward the same loudness: he lets "manda" fall away, and it is the word that matters."""
    c = []
    for s0, s1 in marks:
        seg = y[max(0, int(s0 * SR)):max(1, int(s1 * SR))]; h = 441; n = len(seg) // h
        c.append(((s0 + s1) / 2, ref - 20 * np.log10(np.sqrt((seg[:n * h].reshape(n, h) ** 2).mean(1).max()) + 1e-6) if n else 0))
    top = np.array([g for _, g in c]); g = amount * top + (1 - amount) * top.min()
    ts, gs = [], []
    for (s0, s1), v in zip(marks, g): ts += [s0 + .005, max(s0 + .006, s1 - .02)]; gs += [v, v]
    return y * 10 ** (np.interp(np.arange(len(y)) / SR, ts, gs) / 20)


def phrase(take, notes, **k):
    """Sing a whole phrase in one breath. notes: [(on s, off s, syllable, midi)] with the syllables in the take's order.
    Returns (audio, seconds before t = 0)."""
    B = [bounds(take, s) for _, _, s, _ in notes]; a, b = B[0][0] - .02, B[-1][2] + .03
    lead = -(notes[0][0] - (B[0][1] - a)); tmap = [(a, -lead)]
    for i, ((on, off, s, m), (s0, rel, s1)) in enumerate(zip(notes, B)):
        tmap.append((rel, on))
        nxt = notes[i + 1][0] - .02 if i + 1 < len(notes) else 1e9
        if i + 1 == len(notes) or off < nxt - .15: tmap.append((s1, min(off, nxt)))
    tmap.append((max(b, tmap[-1][0] + .01), tmap[-1][1] + max(.01, b - tmap[-1][0]))); assert all(q[0] > r[0] and q[1] > r[1] for r, q in zip(tmap, tmap[1:])), (take, tmap)
    y = psola(a, b, tmap, [(s0, s1, m) for (*_, m), (s0, _, s1) in zip(notes, B)], **k)
    return edges(level(y, [(on + lead, off + lead) for on, off, *_ in notes])), lead


def syllable(take, s, dur, m, **k):
    """One syllable at one pitch, dur seconds from its release. Returns (audio, seconds before the release)."""
    s0, rel, s1 = bounds(take, s); a = s0 - .005; n = rel - a
    y = psola(a, s1 + .01, [(a, -n), (rel, 0), (s1, dur), (s1 + .01, dur + .01)], [(s0, s1, m)], **k)
    return edges(level(y, [(n, n + dur)], 1.0), o=min(.05, dur / 4)), n


def whisper(s, dur=None):
    """One whispered syllable, untouched but for its length (cut, never stretched)."""
    s0, rel, s1 = bounds('whisper', s); s0 = rel - .015; s1 = min(s1, rel + dur) if dur else s1
    return edges(recording()[int(s0 * SR):int(s1 * SR)], .003, min(.05, (s1 - rel) / 3)), .015
