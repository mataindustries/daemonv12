"""Everything that leaves the studio, read back and proved. usage: python deliver.py OUT_V3 OUT_V4 DELIVERY_DIR [MAX_MB]

mp3 320k; 24-bit FLAC master and ten stems at unity (no trim: added together they are the master);
a 30 s release cut that ends on its own; V3 then V4 at the same loudness, one file for each thing that was asked for."""
import hashlib, json, os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
import numpy as np, pyloudnorm as pln, soundfile as sf
from clean import *
old, out, dst = sys.argv[1:4]; cap = float(sys.argv[4]) if len(sys.argv) > 4 else 1e9; tmp = out + '/work'; [os.makedirs(f'{dst}/{d}', exist_ok=True) for d in ('master', 'stems', 'V3-V4')]; bar = lambda b, q=0: int(round(sec(at(b, q)) * SR)); lu = pln.Meter(SR).integrated_loudness; T = 'PULSO CLANDESTINO V4'; NAME = 'PULSO-CLANDESTINO-V4'
def decode(p): return np.frombuffer(subprocess.run(['ffmpeg', '-v', 'error', '-i', p, '-ar', str(SR), '-ac', '2', '-f', 'f32le', '-'], capture_output=True, check=True).stdout, '<f4').reshape(-1, 2).astype(float)
def ends(x, a, z): x = x.copy(); i, o = int(a * SR), int(z * SR); x[:i] *= np.linspace(0, 1, i)[:, None] ** .5; x[-o:] *= (.5 + .5 * np.cos(np.linspace(0, np.pi, o)))[:, None]; return x
def mp3(x, name, title): w = f'{tmp}/{os.path.basename(name)}.wav'; sf.write(w, x, SR, 'PCM_24'); p = f'{dst}/{name}.mp3'; subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', w, '-c:a', 'libmp3lame', '-b:a', '320k', '-metadata', f'title={title}', '-metadata', 'artist=MATARUIDO', '-id3v2_version', '3', p], check=True); os.remove(w); return p
def flac(x, p):
    """24-bit FLAC, in as many parts as the size cap asks for, cut on bar lines; the parts butt together exactly."""
    put = lambda f, y: sf.write(f, y, SR, 'PCM_24', compression_level=1.); assert np.abs(x).max() < 1, p; put(p + '.flac', x); mb = os.path.getsize(p + '.flac') / 1e6
    if mb <= cap: return [p + '.flac']
    os.remove(p + '.flac')
    for n in range(int(np.ceil(mb / cap)), 40):
        e = [0] + [bar(1 + round(88.8 * j / n)) for j in range(1, n)] + [len(x)]; fs = [f'{p}.part{j + 1}of{n}.flac' for j in range(n)]; [put(f, x[u:v]) for f, u, v in zip(fs, e, e[1:])]
        if max(map(os.path.getsize, fs)) / 1e6 <= cap: return fs
        [os.remove(f) for f in fs]
rd = lambda fs: np.concatenate([sf.read(f)[0] for f in fs]); M = sf.read(out + '/master.wav')[0]; O = sf.read(old + '/master.wav')[0]; rep = {'whole_lufs': dict(v3=round(lu(O), 2), v4=round(lu(M), 2))}

# ---- the release cut: bars 55-64 (roll, silence, shout, drop, hook) into 77-80 (the owner's voice on the hook), then the door shuts on the downbeat of 81
j = int(.004 * SR); a, b = M[bar(55):bar(65)].copy(), M[bar(77) - j:].copy(); b = b[:30 * SR - len(a) + j]; r = np.linspace(0, 1, j)[:, None]; cut = np.concatenate([a[:-j], a[-j:] * (1 - r) ** .5 + b[:j] * r ** .5, b[j:]]); cut = ends(cut, .003, 1.2); assert len(cut) == 30 * SR
# ---- V3 | V4: the louder of the two is turned down, never up, so nothing is limited again
AB = {'1-hook-bars-61-64': (61, 65), '2-voice-bars-65-68': (65, 69), '3-second-drop-bars-72-76': (72, 77), '4-hiss-street-bars-45-52': (45, 53), '5-film-window-bars-53-60': (53, 61)}; gap = np.zeros((int(.8 * SR), 2)); pairs, marks, t = {}, [], 0.
for k, (a_, z_) in AB.items():
    x, y = O[bar(a_):bar(z_)], M[bar(a_):bar(z_)]; lx, ly = lu(x), lu(y); q = min(lx, ly); x, y = ends(x * db(q - lx), .005, .05), ends(y * db(q - ly), .005, .05); pairs[k] = np.concatenate([x, gap, y]); rep.setdefault('ab', {})[k] = dict(v3=round(lx, 2), v4=round(ly, 2), both_now=[round(lu(x), 2), round(lu(y), 2)])
    marks.append('%d:%04.1f V3, %d:%04.1f V4   %s' % (t // 60, t % 60, (t + (len(x) + len(gap)) / SR) // 60, (t + (len(x) + len(gap)) / SR) % 60, k)); t += (len(pairs[k]) + 2 * len(gap)) / SR
rep['ab_marks'] = marks; reel = np.concatenate([np.concatenate([p, gap, gap]) for p in pairs.values()])[:-2 * len(gap)]

names = [f[5:-4] for f in sorted(os.listdir(out)) if f.startswith('stem_')]; S_ = {n: sf.read(f'{out}/stem_{n}.wav')[0] for n in names}
with ThreadPoolExecutor(4) as ex:
    J = {NAME: (M, T), NAME + '-release-cut-30s': (cut, T + ' (30 s)'), 'V3-V4/all-five': (reel, 'PULSO CLANDESTINO, V3 then V4, same loudness')}; mp = {k: ex.submit(mp3, x, k, ti) for k, (x, ti) in J.items()}
    fl = {'master': ex.submit(flac, M, f'{dst}/master/{NAME}-master-24bit'), 'cut': ex.submit(flac, cut, f'{dst}/{NAME}-release-cut-30s-24bit'), **{k: ex.submit(flac, x, f'{dst}/V3-V4/{k}') for k, x in pairs.items()}, **{n: ex.submit(flac, x, f'{dst}/stems/{n}') for n, x in S_.items()}}; mp = {k: v.result() for k, v in mp.items()}; fl = {k: v.result() for k, v in fl.items()}
# ---- read back from the written files
tp = lambda x: round(float(todb(truepeak(x).max())), 2); back = {n: rd(fl[n]) for n in names}; assert np.array_equal(rd(fl['master']), M); u = sum(back.values()); rep['stems_minus_master_db'] = round(float(todb(np.abs(u - M).max())), 1); rep['true_peak_db'] = {'master': tp(M), 'cut': tp(cut), **{n: tp(x) for n, x in back.items()}}; rep['kick_and_bass_side_db'] = {n: round(float(todb(np.abs(back[n][:, 0] - back[n][:, 1]).max())), 1) for n in ('03-kick', '04-bass')}
def look(k):
    x, src = decode(mp[k]), J[k][0]; w, y = src[:4 * SR].mean(1), x[:4 * SR + 4096].mean(1); c = np.fft.irfft(np.fft.rfft(y, 2 ** 19) * np.conj(np.fft.rfft(w, 2 ** 19))); q = int(np.argmax(np.r_[c[-4096:], c[:4096]])) - 4096; return k, dict(seconds=round(len(x) / SR, 3), lossless_seconds=round(len(src) / SR, 3), lufs=round(lu(x), 2), true_peak_db=tp(x), offset_samples=q)
with ThreadPoolExecutor(3) as ex: rep['mp3'] = dict(ex.map(look, J))
rep['files'] = {os.path.relpath(f, dst): dict(mb=round(os.path.getsize(f) / 1e6, 2), sha256=hashlib.sha256(open(f, 'rb').read()).hexdigest()) for f in [*mp.values(), *[f for fs in fl.values() for f in fs]]}; json.dump(rep, open(f'{tmp}/deliver.json', 'w'), indent=1); print(json.dumps({k: v for k, v in rep.items() if k != 'files'}, indent=1)); [print('%6.2f MB  %s' % (v['mb'], k)) for k, v in rep['files'].items()]
