"""Masters, stems, the 30 s cut and the V2/V3 A/B. usage: python3 deliver.py OUT_DIR V2-master.wav   (writes OUT_DIR/deliver)"""
import json, os, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
import numpy as np
import soundfile as sf
from mix import SR, BEAT, T, PARTS

out, v2file = sys.argv[1], sys.argv[2]; d = os.path.join(out, 'deliver'); os.makedirs(d, exist_ok=True); P = 'el-tambor-manda-v3'
def ff(*a): subprocess.run(['ffmpeg', '-hide_banner', '-nostdin', '-v', 'error', '-y', *a], check=True)
def measure(path):
    s = subprocess.run(['ffmpeg', '-hide_banner', '-nostdin', '-nostats', '-i', path, '-af', 'ebur128=peak=true', '-f', 'null', '-'], capture_output=True, text=True).stderr
    s = s[s.rindex('Summary:'):]; return float(re.search(r'I:\s+(-?[\d.]+)', s)[1]), float(re.search(r'Peak:\s+(-?[\d.]+)', s)[1])
def tags(t): return ['-map_metadata', '-1', '-metadata', f'title={t}', '-metadata', 'artist=MATARUIDO', '-metadata', 'album=HUMAN PERCUSSION SESSIONS 001']
def mp3(src, dst, t): ff('-i', src, '-codec:a', 'libmp3lame', '-b:a', '320k', '-id3v2_version', '3', *tags(t), dst)
def flac(src, dst, t, bits=24): ff('-i', src, '-c:a', 'flac', '-compression_level', '12', '-sample_fmt', 's32' if bits == 24 else 's16', *(['-bits_per_raw_sample', '24'] if bits == 24 else []), *tags(t), dst)
LIMIT = 6.8e6      # the Drive connector refuses larger files
def split(src, base, t, bits):
    """Write a lossless file; if it is over the limit, write equal parts instead. Joined in order they are the file, sample for sample."""
    dst = base + '.flac'; flac(src, dst, t, bits); size = os.path.getsize(dst); n = 1
    while n == 1 and size > LIMIT or n > 1 and max(os.path.getsize(p) for p in parts) > LIMIT:
        n = n + 1 if n > 1 else int(np.ceil(size / LIMIT)); info = sf.info(src).frames; edges = [info * i // n for i in range(n + 1)]
        for old in ([] if n == 1 else [f for f in os.listdir(os.path.dirname(base)) if f.startswith(os.path.basename(base) + '.part')]): os.remove(os.path.join(os.path.dirname(base), old))
        parts = []
        for i in range(n):
            x, _ = sf.read(src, start=edges[i], stop=edges[i + 1], dtype='int32'); w = f'{src}.{i}.wav'; sf.write(w, x, SR, subtype='PCM_24' if bits == 24 else 'PCM_16')
            p = f'{base}.part{i + 1}of{n}.flac'; flac(w, p, f'{t} (part {i + 1} of {n})', bits); parts.append(p); os.remove(w)
def put(name, x, t, lossless=True):
    w = os.path.join(out, name + '.wav'); sf.write(w, x, SR, subtype='PCM_24'); mp3(w, os.path.join(d, name + '.mp3'), t)
    if lossless: flac(w, os.path.join(d, name + '.flac'), t)
    return w

m, _ = sf.read(os.path.join(out, 'master.wav')); full = os.path.join(out, 'master.wav')
jobs = [lambda: mp3(full, f'{d}/{P}_320k.mp3', 'EL TAMBOR MANDA V3'), lambda: split(full, f'{d}/{P}_master-24bit', 'EL TAMBOR MANDA V3', 24)]
# stems: one common gain so none clips; they sum to the pre-master mix at that gain
peak = max(np.abs(sf.read(os.path.join(out, 'stems', n + '.wav'))[0]).max() for n in PARTS); g = min(1.0, 10 ** (-1 / 20) / peak)
os.makedirs(f'{d}/stems', exist_ok=True)
order = [n for n in PARTS if n != '14-golpe']; order.insert(4, '14-golpe')
def stem(i, n):
    x, _ = sf.read(os.path.join(out, 'stems', n + '.wav')); w = os.path.join(out, 'stems', n + '.16.wav'); sf.write(w, x * g, SR, subtype='PCM_16')
    split(w, f'{d}/stems/{P}_stem-{i + 1:02d}-{n[3:]}', f'EL TAMBOR MANDA V3: {n[3:]}', 16); os.remove(w)
jobs += [lambda i=i, n=n: stem(i, n) for i, n in enumerate(order)]
# the 30 s cut, exactly 30.0 s from the pickup of bar 46: "¿el tambor manda?", "nada me pa-", el golpe, the silence, the whisper, the return
a = round(T(45, 3.44) * SR); b = a + 30 * SR; cut = m[a:b].copy(); cut[:220] *= np.linspace(0, 1, 220)[:, None]; f = int(BEAT * SR); cut[-f:] *= np.cos(np.linspace(0, np.pi / 2, f))[:, None] ** 2
jobs.append(lambda: put(f'{P}_30s-cut', cut, 'EL TAMBOR MANDA V3: el golpe (30 s)'))
with ThreadPoolExecutor(4) as ex: [j.result() for j in [ex.submit(j) for j in jobs]]

# A/B: the same moments of both records, each excerpt at -20 LUFS with no limiting, V2 first
v2, sr2 = sf.read(v2file); assert sr2 == SR; ab, cues, t = [], [], 0.0
for name, b2, b3 in (('opening', (1, 6), (1, 6)), ('the title, sung', (13, 17), (13, 17)), ('el golpe, the hush, the return', (48, 57), (48, 57)), ('the climax', (57, 61), (61, 65))):
    for who, x, (s, e) in (('V2', v2, b2), ('V3', m, b3)):
        y = x[int(T(s) * SR):int(T(e) * SR)].copy(); y[:220] *= np.linspace(0, 1, 220)[:, None]; k = int(.25 * SR); y[-k:] *= np.linspace(1, 0, k)[:, None]
        tmp = os.path.join(out, 'ab.wav'); sf.write(tmp, y, SR, subtype='PCM_24'); l, pk = measure(tmp); gain = -20 - l
        assert pk + gain < -0.5, (name, who, pk + gain)
        y *= 10 ** (gain / 20); cues.append(f'{int(t // 60)}:{t % 60:04.1f}  {who}  {name} (bars {s}-{e - 1})'); ab += [y, np.zeros((int(.6 * SR), 2))]; t += len(y) / SR + .6
put(f'{P}_AB-v2-v3', np.concatenate(ab), 'EL TAMBOR MANDA: V2 / V3 at matched loudness', lossless=False)
open(f'{d}/{P}_AB-cues.txt', 'w').write('V2 and V3, the same moments, every excerpt at -20.0 LUFS, no limiting.\n\n' + '\n'.join(cues) + '\n')
C = json.load(open(os.path.join(out, 'score/calls.json')))
fmt = lambda s: f'{int(s // 60)}:{s % 60:06.3f}'
with open(f'{d}/{P}_drum-calls.csv', 'w') as fcsv:
    fcsv.write('bar,beats,times,first_seconds,call,band\n')
    for c in C: fcsv.write(f"{c['bar']},{' '.join(f'{x + 1:g}' for x in c['beats'])},{' '.join(fmt(s) for s in c['seconds'])},{c['seconds'][0]:.3f},\"{c['call']}\",\"{c['band'].replace(chr(34), chr(39))}\"\n")
for n in (f'{P}_320k.mp3', f'{P}_master-24bit.flac', f'{P}_30s-cut.mp3', f'{P}_AB-v2-v3.mp3'): print(n, '%.1f MB' % (os.path.getsize(f'{d}/{n}') / 1e6), 'LUFS %.1f, true peak %.1f' % measure(f'{d}/{n}'))
print('stem gain %.1f dB' % (20 * np.log10(g)))
