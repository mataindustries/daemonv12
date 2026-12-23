"""Does the word survive a phone speaker? usage: python phone.py OUT_DIR [V2.mp3]

Phone: mono, nothing under 500 Hz, little over 9 kHz. For every note of the hook: the level of tab and cup in the 70 ms
after it, against everything else that sounds in those 70 ms. Around 0 dB the hook is as loud as the rest put together."""
import glob, os, sys
import numpy as np, soundfile as sf
from scipy.signal import butter, sosfilt
import song as S
from dsp import SR, sec, at
sos = np.vstack([butter(4, 500, 'high', fs=SR, output='sos'), butter(2, 9000, 'low', fs=SR, output='sos')]); ph = lambda x: sosfilt(sos, x.mean(1)); out = sys.argv[1]
st = {os.path.basename(p)[5:-4]: ph(sf.read(p)[0]) for p in sorted(glob.glob(f'{out}/stem_*.wav'))}; h = st['05-can-tab'] + st['06-cup']; rest = sum(v for k, v in st.items() if k not in ('05-can-tab', '06-cup', '10-rooms'))
e = lambda x, b, w=.07: 10 * np.log10((x[int(sec(b) * SR):int((sec(b) + w) * SR)] ** 2).mean() + 1e-12)
print('section        notes  hook-vs-rest dB: median  worst  | stressed RUI median | loudest rival')
for n, a, z in (('cocina', 1, 13), ('palabra', 13, 21), ('solos', 21, 25), ('rueda', 33, 41), ('DROP 57-60', 57, 61), ('61-64', 61, 65), ('65-70', 65, 71), ('dembow', 73, 81), ('salida', 81, 89)):
    N_ = sorted({b for b, p, v, w, r in S.hook if at(a) <= b < at(z)}); d = [e(h, b) - e(rest, b) for b in N_]; R = sorted({b for b, p, v, w, r in S.hook if at(a) <= b < at(z) and p == 'E5'}); rv = {k: np.mean([e(v, b) for b in N_]) for k, v in st.items() if k not in ('05-can-tab', '06-cup')}; q = sorted(rv, key=rv.get)[::-1][:2]
    print(f'{n:14s} {len(N_):4d}  {np.median(d):+22.1f} {min(d):+6.1f}  | {np.median([e(h, b) - e(rest, b) for b in R]) if R else 0:+12.1f}        |', ', '.join(f'{k} {rv[k] - np.mean([e(h, b) for b in N_]):+.1f}' for k in q))
