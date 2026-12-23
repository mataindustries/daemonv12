"""V4 against the film's window, bars 53-60. usage: python verify.py OUT_DIR REF_DIR

Runs V3's check (every locked stroke against V1's stems, the film's own detector, silence, shout) with two repairs:
- V4 turns the drum's polarity over, so a stroke is recognised either way up;
- the bass return was read at 40 % of the loudest moment of the next 0.6 s, so a louder second note moved it. Here it is read at fixed levels."""
import io, os, subprocess, sys
import numpy as np, soundfile as sf
from scipy.signal import butter, sosfilt
HERE = os.path.dirname(os.path.abspath(__file__)); V3 = os.path.join(HERE, '..', 'pulso-clandestino-v3'); out, ref = sys.argv[1:3]
s = open(os.path.join(V3, 'verify.py')).read(); a = 'k = int(r.argmax()); return (k - m) / SR * 1000, float(r[k])'; assert s.count(a) == 1; s = s.replace(a, 'k = int(np.abs(r).argmax()); return (k - m) / SR * 1000, float(abs(r[k]))').replace('HERE = os.path.dirname(os.path.abspath(__file__))', f'HERE = {V3!r}').replace("V3 %.4f", "V4 %.4f")
i = s.index('def low(x)'); s = s[:i] + "json.dump(res, open(f'{out}/verify.json', 'w'), indent=1, default=float)\n"; exec(compile(s, 'verify', 'exec'))
sos = butter(2, [28, 200], 'band', fs=SR, output='sos'); f0 = 7.862
def cross(x, d): y = np.abs(sosfilt(sos, x)); i = ix(f0); return f0 + np.argmax(y[i:] > 10 ** (d / 20)) / SR
kb = sum(sf.read(f'{out}/stem_{n}.wav', start=film(-1), stop=film(16.5))[0].mean(1) for n in ('03-kick', '04-bass'))
print('   bass return, first moment the lows (28-200 Hz) pass a level:', '; '.join('%d dBFS: V2 %.4f, V4 %.4f, %+.1f ms' % (d, cross(v2, d), cross(m3, d), 1000 * (cross(m3, d) - cross(v2, d))) for d in (-20, -16, -12)))
res['bass_return_ms'] = {d: 1000 * (cross(m3, d) - cross(v2, d)) for d in (-20, -16, -12)}; json.dump(res, open(f'{out}/verify.json', 'w'), indent=1, default=float)
