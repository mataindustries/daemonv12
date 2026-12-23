"""Mix and master EL TAMBOR MANDA V3 from the dry stems. usage: python3 mix.py OUT_DIR [LUFS [FROM_BAR TO_BAR]]   (a window reuses the last full run's gains)

What makes it obey: the band bus (every part that is not the drum) is shut, reverb included, at each order to stop, and
flinches under every commanding stroke. In the mutiny (bars 44-48) the flinch is off and the band loses its low end,
because the floor was the drum. Delivered stems carry their own reverb and automation and sum to the pre-master mix.
"""
import json, os, sys
from multiprocessing import Pool
import numpy as np
import soundfile as sf
from scipy.signal import sosfilt, butter, oaconvolve, resample_poly
from scipy.ndimage import minimum_filter1d, uniform_filter1d

SR, BPM = 44100, 104
BEAT = 60 / BPM
END = 75 * 4 * BEAT + 1.0
L, O = int(END * SR), 0          # length and first frame of the stretch being mixed (a window, when trying things out)
T = lambda bar, beat=0.0: ((bar - 1) * 4 + beat) * BEAT


# ---------------------------------------------------------------- tools
def sosfilt_loud(s, x, axis=0): return sosfilt(s, x + np.random.default_rng(1).normal(0, 1e-12, (len(x), 1)), axis=axis)
def biquad(kind, f, g=0.0, q=.707):
    A = 10 ** (g / 40); w = 2 * np.pi * f / SR; c, al = np.cos(w), np.sin(w) / 2 / q; s = 2 * np.sqrt(A) * al
    if kind == 'peak': b, a = [1 + al * A, -2 * c, 1 - al * A], [1 + al / A, -2 * c, 1 - al / A]
    if kind == 'high': b, a = [A * (A + 1 + (A - 1) * c + s), -2 * A * (A - 1 + (A + 1) * c), A * (A + 1 + (A - 1) * c - s)], [A + 1 - (A - 1) * c + s, 2 * (A - 1 - (A + 1) * c), A + 1 - (A - 1) * c - s]
    if kind == 'low': b, a = [A * (A + 1 - (A - 1) * c + s), 2 * A * (A - 1 - (A + 1) * c), A * (A + 1 - (A - 1) * c - s)], [A + 1 + (A - 1) * c + s, -2 * (A - 1 + (A + 1) * c), A + 1 + (A - 1) * c - s]
    return np.array([[*b, *a]]) / a[0]
_hush = None
def eq(x, *bands):
    global _hush
    if _hush is None or len(_hush) != len(x): _hush = np.random.default_rng(0).normal(0, 1e-12, (len(x), 1))
    x = np.ascontiguousarray(x + _hush, dtype=float)                    # -240 dB: filters crawl on perfect silence
    for kind, f, *r in bands:
        sos = butter(r[0] if r else 2, f, 'highpass' if kind == 'hp' else 'lowpass', fs=SR, output='sos') if kind in ('hp', 'lp') else biquad(kind, f, *r)
        x = sosfilt(sos, x, axis=0)
    return x
def envelope(level_db, att, rel, hop):
    a, r = np.exp(-hop / SR / att), np.exp(-hop / SR / rel); y = np.empty_like(level_db); s = 0.0
    for i, v in enumerate(level_db):
        s = v + (s - v) * (a if v < s else r); y[i] = s
    return y
def comp(x, th, ratio, att=.01, rel=.12, makeup=0.0, mix=1.0, hop=32):
    n = len(x) // hop + 1; m = np.zeros(n * hop); m[:len(x)] = np.abs(x).max(1)
    lv = 20 * np.log10(np.sqrt(np.mean(m.reshape(n, hop) ** 2, 1)) + 1e-9)
    over = np.maximum(0, lv - th); g = envelope(-over * (1 - 1 / ratio), att, rel, hop)
    gain = np.interp(np.arange(len(x)), np.arange(n) * hop + hop / 2, g)
    return x * (1 - mix) + x * 10 ** ((gain + makeup) / 20)[:, None] * mix
def drive(x, db, mix):
    k = 10 ** (db / 20); return x * (1 - mix) + np.tanh(x * k) / k ** .55 * mix
def kweight(x): return sosfilt_loud(np.array([[1.53512485958697, -2.69169618940638, 1.19839281085285, 1, -1.69065929318241, .73248077421585], [1, -2, 1, 1, -1.99004745483398, .99007225036621]]), x, axis=0)
def lufs(x):
    """Integrated loudness, BS.1770 gating. (48 kHz filter constants; within 0.1 LU at 44.1 kHz. Deliverables are measured with ffmpeg.)"""
    p = (kweight(x) ** 2).sum(1); h = int(.1 * SR); n = len(p) // h; b = p[:n * h].reshape(n, h).mean(1); b = np.convolve(b, np.ones(4) / 4, 'valid')
    db = -.691 + 10 * np.log10(b + 1e-12); k = b[db > -70]
    if not len(k): return -99.0
    r = -.691 + 10 * np.log10(k.mean()) - 10; return -.691 + 10 * np.log10(b[(db > -70) & (db > r)].mean())
def ir(rt, bright, pre, seed, size=1.0):
    rng = np.random.default_rng(seed); n = int(rt * 1.3 * SR); t = np.arange(n) / SR; out = np.zeros((n, 2))
    for c in range(2):
        for lo, hi, k in ((150, 700, 1.0), (700, 2500, .9), (2500, 9000, bright)):
            out[:, c] += sosfilt(butter(2, (lo, hi), 'bandpass', fs=SR, output='sos'), rng.normal(0, 1, n)) * np.exp(-6.9 * t / (rt * k)) * (1 if k == 1 else .9)
        for _ in range(9): out[int(rng.uniform(.004, .045) * size * SR), c] += rng.choice([-1, 1]) * rng.uniform(4, 9)
    out *= np.minimum(1, t / .004)[:, None]; out /= np.sqrt((out ** 2).sum(0)).mean(); return np.vstack([np.zeros((int(pre * SR), 2)), out])
ROOM, PLAZA = ir(.55, .55, .006, 1), ir(1.9, .5, .022, 2, 2.0)
def verb(x, room, plaza):
    y = np.zeros_like(x)
    for w, h in ((room, ROOM), (plaza, PLAZA)):
        if np.any(w):
            s = x * (w if np.isscalar(w) else w[:, None])
            for c in range(2): y[:, c] += oaconvolve(s[:, c], h[:, c])[:len(x)]
    return y
def curve(*pts):
    """Automation in (bar, beat, value)."""
    return np.interp((np.arange(L) + O) / SR, [T(b, k) for b, k, _ in pts], [v for *_, v in pts])
def at_frame(sec): return min(L, max(0, int(sec * SR) - O))
db = lambda x: 10 ** (np.asarray(x) / 20)


# ---------------------------------------------------------------- the desk
# name: files, target loudness (LUFS of the part alone), pan, room, plaza, drum?
H, D = 'hands/render/project.stems/', 'low/render/project.stems/'
PARTS = {
    '01-tumba':  dict(f=[H + 'tumba'], lu=-19.0, pan=-.30, room=.10, plaza=0, drum=True),
    '02-conga':  dict(f=[H + 'conga'], lu=-19.0, pan=.04, room=.10, plaza=0, drum=True),
    '03-quinto': dict(f=[H + 'quinto'], lu=-20.0, pan=.32, room=.13, plaza=.03, drum=True),
    '04-bombo':  dict(f=[D + 'bombo'], lu=-20.5, pan=0, room=.05, plaza=0, drum=True),
    '05-clave':  dict(f=[D + 'clave'], lu=-26.5, pan=-.12, room=.18, plaza=.03, drum=True),
    '06-bass':   dict(f=['bass/stems/bass'], lu=-20.0, pan=0, room=0, plaza=0),
    '07-hummed-bass': dict(f=['voice/humbass'], lu=-26.0, pan=0, room=.06, plaza=0),
    '08-tres-machine': dict(f=['tine/stems/tine', 'bar/stems/bar'], lu=-24.0, pan=.34, room=.14, plaza=.03),
    '09-reed':   dict(f=['reed/stems/reed'], lu=-21.0, pan=-.18, room=.12, plaza=.10),
    '10-voz':    dict(f=['voice/lead'], lu=-17.6, pan=0, room=.07, plaza=.05),
    '11-coro':   dict(f=['voice/coro', 'voice/shout'], lu=-18.0, pan=0, room=.10, plaza=.06),
    '12-nada-me-para': dict(f=['voice/nada', 'voice/uh'], lu=-18.0, pan=0, room=.10, plaza=.12),
    '13-susurro': dict(f=['voice/whisper', 'voice/mouth'], lu=-23.0, pan=0, room=.03, plaza=0),
    '14-golpe': dict(f=[D + 'golpe'], lu=-7.5, pan=0, room=.10, plaza=0, drum=True),
}


def tone(name, xs):
    n = name[3:]
    # The hands: the groove's ghost strokes sit 10-15 dB under the orders. A slow-attack squeeze (the crack passes) brings
    # them up to where a phone can play them, and the lift above 1.5 kHz is skin and fingers, not hiss.
    if n == 'tumba': return drive(squeeze(eq(xs[0], ('hp', 45), ('peak', 98, 1.5, .9), ('peak', 1900, 5, .7), ('high', 3500, 4))), 8, .45)
    if n == 'conga': return drive(squeeze(eq(xs[0], ('hp', 80), ('peak', 330, -1.5, 1.0), ('peak', 1800, 6, .6), ('high', 4000, 5))), 7, .4)
    if n == 'quinto': return drive(squeeze(eq(xs[0], ('hp', 120), ('peak', 450, -1.0, 1.0), ('peak', 1900, 6, .6), ('high', 4500, 5))), 8, .4)
    if n == 'bombo': return drive(eq(xs[0], ('hp', 32), ('peak', 62, 2.5, 1.0), ('peak', 240, -3, 1.0), ('lp', 3500)), 9, .5)
    if n == 'golpe': 
        lo = eq(xs[0], ('hp', 34), ('lp', 200, 4)); hi = drive(comp(eq(xs[0], ('hp', 260), ('peak', 1300, 5, .5), ('high', 3500, 4)), -30, 5, .03, .35, 14), 16, .75)
        return lo * db(-3) + hi * db(5)                              # weight for the car, body for the phone
    if n == 'clave': return eq(xs[0], ('hp', 450), ('peak', 1700, 3, 1.0))
    if n == 'bass':
        x = comp(eq(xs[0], ('hp', 36)), -24, 3.5, .012, .14, 4)
        return eq(drive(x, 15, .55), ('peak', 240, -2, 1.0), ('peak', 1000, 5.0, .7), ('lp', 7000))
    if n == 'hummed-bass': return comp(eq(xs[0], ('hp', 85), ('peak', 700, 4, .8), ('lp', 3200, 4)), -34, 3, .01, .12, 8)
    if n == 'tres-machine':
        t, b = eq(xs[0], ('hp', 320), ('high', 1800, 4.5), ('lp', 11000)), eq(xs[1], ('hp', 170), ('peak', 1500, 4, .8))
        b = np.stack([b[:, 0] * 1.15, b[:, 1] * .45], 1)          # the low course sits left of the high one: one wide instrument
        return comp(t + b * db(2), -22, 2.5, .006, .1, 3)
    if n == 'reed': return comp(eq(xs[0], ('hp', 190), ('peak', 420, -1.5, 1.0), ('peak', 2900, -2, 1.2), ('lp', 9500)), -22, 3, .008, .12, 3)
    if n == 'voz':                                                 # one man, close: chest kept, words in front
        x = comp(eq(xs[0], ('hp', 85), ('peak', 260, -2, .9), ('peak', 1300, 2.5, .8), ('peak', 3000, 6, .7), ('high', 7000, 4)), -28, 3.5, .004, .12, 8)
        return drive(comp(x, -20, 2.5, .001, .06, 2), 9, .35)
    if n == 'coro':
        c = drive(comp(eq(xs[0], ('hp', 120), ('peak', 330, -2.5, .9), ('peak', 2600, 5, .7), ('high', 6500, 3)), -24, 3.5, .005, .13, 5), 9, .35)
        return c + drive(comp(eq(xs[1], ('hp', 130), ('peak', 350, -2, .9), ('peak', 2300, 4, .7), ('high', 6500, 3)), -20, 3, .008, .12, 4), 11, .45) * db(1)
    if n == 'nada-me-para': return drive(comp(eq(xs[0], ('hp', 170), ('peak', 300, -2, 1.0), ('peak', 2500, 3, .8)), -24, 4, .004, .1, 6), 12, .5) + eq(xs[1], ('hp', 140), ('peak', 2500, 2, .8)) * db(6)
    if n == 'susurro': return comp(eq(xs[0], ('hp', 220), ('peak', 3200, 4, .7), ('high', 6000, 3)), -40, 2.5, .003, .10, 14) + eq(xs[1], ('hp', 1800), ('lp', 12000)) * db(-15)


def squeeze(x):
    pk = 20 * np.log10(np.abs(x).max()); return comp(comp(x, pk - 22, 2.6, .018, .16), pk - 34, 4, .010, .10, 14, mix=.35)


def window(bars):
    global L, O
    if bars: O = int(T(bars[0]) * SR); L = int(T(bars[1]) * SR) - O


def part(a):
    name, out, bars = a; p = PARTS[name]; xs = []; window(bars); known = os.path.join(out, 'gains', name)
    for f in p['f']:
        x, sr = sf.read(os.path.join(out, f + '.wav')); assert sr == SR
        x = x[O:O + L]; y = np.zeros((L, 2)); y[:len(x)] = x if x.ndim == 2 else x[:, None]; xs.append(y)
    x = tone(name, xs)
    if bars: g = float(open(known).read())
    else: g = -lufs(x); os.makedirs(os.path.dirname(known), exist_ok=True); open(known, 'w').write(str(g))
    x = x * db(g + p['lu'])
    pan = p['pan']; x = x * np.array([np.cos((pan + 1) * np.pi / 4), np.sin((pan + 1) * np.pi / 4)]) * 1.4142
    t = (np.arange(L) + O) / SR; G = json.load(open(os.path.join(out, 'score/gates.json')))
    drum = p.get('drum'); wet_room, wet_plaza = p['room'], p['plaza']
    golpe = T(49)
    if drum:
        # orders are a little larger than the groove; el golpe opens the whole plaza, and the palm closes it
        w = np.ones(L)
        for b, v in G['hits']:
            i0, i1 = at_frame(b * BEAT - .03), at_frame(b * BEAT + .24); w[i0:i1] = np.maximum(w[i0:i1], db(1.5 * v))
        x = x * db(curve((1, 0, 0), (4, 3.9, 0), (5, 0, 3.5), (8, 0, 2.5), (9, 0, 1), (12, 3, 0), (76, 0, 0)))[:, None]     # alone after the hook, the drum fills the room
        w = uniform_filter1d(w, 400) if name[3:] != 'golpe' else np.ones(L)
        big = np.where((t > golpe - .03) & (t < golpe + .5), 1.0, 0.0); x = x * w[:, None] * db((0 if name[3:] == 'golpe' else 1.0) * uniform_filter1d(big, 400))[:, None]
        r = verb(x, wet_room, wet_plaza + .22 * big)
        shut = np.interp(t, [T(49, 2.0), T(49, 2.0) + .09, T(50, .8), T(50, .9), T(74, 2.0), T(74, 2.0) + .5, T(74, 2.0) + .6], [1, 0, 0, 1, 1, .15, 1]); y = x + r * shut[:, None]
    else:
        auto = curve((1, 0, 0), (36, 3.9, 0), (37, 0, 1.3), (44, 3, 1.0), (45, 1, -2.0), (47, 0, -4.0), (48, 3.9, -8.0), (49, 1, 0), (60, 3.9, 0), (61, 0, 1.2), (68, 3, 1.2), (69, 0, 0), (76, 0, 0))
        if name[3:] == 'susurro': auto = curve((1, 0, 2.5), (4, 0, 2.5), (5, 0, 0), (50, 0, 0), (50, 3.4, -9), (52, 0, -9), (53, 0, 0), (74, 3, 0), (75, 0, -3), (76, 4, -3))
        lines = [(e['beat'] * BEAT - .3, (e['beat'] + 4) * BEAT) for e in json.load(open(os.path.join(out, 'score/voice.json')))['events'] if e.get('layers') == 'lead']
        aside = {'reed': -3.0, 'tres-machine': -2.5, 'coro': -1.0, 'hummed-bass': -2.0}.get(name[3:], 0)   # when he sings, the rest steps aside
        if aside:
            q = np.zeros(L)
            for a0, a1 in lines: q[at_frame(a0):at_frame(a1)] = aside
            auto = auto + uniform_filter1d(q, 4000)
        x = x * db(auto)[:, None]
        if name[3:] not in ('nada-me-para', 'coro'):                       # without the drum there is no floor
            m = curve((46, 3.5, 0), (48, 2, 1), (49, 0, 1), (49, 1, 0))[:, None]; x = x * (1 - m) + eq(x, ('hp', 230, 2)) * m
        y = x + verb(x, wet_room, wet_plaza + curve((44, 0, 0), (48, 3, .10), (49, 0, .10), (49, 1, 0)) * (wet_plaza > 0))
        duck = np.zeros(L); deep = {'voz': .45, 'coro': .6, 'susurro': 0}.get(name[3:], 1.0)   # the voices stand; the machine flinches
        for b, v in G['hits']:
            s = b * BEAT
            if T(44) - .01 <= s < T(49): continue                    # the mutiny: nobody flinches
            i0, i1 = at_frame(s - .008), at_frame(s + .20)
            duck[i0:i1] = np.minimum(duck[i0:i1], np.interp(np.arange(i1 - i0) / SR, [0, .008, .06, .2], [0, -4.5 * v * deep, -3.5 * v * deep, 0]))
        y = y * db(duck)[:, None]
        gate = np.ones(L)
        for a0, a1, ms, free in G['gates']:
            if free == name[3:]: continue                            # one voice is let through
            i0, i1 = at_frame(a0 * BEAT), at_frame(a1 * BEAT); f = max(8, int(ms / 1000 * SR)); gate[i0:i1] = 0
            seg = gate[i0:min(L, i0 + f)]; seg[:] = np.linspace(1, 0, f)[:len(seg)]
        y = y * gate[:, None]
    f = int((.02 if bars else .4) * SR); y[-f:] *= np.linspace(1, 0, f)[:, None]
    d = 'try' if bars else 'stems'; os.makedirs(os.path.join(out, d), exist_ok=True); sf.write(os.path.join(out, d, name + '.wav'), y, SR, subtype='FLOAT')
    return name, round(g, 1), round(lufs(y), 1)


def master(mix, target, known, bars):
    x = eq(mix, ('hp', 27), ('low', 80, 1.0), ('peak', 330, -1.5, .7), ('high', 2200, 2.0), ('high', 8000, 1.0))
    x = comp(x, -20, 1.8, .025, .22)
    if bars: return limit(x * db(float(open(known).read())), -1.2)
    g = target - lufs(x)
    for _ in range(2):                                               # settle the loudness through the limiter
        y = limit(x * db(g), -1.2); g += target - lufs(y)
    open(known, 'w').write(str(g))
    return limit(x * db(g), -1.2)
def limit(x, ceil_db):
    """Look-ahead limiter on 4x oversampled peaks."""
    c = db(ceil_db); k = .72 * c * 1.25; a = np.abs(x)               # peaks first lean on a soft clip, then the limiter
    x = np.where(a > k, np.sign(x) * (k + (1.25 * c - k) * np.tanh((a - k) / (1.25 * c - k))), x)
    up4 = np.abs(np.stack([resample_poly(x[:, i], 4, 1) for i in (0, 1)], 1)).max(1); pk = up4[:len(x) * 4].reshape(-1, 4).max(1)
    n = int(.002 * SR); need = np.minimum(1, c / np.maximum(pk, 1e-9)); g = minimum_filter1d(need, 2 * n + 1)
    hop = 16; m = len(g) // hop + 1; gg = np.ones(m * hop); gg[:len(g)] = g; gb = gg.reshape(m, hop).min(1); rel = np.exp(-hop / SR / .06); s = 1.0; o = np.empty(m)
    for i, v in enumerate(gb): s = v if v < s else v + (s - v) * rel; o[i] = s
    sm = np.interp(np.arange(len(g)), np.arange(m) * hop + hop / 2, o); return x * np.minimum(uniform_filter1d(np.minimum(sm, g), n), 1)[:, None]


def main(out, target=-12.0, bars=None):
    with Pool(4) as p:
        for r in p.imap(part, [(n, out, bars) for n in PARTS]): print(*r, end=' | ')
    print()
    mix = sum(sf.read(os.path.join(out, 'try' if bars else 'stems', n + '.wav'))[0] for n in PARTS); d = os.path.join(out, 'try') if bars else out
    sf.write(os.path.join(d, 'premaster.wav'), mix, SR, subtype='FLOAT')
    y = master(mix, target, os.path.join(out, 'gains', 'master'), bars); sf.write(os.path.join(d, 'master.wav'), y, SR, subtype='PCM_24')
    print('premaster %.1f LUFS, master %.1f LUFS, peak %.2f dBFS' % (lufs(mix), lufs(y), 20 * np.log10(np.abs(y).max())))


if __name__ == '__main__':
    main(sys.argv[1], *(float(a) for a in sys.argv[2:3]), *([[int(a) for a in sys.argv[3:5]]] if len(sys.argv) > 4 else []))
