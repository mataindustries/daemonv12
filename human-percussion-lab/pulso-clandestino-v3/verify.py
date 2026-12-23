"""Check V3 against the film's window, bars 53-60.

usage: python verify.py OUT_DIR REF_DIR       REF_DIR: v2.mp3, v1-hand-main.wav, v1-hand-fx.wav (V1's drum stems, the timing V2 kept)

1. every locked stroke, V3's drum stems against V1's, by cross-correlation: the timing error itself
2. the film's own detector (el-antro/cues.py) on V3's master against video-cues.json: what the picture will see
3. silence, shout and bass return against V2"""
import json, os, subprocess, sys
import numpy as np, soundfile as sf
from scipy.signal import butter, sosfiltfilt, find_peaks
SR = 44100; T0 = 52 * 4 * 60 / 122; HERE = os.path.dirname(os.path.abspath(__file__)); out, ref = sys.argv[1:3]; res = {}
bp = lambda x, a, b: sosfiltfilt(butter(2, [a, b], 'band', fs=SR, output='sos'), x)
film = lambda t: int(round((T0 + t) * SR))
def win(p): x, sr = sf.read(p, start=film(-1), stop=film(16.5)); assert sr == SR; return x.mean(1)
def mp3(p): r = subprocess.run(['ffmpeg', '-v', 'error', '-i', p, '-ar', str(SR), '-ac', '1', '-f', 'f32le', '-'], capture_output=True, check=True).stdout; return np.frombuffer(r, '<f4').astype(float)[film(-1):film(16.5)]
ix = lambda t: int(round((t + 1) * SR))
def lag(a, b, t, pre=.004, post=.03, s=.02):
    """Milliseconds b is late against a around film time t, and how alike they are."""
    i, j, m = ix(t - pre), ix(t + post), int(s * SR); u = a[i:j]; w = b[i - m:j + m]; c = np.correlate(w, u, 'valid'); e = np.sqrt(np.convolve(w * w, np.ones(len(u)), 'valid') * (u @ u)) + 1e-12; r = c / e; k = int(r.argmax()); return (k - m) / SR * 1000, float(r[k])
m3 = win(f'{out}/master.wav'); v2 = mp3(f'{ref}/v2.mp3'); hand = {'hand-main': '01-hand-drum', 'hand-fx': '02-drum-answers'}
lock = json.load(open(os.path.join(HERE, 'locked-53-60.json')))['parts']; rows = []
for part, stem in hand.items():
    a, b = bp(win(f'{ref}/v1-{part}.wav'), 1500, 9000), bp(win(f'{out}/stem_{stem}.wav'), 1500, 9000)     # the attack lives here; lower down the ring of the stroke before fools the match
    for n in lock[part]: t = n['tick'] / 960 * 60 / 122 - T0; d, r = lag(a, b, t); rows.append((abs(d), d, r, round(t, 3), part, n['art'], n['v']))
good = [r for r in rows if r[2] > .6]; rows.sort(key=lambda r: -r[0]); g = sorted(good, key=lambda r: -r[0])
print(f'1. strokes: {len(rows)} locked, {len(good)} recognised (r > .6); largest error {g[0][0]:.2f} ms at {g[0][3]} s ({g[0][4]} {g[0][5]}); median {np.median([x[0] for x in good]):.2f} ms'); res['stroke_max_ms'] = g[0][0]
for r in rows[:5]: print('     %.2f ms r=%.2f film %.3f %s %s v%.2f' % (r[1], r[2], *r[3:]))
# ---- the film's detector, same constants as cues.py
def env(x, lo, hi, w=.008): y = sosfiltfilt(butter(4, [lo, hi], 'band', fs=SR, output='sos'), x); n = int(w * SR); return np.sqrt(np.convolve(y * y, np.ones(n) / n, 'same'))[::44]
def onsets(e, thr, gap): fs = SR / 44; d = np.maximum(0, e - np.r_[np.full(18, e[0]), e[:-18]]); pk, pr = find_peaks(d, height=thr * d.max(), distance=int(gap * fs)); return [(p / fs - .009, h / d.max()) for p, h in zip(pk, pr['peak_heights'])]
def detect(x):
    x = x[ix(-.5):ix(16.3)]; fs = SR / 44; ti = lambda t: int((t + .5) * fs); E = env(x, 75, 900); o = {'drum': [t - .5 for t, h in onsets(E, .10, .07) if 0 <= t - .5 <= 15.75]}
    a, b = ti(3.9), ti(6.); w = E[a:b] / np.exp(np.convolve(np.log(E[a:b] + 1e-6), np.ones(120) / 120, 'same')); o['roll'] = [t + 3.9 for t, h in onsets(w, .12, .035)]; H = env(x, 1500, 6000); a = ti(7.87); o['tab'] = [t + 7.87 for t, h in onsets(H[a:], .10, .06) if t + 7.87 < 15.75]; return o
cues = json.load(open(os.path.join(HERE, 'video-cues.json'))); now = detect(m3); res['film'] = {}
hits = {'strikes (film moves on these)': [(c, 'drum') for c, s in cues['drum'] if c < 3 and s > .5] + [(c, 'drum') for c, s in cues['drum'] if 5.9 < c < 6.3 and c != 6.024], 'roll': [(c, 'roll') for c, _ in cues['roll']], 'drop, drum cues > .45': [(c, 'drum') for c, s in cues['drum'] if c > 7.85 and s > .45], 'drop, tab cues': [(c, 'tab') for c, *_ in cues['tab']]}
allon = {'drum': np.array(now['drum']), 'roll': np.array(now['roll']), 'tab': np.array(now['tab'])}
for name, L in hits.items():
    d = [(1000 * (allon[k][np.abs(allon[k] - c).argmin()] - c), c) for c, k in L]; ok = [x for x in d if abs(x[0]) <= 25]; miss = [round(c, 3) for x, c in d if abs(x) > 25]; w = max(ok, key=lambda x: abs(x[0])); res['film'][name] = {'found': len(ok), 'of': len(d), 'max_ms': w[0], 'missed': miss}
    print(f'2. {name}: {len(ok)}/{len(d)} found, largest {w[0]:+.1f} ms at {w[1]}, median {np.median([abs(x[0]) for x in ok]):.1f} ms', 'missed ' + str(miss) if miss else '')
def quiet(x, thr=3e-5): a, b = ix(6.2), ix(7.8); q = np.where(np.abs(x[a:b]) > thr)[0]; k = np.diff(q).argmax(); return q[k] / SR + 6.2, q[k + 1] / SR + 6.2
q2, q3 = quiet(v2), quiet(m3); print('3. silence, film s: V2 %.4f-%.4f  V3 %.4f-%.4f' % (*q2, *q3)); res['silence_ms'] = [1000 * (q3[i] - q2[i]) for i in (0, 1)]; print('   edges %+.2f ms and %+.2f ms' % tuple(res['silence_ms']))
vo = bp(win(f'{out}/stem_08-voice.wav'), 300, 3000); a = bp(v2, 300, 3000); d, r = lag(vo, a, 7.45, 0, .38, .03); res['shout_ms'] = -d; print(f'   shout: {-d:+.2f} ms (r {r:.2f})')
def low(x): y = sosfiltfilt(butter(4, [28, 120], 'band', fs=SR, output='sos'), x); n = int(.01 * SR); return np.sqrt(np.convolve(y * y, np.ones(n) / n, 'same'))
def ret(x): e = low(x); a = ix(7.6); s = e[a:ix(8.2)]; return np.argmax(s > .4 * s.max()) / SR + 7.6
r2, r3 = ret(v2), ret(m3); res['bass_return_ms'] = 1000 * (r3 - r2); print(f'   bass return: V2 {r2:.4f}  V3 {r3:.4f}  {1000 * (r3 - r2):+.1f} ms'); json.dump(res, open(f'{out}/verify.json', 'w'), indent=1, default=float)
