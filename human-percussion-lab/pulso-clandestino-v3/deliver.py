"""Everything that leaves the studio, and proof that the files are what they say.

usage: python deliver.py OUT_DIR REF_DIR DELIVERY_DIR [MAX_MB]     after render.py; REF_DIR holds v2.mp3

mp3 320k CBR; master and stems as 24-bit FLAC. Alone, a stem can stand higher than the finished sum (the drum reaches
+2.5 dBFS), so all ten are written 3 dB down: all faders level, master fader +3 dB, and they are the master;
a 30 s cut that opens on the roll and drops after 3.9 s; A/B of V2 and V3 with each pair at the same loudness."""
import hashlib, json, os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
import numpy as np, pyloudnorm as pl, soundfile as sf
from dsp import SR, truepeak, todb, db
out, ref, dst = sys.argv[1:4]; cap = float(sys.argv[4]) if len(sys.argv) > 4 else 1e9; os.makedirs(dst + '/stems', exist_ok=True); BAR = 240 / 122; bar = lambda b: int(round((b - 1) * BAR * SR)); lu = pl.Meter(SR).integrated_loudness; tmp = out + '/work'; T = 'PULSO CLANDESTINO V3'; TRIM = db(-3)
def run(*a): subprocess.run(['ffmpeg', '-v', 'error', '-y', *a], check=True)
def decode(p): return np.frombuffer(subprocess.run(['ffmpeg', '-v', 'error', '-i', p, '-ar', str(SR), '-ac', '2', '-f', 'f32le', '-'], capture_output=True, check=True).stdout, '<f4').reshape(-1, 2).astype(float)
def fades(x, a, z): x = x.copy(); i, o = int(a * SR), int(z * SR); x[:i] *= np.linspace(0, 1, i)[:, None] ** .5; x[-o:] *= np.linspace(1, 0, o)[:, None]; return x
def mp3(x, name, title): w = f'{tmp}/{name}.wav'; sf.write(w, x, SR, 'PCM_24'); p = f'{dst}/{name}.mp3'; run('-i', w, '-c:a', 'libmp3lame', '-b:a', '320k', '-metadata', f'title={title}', '-metadata', 'artist=MATARUIDO', '-id3v2_version', '3', p); os.remove(w); return p
M, _ = sf.read(out + '/master.wav'); V2 = decode(ref + '/v2.mp3'); rep = {}
# ---- A/B: V3 turned down to V2, pair by pair; V2 is never touched, so nothing is limited twice
def pair(a, z): A, B = V2[bar(a):bar(z)], M[bar(a):bar(z)]; la, lb = lu(A), lu(B); C = B * db(la - lb); return fades(A, .01, .06), fades(C, .01, .06), dict(bars=[a, z], v2_lufs=round(la, 2), v3_lufs=round(lb, 2), v3_turned_down_db=round(la - lb, 2), after=round(lu(C), 2))
gap = np.zeros((int(1. * SR), 2)); seq, marks, t = [], [], 0
for a, z in ((13, 21), (53, 69)):
    A, B, info = pair(a, z); rep.setdefault('ab', []).append(info)
    for n, x in (('V2', A), ('V3', B)): marks.append(f'{int(t // 60)}:{t % 60:04.1f}  {n}, bars {a}-{z - 1}'); seq += [x, gap]; t += (len(x) + len(gap)) / SR
rep['ab_marks'] = marks; i = bar(55); cut = fades(M[i:i + 30 * SR], .003, .35); names = [n[5:-4] for n in sorted(os.listdir(out)) if n.startswith('stem_')]
def flac(x, p):
    """24-bit FLAC, in as many equal parts as the size cap asks for. Parts are cut on a bar line and butt together exactly."""
    sf.write(p + '.flac', x, SR, 'PCM_24', compression_level=1.); mb = os.path.getsize(p + '.flac') / 1e6
    if mb <= cap: return [p + '.flac']
    os.remove(p + '.flac')
    for n in range(int(np.ceil(mb / cap)), 40):
        e = [0] + [bar(1 + round(88.8 * j / n)) for j in range(1, n)] + [len(x)]; fs = [f'{p}.part{j + 1}of{n}.flac' for j in range(n)]
        for f, u, v in zip(fs, e, e[1:]): sf.write(f, x[u:v], SR, 'PCM_24', compression_level=1.)
        if max(map(os.path.getsize, fs)) / 1e6 <= cap: return fs
        [os.remove(f) for f in fs]
def stem(n): x = sf.read(f'{out}/stem_{n}.wav')[0] * TRIM; assert np.abs(x).max() < 1, n; return x, flac(x, f'{dst}/stems/{n}')
with ThreadPoolExecutor(4) as ex:
    J = [ex.submit(mp3, M, 'PULSO-CLANDESTINO-V3', T), ex.submit(mp3, cut, 'PULSO-CLANDESTINO-V3-drop-30s', T + ' (drop, 30 s)'), ex.submit(mp3, np.concatenate(seq[:-1]), 'V2-V3-AB-matched-loudness', 'PULSO CLANDESTINO, V2 / V3 at matched loudness')]
    F = ex.submit(flac, M, f'{dst}/PULSO-CLANDESTINO-V3-master-24bit'); C = ex.submit(flac, cut, f'{dst}/PULSO-CLANDESTINO-V3-drop-30s-24bit'); stems = list(ex.map(stem, names)); full, drop, ab = [j.result() for j in J]; mf, cf = F.result(), C.result()
# ---- read back what was written
rd = lambda fs: np.concatenate([sf.read(f)[0] for f in fs]); m2 = rd(mf); assert np.array_equal(m2, M); s2 = sum(rd(f) for _, f in stems); rep['stems_minus_master_db'] = round(float(todb(np.abs(s2 / TRIM - M).max())), 1); rep['cut_is_master'] = bool(np.array_equal(rd(cf)[int(.01 * SR):29 * SR], M[i:][int(.01 * SR):29 * SR]))
def look(p):
    x = decode(p); a = x.mean(1); src = {full: M, drop: cut, ab: np.concatenate(seq[:-1])}[p].mean(1); s = min(len(src), 4 * SR); w = src[:s]; c = np.fft.irfft(np.fft.rfft(a[:s + 4096], 2 ** 19) * np.conj(np.fft.rfft(w, 2 ** 19))); k = int(np.argmax(c[:4096])); k = k if c[k] >= c[-4096:].max() else int(np.argmax(c[-4096:])) - 4096
    return os.path.basename(p), dict(seconds=round(len(x) / SR, 3), source_seconds=round(len(src) / SR, 3), lufs=round(lu(x), 2), true_peak_db=round(float(todb(truepeak(x).max())), 2), offset_samples=k)
with ThreadPoolExecutor(3) as ex: rep['mp3'] = dict(ex.map(look, (full, drop, ab)))
rep['files'] = {os.path.relpath(f, dst): dict(mb=round(os.path.getsize(f) / 1e6, 2), sha256=hashlib.sha256(open(f, 'rb').read()).hexdigest()) for f in [full, drop, ab, *mf, *cf, *[f for _, fs in stems for f in fs]]}
json.dump(rep, open(f'{tmp}/deliver.json', 'w'), indent=1); print(json.dumps({k: v for k, v in rep.items() if k != 'files'}, indent=1)); [print(f"{v['mb']:7.2f} MB  {k}") for k, v in rep['files'].items()]
