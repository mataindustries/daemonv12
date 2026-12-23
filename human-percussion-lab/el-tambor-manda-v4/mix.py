"""EL TAMBOR MANDA V4: V3's mix with the voices restored. Everything that is not a voice is V3's own stem, bit for bit.

usage: python3 mix.py V3_OUT OUT MODE [stems|master]     MODE: A (V3's chain on V3's voices, the proof that nothing else moved),
       B (transparent restoration), C (warmer and deeper)

Pan, automation, the yielding to the drum and the shutting on its orders are V3's code, run again. What changes is how each
voice is treated, one chain per kind of voice, and each is brought to the level V3 gave it, measured in the body of the
voice (250 Hz - 4 kHz), so what is taken out of the top is not made up by turning him up.
"""
import importlib.util, json, os, shutil, sys
from multiprocessing import Pool
import numpy as np
import soundfile as sf
from scipy.ndimage import maximum_filter1d, uniform_filter1d
from scipy.signal import butter, sosfiltfilt

HERE = os.path.dirname(os.path.abspath(__file__))
_s = importlib.util.spec_from_file_location('mix3', os.path.join(HERE, '../el-tambor-manda-v3/mix.py')); M = importlib.util.module_from_spec(_s); _s.loader.exec_module(M)
SR, BEAT, T, eq, comp, db = M.SR, M.BEAT, M.T, M.eq, M.comp, M.db
TARGET = -12.0
SAME = [n for n in M.PARTS if n not in ('10-voz', '11-coro', '12-nada-me-para', '13-susurro')]
# V4 stem: (V3 part whose place it takes, V3's files, V4's files). V3's one whisper stem becomes two, the whispers and the beat made of them
VOICES = {
    '10-voz': ('10-voz', ['lead'], ['lead']),
    '11-coro': ('11-coro', ['coro', 'shout'], ['coro+corolow', 'shout']),
    '12-nada-me-para': ('12-nada-me-para', ['nada', 'uh'], ['nada', 'uh']),
    '13-susurro': ('13-susurro', ['whisper', 'mouth'], ['whisper', None]),
    '15-whispered-shaker': ('13-susurro', ['whisper', 'mouth'], ['shaker', 'mouth']),
}
STEMS = [*M.PARTS, '15-whispered-shaker']


# ---------------------------------------------------------------- tools
def zband(x, f, kind, order=2): return sosfiltfilt(butter(order, f, kind, fs=SR, output='sos'), x + M._hush, axis=0)
def smooth_db(x, hop=64):
    n = len(x) // hop + 1; m = np.zeros(n * hop); m[:len(x)] = (x ** 2).mean(1); return 10 * np.log10(m.reshape(n, hop).mean(1) + 1e-12)
def deess(x, ratio, most, edge=4800, amount=.75):
    """Pull the band above `edge` down only while it stands out: when it is more than `ratio` dB over the voice's body it is
    brought back, never by more than `most` dB. The split is phase-true, so when it does nothing it is nothing."""
    hop = 64; hi = zband(x, edge, 'highpass'); body = uniform_filter1d(maximum_filter1d(smooth_db(zband(x, (300, 3000), 'bandpass')), 9), 9)
    over = np.maximum(0, smooth_db(hi) - np.maximum(body, -62) - ratio); cut = np.minimum(over * amount, most)
    cut = uniform_filter1d(maximum_filter1d(cut, 5), 7); g = 10 ** (-np.interp(np.arange(len(x)), np.arange(len(cut)) * hop + hop / 2, cut) / 20)
    return x - hi * (1 - g)[:, None]
def heat(x, gain, mix):
    """V3's drive, split in two: the voice itself passes whole, and only the harmonics the drive adds are stopped at 6 kHz."""
    k = db(gain); g = k ** .45; low = eq(x, ('lp', 7000)); return x * (1 - mix + mix * g) + eq(np.tanh(low * k) / k ** .55 - low * g, ('lp', 6000)) * mix
def body(x):
    """Level of the voice where the voice is: 250 Hz - 4 kHz, over the moments it sounds."""
    lv = smooth_db(zband(x, (250, 4000), 'bandpass'), 441); lv = lv[lv > lv.max() - 25]; return 10 * np.log10((10 ** (lv / 10)).mean())
def like(new, ref): return new * db(body(ref) - body(new))


# ---------------------------------------------------------------- one chain per kind of voice
# B keeps V3's words-in-front tone and stops lifting the top; C gives back the chest V3 carved out and lets the top fall
def lead(x, m):
    if m == 'B': x = comp(eq(x, ('hp', 80), ('peak', 260, -1, .9), ('peak', 1300, 2, .8), ('peak', 3000, 3, .7)), -28, 3, .006, .14, 8); return heat(comp(deess(x, -13, 6), -20, 2.2, .002, .08, 2), 9, .3)
    x = comp(eq(x, ('hp', 65), ('low', 210, 3), ('peak', 1300, 1.5, .8), ('peak', 2700, 1.5, .7), ('high', 6500, -2.5)), -28, 2.8, .008, .16, 8); return heat(comp(deess(x, -16, 8), -20, 2, .003, .10, 2), 9, .4)
def coro(x, m):
    if m == 'B': return heat(deess(comp(eq(x, ('hp', 110), ('peak', 330, -2, .9), ('peak', 2600, 3, .7)), -24, 3.2, .005, .14, 5), -13, 6), 9, .3)
    return heat(deess(comp(eq(x, ('hp', 95), ('low', 230, 1.5), ('peak', 2500, 2, .7), ('high', 6500, -2.5)), -24, 3, .007, .15, 5), -16, 8), 9, .4)
def shout(x, m):
    if m == 'B': return heat(deess(comp(eq(x, ('hp', 120), ('peak', 350, -1.5, .9), ('peak', 2300, 2.5, .7)), -20, 3, .008, .12, 4), -12, 6), 11, .4)
    return heat(deess(comp(eq(x, ('hp', 100), ('low', 230, 1.5), ('peak', 2200, 2, .7), ('high', 6500, -2.5)), -20, 3, .008, .13, 4), -15, 8), 11, .45)
def nada(x, m):
    if m == 'B': return heat(deess(comp(eq(x, ('hp', 150), ('peak', 300, -1.5, 1.0), ('peak', 2500, 1, .8)), -24, 3.5, .004, .1, 6), -12, 6), 12, .45)
    return heat(deess(comp(eq(x, ('hp', 110), ('low', 230, 2), ('peak', 2400, .5, .8), ('high', 6500, -3)), -24, 3.2, .005, .12, 6), -15, 8), 12, .5)
def uh(x, m): return eq(x, ('hp', 120), ('peak', 2500, 1.5, .8)) if m == 'B' else eq(x, ('hp', 90), ('low', 230, 1.5), ('peak', 2400, 1, .8), ('high', 7000, -3))
# A whisper has no notes, only shaped breath: all of it is "hiss", and what makes it a voice is the 200 Hz - 4 kHz shape. V3
# cut below 220 Hz, lifted 3 kHz and 6 kHz, and the master lifted both again. B undoes exactly that; C leans into the mouth
def whisper(x, m):
    if m == 'B': return comp(deess(eq(x, ('hp', 110), ('peak', 330, 1.5, .7), ('high', 2400, -1.5), ('high', 7500, -2.5)), -14, 7), -40, 2, .006, .14, 10)
    return comp(deess(eq(x, ('hp', 90), ('peak', 380, 3.5, .6), ('peak', 1500, 1, .8), ('high', 2600, -2.5), ('high', 6500, -3.2)), -16, 8), -40, 2, .008, .16, 10)
def shaker(x, m): return deess(whisper(x, m), -18, 8)                # a beat, not a word: it can sit darker still
def mouth(x, m): return deess(eq(x, ('hp', 1800), ('lp', 9000 if m == 'B' else 7000)), 2 if m == 'B' else 0, 6)
CHAIN = {'lead': lead, 'coro+corolow': coro, 'shout': shout, 'nada': nada, 'uh': uh, 'whisper': whisper, 'shaker': shaker, 'mouth': mouth}


def split3(n, xs):
    """V3's chain, one file at a time (it adds the two at the end, so this is the same sum)."""
    z = np.zeros_like(xs[0]); return [M._tone(n, [xs[0], z]) if len(xs) > 1 else M._tone(n, xs)] + ([M._tone(n, [z, xs[1]])] if len(xs) > 1 else [])
def load(out, f):
    y = np.zeros((M.L, 2))
    for k in f.split('+'): x, sr = sf.read(os.path.join(out, 'voice', k + '.wav')); assert sr == SR; x = x[:M.L]; y[:len(x)] += x
    return y


M._tone, M._verb = M.tone, M.verb
def soft_send(x, room, plaza): return M._verb(eq(x, ('hp', 160), ('lp', 5000)), room, plaza)    # the room answers the voice, not its breath


def voice_part(job):
    """One V4 vocal stem, through V3's own part(): same pan, rides, ducking, gates, fade."""
    name, v3, out, mode = job; old, f3, f4 = VOICES[name]; M.window(None); eq(np.zeros((M.L, 2)))
    work = os.path.join(out, mode, 'work', name); os.makedirs(os.path.join(work, 'voice'), exist_ok=True); os.makedirs(os.path.join(work, 'score'), exist_ok=True)
    for f in ('gates', 'voice'): shutil.copy(os.path.join(v3, 'score', f + '.json'), os.path.join(work, 'score'))
    for f in f3: 
        dst = os.path.join(work, 'voice', f + '.wav')
        if not os.path.exists(dst): os.symlink(os.path.join(os.path.abspath(v3), 'voice', f + '.wav'), dst)
    if mode != 'A':
        def tone4(n, xs):
            tot = 0
            for ref, f, x3 in zip(split3(n, xs), f4, xs):
                if f is None: continue
                y = CHAIN[f](load(out, f), mode)
                if name in ('13-susurro', '15-whispered-shaker') and f != 'mouth':                # V3 had these in one file: compare like with like
                    on = maximum_filter1d((np.abs(load(out, f)).max(1) > 0).astype(np.int8), 2205)[:, None]; ref = ref * on
                tot = tot + like(y, ref)
            return tot
        M.tone, M.verb = tone4, soft_send
    M.part((old, work, None)); g3, g4 = (float(open(os.path.join(d, 'gains', old)).read()) for d in (v3, work))
    x, _ = sf.read(os.path.join(work, 'stems', old + '.wav')); os.makedirs(os.path.join(out, mode, 'stems'), exist_ok=True)
    x = x * db(g3 - g4); sf.write(os.path.join(out, mode, 'stems', name + '.wav'), x, SR, subtype='FLOAT'); shutil.rmtree(work); return name, round(float(g3 - g4), 2)


def premaster(v3, out, mode):
    names = [n for n in STEMS if not (mode == 'A' and n == '15-whispered-shaker')]
    return sum(sf.read(os.path.join(v3 if n in SAME else os.path.join(out, mode), 'stems', n + '.wav'))[0] for n in names)


def master(v3, out, mode):
    M.window(None); x = premaster(v3, out, mode); d = os.path.join(out, mode); sf.write(os.path.join(d, 'premaster.wav'), x, SR, subtype='FLOAT')
    y = M.master(x, TARGET, os.path.join(d, 'gain'), None); sf.write(os.path.join(d, 'master.wav'), y, SR, subtype='PCM_24')
    print(mode, 'premaster %.1f LUFS, master %.1f LUFS, peak %.2f dBFS, master gain %s (V3 %s)' % (M.lufs(x), M.lufs(y), 20 * np.log10(np.abs(y).max()), open(os.path.join(d, 'gain')).read()[:5], open(os.path.join(v3, 'gains/master')).read()[:5]))


if __name__ == '__main__':
    v3, out, modes, what = sys.argv[1], sys.argv[2], sys.argv[3], (sys.argv[4:] or ['all'])[0]
    if what != 'master':
        with Pool(4) as p:
            for r in p.imap(voice_part, [(n, v3, out, m) for m in modes for n in VOICES if not (m == 'A' and n == '15-whispered-shaker')], chunksize=1): print(*r, end=' | ')
        print()
    if what != 'stems':
        with Pool(3) as p: p.starmap(master, [(v3, out, m) for m in modes])
