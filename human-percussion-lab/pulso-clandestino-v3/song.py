"""PULSO CLANDESTINO V3, the score. 122 BPM, A minor, 88 bars. Beats count from 0; at(bar, beat).

  1  cocina       the owner's kitchen. The can says MA-TA-RUI-DO, the drum repeats it. Half-time, door slam for a kick
 13  la palabra   the hook whole: tab and cup, the drum around it, backbeat on the washing machine; 21 drum and cup alone
 25  baile        four on the floor, the drum leads, no hook; 33 the word on a three-beat wheel against the four
 40  the door slams
 41  la calle     outside: the party through the wall, gravel, a hum; 48 the whisper; 49 the word knocked on the wall,
                  50 the drum answers from inside; 52 the door opens
 53  quiebre      LOCKED to the film, with 57-60: strikes, roll, palm kill, silence, shout
 57  adentro      the other room; 64 everybody plays the word; 65 the bass says it with the owner's voice; 71 two drums alone
 73  dembow       the second drop: other gait, long bass, the owner's voice on the hook
 81  salida       the door shuts, the party goes on without you; the can and the drum say the word once more
"""
import json, os
from dsp import at
BARS = 88
HERE = os.path.dirname(os.path.abspath(__file__))
SWING = [(1, 13, .034), (13, 25, .03), (25, 41, .018), (73, 81, .014), (81, 89, .034)]            # beats added to odd sixteenths; bars 41-72 are straight
def swing(b):
    bar = int(b // 4) + 1; s = next((v for a, z, v in SWING if a <= bar < z), 0.); q = round(b * 4); return b + s if abs(b * 4 - q) < 1e-6 and q % 2 else b
def grid(bar, g): return [(at(bar, i / 4), c) for i, c in enumerate(g) if c != '.']

# ---------------------------------------------------------------- the hand drum
H = {'C': ('center', .9), 'c': ('center', .66), 'S': ('slap', .9), 's': ('slap', .66), 'm': ('mute', .57), 'n': ('mute', .47), 'M': ('mute-press', .74), 'e': ('edge', .68), 'E': ('edge', .82),
     'T': ('edge-ring', .86), 't': ('edge-ring', .68), 'b': ('body', .62), 'B': ('body-open', .7)}
WORD = 'C..S.S.T..S.....'                                    # MA-TA-RUI-DO on the drum
K1, K2, K3 = 'C.mn.mE.S.mnmTn.', 'C.mncmE.S.mTmnsE', 'C.mnsmE.S.mnmTnE'
A, B, Cc, TURN = 'C.mnS.mE.mMnS.ET', 'C.mnS.mEm.MnSnET', 'C.msS.mEmsMnS.ET', 'C.mnS.meSsT.SmST'
R1, R2, R3 = 'C.msS.memeMmSmET', 'C.msS.mTmeMsSnET', 'CnmsS.mE.eMmSmTT'
D1, P1, P2 = 'C.mSsmE.mTMnSmsT', 'C.mS.mS.CnmS.mS.', 'C.mS.mS.CnTS.EST'
MAIN = {1: 'C...........n.me', 2: 'C..s.s.T..E..e.T', 3: 'C.mnsm.S..mnS.m.', 4: 'C..S.S.T..SsS.Ss', 5: K1, 6: K2, 7: K1, 8: 'C.mncmE.SsT.S.sS', 9: K3, 10: K2, 11: K3, 12: WORD,
        13: A, 14: B, 15: A, 16: TURN, 17: A, 18: Cc, 19: B, 20: 'C..S.S.T..SsS...', 21: 'C.mn.mE...mT..m.', 22: 'C..s.s.T..E.SsST', 23: 'C.mn.mE...mT..m.', 24: 'C..S.S.T........',
        25: R1, 26: R2, 27: R1, 28: TURN, 29: R1, 30: R2, 31: R3, 32: TURN, 33: R2, 34: R1, 35: R2, 36: TURN, 37: R1, 38: R2, 39: R1, 40: 'C.S.S.M.C.S.T...',
        61: R1, 62: R3, 63: R2, 64: WORD, 65: D1, 66: R2, 67: D1, 68: TURN, 69: D1, 70: R3, 71: 'CsSs....ECsS....', 72: 'C.S.............',
        73: P1, 74: P2, 75: P1, 76: 'C.mS.mS.SsT.SsST', 77: P1, 78: P2, 79: P1, 80: WORD, 81: K1, 82: K2, 83: K1, 84: 'C..s.s.T..E.....', 85: 'C.....m....b....', 86: 'c...............', 87: '...s.s.T..E.....', 88: '..........C.....'}
SOFT = {81: .92, 82: .92, 83: .88, 84: .88, 85: .8, 86: .8, 87: .92}
HEART = [(0, 'center', .66, {'ring': True}), (1.5, 'body', .5, {}), (2.75, 'mute-press', .5, {}), (3, 'center', .57, {})]
BREAK = [(0, 'center', .9, {'ring': True}), (2, 'slap', .8, {}), (3.5, 'body', .6, {}), (4, 'center', .75, {}), (5.5, 'body-open', .6, {}), (6, 'slap', .7, {}), (6.75, 'mute', .5, {}), (7, 'mute-press', .6, {}), (7.5, 'mute-press', .7, {})]
G2 = 'C.mnS.memMmSmET'                                       # placeholder: the lock replaces every stroke of 53-60
def drum_score():
    m = []
    for bar, g in MAIN.items(): m += [[swing(b), 0, H[c][0], round(H[c][1] * SOFT.get(bar, 1), 3)] for b, c in grid(bar, g)]
    m += [[at(40, 3.5), 0, 'damp', 0, {'release': .04}], [at(88, 3), 0, 'damp', 0, {'release': .05}]]
    for bar in (43, 44, 45, 46, 47, 51): m += [[at(bar, b), 0, a, v, o] for b, a, v, o in HEART]
    m += [[at(48), 0, 'center', .66, {'ring': True}], [at(52), 0, 'center', .6, {'ring': True}]]
    m += [[at(53) + b, 0, a, v, o] for b, a, v, o in BREAK]
    for bar in range(57, 61): m += [[b, 0, H[c][0], H[c][1]] for b, c in grid(bar, G2)]
    f = []; S = lambda bar, *n: f.extend([[swing(at(bar, x[0])), x[1] if len(x) > 4 else 0, x[2] if len(x) > 4 else x[1], x[3] if len(x) > 4 else x[2], *([x[4]] if len(x) > 4 else x[3:4])] for x in n])
    roll = lambda b, n, v, to, r=.125, r2=.0625: (b, n, 'roll', v, {'to': to, 'rate': r, 'rateTo': r2}); fl = {'flam': 18}
    S(6, (1.75, 'slap', .78), (3.25, 'slap', .72)); S(8, roll(2, 2, .3, .85, .25)); S(9, (0, 'slap', .9, fl)); S(10, (.75, 'slap', .62), (1.75, 'slap', .84, fl)); S(12, roll(2.5, 1.5, .35, 1.)); S(13, (0, 'edge-ring', 1.))
    for b in (14, 18): S(b, (2.25, 'slap', .74), (2.5, 'slap', .82))
    S(16, (3.5, 'slap', .8), (3.75, 'slap', .86)); S(20, (2.75, 'edge-ring', .72), (3.5, 'slap', .85, fl), (3.75, 'slap', .9))
    S(22, (.5, 'slap', .8), (.75, 'slap', .68), (1.5, 'edge-ring', .85), (2.25, 'slap', .86, fl), (2.75, 'mute-press', .66), (3.5, 'slap', .9)); S(24, (.5, 'slap', .82), (1.25, 'slap', .75), roll(2, 2, .35, 1.))
    S(25, (0, 'slap', 1., fl)); S(26, (1.75, 'slap', .8), (3.25, 'slap', .75)); S(28, (1.75, 'slap', .85, fl), (3.5, 'edge-ring', .75)); S(30, (.75, 'slap', .78), (1.75, 'slap', .85), (3.25, 'slap', .8)); S(32, (.75, 'slap', .85), roll(2, 2, .3, .95)); S(33, (0, 'slap', .92))
    S(34, (1.75, 'slap', .85, fl), (3.5, 'edge-ring', .75)); S(36, (.75, 'slap', .8), roll(2, 2, .3, .9, .125, .07)); S(37, (0, 'edge-ring', .86)); S(38, (.75, 'slap', .78), (1.75, 'slap', .85), (3.25, 'slap', .8)); f.append([at(40, 3.5), 0, 'damp', 0, {'release': .04}])
    S(44, (3.75, 'slap', .6)); S(46, (1.75, 'edge-ring', .55)); S(52, (3.75, 'slap', .7))
    S(55, roll(0, 4, .2, 1.)); S(56, (0, 'edge-ring', 1.)); f.append([at(56, .5), 0, 'damp', 0, {'release': .04}])
    S(61, (0, 'slap', 1., fl)); S(62, (2.25, 'slap', .8), (2.5, 'slap', .88), (3.75, 'edge-ring', .8)); S(64, roll(3, 1, .45, 1.)); S(65, (0, 'slap', 1., fl)); S(66, (1.75, 'slap', .84), (3.25, 'slap', .8)); S(68, (1.75, 'slap', .88, fl), (3.5, 'edge-ring', .8)); S(70, (.75, 'slap', .82), (1.75, 'slap', .9), (3.25, 'slap', .85))
    S(71, (1, 'slap', .88), (1.25, 'slap', .7), (1.5, 'slap', .84), (1.75, 'edge-ring', .9), (3, 'slap', .88), (3.25, 'slap', .84), (3.5, 'slap', .7), (3.75, 'edge-ring', .92)); S(72, roll(1, 2, .3, 1.)); S(73, (0, 'edge-ring', 1., fl))
    S(74, (2.25, 'slap', .84), (2.5, 'slap', .9)); S(76, (1.75, 'slap', .88, fl), (3.5, 'edge-ring', .85)); S(78, (.75, 'slap', .84), (1.25, 'slap', .8), (2.5, 'edge-ring', .9), (3.25, 'slap', .86)); S(80, roll(2.5, 1.25, .4, 1.)); S(81, (0, 'edge-ring', .85)); S(84, (3.75, 'slap', .55))
    f.append([at(88, 3), 0, 'damp', 0, {'release': .05}])
    fx = {'seed': 301, 'tune': 1, 'level': -9, 'humanize': {'timingMs': 5, 'velocity': .04}}
    key = lambda n: n[0]
    json.dump({'parts': [{'id': 'main', 'lock': 'hand-main', 'base': {'seed': 300, 'tune': -2, 'level': -6, 'damping': 'tight', 'humanize': {'timingMs': 4, 'velocity': .035}}, 'notes': sorted(m, key=key)},
                         {'id': 'answer', 'lock': 'hand-fx', 'base': fx, 'notes': sorted(f, key=key)}]}, open(os.path.join(HERE, 'drum-score.json'), 'w'), indent=0)

# ---------------------------------------------------------------- the hook: (beat, beats, pitch, velocity, who)
# MA and TA are the can, RUI is the stressed cup, DO is where they meet.
CALL = [(.75, .5, 'A4', .78, 't'), (1.25, .5, 'C5', .82, 't'), (1.75, .75, 'E5', 1., 'tc'), (2.5, .5, 'D5', .86, 'tc')]
FALL = [(3.25, .25, 'C5', .6, 't'), (3.75, .75, 'B4', .74, 'c')]
REPLY = [(4.5, 1.5, 'A4', .84, 'tc'), (6.75, .25, 'G4', .62, 't'), (7, 1, 'A4', .76, 'c')]
CLOSE = [(12.5, .5, 'A4', .8, 'tc'), (13, .5, 'G4', .72, 't'), (13.5, 2, 'E4', .84, 'tc')]
HOOK = CALL + FALL + REPLY + [(b + 8, d, p, v, w) for b, d, p, v, w in CALL + FALL] + CLOSE
hook = []                                                    # (beat, pitch, velocity, who, section)
def say(bar, cell, v=1., sec_='k', stretch=1.): hook.extend((swing(at(bar) + b * stretch), p, v_ * v, w, sec_) for b, d, p, v_, w in cell)
say(1, [(b, d, p, v, 't') for b, d, p, v, w in CALL]); say(3, CALL + FALL)
say(7, [(b, d, p, v, 't') for b, d, p, v, w in CALL], .8); say(11, CALL, .85); say(12, [(b, d, p, v, 't') for b, d, p, v, w in CALL], .9)
say(13, HOOK); say(17, HOOK, 1.03)
for b in (21, 23): say(b, [(x, d, p, v, 'c') for x, d, p, v, w in CALL])
wheel = [(0, 'A4', .8), (.5, 'C5', .8), (1., 'E5', 1.), (1.75, 'D5', .85)]
for bar in (33, 37):                                         # the word every three beats: five turns against four bars
    for k in range(5):
        for b, p, v in wheel:
            x = at(bar, .75 + 3 * k + b)
            if x < at(40, 1): hook.append((swing(x), p, v * .92, 't', 'k'))
            y = x + 1.5
            if bar == 37 and y < at(40): hook.append((swing(y), p, v * .8, 'c', 'k'))  # the cup chases a beat and a half behind
hook.append((at(40, 1.5), 'E5', .95, 'tc', 'k'))
say(57, HOOK, 1., 'd'); say(61, CALL + FALL + REPLY, 1., 'd'); say(63, CALL + FALL, 1., 'd'); say(64, CALL, 1.05, 'd')
for b in (65, 67, 69): say(b, [(x, d, p, v, w) for x, d, p, v, w in REPLY] + ([(7.5, .5, 'E4', .8, 'tc')] if b == 67 else []), 1., 'd')
say(71, CALL, .9, 'd')
say(73, HOOK, 1., 'd'); say(77, CALL + FALL + REPLY, 1., 'd'); say(79, CALL + FALL, 1., 'd'); say(80, CALL, 1.05, 'd')
say(81, [(b, d, p, v, 't') for b, d, p, v, w in CALL], .8); say(83, CALL, .75); say(86, [(b, d, p, v, 'c') for b, d, p, v, w in CALL], .5); say(88, [(b, d, p, v, 't') for b, d, p, v, w in CALL[:3]], .95)
BELLS = [(at(45) + 2 * b, p[0] + str(int(p[1]) - 1), v) for b, d, p, v, w in CALL]

# ---------------------------------------------------------------- low end: (beat, velocity) and (beat, pitch, beats, velocity)
kick_k, kick_c, bass_k, bass_c = [], [], [], []
for bar in range(5, 12): kick_k += [(swing(at(bar, s / 4)), v) for s, v in ((0, 1.), (6, .85), (11, .6))]
kick_k += [(at(12), 1.)]
for bar in range(13, 20): kick_k += [(swing(at(bar, s / 4)), v) for s, v in ((0, 1.), (6, .85), (10, .9))]
kick_k += [(at(20), 1.), (at(21), .95), (at(23), .95), (at(24), 1.)]
for bar in range(25, 40): kick_k += [(at(bar, b), 1. - .06 * (b % 2)) for b in range(4)]
kick_k += [(at(40), 1.)]
for bar in list(range(57, 64)) + list(range(65, 71)) + list(range(73, 80)): kick_c += [(at(bar, b), 1. - .05 * (b % 2)) for b in range(4)]
kick_c += [(at(b, x), 1.) for b in (64, 80) for x in (0, .75, 1.25, 1.75, 2.5)] + [(at(71), 1.), (at(72), 1.)]
for bar in range(5, 12): t = 'A#1' if bar in (8,) else 'G1' if bar in (7, 11) else 'A1'; bass_k += [(swing(at(bar, s / 4)), p, d, v) for s, p, d, v in ((0, 'A1', .9, 1.), (6, 'A1', .5, .8), (11, t, .4, .75), (14, 'A1', .4, .8))]
bass_k += [(at(12), 'A1', 1., 1.)]
for bar in range(13, 20):
    r, u, w = (('A1', 'C2', 'G1'), ('A1', 'C2', 'A#1'), ('F2', 'A2', 'E2'), ('E2', 'G2', 'A#1'))[(bar - 13) % 4]
    bass_k += [(swing(at(bar, s / 4)), p, d, v) for s, p, d, v in ((0, r, .7, 1.), (3, r, .3, .6), (6, u, .5, .85), (10, r, .5, .9), (13, w, .35, .75), (15, r, .25, .6))]
bass_k += [(at(b), 'A1', 1.6, 1.) for b in (20, 21, 23, 24)]
for bar in range(25, 40):
    r = ('A1', 'A1', 'F2', 'G2')[(bar - 25) % 4] if bar < 33 else ('A1', 'A1', 'A#1', 'A1')[(bar - 33) % 4]
    bass_k += [(at(bar, b + .5), ('C2' if b == 2 else 'G1') if b >= 2 and bar % 4 == 0 else r, .4, .95 - .1 * (b % 2)) for b in range(4)] + ([(swing(at(bar, 3.75)), r, .22, .6)] if bar % 2 else [])
bass_k += [(at(40), 'A1', .9, 1.)]
ROOT = {57: 'F1', 58: 'G1', 59: 'A1', 60: 'A1', 61: 'F1', 62: 'G1', 63: 'A1', 65: 'D2', 66: 'F1', 67: 'A1', 68: 'E1', 69: 'D2', 70: 'F1', 73: 'A1', 74: 'A1', 75: 'F1', 76: 'G1', 77: 'A1', 78: 'A1', 79: 'F1'}
up = lambda p: p[:-1] + str(int(p[-1]) + 1)
for bar in list(range(57, 64)) + [66, 68, 70]:
    for b in range(4):
        r = ('C2' if b == 2 else 'G1') if bar in (60, 63) and b >= 2 else ROOT[bar]
        for o, v in ((.25, .8), (.5, 1.), (.75, .72)):
            s = b * 4 + int(o * 4); bass_c.append((at(bar, b + o), up(r) if bar > 60 and s in (7, 15) else r, .23, v))     # from 61 the stress of the word jumps an octave
for b in (64, 80): bass_c += [(at(b, x), p, d, 1.) for x, p, d in ((0, 'A1', .5), (.75, 'A1', .4), (1.25, 'C2', .4), (1.75, 'E2', .6), (2.5, 'D2' if b == 64 else 'E1', 1.2))]
speak = [65, 67, 69]                                         # here the bass is the owner's voice
for bar in speak: bass_c += [(at(bar, x), ROOT[bar], d, 1.) for x, d in ((.25, .4), (.75, .4), (1.25, .4), (1.75, .65), (2.5, .7), (3.5, .4))]
for bar in range(73, 80): bass_c += [(at(bar, x), p, d, v) for x, p, d, v in ((.25, ROOT[bar], .45, .9), (.75, ROOT[bar], .7, 1.), (1.5, up(ROOT[bar]), .4, .8), (2.25, ROOT[bar], .45, .9), (2.75, ROOT[bar], .7, 1.), (3.5, 'E2' if bar % 2 == 0 else ROOT[bar], .45, .85))]

# ---------------------------------------------------------------- the kitchen as percussion
washer, clap, tick, sizzle, ts, knock = [], [], [], [], [], []
for bar in range(5, 12): washer.append((at(bar, 2), .95, 'k')); knock += [(swing(at(bar, 3.75)), .4)] if bar % 2 == 0 else []
for bar in list(range(13, 20)) + list(range(25, 40)): washer += [(at(bar, 1), .85, 'k'), (at(bar, 3), .95, 'k')]
for bar in list(range(57, 64)) + list(range(65, 71)): washer += [(at(bar, 1), .92, 'd'), (at(bar, 3), 1., 'd')]; clap += [(at(bar, 1), .8), (at(bar, 3), .9)]
washer += [(at(71, 3), .9, 'd'), (at(64, 2.5), 1., 'd'), (at(80, 2.5), 1., 'd')]; clap += [(at(64, 2.5), 1.), (at(80, 2.5), 1.)]
for bar in range(73, 80): washer += [(swing(at(bar, s / 4)), v, 'd') for s, v in ((3, .9), (6, 1.), (11, .9), (14, 1.))]; clap += [(at(bar, 3), .55)]
for bar in range(5, 12): tick += [(swing(at(bar, s / 4)), .75 if s % 4 else .55, .6) for s in range((2 + bar) % 3, 16, 3)]                         # every three sixteenths: never the same bar twice
for bar in range(13, 20): tick += [(swing(at(bar, i / 4)), v, .55) for i, v in enumerate((.5, 0, .7, .35, .5, 0, .8, .35, .5, 0, .7, .4, .5, 0, .85, .45)) if v]
for bar in range(25, 40): tick += [(swing(at(bar, i / 4)), (.4, .3, .85, .35)[i % 4] * (1.1 if i > 11 else 1), .5) for i in range(16)]
for bar in list(range(57, 64)) + list(range(65, 71)): tick += [(at(bar, i / 4), (.45, .35, .7, .4)[i % 4], (-.7, .7)[i % 2]) for i in range(16)]; sizzle += [(at(bar, b + .5), .8 + .1 * (b % 2), (-.65, .65)[b % 2]) for b in range(4)]
for bar in range(73, 80): tick += [(swing(at(bar, i / 4)), .9 if i % 3 == 0 else .4, (-.75, .75)[(i // 3) % 2]) for i in range(16)]; sizzle += [(at(bar, .5), .9, .6), (at(bar, 2.5), .9, -.6)]
for bar in list(range(9, 12)) + list(range(13, 20)) + list(range(25, 40)) + list(range(57, 64)) + list(range(65, 71)): ts += [(at(bar, b + .5), .8 + .1 * (b == 3), -.6) for b in range(4)] + ([(swing(at(bar, 3.75)), .6, -.6)] if bar > 32 else [])
for bar in range(81, 84): tick += [(swing(at(bar, s / 4)), .6, .6) for s in range((2 + bar) % 3, 16, 3)]
WALL_WORD = [(at(49, .75), .8), (at(49, 1.25), .85), (at(49, 1.75), 1.), (at(49, 2.5), .9)]; INSIDE = [(at(50, b + .0), v) for b, v in ((.75, .8), (1.25, .85), (1.75, 1.), (2.5, .9))]

# ---------------------------------------------------------------- outside
STEPS = [(at(41) + k, .55 + .45 * k / 28, -.6 + 1.1 * k / 28) for k in range(29)] + [(at(51, 2), .8, .1), (at(51, 3), .9, .0)] + [(at(85) + k, .8 * .8 ** k, .15 + .08 * k) for k in range(8)]
if __name__ == '__main__': drum_score(); print('bars', BARS, 'hook', len(hook), 'bass', len(bass_k) + len(bass_c))
