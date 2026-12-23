"""PULSO CLANDESTINO V4: V3's song, mixed again from the sources.

usage: python mix.py HUMAN_DIR DRUM_SAMPLES_DIR OUT_DIR

Same score, same strokes, same 88 bars. What changed: the recordings are cleaned, every player's peaks are handled before
they meet, the hook and the voice get room made for them while they speak, and the rooms lost their hiss."""
import hashlib, glob, json, multiprocessing as mp, os, sys, time
from concurrent.futures import ThreadPoolExecutor
import numpy as np, soundfile as sf
from clean import *
import render as V3
import song as S
from render import N, SIL, Z, bar, loud, Rec, through_wall, up8
at = S.at

LIFT = {211089: 2., 230364: -4.}      # dB. The roll stroke the film shows at 5.850 s sat just under its detector's threshold; the grace note before bar 61 hid the downbeat the film ends on
def g_drum(k):
    """V3's strokes, note for note. The chain leans less on the attack, and the parallel compressor no longer lifts what lies under the stroke."""
    L = {}; st = json.load(open(os.path.join(V3DIR, 'strokes.json'))); tk = 1 / 960; mem = {}
    def stroke(n, soft_floor=0.):
        x, on = k.drum[n['sample']]; r = n['rate']; key = (n['sample'], r)
        if key not in mem: mem[key] = repitch(x, r)
        y = mem[key]
        if n['gate']: e = int(sec(n['gate'] * tk) * SR); q = int((n['release'] or .01) * SR); y = y[:e + q].copy(); t = np.arange(max(0, len(y) - e)) / q; y[e:] *= np.exp(-5 * t) * (1 - t) if len(y) > e else 1
        return fade(y, .0002, .004), n['gain'] + (soft_floor if n['art'] in ('mute',) else 0)
    main, ans, roll = Z(), Z(), Z(); groups = {}
    for n in st['main']: y, g = stroke(n, 5.); place(main, y, n['trigger'] * tk, db(g))
    for n in st['answer']:
        if n['art'] == 'roll': groups.setdefault(n['tick'] // 7680, []).append(n)
    for n in st['answer']:
        y, g = stroke(n); b = n['tick'] * tk
        if n['art'] == 'roll': G = groups[n['tick'] // 7680]; i = G.index(n); u = i / max(1, len(G) - 1); lift = (9 * (1 - u) if at(55) - .1 <= b < at(56) - .02 else 3 * (1 - u)) + LIFT.get(n['tick'], 0); place(roll, y, n['trigger'] * tk, db(g + lift), (-1) ** i * (.1 + .6 * u))
        else: place(ans, y, n['trigger'] * tk, db(g + LIFT.get(n['tick'], 0)), 0. if abs(b - at(56)) < .1 or abs(b - at(53)) < .1 else (.78 if round(b * 4) % 2 == 0 else -.78) if round(b * 4) % 16 else .3)
    D = curve(N, [(0, 0), (at(57) - .3, 0), (at(57) - .1, 1), (at(81), 1), (at(81) + .1, 0)])[:, None]
    def hand(x, inside):
        y = hp(x, 95 if inside else 70, 2); y = comp(y, -24, 3, .006, .09, 5); y = drive(y, 6, .35); y = bell(y, 280, -2.5, .9); y = bell(y, 1900, 2.5, .8); y = shelf(y, 3600, 8 if inside else 6.5); y = transient(y, 2.5 if inside else 2.); return crush(y, .55 if inside else .32)
    L['hand'] = hand(main, False) * (1 - D) + hand(main, True) * D
    a = hp(ans + roll, 150); a = drive(a, 10, .45); a = shelf(bell(a, 2400, 2, .8), 3800, 6.5); a = transient(a, 2.); tap = echo(a, .75, tone=(260, 5200), cross=True); keep = gate(N, [(0, at(55)), (at(56), at(56) + 1.6), (at(57), S.BARS * 4 + 3)])[:, None]
    L['answer'] = a + db(-9.5) * tap * keep + db(-14) * tap * (1 - keep); return L

ACCENT = {at(57, .25): (1.8, 1.7), at(60, 2.75): (4.5, 2.2)}      # two bass notes the film shows as hits (8.003 and 15.137 s): same note, same place, more bite. (filter, level)
def g_low(k):
    """V3's low end. Two notes speak up for the film; under the voice the growl leaves the middle to it."""
    club = k.club_bass; notes = iter(S.bass_c)
    def accented(p, d, v, bite, glide): b = next(notes)[0]; f, g = next((x for q, x in ACCENT.items() if abs(q - b) < 1e-6), (1., 1.)); s, m = club(p, d, v, bite * f, glide); return s, m * g
    k.club_bass = accented; L = V3.g_low(k); del k.club_bass; return L

def g_voco(k):
    """The owner's voice as the bass, then the owner's voice. The carrier hisses only where the voice does (consonants), and the natural take rides on top, on the same syllables."""
    vo, dry = Z(), Z()
    for b_ in S.speak:
        n = int(sec(4.2) * SR); mod = np.zeros(n); f = np.zeros(n)
        for s, x, d in (('MA', .75, 0), ('TA', 1.25, 0), ('RUI', 1.75, 7), ('DO', 2.5, 0)): y = repitch(k.syl(s)[0], .86); i = int(sec(x) * SR); mod[i:i + len(y)] += y; f[i:] = d
        f = 55 * 2 ** ({65: 5, 67: 0, 69: 5}[b_] / 12) * 2 ** (lp(f, 18, 1) / 12) * 2; car = k.saw(f, n, (-7, 0, 6), 7000) + .5 * k.saw(f / 2, n)
        sm = lambda z: lp(np.abs(z), 40); hiss = np.clip((todb(sm(hp(mod, 3000, 4)) + 1e-6) - todb(sm(lp(mod, 1500, 4)) + 1e-6) + 14) / 10, 0, 1); e = np.geomspace(130, 7600, 29); y = np.zeros(n); r = np.random.default_rng(5).standard_normal(n) * .12
        for a, b in zip(e[:-1], e[1:]): m = np.maximum(0, lp(np.abs(bp(mod, a, b)), 70)); c = bp(car, a, b); w = bp(r, a, b) if a > 2500 else 0 * r; y += m * (c / (c.std() + 1e-6) * (1 - hiss if a > 2500 else 1) + w / (w.std() + 1e-6) * hiss)
        y = drive(y / np.abs(y).max(), 6); i = bar(b_); vo[i:i + n] += np.outer(y, [1, 1]); dry[i:i + n] += np.outer(mod, [1, 1])
    dry = comp(hp(dry, 150, 4), -20, 4, .003, .08, 6); dry = shelf(bell(bell(dry, 350, -2.5, .9), 2900, 5.5, .7), 5500, 3); return {'voco': shelf(hp(vo, 140), 3000, 2.5), 'dry': dry}

def g_voice(k):
    L = V3.g_voice(k); L['chops'] = bell(shelf(L['chops'], 4200, -2), 2600, 2.5, .8); L['shout'] = shelf(L['shout'], 6500, -2); return L
def g_street(k):
    L = V3.g_street(k); L['hum'] = lp(L['hum'], 3500, 4); return L                                  # a hum has nothing up there but the recorder

GROUPS = [g_drum, g_low, g_voco, V3.g_hook, V3.g_kitchen, g_voice, g_street]; _K = None
def _init(h, d): global _K; _K = CleanKit(h, d)
def _run(a):
    i, p = a
    for n, x in GROUPS[i](_K).items(): np.save(f'{p}.{n}.npy', x.astype(np.float32))
    open(p + '.ok', 'w').close()
def lanes(human, drum, work):
    """Every player alone, rendered in parallel, kept until its code changes."""
    import inspect; os.makedirs(work, exist_ok=True); rd = lambda *f: open(os.path.join(*f), 'rb').read(); base = (inspect.getsource(CleanKit) + inspect.getsource(denoise) + inspect.getsource(profile)).encode() + b''.join(rd(V3DIR, f) for f in ('dsp.py', 'kit.py', 'song.py', 'strokes.json', 'render.py')); todo, ps = [], []
    for i, g in enumerate(GROUPS):
        p = f'{work}/{g.__name__}-' + hashlib.sha256(base + inspect.getsource(g).encode() + (repr(ACCENT).encode() if g is g_low else b'')).hexdigest()[:16]; ps.append(p)
        if not os.path.exists(p + '.ok'): [os.remove(f) for f in glob.glob(f'{work}/{g.__name__}-*')]; todo.append((i, p))
    if todo:
        with mp.get_context('fork').Pool(4, _init, (human, drum)) as pool: list(pool.imap_unordered(_run, todo))
    return Rec({f.split('.')[-2]: np.load(f).astype(float) for p in ps for f in glob.glob(p + '.*.npy')})

SPEAK = [(at(b, x), d) for b in S.speak for x, d in ((.75, .23), (1.25, .30), (1.75, .33), (2.5, .28))]      # where the word sounds in 65, 67, 69: beat, seconds
CHOPS = [(at(b, x), .2) for b in (73, 75, 77, 79, 80) for x in (.75, 1.25, 1.75, 2.5)]
def mix(k, L):
    lv = L.level; kcb = [b for b, _ in S.kick_c]
    # ---- balance: V3's, lane by lane
    lv('hand', (57, 61), -15.5); lv('answer', (66, 71), -21); lv('kick_k', (25, 33), -21.5); lv('kick_c', (57, 61), -17.5); lv('bass_k', (25, 33), -21); lv('sub', (57, 61), -20.5); lv('growl', (61, 64), -21.); lv('held', (53, 55), -27)
    lv('tab', (57, 61), -20.5); lv('cup', (57, 61), -20.); lv('bells', (45, 47), -27); lv('washer', (57, 61), -21.5); lv('clap', (57, 61), -23.5); lv('metal', (57, 61), -23.8); lv('ts', (57, 61), -30); lv('knock', (6, 9), -34); lv('wallknock', (49, 50), -21)
    lv('voco', (65, 66), -17.5); lv('dry', (65, 66), -16.); lv('shout', (56, 58), -21.5); lv('chops', (73, 74), -21); lv('low', (48, 49), -22); lv('steps', (45, 48), -26.5); lv('hum', (46, 52), -27.5); lv('door', (40, 41), -19); lv('scrape', (52, 53), -25)
    # ---- polarity: inside, the drum is turned over against the club kick. As recorded they fought for the first 30 ms of every downbeat (2 dB of low end) and
    #      their tails beat 85 ms after it, which the film's detector took for a hit. It turns over in the silence and back in the last breath of bar 80.
    turn = curve(N, [(0, 1), (at(56, 3), 1), (at(56, 3), -1), (at(81) - .06, -1), (at(81) - .01, 1)])[:, None]; L['hand'], L['answer'] = L['hand'] * turn, L['answer'] * turn
    L['washer'] = shelf(L['washer'], 5000, 1.5)                 # the rooms used to carry this top end, as hiss; now the hits do
    A = lambda *p: curve(N, p)[:, None]; ride = lambda name, *p: L.__setitem__(name, L[name] * db(curve(N, p))[:, None]); par = lambda f, items: dict(ThreadPoolExecutor(4).map(f, items))
    ride('hand', (0, -.5), (at(5), 0), (at(12, 3.9), 0), (at(13), -.5), (at(25), .5), (at(40, 3.4), .5), (at(43), -2), (at(52, 3.9), -1), (at(53), 2.5), (at(56, 3.9), 2.5), (at(57), 0), (at(71) - .1, 0), (at(71), 1.5), (at(72, 3.9), 1.5), (at(73), 0), (at(81) - .1, 0), (at(81), -1), (at(85), -2), (at(87), 1))
    ride('answer', (0, 0), (at(52, 3.7), 1), (at(53) - .1, 2), (at(55) - .1, 2), (at(55), 3), (at(56, 1), 3), (at(57), 0), (at(71) - .1, 0), (at(71), 4), (at(72, 3.9), 4), (at(73) - .06, 4), (at(73), -1.5), (at(73, .5), 0))
    hook = lambda base: [(0, base), (at(25), 0), (at(61) - .1, 0), (at(61), 1.2), (at(65) - .1, 1.2), (at(65), 2.2), (at(71) - .1, 2.2), (at(71), 0)]
    ride('cup', *hook(0)); ride('tab', *hook(1.), (at(81) - .1, 0), (at(81), .5), (at(88), 2.5)); ride('washer', (0, 1), (at(57) - .1, 1), (at(57), 0), (at(72), 0), (at(73), -1.)); ride('metal', (0, 1.5), (at(25), 1), (at(57) - .1, 1), (at(57), 0), (at(81) - .1, 0), (at(81), 2)); ride('kick_c', (0, 0), (at(56, 3.8), 0), (at(56, 3.8), 1.8), (at(57, .9), 1.8), (at(57, .9), 0)); ride('steps', (0, 0), (at(44), 1), (at(48), 3), (at(84), 1))
    # ---- room for whoever is speaking: the word on tab and cup, and the voice in 65, 67, 69
    deep = lambda b: 1. if at(61) <= b < at(65) else .7 if at(65) <= b < at(81) else .45 if at(57) <= b < at(61) else .5 if at(33) <= b < at(41) else .3
    hk = keyed(N, [(b, None, deep(b) * min(1, v + .15)) for b, p, v, w, r in S.hook]); vk = keyed(N, [(b, d, 1.) for b, d in SPEAK] + [(b, d, .5) for b, d in CHOPS], rel=.06, att=.012); both = np.maximum(hk, vk)
    L.update(par(lambda q: (q[0], yield_(yield_(L[q[0]], hk, *q[1]), vk, *q[2])), [('hand', [(1150, -4.5, .8), (3600, -5, .7)], [(700, -2.5, .8), (2300, -5, .6)]), ('answer', [(1150, -3, .8), (3600, -4, .7)], [(2300, -5, .6)]), ('growl', [(900, -5, .6), (2600, -5, .7)], [(450, -8, .6), (1500, -10, .5)]),
              ('washer', [(1150, -3, .8), (3600, -3, .7)], [(2300, -5, .6)]), ('metal', [(4200, -3, .8)], [(4000, -5, .6)]), ('ts', [(4200, -2, .8)], [(4000, -5, .6)])]))
    # ---- each player's own ceiling: strays limited, strokes rounded, before anybody meets
    pks = dict(hand=(-1., -4.6), answer=(-5., -6.5), washer=(-6., -7.5), metal=(-8., -9.), ts=(-9., -10.5), clap=(-9., -10.), tab=(-8., -8.5), cup=(-9., -9.5), growl=(-7.5, -7.5), sub=(-11., None), shout=(-8., -9.), chops=(-9., -10.), voco=(-8., -9.), dry=(-8., -9.), door=(-5., -6.), wallknock=(-6., -6.5), steps=(-12., -13.), knock=(-12., -13.))
    def own(q): n, (a, b) = q; x = L[n] * (limiter_gain(np.abs(L[n]).max(1), db(a), .001, .03) ** .75)[:, None]; return n, x if b is None else shave(x, b)
    L.update(par(own, pks.items()))
    # ---- drums and kitchen meet on one bus first: when they land together, they make way for each other, not the bass, the hook or the voice
    BUS = ('hand', 'answer', 'washer', 'metal', 'ts', 'clap'); u = sum(L[n] for n in BUS); bg = limiter_gain(np.abs(resample_poly(u, 4, 1, axis=0)).max(1).reshape(-1, 4).max(1), db(-4.2), .001, .025); Rec.log['bus limiter, dB'] = round(float(todb(bg.min())), 1)
    for n in BUS: L[n] = L[n] * bg[:, None]
    # ---- the party heard from outside, as V3
    party = lambda *n: sum(L[x] for x in n); wall = Z(); p1 = through_wall(party('kick_k', 'bass_k', 'hand', 'answer')); p2 = through_wall(party('kick_c', 'sub', 'hand', 'answer', 'washer'))
    s, n = bar(25), bar(33) - bar(25); wall[bar(41):bar(41) + n] += p1[s:s + n]; m = bar(53) - bar(49); wall[bar(49):bar(53)] += p1[s:s + m]; s = bar(73); n = bar(80) - bar(73); wall[bar(81):bar(81) + n] += p2[s:s + n]; inside = Z()
    for q, (b, v) in enumerate(S.INSIDE): x, o = k.drum[('slap-4a', 'slap-3d', 'edge-ring-2d', 'center-3c')[q]]; place(inside, repitch(x, .891), b, v, 0, o)
    inside = through_wall(conv(inside, hall(1.1, .01, 80, 3000, .5, seed=9)) * .7 + inside, 420); inside *= db(-24 - loud(inside, 50, 51))
    w0 = wall[:, 0] * db(curve(N, [(0, 0), (at(41), 0), (at(45), -4), (at(47, 3), -8), (at(48), -15), (at(48, 3), -15), (at(49), -9), (at(52), -7), (at(53) - .2, 1), (at(53) - .14, -120), (at(81) - .1, -120), (at(81), -2.5), (at(84), -7), (at(87), -13), (at(88), -18), (at(88, 3), -40)]))
    wall = np.outer(w0, [1, 1]); wall *= db(-28 - loud(wall, 41, 45)); L['wall'] = monolow(wall + .5 * conv(wall, hall(.7, .012, 60, 700, .6, seed=4)), 110) + inside
    st = {'01-hand-drum': L['hand'], '02-drum-answers': L['answer'], '03-kick': L['kick_k'] + L['kick_c'], '04-bass': L['bass_k'] + L['sub'] + L['growl'] + L['held'], '05-can-tab': L['tab'], '06-cup': L['cup'] + L['bells'],
          '07-kitchen-percussion': L['washer'] + L['clap'] + L['metal'] + L['ts'] + L['knock'], '08-voice': L['shout'] + L['chops'] + L['low'] + L['voco'] + L['dry'], '09-street-and-door': L['steps'] + L['hum'] + L['door'] + L['scrape'] + L['wall'] + L['wallknock']}
    # ---- rooms: V3's walls, but the top of the send is rolled off and dies sooner. A noise-tail reverb turns every tick into hiss
    ins = A((0, 0), (at(56, 2.8), 0), (at(56, 2.9), 1), (at(81) - .05, 1), (at(81) + .05, 0)); brk = A((0, 0), (at(52, 3.9), 0), (at(53) - .01, 1), (at(56, 1.6), 1), (at(56, 1.7), 0)); strt = A((0, 0), (at(41) - .5, 0), (at(41) - .4, 1), (at(53) - .1, 1), (at(53), 0), (at(84), 0), (at(85), 1)); ktc = 1 - np.maximum(np.maximum(ins, brk), strt)
    tile = hall(.32, .004, 350, 6500, .6, 1., 21, 1.25); club = hall(1.7, .024, 230, 5000, .32, .35, 22, 1.3); yard = hall(4.2, .045, 200, 4200, .35, 0, 23, 1.3); tub = lp(k.washer_ir(), 6000, 2)
    hs, an = L['hand'] * turn, L['answer'] * turn                          # the rooms hear the drum the way it was recorded
    s_tile = hs * .5 + L['tab'] * .8 + L['cup'] * .8 + L['washer'] * .7 + an * .8 + L['knock'] + L['metal'] * .15 + L['wallknock'] * .4 + L['low'] * .4
    s_club = hs * .42 + an * .9 + L['washer'] * .85 + L['clap'] * .9 + L['tab'] * .8 + L['cup'] * .9 + L['shout'] * .9 + L['chops'] * .55 + L['metal'] * .1 + L['voco'] * .2 + L['dry'] * .15
    s_yard = L['bells'] * 1.1 + L['hum'] * .9 + an * .9 + hs * .35 + L['steps'] * .12 + L['low'] * .4 + L['door'] * .5 + L['wallknock'] * .25
    s_tub = an * .8 + hs * .3 + L['shout'] * .35 + L['washer'] * .2
    dark = lambda x: lp(x, 5500, 4); jobs = [(dark(s_tile) * ktc, tile, -13.5), (dark(s_club) * ins, club, -10.7), (dark(s_yard) * strt, yard, -9.5), (hp(s_yard * strt, 300), tub, -16), (s_tub * brk, tub, -13.5), (dark(s_tub) * brk, club, -16), (dark(s_tub) * ins, tub, -18.5)]
    with ThreadPoolExecutor(4) as ex: wet = list(ex.map(lambda j: conv(j[0], j[1]) * db(j[2]), jobs))
    wet[1] *= ducker(N, kcb, .55, .03, .18)[:, None]; rt = monolow(hp(sum(wet), 150), 260); st['10-rooms'] = yield_(yield_(rt, hk, (1500, -3, .6)), vk, (1800, -6, .5))
    for n in ('03-kick', '04-bass'): st[n] = np.outer(st[n].mean(1), [1, 1])
    st.update(par(lambda n: (n, monolow(st[n], 130)), [n for n in st if n not in ('03-kick', '04-bass')])); st = {n: st[n] for n in sorted(st)}
    cut = np.ones(N); a, z = SIL; f = int(.004 * SR); cut[a:z] = 0; cut[a - f:a] = np.linspace(1, 0, f) ** .5; e = int(sec(at(88, 5.6)) * SR); cut[e:] = 0; cut[e - SR:e] *= np.linspace(1, 0, SR) ** 2
    return {n: x * cut[:, None] for n, x in st.items()}, L

SCENE = [(0, 3.6), (at(5), 3.0), (at(13), 2.6), (at(25), 2.4), (at(40, 3.4), 2.4), (at(41), 1.), (at(48), 1.), (at(52, 3.8), 1.5), (at(53), 3.2), (at(53, 1), 2.8), (at(55), 2.2), (at(56, 1.5), 2.8), (at(56, 3), 3.5), (at(57) - .02, 3.5), (at(57), 4.1), (at(57, 1), 4.5), (at(65) - .02, 4.5),
         (at(65), 4.), (at(71) - .02, 4.3), (at(71), 1.7), (at(72, 3), 2.7), (at(73) - .02, 2.7), (at(73), 3.7), (at(73, 1), 4.7), (at(81) - .02, 4.7), (at(81), 2.4), (at(88), 2.4)]
def master(st):
    """V3's master, a little more open at the top now that the hiss is gone: linear tone, then one gain curve shared by every stem, so the stems add up to it. A look-ahead limiter takes what stands more than 4 dB over, for milliseconds; the clipper rounds the rest."""
    tone = lambda x: shelf(shelf(bell(hp(x, 24), 330, -1.2, .8), 90, .5, False), 6000, 2.6); names = list(st); pool = ThreadPoolExecutor(4); st = dict(zip(names, pool.map(tone, st.values()))); m = sum(st.values())
    g = db(curve(N, SCENE)); gc = comp_gain(hp(m * g[:, None], 90), -11.5, 1.8, .018, .16); g = g * gc; C = db(-1.); up4 = lambda y: resample_poly(y, 4, 1, axis=0); pk = np.abs(up4(m * g[:, None])).max(1); gp = limiter_gain(pk.reshape(-1, 4).max(1), C * db(4), .0015, .012); g = g * gp; link = np.abs(up4(m * g[:, None])).max(1); gq = softclip_gain(link, C * db(.4), .66); y = resample_poly(up4(m * g[:, None]) * gq[:, None], 1, 4, axis=0)[:N]; gl = limiter_gain(truepeak(y)[:N], C * db(-.05)); dead = np.ones(N); dead[SIL[0]:SIL[1]] = 0
    fin = lambda q: resample_poly(up4(q * g[:, None]) * gq[:, None], 1, 4, axis=0)[:N] * (gl * dead)[:, None]; R = list(pool.map(fin, [m, *st.values()])); bars = range(1, S.BARS + 1)
    info = dict(comp=float(todb(gc.min())), peak_limiter=float(todb(gp.min())), clip=float(todb(gq.min())), limiter=float(todb(gl.min())), over_by_bar={b: round(float(todb(pk[4 * bar(b):4 * bar(b + 1)].max() / C)), 1) for b in bars}, limiter_by_bar={b: round(float(todb(gp[bar(b):bar(b + 1)].min())), 1) for b in bars}, clip_by_bar={b: round(float(todb(gq[4 * bar(b):4 * bar(b + 1)].min())), 1) for b in bars})
    return R[0], dict(zip(names, R[1:])), info

if __name__ == '__main__':
    t = time.time(); h, d, out = sys.argv[1:4]; tick = lambda s: print(s, round(time.time() - t), 's', flush=True); os.makedirs(out, exist_ok=True)
    with ThreadPoolExecutor(2) as ex: kf = ex.submit(CleanKit, h, d); L = lanes(h, d, out + '/work'); k = kf.result()
    tick('lanes'); st, L = mix(k, L); tick('mixed'); print({n: round(float(v), 1) for n, v in Rec.log.items()}); M, stems, info = master(st); tick('mastered'); json.dump(info, open(f'{out}/work/master.json', 'w'))
    print({x: round(info[x], 1) for x in ('comp', 'peak_limiter', 'clip', 'limiter')}, 'clip by bar', info['clip_by_bar']); sf.write(f'{out}/master.wav', M, SR, 'PCM_24')
    with ThreadPoolExecutor(4) as ex: list(ex.map(lambda a: sf.write(f'{out}/stem_{a[0]}.wav', a[1], SR, 'FLOAT'), stems.items()))
    print('stem peaks', {n: round(float(todb(np.abs(x).max())), 2) for n, x in stems.items()}, '\nstems - master %.1f dB, true peak %.2f dBTP' % (todb(np.abs(sum(stems.values()) - M).max()), todb(truepeak(M).max())))
