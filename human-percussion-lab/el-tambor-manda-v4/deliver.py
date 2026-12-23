"""Masters, 24-bit stems, the 30 s cut and the three auditions. usage: python3 deliver.py V3_OUT OUT PICK [auditions|master|stems]   (writes OUT/deliver)"""
import json, os, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
import numpy as np
import soundfile as sf
from mix import SR, BEAT, T, STEMS, SAME, VOICES

v3, out, pick, only = sys.argv[1], sys.argv[2], sys.argv[3], (sys.argv[4:] or ['all'])[0]
d = os.path.join(out, 'deliver'); os.makedirs(os.path.join(d, 'stems'), exist_ok=True); P = 'el-tambor-manda-v4'; tmp = os.path.join(out, 'tmp'); os.makedirs(tmp, exist_ok=True)
NAME = {'A': 'original-v3', 'B': 'transparent', 'C': 'warmer-deeper'}
def ff(*a): subprocess.run(['ffmpeg', '-hide_banner', '-nostdin', '-v', 'error', '-y', *a], check=True)
def measure(path):
    s = subprocess.run(['ffmpeg', '-hide_banner', '-nostdin', '-nostats', '-i', path, '-af', 'ebur128=peak=true', '-f', 'null', '-'], capture_output=True, text=True).stderr
    s = s[s.rindex('Summary:'):]; return float(re.search(r'I:\s+(-?[\d.]+)', s)[1]), float(re.search(r'Peak:\s+(-?[\d.]+|-inf)', s)[1])
def tags(t): return ['-map_metadata', '-1', '-metadata', f'title={t}', '-metadata', 'artist=MATARUIDO', '-metadata', 'album=HUMAN PERCUSSION SESSIONS 001']
def mp3(src, dst, t): ff('-i', src, '-codec:a', 'libmp3lame', '-b:a', '320k', '-id3v2_version', '3', *tags(t), dst)
def flac(src, dst, t): ff('-i', src, '-c:a', 'flac', '-compression_level', '12', '-sample_fmt', 's32', '-bits_per_raw_sample', '24', *tags(t), dst)
LIMIT = 6.8e6      # the Drive connector refuses larger files
def pack(src, base, t):
    """24-bit FLAC, in as many equal parts as the limit needs. Joined in order they are the file, sample for sample."""
    n = 1
    while True:
        N = sf.info(src).frames; e = [N * i // n for i in range(n + 1)]; made = []
        for i in range(n):
            w, p = src, base + '.flac'
            if n > 1: w = f'{src}.{i}.wav'; p = f'{base}.part{i + 1}of{n}.flac'; sf.write(w, sf.read(src, start=e[i], stop=e[i + 1], dtype='int32')[0], SR, subtype='PCM_24')
            flac(w, p, t if n == 1 else f'{t} (part {i + 1} of {n})'); made.append(p)
            if w != src: os.remove(w)
        big = max(map(os.path.getsize, made))
        if big <= LIMIT: return made
        n = max(n + 1, int(np.ceil(n * big / LIMIT)))
        for p in made: os.remove(p)
def stem_path(m, n): return os.path.join(v3 if m == 'A' or n in SAME else os.path.join(out, m), 'stems', n + '.wav')
def master_path(m): return os.path.join(v3, 'master.wav') if m == 'A' else os.path.join(out, m, 'master.wav')
def fade(x, i=.005, o=.05): x = x.copy(); a, b = int(i * SR), int(o * SR); x[:a] *= np.linspace(0, 1, a)[:, None]; x[-b:] *= np.linspace(1, 0, b)[:, None]; return x

# the same moments, first in the record and then the voices alone, every excerpt of every version at the same loudness
CLIPS = (('opening whisper and hook', T(1), T(4)), ('title, his voice', T(13, -.4), T(16, 3.9)), ('mutiny, golpe, whisper 1:55', T(48), T(52, .4)), ('candela, everybody', T(61), T(63)), ('last title and final whisper', T(73), T(75, 4.6)))
ALONE = (('opening whisper', T(1, 3), T(2, .5)), ('title, his voice', T(13, -.4), T(16, 3.9)), ('whisper 1:55', T(51, -.6), T(52, .3)), ('coro and ad-libs', T(46, -.6), T(48, 3.9)), ('candela, everybody', T(61), T(63)), ('final whisper', T(75, 2.9), T(75, 4.6)))
def audition(m):
    parts, cues, t = [], [], 0.0
    for alone, clips in ((0, CLIPS), (1, ALONE)):
        for name, a, b in clips:
            r = lambda p: sf.read(p, start=int(a * SR), stop=int(b * SR))[0]
            x = fade(sum(r(stem_path(m, n)) for n in VOICES if os.path.exists(stem_path(m, n)) and not (m == 'A' and n[:2] == '15')) if alone else r(master_path(m)))
            w = os.path.join(tmp, f'{m}{len(cues)}.wav'); pad = np.zeros((int(.5 * SR), 2)); sf.write(w, np.concatenate([pad, x, pad]), SR, subtype='FLOAT'); l, pk = measure(w); g = -20 - l
            if pk + g > -1: raise SystemExit(f'{m} {name}: would clip, {pk + g:.1f}')
            x = x * 10 ** (g / 20); cues.append((t, ('voices alone: ' if alone else 'in the record: ') + name)); parts += [x, np.zeros((int(.7 * SR), 2))]; t += len(x) / SR + .7
    w = os.path.join(tmp, f'aud{m}.wav'); sf.write(w, np.concatenate(parts), SR, subtype='PCM_24'); dst = f'{d}/{P}_audition-{m}_{NAME[m]}.mp3'; mp3(w, dst, f'EL TAMBOR MANDA audition {m}: {NAME[m]}'); return cues, os.path.basename(dst), measure(dst)


if only in ('all', 'auditions'):
    with ThreadPoolExecutor(3) as ex: R = list(ex.map(audition, 'ABC'))
    open(f'{d}/{P}_audition-cues.txt', 'w').write('A = V3 as it was, B = transparent restoration, C = warmer and deeper. Same moments at the same times in all three files,\nevery excerpt at -20 LUFS, no limiting. In "voices alone" the whispers are turned up as loud as the singing, so any hiss is easy to hear.\n\n' + '\n'.join(f'{int(t // 60)}:{t % 60:04.1f}  {n}' for t, n in R[0][0]) + '\n')
    for c, n, l in R: print(n, 'LUFS %.1f, true peak %.1f' % l)
if only in ('all', 'master'):
    full = master_path(pick); m, _ = sf.read(full); a = round(T(45, 3.44) * SR); cut = m[a:a + 30 * SR].copy(); cut[:220] *= np.linspace(0, 1, 220)[:, None]; f = int(BEAT * SR); cut[-f:] *= np.cos(np.linspace(0, np.pi / 2, f))[:, None] ** 2
    c = os.path.join(tmp, 'cut.wav'); sf.write(c, cut, SR, subtype='PCM_24'); t = 'EL TAMBOR MANDA V4'
    with ThreadPoolExecutor(4) as ex: [j.result() for j in [ex.submit(mp3, full, f'{d}/{P}_320k.mp3', t), ex.submit(pack, full, f'{d}/{P}_master-24bit', t), ex.submit(mp3, c, f'{d}/{P}_30s-cut.mp3', t + ': el golpe (30 s)'), ex.submit(flac, c, f'{d}/{P}_30s-cut.flac', t + ': el golpe (30 s)')]]
    fmt = lambda s: f'{int(s // 60)}:{s % 60:06.3f}'
    with open(f'{d}/{P}_drum-calls.csv', 'w') as o:
        o.write('bar,beats,times,first_seconds,call,band\n')
        for q in json.load(open(os.path.join(v3, 'score/calls.json'))): o.write(f"{q['bar']},{' '.join(f'{x + 1:g}' for x in q['beats'])},{' '.join(fmt(s) for s in q['seconds'])},{q['seconds'][0]:.3f},\"{q['call']}\",\"{q['band'].replace(chr(34), chr(39))}\"\n")
    print('master  LUFS %.1f, true peak %.1f' % measure(full)); [print(n, 'LUFS %.1f, true peak %.1f' % measure(f'{d}/{P}_{n}')) for n in ('320k.mp3', '30s-cut.mp3')]
if only in ('all', 'stems'):
    order = [n for n in STEMS if n[:2] not in ('14', '15')]; order.insert(4, '14-golpe'); order.append('15-whispered-shaker')
    peak = max(np.abs(sf.read(stem_path(pick, n))[0]).max() for n in order); g = min(1.0, 10 ** (-1 / 20) / peak)
    def stem(k):
        i, n = k; w = os.path.join(tmp, n + '.wav'); sf.write(w, sf.read(stem_path(pick, n))[0] * g, SR, subtype='PCM_24'); r = pack(w, f'{d}/stems/{P}_stem-{i + 1:02d}-{n[3:]}', f'EL TAMBOR MANDA V4: {n[3:]}'); os.remove(w); return n[3:], len(r)
    with ThreadPoolExecutor(4) as ex: print('stems at %+.2f dB, one gain for all:' % (20 * np.log10(g)), ' '.join('%s x%d' % r for r in ex.map(stem, enumerate(order))))
    json.dump({'gain': g, 'order': order}, open(os.path.join(out, 'stems.json'), 'w'))
