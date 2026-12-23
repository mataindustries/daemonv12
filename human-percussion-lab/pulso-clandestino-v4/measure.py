"""V4 against V3, by the numbers behind each request. usage: python measure.py PART OUT_V3 OUT_V4 [HUMAN_DIR]      PART: levels, hiss, voice, mono, small

levels  loudness, crest, brightness and width by section          mono   what is lost when left and right are summed
hiss    6-16 kHz in every stem: the bed between hits (median) and the hits (98th percentile)
voice   bars 65, 67, 69: STOI (0 to 1, how much of the speech survives) and voice against everything else in the speech bands
small   what a section loses, in LUFS, on a phone (mono, 500 Hz up), a laptop (200 Hz up) and a mono radio, and how loud the bass still is there"""
import glob, os, sys
from concurrent.futures import ThreadPoolExecutor
import numpy as np, soundfile as sf, pyloudnorm as pln
from clean import *
import song as S
part, A, B = sys.argv[1:4]; bar = lambda b: int(sec(at(b)) * SR); lu = pln.Meter(SR).integrated_loudness; read = lambda p, a=1, b=89: sf.read(p, start=bar(a), stop=bar(b))[0]
SEC = [('cocina', 1, 5), ('half-time', 5, 13), ('palabra', 13, 21), ('solos', 21, 25), ('baile', 25, 33), ('rueda', 33, 41), ('calle', 41, 53), ('quiebre', 53, 55), ('drop 57', 57, 61), ('61-64', 61, 65), ('voice 65-70', 65, 71), ('duel', 71, 73), ('dembow', 73, 81), ('salida', 81, 89), ('whole', 1, 89)]
p10 = lambda x: 10 * np.log10(np.mean(x ** 2) + 1e-20)
if part == 'levels':
    def row(s):
        o = []
        for d in (A, B):
            x = read(d + '/master.wav', *s[1:]); m, si = x.mean(1), (x[:, 0] - x[:, 1]) / 2; X = np.abs(np.fft.rfft(m)) ** 2 + np.abs(np.fft.rfft(si)) ** 2; f = np.fft.rfftfreq(len(m), 1 / SR); hs = lambda q: hp(q, 150, 4)
            o.append((lu(x), todb(np.abs(x).max()) - p10(x), 100 * X[f < 60].sum() / X.sum(), 100 * X[f > 2000].sum() / X.sum(), 100 * X[f > 8000].sum() / X.sum(), p10(si) - p10(m), p10(hs(si)) - p10(hs(m))))
        return s[0], o
    print('%-12s' % 'V3 | V4', *['%-15s' % h for h in ('LUFS', 'crest dB', '% <60 Hz', '% >2 kHz', '% >8 kHz', 'side/mid dB', 's/m >150 Hz')])
    with ThreadPoolExecutor(4) as ex: [print('%-12s' % n, *['%6.1f |%6.1f ' % (a, b) for a, b in zip(*o)]) for n, o in ex.map(row, SEC)]
if part == 'hiss':
    def one(n):
        o = []
        for d in (A, B):
            x = bp(read(f'{d}/{n}'), 6000, 16000, 4); k = 441; e = 10 * np.log10((x[:len(x) // k * k].reshape(-1, k, 2) ** 2).mean((1, 2)) + 1e-12); o.append([np.percentile(e[bar(a) // k:bar(b) // k], (50, 98)) for _, a, b in SEC[:-1]])
        return n, o
    print('%-26s' % 'bed/hit, V3 > V4', *['%-17s' % s[0] for s in SEC[:-1]])
    with ThreadPoolExecutor(4) as ex:
        for n, o in ex.map(one, ['master.wav'] + sorted(os.path.basename(p) for p in glob.glob(B + '/stem_*'))): print('%-26s' % n[:-4], *['%-17s' % ('.' if max(a[1], b[1]) < -75 else '%.0f/%.0f>%.0f/%.0f' % (a[0], a[1], b[0], b[1])) for a, b in zip(*o)])
if part == 'mono':
    print('LUFS stereo minus mono (0 = nothing lost; a hard-panned sound loses 3)'); names = ['master.wav'] + sorted(os.path.basename(p) for p in glob.glob(B + '/stem_*'))
    def one(n):
        o = []
        for d in (A, B):
            x = read(f'{d}/{n}'); m = np.repeat(x.mean(1)[:, None], 2, 1); r = []
            for _, a, b in SEC: u, v = lu(x[bar(a):bar(b)]), lu(m[bar(a):bar(b)]); r.append(u - v if u > -55 else np.nan)
            o.append(r)
        return n, o
    print('%-26s' % 'V3 | V4', *['%-11s' % s[0] for s in SEC])
    with ThreadPoolExecutor(4) as ex: [print('%-26s' % n[:-4], *['%-11s' % ('.' if np.isnan(a) or np.isnan(b) else '%.1f|%.1f' % (a, b)) for a, b in zip(*o)]) for n, o in ex.map(one, names)]
if part == 'small':
    SP = {'phone': (500, 9000), 'laptop': (200, 14000), 'mono radio': (100, 10000)}
    def one(s):
        o = []
        for d in (A, B):
            x, l = read(d + '/master.wav', *s[1:]), read(d + '/stem_04-bass.wav', *s[1:]) + read(d + '/stem_03-kick.wav', *s[1:]); u = lu(x)
            for a, b in SP.values(): f = lambda y: np.repeat(lp(hp(y.mean(1), a, 4), b, 2)[:, None], 2, 1); v = lu(f(x)); w = lu(f(l)); o.append((v - u, w - v if np.isfinite(w) else np.nan))
        return s[0], o
    print('LUFS lost, V3 | V4, and (bass and kick against the rest of it)\n%-12s' % '', *['%-32s' % n for n in SP])
    with ThreadPoolExecutor(4) as ex: [print('%-12s' % n, *['%5.1f | %5.1f   (%4.0f | %4.0f)      ' % (o[i][0], o[i + 3][0], o[i][1], o[i + 3][1]) for i in range(3)]) for n, o in ex.map(one, SEC)]
if part == 'voice':
    from pystoi import stoi
    k = CleanKit.__new__(CleanKit); x = hp(sf.read(sys.argv[4] + '/MATARUIDO-TAGS.wav')[0], 25); k.raw = {'MATARUIDO-TAGS': denoise(x, profile(x))}
    for name, words, rate, take in (('65', [65], .86, 1), ('67', [67], .86, 1), ('69', [69], .86, 1), ('65+67+69', [65, 67, 69], .86, 1), ('chops 73', [73], 1., 1), ('chops 75', [75], 1., 2)):
        o = []
        for d in (A, B):
            ref, mx, vo, rest = [], [], [], []
            for b in words:
                a, z = bar(b), bar(b) + int(sec(3.4) * SR); r = np.zeros(z - a)
                for s, q in (('MA', .75), ('TA', 1.25), ('RUI', 1.75), ('DO', 2.5)): y = repitch(k.syl(s, take)[0], rate); i = int(sec(q) * SR) - (0 if rate < 1 else int((.06 if s == 'RUI' else .01) * SR)); y = y[:len(r) - i]; r[i:i + len(y)] += y
                c = int(sec(.6) * SR); m = sf.read(d + '/master.wav', start=a, stop=z)[0].mean(1); v = sf.read(d + '/stem_08-voice.wav', start=a, stop=z)[0].mean(1); ref.append(r[c:]); mx.append(m[c:]); vo.append(v[c:]); rest.append((m - v)[c:])
            r, m, v, e = map(np.concatenate, (ref, mx, vo, rest)); w = np.array([.6, 1, 1.4, 1.6, 1.2, .8]); live = lp(np.abs(r), 20) > .02; snr = [p10(bp(v, f / 2 ** .5, f * 2 ** .5)[live]) - p10(bp(e, f / 2 ** .5, f * 2 ** .5)[live]) for f in (250, 500, 1000, 2000, 4000, 7000)]
            ph = lambda q: lp(hp(q, 500, 4), 9000); tile = lambda q: np.tile(q, 1 + int(1.2 * SR / len(q))); o.append((stoi(tile(r), tile(m), SR), stoi(tile(r), tile(ph(m)), SR), stoi(tile(r), tile(v), SR), float(np.sum(np.clip((np.array(snr) + 15) / 30, 0, 1) * w) / w.sum()), *snr))
        print('%-9s' % name, ' | '.join('STOI in the mix %.2f, on a phone %.2f, voice stem alone %.2f, audibility %.2f, voice-rest dB at 250 500 1k 2k 4k 7k: ' % q[:4] + ' '.join('%+.0f' % s for s in q[4:]) for q in o).replace(' | ', '\n    V4    '))
