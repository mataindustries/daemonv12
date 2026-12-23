"""Render and mix PULSO CLANDESTINO V3.

usage: python render.py HUMAN_DIR DRUM_SAMPLES_DIR OUT_DIR

Writes OUT_DIR/premaster.npy-style lanes, the master and ten stems. The master is made only of linear filters and gains
that change over time, so the stems, sent through the same gains, add up to the master."""
import glob, hashlib, inspect, json, multiprocessing as mp, os, sys, time
from concurrent.futures import ThreadPoolExecutor
import numpy as np, soundfile as sf, pyloudnorm as pln
from dsp import *
from kit import Kit, HERE
import song as S
N = int(sec(S.BARS * 4 + 2.5) * SR); SIL = (int(round((sec(208) + 6.5604) * SR)), int(round((sec(208) + 7.3289) * SR)))      # the film's silence, to the sample
_floor = np.random.default_rng(0).standard_normal((N, 2)) * 1e-14; Z = lambda: _floor.copy()       # -280 dB: keeps silent lanes out of denormal numbers, which filters crawl through
bar = lambda b: int(sec(at(b)) * SR); METER = pln.Meter(SR)
def loud(x, a, b): return METER.integrated_loudness(x[bar(a):bar(b)])
class Rec(dict):
    log = {}
    def level(self, name, bars, target):
        """Set a lane by its measured loudness in the bars where it matters. No guessing by fader."""
        g = target - loud(self[name], *bars); self[name] *= db(g); self.log[name] = round(g, 2)

def g_drum(k):
    """The hand drum, stroke by stroke."""
    L = {}; st = json.load(open(os.path.join(HERE, 'strokes.json'))); tk = 1 / 960; mem = {}
    def stroke(n, soft_floor=0.):
        x, on = k.drum[n['sample']]; r = n['rate']; key = (n['sample'], r); y = mem.setdefault(key, None)
        if y is None: y = mem[key] = repitch(x, r)
        if n['gate']: e = int(sec(n['gate'] * tk) * SR); q = int((n['release'] or .01) * SR); y = y[:e + q].copy(); t = np.arange(max(0, len(y) - e)) / q; y[e:] *= np.exp(-5 * t) * (1 - t) if len(y) > e else 1
        return fade(y, .0002, .004), n['gain'] + (soft_floor if n['art'] in ('mute',) else 0)
    main, ans, roll = Z(), Z(), Z(); hop = {}
    for n in st['main']: y, g = stroke(n, 5.); place(main, y, n['trigger'] * tk, db(g))
    rolls = [n for n in st['answer'] if n['art'] == 'roll']; groups = {}
    for n in rolls: groups.setdefault(n['tick'] // 7680, []).append(n)
    for n in st['answer']:
        y, g = stroke(n); b = n['tick'] * tk
        if n['art'] == 'roll':                                # hands move apart as the roll speeds up
            G = groups[n['tick'] // 7680]; i = G.index(n); u = i / max(1, len(G) - 1); lift = 9 * (1 - u) if S.at(55) - .1 <= b < S.at(56) - .02 else 3 * (1 - u)
            place(roll, y, n['trigger'] * tk, db(g + lift), (-1) ** i * (.1 + .6 * u))
        else: place(ans, y, n['trigger'] * tk, db(g), 0. if abs(b - S.at(56)) < .1 or abs(b - S.at(53)) < .1 else (.78 if round(b * 4) % 2 == 0 else -.78) if round(b * 4) % 16 else .3)
    D = curve(N, [(0, 0), (S.at(57) - .3, 0), (S.at(57) - .1, 1), (S.at(81), 1), (S.at(81) + .1, 0)])[:, None]     # 0 kitchen, 1 inside
    def hand(x, inside):
        y = hp(x, 95 if inside else 70, 2); y = comp(y, -24, 3, .006, .09, 5); y = drive(y, 6, .35); y = bell(y, 280, -2.5, .9); y = bell(y, 1900, 2.5, .8); y = shelf(y, 3600, 8 if inside else 6.5); y = transient(y, 4 if inside else 2.5)
        return crush(y, .55 if inside else .32)
    L['hand'] = hand(main, False) * (1 - D) + hand(main, True) * D
    a = ans + roll; a = hp(a, 150); a = drive(a, 10, .45); a = shelf(bell(a, 2400, 2, .8), 3800, 7); a = transient(a, 2.5); tap = echo(a, .75, tone=(260, 5200), cross=True)
    keep = gate(N, [(0, S.at(55)), (S.at(56), S.at(56) + 1.6), (S.at(57), S.BARS * 4 + 3)])[:, None]; L['answer'] = a + db(-9.5) * tap * keep + db(-14) * tap * (1 - keep)
    return L
def g_low(k):
    L = {}; kk, kc = k.door_kick(), k.club_kick(); L['kick_k'], L['kick_c'] = Z(), Z()
    for b, v in S.kick_k: place(L['kick_k'], kk[0], b, v, 0, kk[1])
    for b, v in S.kick_c: place(L['kick_c'], kc[0], b, v, 0, kc[1])
    kb = [b for b, _ in S.kick_k]; kcb = [b for b, _ in S.kick_c]; L['bass_k'], sub, mid = Z(), Z()[:, 0], Z()[:, 0]
    for i, (b, p, d, v) in enumerate(S.bass_k): x, o = k.drum_bass(p, sec(d), i); place(L['bass_k'], x, b, v, 0, o)
    L['bass_k'] *= ducker(N, kb, .55, .03, .09)[:, None]
    for b, p, d, v in S.bass_c:
        lng = d > .3; s, m = k.club_bass(p, sec(d), v, 1.2 if v > .95 else .75, 5 if lng and d > .6 else None); i = int(round(sec(b) * SR)); sub[i:i + len(s)] += s; mid[i:i + len(m)] += m
    t0, t1 = int(sec(208) * SR), int(sec(215.5) * SR); n = t1 - t0 + int(.4 * SR); t = np.arange(n) / SR                                                       # the held A under the break, V1's length and release
    held = np.sin(2 * np.pi * 55 * t) * np.minimum(1, t / .02) * np.clip((sec(7.5) + .4 - t) / .4, 0, 1) ** 1.5; L['held'] = Z(); L['held'][t0:t0 + n] += (held + .16 * drive(held, 14))[:, None]
    duck = ducker(N, kcb, .82, .045, .11); L['sub'] = np.outer(lp(sub, 150) * duck, [1, 1]); L['growl'] = np.outer(mid * ducker(N, kcb, .6, .02, .1), [1, 1])
    return L
def g_voco(k):
    """The owner's voice shapes the bass."""
    L = {}; vo = Z()
    for b_ in S.speak:
        n = int(sec(4.2) * SR); mod = np.zeros(n); f = np.zeros(n)
        for s, x, d in (('MA', .75, 0), ('TA', 1.25, 0), ('RUI', 1.75, 7), ('DO', 2.5, 0)):
            y = repitch(k.syl(s)[0], .86); i = int(sec(x) * SR); mod[i:i + len(y)] += y; f[i:] = d
        f = 55 * 2 ** ({65: 5, 67: 0, 69: 5}[b_] / 12) * 2 ** (lp(f, 18, 1) / 12) * 2; y = k.vocode(mod, k.saw(f, n, (-7, 0, 6), 7000) + .5 * k.saw(f / 2, n)); y = drive(y, 8); i = bar(b_); vo[i:i + n] += np.outer(y, [1, 1])
    L['voco'] = shelf(hp(vo, 140), 3000, 4)
    return L
def g_hook(k):
    """Tab and cup: the word."""
    L = {}; L['tab'], L['cup'] = Z(), Z(); i = j = 0
    for b, p, v, who, room in S.hook:
        ins = room == 'd'
        if 't' in who: x, o = k.tab(p, i, .55 if ins else .3, .8 if ins else .55, .55 if ins else .4); place(L['tab'], x, b, v, -.42 if ins else -.3, o); i += 1
        if 't' in who and ins: x, o = k.cup(up8(p), j, .5, .35, .3); place(L['cup'], x, b, .55 * v, .62, o); j += 1             # inside, the cup shadows the can an octave up
        if 'c' in who: x, o = k.cup(up8(p), j, 1. if ins else .6, .55); place(L['cup'], x, b, v, .5 if ins else .38, o); j += 1
    for x_ in ('tab', 'cup'): L[x_] = crush(drive(bell(L[x_], 2600, 3, .7), 5, .4), .3, -30, 6, 10, 400)
    L['bells'] = Z()
    for q, (b, p, v) in enumerate(S.BELLS): x, o = k.bell(p); x = x[:int(3.2 * SR)]; r = fade(x[::-1][-int(sec(.9) * SR):], .3, .004); place(L['bells'], r, b, .3 * v, (-1) ** q * .5, len(r)); place(L['bells'], fade(x, .001, 1.), b, v, (-1) ** q * -.35, o)
    return L
def g_kitchen(k):
    L = {}; L['washer'], L['clap'], L['metal'], L['ts'], L['knock'], L['wallknock'] = (Z() for _ in range(6)); nc, tc = k.v12('04-neon-clap'), k.v12('03-titanium-crack')
    for q, (b, v, room) in enumerate(S.washer):
        if room == 'k': x, o = k.washer(q, .2); place(L['washer'], x, b, v, -.12, o)
        elif S.at(73) <= b < S.at(80): x, o = k.washer(q, .26, (1.06, .94)[q % 2]); place(L['washer'], x, b, v, (-.7, .7)[q % 2], o); x, o = k.washer(q + 1, .2, .8); place(L['washer'], x, b, .5 * v, 0, o)
        else:
            for c in (0, 1): x, o = k.washer(q + c, .3, (.94, 1.07)[c]); place(L['washer'], x, b, .8 * v, (-.85, .85)[c], o)
    for b, v in S.clap: place(L['clap'], width(hp(nc, 260), 1.5), b, .8 * v); place(L['clap'], width(hp(tc, 180), 1.2), b, .55 * v)
    for q, (b, v, p) in enumerate(S.tick): x, o = k.tick(q, .05 if b < S.at(57) else .06); place(L['metal'], x, b, .5 * v, p, o)
    for q, (b, v, p) in enumerate(S.sizzle): x, o = k.sizzle(q, .22); place(L['metal'], x, b, .8 * v, p, o)
    for q, (b, v, p) in enumerate(S.ts): x, o = k.ts(q); place(L['ts'], x, b, v, p, o)
    for q, (b, v) in enumerate(S.knock): x, o = k.knock(q, .9); place(L['knock'], x, b, v, .5, o)
    for q, (b, v) in enumerate(S.WALL_WORD): x, o = k.knock(q, .92); place(L['wallknock'], x, b, v, 0, o)
    L['wallknock'] = drive(bell(L['wallknock'], 230, 5, 1.), 5, .5); L['metal'] = shelf(L['metal'], 9000, -4)
    return L
def g_voice(k):
    L = {}; v = Z(); sh = hp(k.say(*k.SHOUT[:2], .004, .1), 120); i = S.at(57) - (k.SHOUT[2] - k.SHOUT[0]) / BEAT; place(v, sh, i, 1.)
    for c, r in ((-.9, .988), (.9, 1.012)): place(v, repitch(sh, r), i, .42, c)
    L['shout'] = shelf(bell(crush(v, .5, -26, 6, 9), 1800, 3, .8), 4500, 5); L['chops'] = Z(); q = 0
    for b_, tk_ in ((64, 1), (73, 1), (75, 2), (77, 1), (79, 2), (80, 1)):
        for s, x in (('MA', .75), ('TA', 1.25), ('RUI', 1.75), ('DO', 2.5)):
            if b_ == 64 and s != 'DO': continue
            y, _ = k.syl(s, tk_); lead = .06 if s == 'RUI' else .01; place(L['chops'], y, S.at(b_, x), 1., 0, int(lead * SR)); place(L['chops'], repitch(y, (.944, 1.06)[q % 2]), S.at(b_, x), .4, (-.8, .8)[q % 2], int(lead * SR)); q += 1
    for s, b in (('MA', S.at(72, 3.25)), ('TA', S.at(72, 3.5))): place(L['chops'], k.syl(s, 2)[0], b, 1.)
    L['chops'] = shelf(crush(L['chops'], .5, -26, 6, 9), 4200, 5)
    L['low'] = Z(); place(L['low'], shelf(k.say(*k.WHISPER, .01, .12), 3500, 3), S.at(48, 1), 2.2); place(L['low'], k.say(*k.LOW[:2], .01, .12), S.at(81, 2) - (k.LOW[2] - k.LOW[0]) / BEAT, 3.); L['low'] = comp(hp(L['low'], 100), -30, 3, .005, .1, 6)
    return L
def g_street(k):
    L = {}; L['steps'], L['hum'], L['door'], L['scrape'] = Z(), Z(), Z(), Z(); gw = k.raw['Gravel-walk']; G = [.993, 2.834, 4.141, 5.233, 5.827, 7.139, 7.722, 8.511]
    for q, (b, v, p) in enumerate(S.STEPS): t = G[q % 8] - .01; x = hp(fade(gw[int(t * SR):int((t + .36) * SR)], .003, .08), 140); place(L['steps'], x, b, v, p)
    hs = k.raw['HUM-SCALES']
    for (a_, z_, r), b, v, at_, p in (((17.55, 24.45, .981118), 45, .8, .8, -.55), ((26.35, 32.85, 1.017487), 45.5, .6, 1.2, .6), ((17.55, 24.45, .981118), 49, .9, .5, -.55), ((26.35, 32.85, 1.017487), 49.25, .7, 1., .6)): place(L['hum'], fade(repitch(hs[int(a_ * SR):int(z_ * SR)], r), at_, 1.1), S.at(b), v, p)
    dr = k.raw['Doorclose']; latch = fade(hp(dr[int(1.548 * SR):int(1.66 * SR)], 900), .001, .03); slam = fade(dr[int(1.69 * SR):int(2.15 * SR)], .001, .2); slam = drive(bell(slam, 75, 5, 1.), 6, .5); 
    for b in (40 * 4 - .5, 320.): place(L['door'], latch, b - .32, .5, .1); place(L['door'], slam, b, 1.2)
    place(L['door'], latch, S.at(52, 2.75), .55, .15); place(L['door'], latch, S.at(52, 2.98), .35, .1)
    sc = repitch(k.raw['Can-hits-washermachine'][int(26.95 * SR):int(31.6 * SR)], .5); a, z = int(sec(S.at(51, 2.5)) * SR), int(sec(S.at(53) - .16) * SR); sc = sc[:z - a] * np.linspace(0, 1, z - a)[:len(sc[:z - a])] ** 2.2; e = np.linspace(200, 2600, len(sc)); sc = svf(sc, e, .9, 0); L['scrape'][a:a + len(sc)] += np.outer(fade(sc, .01, .02), [1, 1])     # stops a breath before 53: the first stroke lands in a hole
    return L

# ---------------------------------------------------------------- parallel, cached until the code or the score changes
GROUPS = [g_drum, g_low, g_voco, g_hook, g_kitchen, g_voice, g_street]
_K = None
def _init(h, d): global _K; _K = Kit(h, d)
def _run(a):
    i, path = a
    for n, x in GROUPS[i](_K).items(): np.save(f'{path}.{n}.tmp.npy', x.astype(np.float32)); os.replace(f'{path}.{n}.tmp.npy', f'{path}.{n}.npy')
    open(path + '.ok', 'w').close(); return i
def lanes(human, drum, work):
    os.makedirs(work, exist_ok=True); rd = lambda f: open(os.path.join(HERE, f), 'rb').read(); base = rd('dsp.py') + rd('kit.py'); todo, paths = [], []
    for i, g in enumerate(GROUPS):
        h = hashlib.sha256(base + inspect.getsource(g).encode() + (rd('strokes.json') if g is g_drum else b'' if g in (g_voco,) else rd('song.py'))).hexdigest()[:16]; p = f'{work}/{g.__name__}-{h}'; paths.append(p)
        if not os.path.exists(p + '.ok'): [os.remove(f) for f in glob.glob(f'{work}/{g.__name__}-*')]; todo.append((i, p))
    if todo:
        with mp.get_context('fork').Pool(4, _init, (human, drum)) as pool: print('rendered', sorted(GROUPS[i].__name__ for i in pool.imap_unordered(_run, todo)))
    return Rec({f.split('.')[-2]: np.load(f).astype(float) for p in paths for f in glob.glob(p + '.*.npy')})

up8 = lambda p: p[:-1] + str(int(p[-1]) + 1)
def through_wall(x, f=165): y = lp(x.mean(1), f, 4); return np.outer(bell(bell(y, 88, 4, 1.2), 52, -3, .8), [1, 1])

def mix(k, L):
    lv = L.level; kcb = [b for b, _ in S.kick_c]
    # ---- balance: LUFS of each lane, alone, in the bars that define it
    lv('hand', (57, 61), -15.5); lv('answer', (66, 71), -21); lv('kick_k', (25, 33), -21.5); lv('kick_c', (57, 61), -17.5); lv('bass_k', (25, 33), -21); lv('sub', (57, 61), -20.5); lv('growl', (57, 61), -21.5); lv('held', (53, 55), -27)
    lv('tab', (57, 61), -20.5); lv('cup', (57, 61), -20.); lv('bells', (45, 47), -27); lv('washer', (57, 61), -21.5); lv('clap', (57, 61), -23.5); lv('metal', (57, 61), -25.5); lv('ts', (57, 61), -30); lv('knock', (6, 9), -34); lv('wallknock', (49, 50), -21)
    lv('voco', (65, 66), -16.5); lv('shout', (56, 58), -21.5); lv('chops', (73, 74), -21); lv('low', (48, 49), -22); lv('steps', (45, 48), -26.5); lv('hum', (46, 52), -27.5); lv('door', (40, 41), -19); lv('scrape', (52, 53), -25)
    A = lambda *p: curve(N, p)[:, None]; at = S.at
    # ---- rides: what each room does to each player (dB)
    ride = lambda name, *p: L.__setitem__(name, L[name] * db(curve(N, p))[:, None])
    ride('hand', (0, -.5), (at(5), 0), (at(12, 3.9), 0), (at(13), -.5), (at(25), .5), (at(40, 3.4), .5), (at(43), -2), (at(52, 3.9), -1), (at(53), 2.5), (at(56, 3.9), 2.5), (at(57), 0), (at(71) - .1, 0), (at(71), 1.5), (at(72, 3.9), 1.5), (at(73), 0), (at(81) - .1, 0), (at(81), -1), (at(85), -2), (at(87), 1))
    ride('answer', (0, 0), (at(52, 3.7), 1), (at(53) - .1, 2), (at(55) - .1, 2), (at(55), 3), (at(56, 1), 3), (at(57), 0), (at(71) - .1, 0), (at(71), 4), (at(72, 3.9), 4), (at(73), 0))
    ride('cup', (0, 0), (at(65) - .1, 0), (at(65), 2.2), (at(71) - .1, 2.2), (at(71), 0)); ride('tab', (0, 1.), (at(12), .5), (at(25), 0), (at(65) - .1, 0), (at(65), 2.2), (at(71) - .1, 2.2), (at(71), 0), (at(81) - .1, 0), (at(81), .5), (at(88), 2.5)); ride('washer', (0, 1), (at(57) - .1, 1), (at(57), 0), (at(72), 0), (at(73), -.5)); ride('metal', (0, 1.5), (at(25), 1), (at(57) - .1, 1), (at(57), 0), (at(81) - .1, 0), (at(81), 2)); ride('steps', (0, 0), (at(44), 1), (at(48), 3), (at(84), 1))
    # ---- peaks: each player's own strays, so the master's clipper only has the sum to deal with
    pks = dict(hand=-1., answer=-5., washer=-6., metal=-8., ts=-9., clap=-9., tab=-7., cup=-9., growl=-10., sub=-11., shout=-8., chops=-9., voco=-8., door=-5., wallknock=-6.)
    with ThreadPoolExecutor(4) as ex: L.update(ex.map(lambda q: (q[0], L[q[0]] * (limiter_gain(np.abs(L[q[0]]).max(1), db(q[1]), .001, .03) ** .75)[:, None]), pks.items()))
    # ---- the party heard from outside: bars 25-32 for the street, 73-79 for the way out
    party = lambda *n: sum(L[x] for x in n); wall = Z(); p1 = through_wall(party('kick_k', 'bass_k', 'hand', 'answer')); p2 = through_wall(party('kick_c', 'sub', 'hand', 'answer', 'washer'))
    s, n = bar(25), bar(33) - bar(25); wall[bar(41):bar(41) + n] += p1[s:s + n]; m = bar(53) - bar(49); wall[bar(49):bar(53)] += p1[s:s + m]; s = bar(73); n = bar(80) - bar(73); wall[bar(81):bar(81) + n] += p2[s:s + n]
    inside = Z()
    for q, (b, v) in enumerate(S.INSIDE): x, o = k.drum[('slap-4a', 'slap-3d', 'edge-ring-2d', 'center-3c')[q]]; place(inside, repitch(x, .891), b, v, 0, o)
    inside = through_wall(conv(inside, hall(1.1, .01, 80, 3000, .5, seed=9)) * .7 + inside, 420); inside *= db(-24 - loud(inside, 50, 51))
    lift = curve(N, [(0, 160), (at(52), 160), (at(53), 900), (at(53) + 1, 160)]); w0 = wall[:, 0] * db(curve(N, [(0, 0), (at(41), 0), (at(45), -4), (at(47, 3), -8), (at(48), -15), (at(48, 3), -15), (at(49), -9), (at(52), -7), (at(53) - .2, 1), (at(53) - .14, -120), (at(81) - .1, -120), (at(81), -2.5), (at(84), -7), (at(87), -13), (at(88), -18), (at(88, 3), -40)]))
    wall = np.outer(w0, [1, 1]); wall *= db(-28 - loud(wall, 41, 45)); L['wall'] = monolow(wall + .5 * conv(wall, hall(.7, .012, 60, 700, .6, seed=4)), 110) + inside
    # ---- stems before the rooms
    st = {'01-hand-drum': L['hand'], '02-drum-answers': L['answer'], '03-kick': L['kick_k'] + L['kick_c'], '04-bass': L['bass_k'] + L['sub'] + L['growl'] + L['held'], '05-can-tab': L['tab'], '06-cup': L['cup'] + L['bells'],
          '07-kitchen-percussion': L['washer'] + L['clap'] + L['metal'] + L['ts'] + L['knock'], '08-voice': L['shout'] + L['chops'] + L['low'] + L['voco'], '09-street-and-door': L['steps'] + L['hum'] + L['door'] + L['scrape'] + L['wall'] + L['wallknock']}
    # ---- rooms
    ins = A((0, 0), (at(56, 2.8), 0), (at(56, 2.9), 1), (at(81) - .05, 1), (at(81) + .05, 0)); brk = A((0, 0), (at(52, 3.9), 0), (at(53) - .01, 1), (at(56, 1.6), 1), (at(56, 1.7), 0)); strt = A((0, 0), (at(41) - .5, 0), (at(41) - .4, 1), (at(53) - .1, 1), (at(53), 0), (at(84), 0), (at(85), 1)); ktc = 1 - np.maximum(np.maximum(ins, brk), strt)
    tile = hall(.32, .004, 350, 11000, .8, 1., 21, 1.2); club = hall(1.7, .024, 230, 8500, .5, .35, 22, 1.35); yard = hall(4.2, .045, 200, 5200, .4, 0, 23, 1.3); tub = k.washer_ir()
    s_tile = L['hand'] * .5 + L['tab'] * .8 + L['cup'] * .8 + L['washer'] * .7 + L['answer'] * .8 + L['knock'] + L['metal'] * .3 + L['wallknock'] * .4 + L['low'] * .5
    s_club = L['hand'] * .42 + L['answer'] * .9 + L['washer'] * .8 + L['clap'] * .9 + L['tab'] * .75 + L['cup'] * .85 + L['shout'] * .9 + L['chops'] * .7 + L['metal'] * .25 + L['voco'] * .3
    s_yard = L['bells'] * 1.1 + L['hum'] * .9 + L['answer'] * .9 + L['hand'] * .35 + L['steps'] * .12 + L['low'] * .5 + L['door'] * .5 + L['wallknock'] * .25
    s_tub = L['answer'] * .8 + L['hand'] * .3 + L['shout'] * .35 + L['washer'] * .2
    jobs = [(s_tile * ktc, tile, -13), (s_club * ins, club, -9.5), (s_yard * strt, yard, -9), (hp(s_yard * strt, 300), tub, -16), (s_tub * brk, tub, -12.5), (s_tub * brk, club, -15), (s_tub * ins, tub, -17)]
    with ThreadPoolExecutor(4) as ex: wet = list(ex.map(lambda j: conv(j[0], j[1]) * db(j[2]), jobs))
    wet[1] *= ducker(N, kcb, .55, .03, .18)[:, None]; rt = sum(wet)
    st['10-rooms'] = monolow(hp(rt, 150), 260)
    for n in ('03-kick', '04-bass'): st[n] = np.outer(st[n].mean(1), [1, 1])                                              # kick and sub: centre, exactly
    for n in st: st[n] = monolow(st[n], 130) if n not in ('03-kick', '04-bass') else st[n]
    # ---- the palm kill at bar 40, the film's silence, the end
    cut = np.ones(N); a, z = SIL; f = int(.004 * SR); cut[a:z] = 0; cut[a - f:a] = np.linspace(1, 0, f) ** .5; e = int(sec(at(88, 5.6)) * SR); cut[e:] = 0; cut[e - SR:e] *= np.linspace(1, 0, SR) ** 2
    for n in st: st[n] = st[n] * cut[:, None]
    return st, L

def master(st):
    """Tone, level per scene, glue, clip, limit. Everything after the tone is one gain curve, shared by all stems."""
    at = S.at; tone = lambda x: shelf(shelf(bell(hp(x, 24), 330, -1.2, .8), 90, .5, False), 6500, 2.)
    names = list(st); pool = ThreadPoolExecutor(4); st = dict(zip(names, pool.map(tone, st.values()))); mix_ = sum(st.values())
    scene = curve(N, [(0, 3.6), (at(5), 3.0), (at(13), 2.6), (at(25), 2.4), (at(40, 3.4), 2.4), (at(41), 1.), (at(48), 1.), (at(52, 3.8), 1.5), (at(53), 3.2), (at(53, 1), 2.8), (at(55), 2.2), (at(56, 1.5), 2.8), (at(56, 3), 3.5), (at(57) - .02, 3.5), (at(57), 4.8), (at(65) - .02, 4.8),
                      (at(65), 4.2), (at(71) - .02, 4.6), (at(71), 2.), (at(72, 3), 3.), (at(73) - .02, 3.), (at(73), 5.3), (at(81) - .02, 5.3), (at(81), 2.4), (at(88), 2.4)])
    g = db(scene); x = mix_ * g[:, None]; gc = comp_gain(hp(x, 90), -11.5, 1.8, .018, .16); g = g * gc
    CEIL = db(-1.); up4 = lambda y: resample_poly(y, 4, 1, axis=0); x4 = up4(mix_ * g[:, None]); link = np.abs(x4).max(1); gq = softclip_gain(link, CEIL * db(.4), .66); y = resample_poly(x4 * gq[:, None], 1, 4, axis=0)[:N]; gl = limiter_gain(truepeak(y)[:N], CEIL * db(-.05)); a, z = SIL
    dead = np.ones(N); dead[a:z] = 0
    fin = lambda q: resample_poly(up4(q * g[:, None]) * gq[:, None], 1, 4, axis=0)[:N] * (gl * dead)[:, None]
    return (lambda R: (R[0], dict(zip(names, R[1:]))))(list(pool.map(fin, [mix_, *st.values()]))) + (dict(comp_max=float(todb(gc.min())), clip_max=float(todb(gq.min())), lim_max=float(todb(gl.min())), clip_time=float((gq < .999).mean()), clip_db_by_bar={b: round(float(todb(gq[4 * bar(b):4 * bar(b + 1)].min())), 1) for b in range(1, S.BARS + 1)}),)

if __name__ == '__main__':
    t = time.time(); k = Kit(sys.argv[1], sys.argv[2]); out = sys.argv[3]; os.makedirs(out, exist_ok=True); L = lanes(sys.argv[1], sys.argv[2], out + '/work'); print('lanes', round(time.time() - t), 's'); st, L = mix(k, L); print('mixed', round(time.time() - t), 's'); print(Rec.log); M, stems, info = master(st); print('mastered', round(time.time() - t), 's', info)
    sf.write(f'{out}/master.wav', M, SR, 'PCM_24')
    print('stem peaks, dBFS:', {n: round(float(todb(np.abs(x).max())), 1) for n, x in stems.items()})                    # alone, a stem may stand above the sum: float files, or it clips
    with ThreadPoolExecutor(4) as ex: list(ex.map(lambda a: sf.write(f'{out}/stem_{a[0]}.wav', a[1], SR, 'FLOAT'), stems.items()))
    print('stems - master, dB:', round(float(todb(np.abs(sum(stems.values()) - M).max())), 1), ' true peak', round(float(todb(truepeak(M).max())), 2))
