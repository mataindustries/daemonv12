"""V4 against V3, by numbers, where the hiss was heard. usage: python3 check.py V3_OUT OUT [MODES]"""
import json, os, sys
from multiprocessing import Pool
import numpy as np
import soundfile as sf
from scipy.signal import butter, correlate, sosfiltfilt, welch
from mix import SR, BEAT, T, STEMS, SAME, VOICES

v3, out, modes = sys.argv[1], sys.argv[2], (sys.argv[3:] or ['BC'])[0]
VOX = list(VOICES)
SPOTS = {'opening whisper': (T(1, 3.12), T(2, .3)), 'title sung, b3': (T(3), T(4)), 'title sung, b13': (T(13, -.3), T(14)), 'title b15': (T(15, -.3), T(16)),
         'mutiny, b46': (T(46, -.6), T(48)), 'whisper, 1:55': (T(51, -.5), T(52, .3)), 'candela, b61': (T(61), T(65)), 'final whisper': (T(75, 2.95), T(75, 4.4))}
BANDS = ((100, 300), (300, 1000), (1000, 3000), (3000, 6000), (6000, 10000), (10000, 16000))
db = lambda p: 10 * np.log10(p + 1e-20)


def path(m, n):
    if m == 'A': return None if n.startswith('15') else os.path.join(v3, 'stems', n + '.wav')
    return os.path.join(v3 if n in SAME else os.path.join(out, m), 'stems', n + '.wav')
def vox(m, a, b): return sum(sf.read(path(m, n), start=int(a * SR), stop=int(b * SR))[0] for n in VOX if path(m, n))
def mst(m, a, b): return sf.read(os.path.join(v3, 'master.wav') if m == 'A' else os.path.join(out, m, 'master.wav'), start=int(a * SR), stop=int(b * SR))[0]


def tone(job):
    """Band levels against the 300-3000 Hz body, over the moments the voice sounds; and the hiss left in the gaps between syllables (4-16 kHz, quietest tenth)."""
    m, k = job; a, b = SPOTS[k]; r = []
    for x in (vox(m, a, b), mst(m, a, b)):
        z = x.mean(1); f, p = welch(z, SR, nperseg=2048); s = lambda lo, hi: p[(f >= lo) & (f < hi)].sum(); ref = s(300, 3000); r.append([db(s(*w) / ref) for w in BANDS] + [db(ref * f[1])])
    z = sosfiltfilt(butter(4, (4000, 16000), 'bandpass', fs=SR, output='sos'), vox(m, a, b).mean(1)); n = len(z) // 220; e = db((z[:n * 220].reshape(n, 220) ** 2).mean(1)); return r[0], r[1], np.percentile(e, 10)


def timing(job):
    """Envelope of a stem or master, 1 ms steps, V4 against V3, in 5 s pieces: the lag that fits best."""
    m, n = job
    if n == 'master': x, y = (sf.read(p)[0].mean(1) for p in (os.path.join(v3, 'master.wav'), os.path.join(out, m, 'master.wav')))
    else: x, y = (sum(sf.read(path(q, k))[0] for k in n if path(q, k)).mean(1) for q in ('A', m))
    lo = butter(2, (150, 3500), 'bandpass', fs=SR, output='sos'); h = 11; N = len(x) // h; e = lambda v: np.sqrt(np.convolve(np.abs(sosfiltfilt(lo, v)[:N * h].reshape(N, h)).mean(1), np.hanning(24), 'same'))
    x, y = e(x), e(y); w = 5 * SR // h; lags = []
    for i in range(0, N - w, w):
        a, b = x[i:i + w], y[i:i + w]
        if a.max() < .02: continue
        a, b = a - a.mean(), b - b.mean(); c = correlate(b, a, 'full', method='fft')[w - 1 - 160:w + 160]; lags.append((c.argmax() - 160) * h / SR * 1000)
    return len(lags), np.median(lags), max(lags, key=abs)


if __name__ == '__main__':
    M = 'A' + modes; jobs = [(m, k) for k in SPOTS for m in M]; tj = [(m, n) for m in modes for n in (('10-voz',), ('11-coro',), ('12-nada-me-para',), ('13-susurro', '15-whispered-shaker'), 'master')]
    with Pool(4) as p: R = dict(zip(jobs, p.map(tone, jobs))); Q = dict(zip(tj, p.map(timing, tj)))
    print('band levels in dB against the body (300-3000 Hz)      VOCAL STEMS' + ' ' * 36 + 'MASTER\n' + ' ' * 24 + '  '.join(f'{a // 100 / 10:g}-{b // 100 / 10:g}k' for a, b in BANDS) + '   body  gap-hiss')
    for k in SPOTS:
        for m in M: s, t, g = R[m, k]; print(f'{k if m == "A" else "":17s} {m}  ' + ' '.join(f'{v:7.1f}' for v in s) + f' {g:7.1f}   |' + ' '.join(f'{v:7.1f}' for v in t))
    for (m, n), (c, a, b) in Q.items(): print(f'timing {m} {n if isinstance(n, str) else n[0]:18s} {c} pieces of 5 s, lag median {a:+.2f} ms, worst {b:+.2f} ms')
