"""Check what was delivered, from the delivered files. usage: python3 verify.py V3_OUT OUT PICK"""
import glob, json, os, re, sys
from concurrent.futures import ThreadPoolExecutor
import numpy as np
import soundfile as sf
from mix import SR, SAME

v3, out, pick = sys.argv[1:4]; d = os.path.join(out, 'deliver'); I = json.load(open(os.path.join(out, 'stems.json')))
def joined(base):
    f = sorted(glob.glob(glob.escape(base) + '.flac')) or sorted(glob.glob(glob.escape(base) + '.part*'), key=lambda p: int(re.search(r'part(\d+)of', p)[1]))
    assert f and all(sf.info(p).subtype == 'PCM_24' for p in f), base; return np.concatenate([sf.read(p)[0] for p in f])
dB = lambda x: 20 * np.log10(np.abs(x).max() + 1e-15)
P = os.path.join(d, 'el-tambor-manda-v4'); m = joined(P + '_master-24bit'); src, _ = sf.read(os.path.join(out, pick, 'master.wav')); a, _ = sf.read(os.path.join(v3, 'master.wav'))
print('master: parts join to the master exactly:', np.array_equal(m, src), '| same length as V3:', len(m) == len(a), '%.2f s' % (len(m) / SR), '| sample peak %.2f dBFS, at full scale: %d, NaN: %d' % (dB(m), (np.abs(m) >= 1).sum(), np.isnan(m).sum()))
def one(k):
    i, n = k; x = joined(f'{d}/stems/el-tambor-manda-v4_stem-{i + 1:02d}-{n[3:]}'); same = '-'
    if n in SAME: same = dB(x / I['gain'] - sf.read(os.path.join(v3, 'stems', n + '.wav'))[0])
    return n, x, dB(x), same
with ThreadPoolExecutor(4) as ex: R = list(ex.map(one, enumerate(I['order'])))
pre, _ = sf.read(os.path.join(out, pick, 'premaster.wav')); tot = sum(r[1] for r in R)
print('stems: %d, sum against the mix before mastering: residual %.0f dBFS (24-bit rounding of %d files is about -130)' % (len(R), dB(tot - pre * I['gain']), len(R)), '| loudest stem %.1f dBFS' % max(r[2] for r in R))
print('instruments against V3\'s stems:', ' '.join(f'{r[0][3:]} {r[3]:.0f}' for r in R if r[3] != '-'), 'dBFS')
