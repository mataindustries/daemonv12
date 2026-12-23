"""What the cleaning took out, recording by recording, and proof that it left the hits alone. usage: python noise.py HUMAN_DIR DRUM_SAMPLES_DIR"""
import sys
from clean import *
k = CleanKit(*sys.argv[1:3]); o = Kit(*sys.argv[1:3]); m = 441
f = lambda x, a, b: 10 * np.log10((bp(x, a, b, 4)[:len(x) // m * m].reshape(-1, m) ** 2).mean(1) + 1e-13)
def line(name, a, b):
    r = []
    for lo, hi in ((500, 5000), (6000, 16000)):
        u, v = f(a, lo, hi), f(b, lo, hi); q = u < np.percentile(u, 5); h = u > np.percentile(u, 98); r += [u[q].mean(), v[q].mean(), (v[h] - u[h]).mean()]
    p = np.abs(a).argmax(); print('%-24s | %4.0f > %4.0f | %+5.2f | %4.0f > %4.0f | %+5.2f | %+5.2f' % (name, *r, todb(np.abs(b[p - 50:p + 50]).max()) - todb(np.abs(a[p]))))
print('%-24s | %-11s | %-5s | %-11s | %-5s | peak' % ('dB', '0.5-5k floor', 'hits', '6-16k floor', 'hits'))
for n in sorted(o.raw): line(n, o.raw[n], k.raw[n])
line('hand drum, 114 strokes', np.concatenate([x for x, _ in o.drum.values()]), np.concatenate([k.drum[n][0] for n in o.drum]))
