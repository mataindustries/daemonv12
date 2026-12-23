"""Numbers instead of ears: loudness per bar and per part, the silence after el golpe, what survives a phone speaker, mono, low end.
usage: python3 check.py OUT_DIR [FROM_BAR TO_BAR]   (with bars: reads the last window tried)"""
import os, sys
from multiprocessing import Pool
import numpy as np
import soundfile as sf
from mix import SR, BEAT, PARTS, T, eq, kweight

out = sys.argv[1]; BARS = [int(a) for a in sys.argv[2:4]] or [1, 69]; t0 = T(BARS[0]); d = os.path.join(out, 'try' if len(sys.argv) > 3 else 'stems')
MASTER = os.path.join(d if len(sys.argv) > 3 else out, 'master.wav')
def db(p): return 10 * np.log10(p + 1e-12) - .7


def power(job):
    """K-weighted power envelope at 10 ms steps; phone = mono, 380 Hz - 9 kHz."""
    path, phone = job; x, _ = sf.read(path); m = x.shape[1]
    if phone: x = eq(x.mean(1, keepdims=True), ('hp', 380, 4), ('lp', 9000, 2)) * 1.4142
    p = (kweight(x) ** 2).sum(1); return p[:len(p) // 441 * 441].reshape(-1, 441).mean(1)


def lev(p, a, b): return db(p[max(0, round((a - t0) * 100)):max(1, round((b - t0) * 100))].mean())


if __name__ == '__main__':
    names = list(PARTS)
    with Pool(4) as pool: km, kp, *st = pool.map(power, [(MASTER, 0), (MASTER, 1)] + [(os.path.join(d, n + '.wav'), 1) for n in names], chunksize=1)
    print('bar  sec   LUFS phone |' + ''.join(f'{n[3:9]:>7}' for n in names) + '   (parts: phone band)')
    for b in range(*BARS):
        a, e = T(b), T(b + 1); r = [lev(s, a, e) for s in st]
        print(f'{b:3d} {a:6.1f} {lev(km, a, e):6.1f} {lev(kp, a, e):5.1f} |' + ''.join(f'{v:7.0f}' if v > -60 else '      .' for v in r))
    if BARS[0] <= 47 and BARS[1] >= 52:
        g = T(49)
        for n, k in (('full range', km), ('phone', kp)):
            print(f'{n}: mutiny last bar %.1f, last beat %.1f | golpe first 150 ms %.1f, first beat %.1f | silence %.1f | the lone voice %.1f' % tuple(lev(k, a, b) for a, b in ((T(48), g), (g - BEAT, g), (g, g + .15), (g, g + BEAT), (T(49, 2.4), T(50, .9)), (T(51), T(52)))))
    if BARS == [1, 69]:
        m, _ = sf.read(MASTER); s = m.sum(1); n = len(s) // 65536; F = (np.abs(np.fft.rfft(s[:n * 65536].reshape(n, -1) * np.hanning(65536))) ** 2).sum(0); f = np.fft.rfftfreq(65536, 1 / SR); mid = F[(f >= 250) & (f < 2000)].sum()
        print('spectrum re 250-2000 Hz:', ' '.join(f'{a}:{10 * np.log10(F[(f >= a) & (f < b)].sum() / mid):.1f}' for a, b in ((20, 60), (60, 120), (120, 250), (250, 500), (500, 1000), (1000, 2000), (2000, 4000), (4000, 8000), (8000, 16000))))
        lo = eq(m, ('lp', 120, 4)); print('correlation: all %.2f, below 120 Hz %.2f' % (np.corrcoef(m.T)[0, 1], np.corrcoef(lo.T)[0, 1]))
