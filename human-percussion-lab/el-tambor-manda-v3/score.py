"""EL TAMBOR MANDA V3: the score. 104 BPM, B Dorian, 76 bars, son clave 3-2 (odd bars are the 3-side).

The title is the rule. Every entrance, stop and change in the band is the answer to a stroke of the drum, so the
score is written as ORDERS: each call names what the drums play and what the band must do. Once, in bars 44-48, the
band refuses. The drum stops playing, lets it run, and shuts it down with one stroke on bar 49.

  python3 score.py OUT_DIR     writes drums-*.json (MEINL HAND DRUM 001 ensembles), rack/*.json (one Signature Rack
                               score per band part), voice.json, gates.json and calls.json
"""
import json, os, sys

BPM, BARS, SEED = 104, 76, 23
BEAT = 60 / BPM


def at(bar, beat=0.0):
    return (bar - 1) * 4 + beat


def sh(cell, by, k=1.0):
    return [[n[0] + by, n[1], n[2], min(1.0, round(n[3] * k, 3)), *n[4:]] for n in cell]


# ------------------------------------------------------------------------------------------------ the drum
# From V1 / the approved seed, stroke for stroke: the tumbao, its variation, the mambo tumbao, the marcha, the ending.
M, SL, E, R, MP, CT = 'mute', 'slap', 'edge', 'edge-ring', 'mute-press', 'center'
TUMBAO = [[0, 0, M, .42], [.5, 0, M, .34], [1, 0, SL, .82], [1.5, 0, M, .36], [2, 0, M, .44], [2.5, 0, M, .35], [3, 0, E, .76], [3.5, 0, E, .72],
          [4, 0, M, .42], [4.5, 0, M, .34], [5, 0, SL, .86], [5.5, 0, M, .36], [6, 0, M, .44], [6.5, 0, M, .35], [7, 0, E, .78], [7.5, 0, E, .74],
          [8, 0, M, .42], [8.5, 0, M, .34], [9, 0, SL, .82], [9.5, 0, M, .36], [10, 0, M, .44], [10.5, 0, M, .35], [11, 0, E, .76], [11.5, 0, E, .72],
          [12, 0, M, .45], [12.5, 0, MP, .55], [13, 0, SL, .9], [13.5, 0, SL, .62], [14, 0, R, .8], [14.5, 0, M, .4], [15, 0, E, .82], [15.5, 0, R, .86]]
TUMBAO_B = [[0, 0, M, .42], [.5, 0, M, .34], [1, 0, SL, .84], [1.5, 0, M, .36], [2, 0, M, .44], [2.5, 0, M, .35], [3, 0, E, .77], [3.5, 0, E, .73],
            [4, 0, M, .42], [4.5, 0, M, .34], [5, 0, M, .4], [5.5, 0, SL, .84], [6, 0, E, .7], [6.5, 0, M, .35], [7, 0, E, .78], [7.5, 0, E, .74],
            [8, 0, M, .42], [8.5, 0, M, .34], [9, 0, SL, .83], [9.5, 0, M, .36], [10, 0, M, .44], [10.5, 0, M, .35], [11, 0, E, .76], [11.5, 0, E, .72],
            [12, 0, M, .45], [12.5, 0, M, .36], [13, 0, SL, .88], [13.5, 0, MP, .58], [14, 0, E, .78], [14.5, 0, SL, .7], [15, 0, E, .82], [15.5, 0, R, .84]]
TUMBAO_MAMBO = [[0, 0, E, .8], [.5, 0, M, .4], [1, 0, SL, .9], [1.5, 0, M, .4], [2, 0, M, .46], [2.5, 0, E, .74], [3, 0, E, .84], [3.5, 0, E, .8],
                [4, 0, M, .44], [4.5, 0, M, .38], [5, 0, SL, .92], [5.5, 0, MP, .6], [6, 0, E, .78], [6.5, 0, M, .4], [7, 0, E, .86], [7.5, 0, R, .86]]
TUMBA_ANSWER = [[3.5, 0, CT, .74], [4, 0, CT, .62], [6, 0, 'body', .45], [7.5, 0, E, .78]]
TUMBA_MARCHA = [[1.5, 0, CT, .66], [3.5, 0, CT, .8], [4, 0, CT, .7], [5.5, 0, E, .6], [6, 0, 'body', .5], [7, 0, CT, .72], [7.5, 0, E, .82]]
ANSWER_1 = [[1, 0, SL, .86], [2, 0, SL, .92, {'flam': 22}], [2.75, 0, M, .45], [3, 0, R, .8]]
ANSWER_2 = [[.5, 0, SL, .7], [1, 0, SL, .88], [1.5, 0, MP, .62], [2, 0, SL, .95], [2.5, 0, E, .7], [3, 0, R, .85], [3.5, 0, SL, .75]]
CONGA_END = [[0, 0, SL, .95], [1.5, 0, SL, .9], [3, 0, R, .92], [5, 0, SL, .95], [6, 0, E, .9], [7, 0, M, .5], [7.5, 0, MP, .6],
             [8, 4, 'roll', .3, {'to': 1.0, 'rate': .125, 'rateTo': .09, 'stroke': 'roll'}], [12, 0, CT, 1.0, {'flam': 22}], [14, 0, 'damp', 0, {'release': .3}]]
TUMBA_END = [[0, 0, CT, .92], [1.5, 0, CT, .86], [3, 0, CT, .9], [5, 0, CT, .92], [6, 0, CT, .86], [8, 0, CT, .6], [10, 0, CT, .75], [11, 0, CT, .85], [11.5, 0, CT, .9],
             [12, 0, CT, 1.0], [14, 0, 'damp', 0, {'release': .3}]]
QUINTO_END = [[0, 0, SL, .95], [1.5, 0, SL, .9], [3, 0, SL, .95], [5, 0, SL, .95], [6, 0, SL, .9], [11, 0, SL, .9, {'flam': 25}], [11.5, 0, SL, .95],
              [12, 0, R, 1.0], [14, 0, 'damp', 0, {'release': .3}]]

tumba, conga, quinto, bombo, clave = [], [], [], [], []
calls = []       # what a video syncs to
hits = []        # beats where a commanding stroke lands (the band flinches under it)
gates = []       # [close beat, open beat, fade ms, kills the room too]
off = []         # stretches where the groove is written out by hand: [from, to)


def order(bar, beats, what, does, v=1.0, damp=None, low=True, groove_off=None):
    """All three drums, plus the same drum an octave down (bombo), speak together. This is the voice that commands."""
    for i, b in enumerate(beats):
        q = at(bar, b)
        quinto.append([q, 0, SL, round(.98 * v, 3), *([{'flam': 20}] if i == 0 and q > 0 else [])])
        conga.append([q, 0, SL if i % 3 != 2 else R, round(.96 * v, 3)])
        tumba.append([q, 0, CT, round(1.0 * v, 3)])
        if low:
            bombo.append([q, 0, CT, round(.98 * v, 3)])
        hits.append([q, v])
    if damp is not None:
        for d in (tumba, conga, quinto, bombo):
            d.append([at(bar, damp), 0, 'damp', 0, {'release': .06}])
    calls.append(dict(bar=bar, beats=list(beats), call=what, band=does))
    if groove_off:
        off.append((at(*groove_off[0]), at(*groove_off[1])))


def cue(bar, beats, who, what, does, strokes):
    """One drum gives a personal order to one player."""
    who.extend([[at(bar, b), 0, a, v, *o] for b, (a, v, *o) in zip(beats, strokes)])
    hits.extend([[at(bar, b), .6] for b in beats])
    calls.append(dict(bar=bar, beats=list(beats), call=what, band=does))


THREE, TWO = (0, 1.5, 3), (1, 2)
# --- 1-4 ORDEN: the drum says the title's rhythm, the band answers, the coro names it
order(1, THREE, 'three strokes: the drum says the title', 'a whisper, "el tambor...", and everybody finishes it: "¡MANDA!" on bar 2', groove_off=((1,), (5,)))
gates += [[at(2, 2.62), at(2, 3.2), 14, True]]
quinto += [[at(2, 3), 0, SL, .6], [at(2, 3.5), 0, MP, .7]]
order(3, THREE, 'the same three strokes', 'the coro sings the title on top of them')
gates += [[at(4, 2.62), at(5, -.1), 14, True]]
quinto += [[at(4, 2.5), 1, 'roll', .35, {'to': .9, 'rate': .125, 'rateTo': .09}], [at(4, 3.5), 0, SL, 1.0, {'flam': 20}]]
calls.append(dict(bar=4, beats=[2.5, 3.5], call='quinto roll and flam', band='the groove starts'))
# --- 5-12 LA MARCHA: the players are called in one at a time
cue(6, (2.5, 3, 3.5), tumba, 'tumba: dum, dum-dum', 'the bass enters on bar 7', [(CT, .8), (CT, .92), (CT, 1.0)])
cue(8, (2, 2.5, 3, 3.5), conga, 'conga: four rising tones', 'the tres machine enters on bar 9', [(SL, .8), (R, .84), (R, .92), (SL, 1.0)])
order(12, TWO, 'two strokes: stop', 'everybody stops dead', damp=2.75, groove_off=((12, 0), (13, 0)))
gates += [[at(12, 2.3), at(12, 3.2), 10, True]]
conga += [[at(12, 0), 0, M, .42], [at(12, .5), 0, M, .34]]
cue(12, (3, 3.5), quinto, 'quinto: flam, slap', 'the coro enters', [(SL, .9, {'flam': 24}), (SL, .8)])
# --- 13-20 TEMA
cue(16, (0, .5), quinto, 'quinto: two slaps', 'the reed enters, answering', [(SL, .95, {'flam': 22}), (SL, .9)])
order(20, TWO, 'two strokes: stop', '"¡man-da!", dead stop', damp=2.75, groove_off=((20, 0), (21, 0)))
conga += [[at(20, 0), 0, M, .42], [at(20, .5), 0, M, .34]]
gates += [[at(20, 2.62), at(21, -.1), 10, True]]
quinto += [[at(20, 3), .5, 'roll', .5, {'to': .95, 'rate': .09, 'rateTo': .07}], [at(20, 3.5), 0, SL, 1.0, {'flam': 20}]]
calls.append(dict(bar=20, beats=[3, 3.5], call='quinto roll and flam: change', band='the harmony turns, the reed takes the song'))
# --- 21-28 CAMBIO: the tumba orders every turn of the harmony
for b in (22, 24, 26):
    cue(b, (3, 3.5), tumba, 'tumba: dum-dum', 'the harmony moves on', [(CT, .84), (CT, .96)])
cue(28, (2, 2.5, 3, 3.5), tumba, 'tumba: four strokes, everyone out', 'the band leaves; the game begins', [(CT, .8), (CT, .88), (CT, .95), (CT, 1.0)])
gates += [[at(28, 3.9), at(30, .7), 40, True]]
# --- 29-36 EL MANDO: orders and answers, no groove underneath
off.append((at(29), at(37)))
order(29, THREE, 'three strokes', '"¡man-da!" on bar 30')
gates += [[at(30, 2.62), at(32, .7), 10, True]]
order(31, (0, .5, 1.5, 3, 3.5), 'five strokes', 'five back on bar 32')
gates += [[at(32, 3.3), at(33, .45), 10, True]]
for b, o in ((33, 0), (33, 2)):
    order(b, (o,), 'one stroke', 'one back, at once')
gates += [[at(33, .85), at(33, 2.45), 8, True], [at(33, 2.85), at(34, .45), 8, True]]
order(34, (0,), 'one stroke', 'one back, at once')
gates += [[at(34, .85), at(34, 2.95), 8, True]]
order(34, (1.5, 1.75, 2), 'three fast strokes', 'three fast back', low=False)
gates += [[at(34, 3.85), at(36, .7), 8, True]]
order(35, THREE, 'three strokes', '"¡man-da!"... and the reed adds two notes nobody asked for')
quinto += [[at(36, 3.5), 0, SL, 1.0, {'flam': 24}]]
hits.append([at(36, 3.5), 1.0])
gates += [[at(36, 3.48), at(37, -.05), 6, True]]
calls.append(dict(bar=36, beats=[3.5], call='one hard slap: a warning', band='the reed shuts up; the mambo starts on bar 37'))
# solo quinto between the answers
quinto += [[at(30, 3), 0, SL, .7], [at(30, 3.25), 0, SL, .6], [at(30, 3.5), 0, R, .8], [at(32, 3.5), 0, SL, .75]]
# --- 37-48 MAMBO, then the mutiny
order(37, (0,), 'downbeat', 'full mambo')
order(44, TWO, 'two strokes: STOP', 'the band does not stop; "¿manda?"', groove_off=((44, 0), (49, 0)))
conga += [[at(44, 0), 0, M, .42], [at(44, .5), 0, M, .34]]
order(45, THREE, 'three strokes: STOP', 'ignored; "nada me para"')
order(46, TWO, 'two strokes: STOP', 'ignored; the crowd mocks it: "¿el tambor manda?"')
quinto += [[at(46, 2.75), 0, SL, .9], [at(46, 3), 0, SL, .95], [at(46, 3.25), 0, SL, .95], [at(46, 3.5), 0, SL, 1.0, {'flam': 24}]]
calls.append(dict(bar=47, beats=[0], call='the drum stops playing and waits', band='runs loose, climbs out of key, "nada me pa..."'))
# --- 49 EL GOLPE
order(49, (0,), 'EL GOLPE: one stroke', 'everything dies mid-word; three beats of silence', damp=2.0)
# el golpe is every hand on the drum at once: the same recorded strokes stacked at several tunings, a few ms apart
golpe = [[at(49) + ms / 1000 / BEAT, 0, a, 1.0, {'tune': tn, 'ring': True}] for ms, a, tn in ((0, SL, 0), (3, SL, -4), (7, SL, 4), (11, SL, -8), (2, R, 0), (5, R, -5), (0, CT, -12), (4, CT, -5), (6, E, 2))]
golpe.append([at(49, 2), 0, 'damp', 0, {'release': .06}])
gates += [[at(49, 0), at(50, 3.2), 3, True]]
off.append((at(49), at(53)))
clave += [[at(50, 1), 0, 'body', .8], [at(50, 2), 0, 'body', .8], [at(51, 0), 0, 'body', .8], [at(51, 1.5), 0, 'body', .8], [at(51, 3), 0, 'body', .8], [at(52, 1), 0, 'body', .85], [at(52, 2), 0, 'body', .85]]
calls.append(dict(bar=50, beats=[1, 2], call='two soft knocks on the shell', band='a whisper, alone, admits it: "el tambor manda"'))
tumba += [[at(52, .5), 0, CT, .5], [at(52, 1.5), 0, CT, .55]]
quinto += [[at(52, 2), 1.5, 'roll', .3, {'to': 1.0, 'rate': .125, 'rateTo': .0625}]]
order(52, (3.5,), 'roll into one stroke', 'the whole band comes back on bar 53')
# --- 53-60 EL TAMBOR MANDA: from here the drum's own low octave joins the groove. The floor belongs to the drum
order(53, (0,), 'downbeat', 'full coro')
order(54, TWO, 'two strokes', '"¡man-da!"', low=False)
cue(56, (0, .5), quinto, 'quinto: two slaps', 'the reed answers, politely', [(SL, .95, {'flam': 22}), (SL, .9)])
order(60, TWO, 'two strokes: stop', '"¡man-da!", dead stop', damp=2.75, groove_off=((60, 0), (61, 0)))
conga += [[at(60, 0), 0, M, .42], [at(60, .5), 0, M, .34]]
gates += [[at(60, 2.62), at(61, -.1), 10, True]]
quinto += [[at(60, 3), .5, 'roll', .5, {'to': .95, 'rate': .09, 'rateTo': .07}], [at(60, 3.5), 0, SL, 1.0, {'flam': 20}]]
calls.append(dict(bar=60, beats=[3, 3.5], call='quinto roll and flam: more', band='coro and mambo at the same time'))
# --- 61-68 CANDELA: everything the drum has called tonight, at once
order(61, (0,), 'downbeat', 'coro and mambo together')
cue(64, (3, 3.25, 3.5), quinto, 'quinto: three slaps', 'the title again, higher', [(SL, .85), (SL, .9), (SL, 1.0)])
order(68, TWO, 'two strokes: stop', 'dead stop', damp=2.75, groove_off=((68, 0), (77, 0)))
conga += [[at(68, 0), 0, M, .42], [at(68, .5), 0, M, .34]]
gates += [[at(68, 2.62), at(70, .7), 10, True]]
order(69, THREE, 'three strokes', '"¡man-da!" on bar 70')
gates += [[at(70, 2.62), at(71, -.05), 10, True]]
quinto += [[at(70, 3), 0, SL, .7], [at(70, 3.25), 0, SL, .7], [at(70, 3.5), 0, SL, .9]]
# --- 71-74 the seed's ending: clave break in unison, conga roll, flammed last stroke, the palm
conga += sh(CONGA_END, at(71)); tumba += sh(TUMBA_END, at(71)); quinto += sh(QUINTO_END, at(71))
for b in (0, 1.5, 3, 5, 6, 12):
    bombo.append([at(71, b), 0, CT, .95]); hits.append([at(71, b), 1.0])
bombo.append([at(74, 2), 0, 'damp', 0, {'release': .06}])
calls += [dict(bar=71, beats=[0, 1.5, 3], call='the clave break', band='in unison with the drum'), dict(bar=72, beats=[1, 2], call='the clave break, 2-side', band='in unison, then out'),
          dict(bar=73, beats=[0], call='conga roll', band='holds its breath; one voice sings "el tambor man-"'), dict(bar=74, beats=[0], call='the last stroke', band='"-DA": everybody, one chord'), dict(bar=74, beats=[2], call='the palm', band='everybody stops')]
gates += [[at(72, 2.62), at(74, -.05), 10, 'voz'], [at(74, 2), at(75, .8), 60, True], [at(75, 2), at(76, 4), 4, 'susurro']]
order(75, (2,), 'one slap', 'cuts off the reed, which had to try once more; the whisper has the last word: "manda"', low=False)

# the groove, everywhere it is not written out
def groove(cell, bars_, start, k=1.0):
    return sh(cell[:], at(start), k)
g_conga = sh(TUMBAO, at(5)) + sh(TUMBAO, at(9)) + sh(TUMBAO_B, at(13)) + sh(TUMBAO, at(17)) + sh(TUMBAO_B, at(21)) + sh(TUMBAO, at(25))
for b in range(37, 45, 2): g_conga += sh(TUMBAO_MAMBO, at(b))
for b in range(53, 69, 2): g_conga += sh(TUMBAO_MAMBO, at(b), 1.02)
g_tumba = []
for b in range(5, 28, 2): g_tumba += sh(TUMBA_ANSWER, at(b))
for b in list(range(37, 45, 2)) + list(range(53, 69, 2)): g_tumba += sh(TUMBA_MARCHA, at(b))
g_quinto = sh(ANSWER_1, at(10), .85) + [[at(11, 2.5), 0, MP, .7], [at(11, 3), 0, R, .75]]
g_quinto += sh(ANSWER_1, at(14)) + sh(ANSWER_2, at(18)) + [[at(16, 3.5), 0, SL, .7]]
for b in (22, 24, 26): g_quinto += [[at(b, .5), 0, SL, .72], [at(b, 2.5), 0, R, .7]]
g_quinto += [[at(28, .5), 0, SL, .8], [at(28, 1), 0, SL, .85]]
for b in range(37, 44, 2):
    g_quinto += [[at(b, 1.5), 0, SL, .88], [at(b, 3), 0, R, .85], [at(b + 1, 1), 0, SL, .9], [at(b + 1, 2), 0, SL, .92, {'flam': 18}]]
    if b % 4 == 3: g_quinto += [[at(b + 1, 2.5), 1, 'roll', .35, {'to': .9, 'rate': .1, 'rateTo': .07}], [at(b + 1, 3.5), 0, SL, .95]]
g_quinto += sh(ANSWER_2, at(58), 1.05) + [[at(55, 1.5), 0, SL, .8], [at(57, 1.5), 0, SL, .85], [at(57, 3), 0, R, .85], [at(59, 1.5), 0, SL, .85], [at(59, 3), 0, R, .9]]
for b in (61, 63, 65, 67):
    g_quinto += [[at(b, 1.5), 0, SL, .9], [at(b, 2.5), 0, SL, .75], [at(b, 3), 0, R, .9], [at(b + 1, .5), 0, SL, .8], [at(b + 1, 1), 0, SL, .92], [at(b + 1, 2), 0, SL, .95, {'flam': 18}], [at(b + 1, 2.75), 0, SL, .7]]
g_bombo = [[at(b, o), 0, CT, v] for b in (*range(53, 60), *range(61, 68)) for o, v in ((0, .86), (1.5, .74), (3, .8))]
CLAVE = [0, 1.5, 3, 5, 6]
g_clave = [[at(b, c), 0, 'body', .92] for b in (*range(5, 28, 2), *range(37, 44, 2), *range(53, 68, 2)) for c in CLAVE]


def merge(hand, auto, tol=.2):
    """An order replaces whatever the same hand would have played there, and calls stand in the clear."""
    keep = [n for n in auto if not any(a <= n[0] < b for a, b in off) and not any(abs(n[0] - h[0]) < tol for h in hand if h[2] != 'damp')]
    return sorted(hand + keep, key=lambda n: n[0])


def thin(auto, spans):
    return [n for n in auto if not any(a <= n[0] < b for a, b in spans)]


# while one drum gives a personal order, the others leave the space
g_conga = thin(g_conga, [(at(6, 2.5), at(7)), (at(28, 2), at(29))] + [(at(b, 3), at(b, 4)) for b in (22, 24, 26)])
g_tumba = thin(g_tumba, [(at(8, 1.5), at(9)), (at(12, 2.4), at(13))])
drums = dict(
    schema='daemonv12.meinl-hand-drum-001.ensemble/1', title='EL TAMBOR MANDA V3: the drum',
    description="The owner's one MEINL hand drum as tumba (-3), conga, quinto (+3), bombo (the same drum an octave down: only for orders, until el golpe) and clave (knocks on its shell, +5).",
    bpm=BPM, key='B minor', seed=SEED, bars=BARS, render={'tail': 'auto'},
    drums=[dict(id='tumba', tune=-3, pan=0, level=-9, humanize=dict(timingMs=5, velocity=.03), notes=merge(tumba, g_tumba)),
           dict(id='conga', pan=0, level=-9, humanize=dict(timingMs=5, velocity=.035), notes=merge(conga, g_conga)),
           dict(id='quinto', tune=3, pan=0, level=-9, humanize=dict(timingMs=6, velocity=.04), notes=merge(quinto, g_quinto)),
           dict(id='bombo', tune=-12, pan=0, level=-9, notes=merge(bombo, g_bombo)),
           dict(id='golpe', pan=0, level=-14, damping='open', notes=golpe),
           dict(id='clave', tune=5, pan=0, level=-2, damping='tight', humanize=dict(timingMs=3, velocity=.04), notes=merge(clave, g_clave))])

# ------------------------------------------------------------------------------------------------ the band
bass, tine, bar, reed = [], [], [], []
def N(part, bar_, beat, d, p, v, **o):
    part.append([at(bar_, beat), d, p, round(min(1, v), 3), *([o] if o else [])])

A = 'articulation'
def bass_vamp(b, v=.85, first=False):
    """V1's bass tumbao: anticipations on 2-and and 4; on the E9 bar the G#-A-B run answers the tumba."""
    if b % 2:
        if first: N(bass, b, 0, 1.2, 'B1', v, **{A: 'accent', 'scoop': 2})
        N(bass, b, 1.5, 1.35, 'F#2', v * .92); N(bass, b, 3, 1.85, 'E2', v, **{A: 'accent'})
    else:
        N(bass, b, 1.5, .8, 'B1', v * .9); N(bass, b, 2.5, .22, 'G#2', v * .8, **{A: 'staccato'}); N(bass, b, 2.75, .25, 'A2', v * .85, **{A: 'legato', 'slide': .1})
        N(bass, b, 3, 1.85, 'B2', v, **{A: 'accent'})
def hit(b, beat, d=.5, v=1.0, top=False):
    N(bass, b, beat, d, 'B1', v, **{A: 'accent', 'scoop': 3}); N(bar, b, beat, d, 'B3', v * .9, **{A: 'hard'}); N(bar, b, beat, d, 'F#4', v * .9, **{A: 'hard'})
    N(tine, b, beat, d, 'D5', v * .8, **{A: 'buzz'}); N(tine, b, beat, d, 'F#5', v * .75, **{A: 'buzz'})
    N(reed, b, beat, d, 'F#5' if top else 'D5', v, **{A: 'accent'})
def manda(b, top=False):
    hit(b, 1, .5, .95, top); hit(b, 2, .55, 1.0, top)

# 1-4
manda(2); manda(4, True)
# 7-12 bass alone, then the tres machine: V1's guajeo on a buzzing steel tine, its low octave on a damped bar
for b in range(7, 12): bass_vamp(b, .86, b == 7)
GUA = [(0.5, .4, 'F#4', .5, 0), (1, .4, 'A4', .82, 1), (1.5, .4, 'F#4', .5, 0), (2.5, .4, 'B4', .84, 1), (3, .4, 'F#4', .55, 0), (3.5, .9, 'D5', .95, 1),
       (4.5, .4, 'F#4', .5, 0), (5, .4, 'B4', .84, 1), (5.5, .4, 'F#4', .5, 0), (6, .4, 'G#4', .84, 1), (6.5, .4, 'F#4', .5, 0), (7.5, .9, 'B4', .95, 1)]
def low(p): return p[:-1] + str(int(p[-1]) - 1)
def guajeo(b, cells=GUA, frm=0, to=8, k=1.0):
    for o, d, p, v, acc in cells:
        if frm <= o < to:
            N(tine, b, o, d, p, v * k)
            if acc: N(bar, b, o, d, low(p), v * k * .9, **{A: 'muted'})
guajeo(9); guajeo(11, to=4)
N(bass, 12, 1, .4, 'B1', .95, **{A: 'accent'}); N(bass, 12, 2, .3, 'B1', 1.0, **{A: 'accent'})
for x in (1, 2): N(tine, 12, x, .3, 'D5', .8); N(bar, 12, x, .3, 'B3', .9, **{A: 'hard'})
# 13-20 tema: thinner guajeo so the coro owns the 3-side
for b in range(13, 20): bass_vamp(b, .86, b == 13)
for b in (13, 15, 17): guajeo(b, frm=3.5)
guajeo(19, to=0)
def rn(b, notes, **k):
    for o, d, p, v, *a in notes: N(reed, b, o, d, p, v, **(a[0] if a else {}))
rn(16, [(1, .45, 'E5', .85, {A: 'scoop', 'bend': 3}), (1.5, .45, 'D5', .8), (2, 1.3, 'B4', .9, {A: 'growl'})])
rn(18, [(3, .5, 'F#4', .6), (3.5, .45, 'A4', .7)])
for o, p in ((0, 'F#4'), (.5, 'G#4'), (1, 'A4'), (1.5, 'B4'), (2.5, 'C#5'), (3, 'D5')): N(tine, 19, o, .45, p, .8); N(bar, 19, o, .4, low(p), .75, **{A: 'muted'})
manda(20, True)
# 21-28 cambio: the circle of V1's coro. The reed sings the odd bars, the coro answers man-da on the even ones
CIRC = {21: ('E2', 'B1', ['E4', 'G4', 'B4', 'D5']), 22: ('A1', 'E2', ['E4', 'G4', 'A4', 'C#5']), 23: ('D2', 'A1', ['F#4', 'A4', 'C#5', 'D5']), 24: ('G1', 'D2', ['F#4', 'G4', 'B4', 'D5']),
        25: ('C#2', 'G1', ['E4', 'G4', 'B4', 'C#5']), 26: ('F#1', 'C#2', ['E4', 'F#4', 'A#4', 'C#5']), 27: ('B1', 'F#2', ['F#4', 'A4', 'B4', 'D5']), 28: ('E2', 'B1', ['E4', 'G#4', 'B4', 'D5'])}
for b, (root, fifth, ch) in CIRC.items():
    if b == 21: N(bass, b, 0, 1.2, root, .92, **{A: 'accent', 'scoop': 2})
    N(bass, b, 1.5, 1.35, fifth, .82)
    if b < 28: N(bass, b, 3, 1.85, CIRC[b + 1][0], .9, **{A: 'accent'})
    pat = [(0, 3), (.5, 1), (1.5, 2), (2, 0), (3, 3), (3.5, 1)] if b % 2 else [(.5, 3), (1, 1), (2, 2), (2.5, 0), (3.5, 3)]
    for o, i in pat:
        if b == 28 and o >= 2: continue
        N(tine, b, o, .4, ch[i], .72 if i == 3 else .52)
        if i == 3: N(bar, b, o, .4, low(ch[i]), .7, **{A: 'muted'})
rn(21, [(0, .9, 'B4', .85, {A: 'scoop', 'bend': 2}), (1, .45, 'A4', .75), (1.5, 1.35, 'G4', .85), (3, .9, 'F#4', .75)])
rn(23, [(0, .9, 'A4', .85), (1, .45, 'G4', .75), (1.5, 1.35, 'F#4', .85), (3, .9, 'E4', .75)])
rn(25, [(0, .9, 'G4', .9, {A: 'scoop', 'bend': 2}), (1, .45, 'F#4', .8), (1.5, 1.35, 'E4', .88), (3, .9, 'B3', .8)])
rn(27, [(0, .9, 'F#4', .92, {A: 'accent'}), (1, .45, 'E4', .85), (1.5, 1.35, 'D4', .92, {A: 'growl'}), (3, .9, 'C#4', .85)])
rn(28, [(1, .45, 'D4', .85), (2, 1.4, 'B3', .9, {A: 'fall', 'fall': 7})])
# 29-36 el mando
manda(30)
for o, t in ((1, 0), (1.5, 0), (2, 0), (2.5, 1), (3, 1)): hit(32, o, .28, .95, bool(t))
for b, o in ((33, .5), (33, 2.5), (34, .5)): hit(b, o, .3, .95, b == 34)
for o in (3, 3.25, 3.5): hit(34, o, .2, .95)
manda(36)
rn(36, [(2.75, .2, 'E5', .8), (3, .45, 'F#5', .95, {A: 'growl'})])      # the first cheek
# 37-48 mambo: V1's block riff, on the reed and the tines, over Bm A G F#; the bass gets hotter
BLOCK = [(0, 0, .5, 'F#4'), (0, 1.5, .9, 'F#4'), (0, 3, .8, 'E4'), (1, 1, .5, 'E4'), (1, 2, .9, 'F#4'), (1, 3.5, .9, 'D4'), (2, 1.5, .9, 'D4'), (2, 3, .8, 'C#4'), (3, 1, .5, 'A#3'), (3, 2, .9, 'C#4'), (3, 3.5, .45, 'F#4')]
def up(p, n):
    names = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B']; m = names.index(p[:-1]) + 12 * int(p[-1]) + n
    return names[m % 12] + str(m // 12)
MROOT = ['B1', 'A1', 'G1', 'F#1']; MFIF = ['F#2', 'E2', 'D2', 'C#2']
def mambo(b0, n=4, k=1.0, octv=0, **o):
    for br, bt, d, p in BLOCK:
        if br >= n: continue
        N(reed, b0 + br, bt, d, up(p, 12 * octv), .92 * k, **(o or {A: 'accent' if bt in (0, 1) else 'tongued'}))
        N(tine, b0 + br, bt, d, up(p, 12), .85 * k, **{A: 'buzz'}); N(bar, b0 + br, bt, d, p, .85 * k, **{A: 'hard'})
    for i in range(n):
        if i == 0: N(bass, b0, 0, 1.2, 'B1', .98, **{A: 'accent', 'scoop': 2})
        N(bass, b0 + i, 1.5, 1.35, MFIF[i], .88 * k)
        N(bass, b0 + i, 3, 1.85 if i < 3 or b0 + n < 47 else .9, MROOT[(i + 1) % 4], .95 * k, **{A: 'accent'})
mambo(37); mambo(41, k=1.04)
mambo(45, 2, 1.08, 1, **{A: 'growl'})
# 47-48: the drum has gone quiet. The band jumps a semitone, out of the drum's key, and climbs
for i in range(8): N(bass, 47, i / 2, .45, 'C2' if i % 4 else 'C3', .95, **{A: 'accent' if i % 2 == 0 else 'normal'})
for i, p in enumerate(['C2', 'C#2', 'D2', 'D#2', 'E2', 'F2', 'F#2', 'G2']): N(bass, 48, i / 2, .5, p, .98, **{A: 'accent', 'slide': .2})
for i in range(43): N(tine, 45, i * .375, .3, ['F#5', 'D5', 'B4', 'A5', 'E5'][i % 5] if i < 22 else up(['G5', 'D#5', 'C5', 'A#5', 'F5'][i % 5], (i - 22) // 5), .6 + .008 * i, **{A: 'buzz'})
for i in range(16): N(bar, 47, i * .5, .3, up('C4', i // 2), .8, **{A: 'hard'})
rn(47, [(0, .45, 'G5', .95, {A: 'growl'}), (.5, .45, 'G5', .95, {A: 'growl'}), (1.5, .9, 'F5', .95, {A: 'growl'}), (2.5, 1.4, 'G5', 1.0, {A: 'flutter'})])
rn(48, [(0, .95, 'G#5', 1.0, {A: 'flutter'}), (1, .95, 'A5', 1.0, {A: 'growl'}), (2, 1.98, 'B5', 1.0, {A: 'overblow'})])
# 53-60: full coro. The band is back, and behaves
for b in range(53, 60): bass_vamp(b, .92, b == 53)
guajeo(53, frm=0, k=1.05); manda(54); guajeo(55, k=1.05); guajeo(57, k=1.05)
rn(56, [(1, .45, 'E5', .9, {A: 'scoop', 'bend': 3}), (1.5, .45, 'D5', .85), (2, 1.3, 'B4', .92, {A: 'growl'})])
for b, ps in ((53, ['D5', 'C#5', 'B4', 'A4']), (57, ['F#5', 'E5', 'D5', 'C#5'])): rn(b, [(0, .9, ps[0], .85), (1, .45, ps[1], .78), (1.5, 1.35, ps[2], .85), (3, .9, ps[3], .8)])
for o, p in ((0, 'F#4'), (.5, 'G#4'), (1, 'A4'), (1.5, 'B4'), (2.5, 'C#5'), (3, 'D5')): N(tine, 59, o, .45, p, .88); N(bar, 59, o, .4, low(p), .8, **{A: 'muted'}); N(reed, 59, o, .42, p, .85)
manda(60, True)
mambo(61, k=1.06); mambo(65, 3, 1.08)
manda(68, True); manda(70)
# 71-74: the clave break with the drum, one chord on the last stroke
for b, o in ((71, 0), (71, 1.5), (71, 3), (72, 1), (72, 2)): hit(b, o, .45, .98, b == 72)
hit(74, 0, 1.9, 1.0)
rn(75, [(1, .5, 'D5', .5, {A: 'scoop', 'bend': 4}), (1.5, .6, 'F#5', .62)])

def dedupe(ns):
    """No part strikes the same pitch twice at once, and the reed plays one note at a time."""
    seen, out = set(), []
    for n in sorted(ns, key=lambda n: (n[0], -n[3])):
        k = (round(n[0], 3), n[2])
        if k not in seen: seen.add(k); out.append(n)
    return out
def mono(ns):
    ns = sorted(dedupe(ns), key=lambda n: n[0]); out = []
    for i, n in enumerate(ns):
        if out and n[0] - out[-1][0] < .02: continue
        if out: out[-1][1] = min(out[-1][1], round(n[0] - out[-1][0], 4))
        out.append([*n])
    return out
bass, reed = mono(bass), mono(reed); tine, bar = dedupe(tine), dedupe(bar)

HEAT_BASS = [[0, .35], [at(7), .18], [at(12), .24], [at(21), .3], [at(29), .42], [at(37), .45], [at(44), .62], [at(47), .9], [at(49), .95], [at(50), .3], [at(61), .45], [at(68), .5], [at(76), .4]]
HEAT_REED = [[0, .72], [at(16), .5], [at(21), .42], [at(28), .55], [at(30), .7], [at(37), .68], [at(44), .85], [at(47), 1.0], [at(50), .5], [at(56), .6], [at(61), .75], [at(74, 2), .75], [at(75), .4], [at(76), .4]]
HEAT_TINE = [[0, .6], [at(9), .45], [at(21), .5], [at(37), .6], [at(45), .95], [at(49), 1], [at(50), .5], [at(61), .65], [at(76), .6]]
def rack(pid, inst, notes, macro, seed, **k):
    return dict(schema='daemonv12.signature-rack.score/1', title=f'EL TAMBOR MANDA V3: {pid}', bpm=BPM, key='B minor', timeSignature='4/4', swing=.5, seed=seed, tailSeconds=4, masterGainDb=0,
                sections=[dict(id='record', bars=BARS)], parts=[dict(id=pid, instrument=inst, gainDb=-3, pan=0, room=0, macro=macro, expression=.85, notes=notes, **k)])
RACK = dict(
    bass=rack('bass', 'living-bass', bass, HEAT_BASS, 11, humanize=dict(timingMs=4, velocity=.05, seed=5)),
    tine=rack('tine', 'mechanical-orchestra/tine', tine, HEAT_TINE, 12, humanize=dict(timingMs=6, velocity=.08, seed=6)),
    bar=rack('bar', 'mechanical-orchestra/bar', bar, .15, 13, humanize=dict(timingMs=5, velocity=.08, seed=7)),
    reed=rack('reed', 'breath-reed', reed, HEAT_REED, 14, humanize=dict(timingMs=6, velocity=.05, seed=8)))

# ------------------------------------------------------------------------------------------------ the voice
MO = [0, 1, 1.5, 3]; MD = [.97, .47, 1.42, .92]; SYL = ['tam', 'bor', 'man', 'da']
voice = []
def coro(b, ps, layers, el=True, syl=SYL, on=MO, du=MD, g=0, **k):
    n = [[o, o + d, s, p] for o, d, s, p in zip(on, du, syl, ps)]
    if el: n = [[k.pop('elOn', -.5), k.pop('elOff', -.05), 'el', ps[0]]] + n
    voice.append(dict(kind='coro', beat=at(b), notes=n, layers=layers, gain=g, **k))
def shout(b, ch=(('D4', 'B3'), ('B3', 'F#3'), ('F#4', 'D4')), layers='shout', g=0, on=(1, 2), **k):
    for a, c in ch: voice.append(dict(kind='coro', beat=at(b), notes=[[on[0], on[0] + .8, 'man', a], [on[1], on[1] + .5, 'da', c]], layers=layers, gain=g, **k))
def susurro(b, syls, g=0): voice.append(dict(kind='whisper', beat=at(b), notes=[list(x) for x in syls], gain=g))
# H0 is where he sings the title: V1's melody a fifth lower, a semitone from the pitch he recorded. H1 is V1's own pitch.
H0, H1, H2, H3 = ['E3', 'D3', 'C#3', 'B2'], ['B3', 'A3', 'G#3', 'F#3'], ['D4', 'C#4', 'B3', 'A3'], ['F#4', 'E4', 'D4', 'C#4']
G0 = ['G3', 'F#3', 'E3', 'D3']
CLIMB = dict(syl=['tam', 'bor', 'man', 'da', 'man', 'da'], on=[0, .5, 1, 1.5, 2.5, 3], du=[.47, .47, .47, .9, .47, .9])
# 1-4: a whisper starts the sentence, the shout ends it
susurro(1, [(3.12, 'el', .2), (3.5, 'tam', .28), (4, 'bor', .3)]); shout(2)
coro(3, H0, 'lead', take='t6', g=1); shout(4)
# 13-20: he sings it alone, then a third higher, then the crowd arrives on V1's pitch, a fifth above him
coro(13, H0, 'lead', take='t11'); coro(15, G0, 'lead', take='t5')
coro(17, H0, 'lead', take='t10'); coro(17, H1, 'men', g=-2)
coro(19, ['F#3', 'G#3', 'A3', 'B3', 'C#4', 'D4'], 'men', **CLIMB)
shout(20, (('E4', 'B3'), ('B3', 'F#3'), ('G#3', 'D4')))
for b, (x, y) in {22: (('G3', 'E3'), ('C#4', 'A3')), 24: (('F#3', 'D3'), ('B3', 'G3')), 26: (('E3', 'C#3'), ('A#3', 'F#3'))}.items():
    for ps, lay in ((x, 'men'), (y, 'high')): coro(b, ps, lay, el=False, syl=['man', 'da'], on=[1, 2], du=[.9, 1.7], g=-2)
shout(30)
for ps in (('B3', 'B3', 'B3', 'D4', 'B3'), ('F#3', 'F#3', 'F#3', 'A3', 'F#3')): coro(32, ps, 'shout', el=False, syl=['tam', 'bor', 'man', 'man', 'da'], on=[1, 1.5, 2, 2.5, 3], du=[.4, .4, .4, .4, .28])
for b, o in ((33, .5), (33, 2.5), (34, .5)):
    for p in ('B3', 'F#3'): coro(b, [p], 'shout', el=False, syl=['da'], on=[o], du=[.32])
shout(36)
AN, FN = (('C#4', 'A3'), ('A3', 'E3')), (('C#4', 'A#3'), ('A#3', 'F#3'))
for b in (38, 40, 42): shout(b, AN if b % 4 == 2 else FN, g=-1)
voice += [dict(kind='uh', beat=at(b, 3.5), take=i, gain=0) for b, i in ((36, 1), (39, 3), (43, 0), (64, 1))]
# the mutiny: they throw the title back at the drum as a question, then "Nada me para". na-da-me-pa-ra lands on 0, .25, .75, 1, 1.5; the last one never gets to -ra
shout(44, (('A3', 'A3'), ('D4', 'D4')), on=(2.5, 3.25), ask=6)
coro(46, ['E3', 'E3', 'F#3', 'G3'], 'mock', on=[0, .75, 1.25, 2], du=[.7, .45, .7, .6], ask=6, g=5)
voice += [dict(kind='nada', beat=at(45, 1.6), take=1, semis=0, gain=0), dict(kind='nada', beat=at(47, 0), take=1, semis=1, gain=1),
          dict(kind='nada', beat=at(47, 2), take=2, semis=2, gain=1), dict(kind='nada', beat=at(48, 0), take=1, semis=3, gain=2), dict(kind='nada', beat=at(48, 2.55), take=1, semis=5, gain=3)]
# the hush: his whisper, on the knocks. Then his long "da", backwards, breathes in while the drum rolls
susurro(51, [(-.5, 'el', .3), (0, 'tam', .5), (1, 'bor', .3), (1.5, 'man', .6), (3, 'da', .4)])
voice.append(dict(kind='swell', beat=at(53), pitches=['B2', 'F#3', 'B3'], gain=0))
coro(53, H0, 'lead', take='t6', g=1); coro(53, H1, 'men'); coro(53, H2, 'high', g=-4); shout(54)
coro(55, G0, 'lead', take='t5', g=1); coro(55, H2, 'men'); coro(55, H3, 'high', g=-4)
coro(57, H0, 'lead', take='t11', g=1); coro(57, H1, 'men'); coro(57, H2, 'high', g=-3); coro(57, H3, 'high', g=-5)
coro(59, ['F#3', 'G#3', 'A3', 'B3', 'C#4', 'D4'], 'men', **CLIMB); coro(59, ['A3', 'B3', 'C#4', 'D4', 'E4', 'F#4'], 'high', g=-3, **CLIMB)
shout(60, (('E4', 'B3'), ('B3', 'F#3'), ('G#3', 'D4')))
# 61-68: the title on Bm, "¡manda!" on A, the title a step down on G, "¡manda!" on F#, over the mambo riff
for b in (61, 65):
    coro(b, H0, 'lead', take='t6' if b == 61 else 't10', g=1); coro(b, ['B3', 'A3', 'F#3', 'F#3'], 'men'); coro(b, H2, 'high', g=-3)
    if b == 65: coro(b, H3, 'high', g=-4)
    shout(b + 1, AN, g=1)
coro(63, ['D3', 'C#3', 'B2', 'B2'], 'lead', take='t11', g=1); coro(63, H2, 'men'); coro(63, H3, 'high', g=-4); shout(64, FN, g=1)
coro(67, ['G3', 'A3', 'B3', 'C#4', 'D4', 'E4'], 'men', **CLIMB); coro(67, ['B3', 'C#4', 'D4', 'E4', 'F#4', 'F#4'], 'high', g=-2, **CLIMB)
shout(68, (('F#4', 'D4'), ('D4', 'B3'), ('B3', 'F#3'))); shout(70)
# the clave break in unison; then one voice over the roll, and its last syllable is the drum's last stroke
for ps, lay in ((['B3', 'A3', 'F#3'], 'men'), (['D4', 'C#4', 'A3'], 'high'), (['E3', 'D3', 'B2'], 'men')): coro(71, ps, lay, syl=['tam', 'man', 'da'], on=[0, 1.5, 3], du=[.6, .6, .6])
shout(72)
coro(73, H0, 'lead', on=[0, 1, 2, 4], du=[.95, .9, 1.95, 1.9], take='t9', g=2)
voice.append(dict(kind='chord', beat=at(74), beats=2.2, pitches=['B2', 'F#3', 'B3', 'D4', 'F#4'], gain=1))
susurro(75, [(3, 'man', .5), (3.75, 'da', .4)])
# the whisper is also the shaker: the title in V1's rhythm, and its t's in between
for b in (*range(9, 12), *range(37, 44), *range(61, 68)):
    susurro(b, [(0, 'tam', .17), (1, 'bor', .15), (1.5, 'man', .2), (3, 'da', .16), (3.5, 'el', .14), *((o, 't', .05) for o in (.5, .75, 2, 2.5, 2.75))], g=-9)
# his hummed bass doubles the machine, an octave apart from nobody: same notes, a person inside them
hum_bass = [[n[0], n[1], n[2], n[3]] for n in bass if at(7) <= n[0] < at(12) or at(13) <= n[0] < at(20) or at(21) <= n[0] < at(28, 3) or at(53) <= n[0] < at(60) or at(61) <= n[0] < at(68)]
# his mouth percussion rides the mambo and the last coro
mouth = [[at(b, o), 'ts' if o % 1 else 'tk', .9 if o % 1 else .55] for b in (*range(37, 44), *range(53, 60), *range(61, 68)) for o in (0, .5, 1, 1.5, 2, 2.5, 2.75, 3, 3.5)]


def main(out):
    os.makedirs(os.path.join(out, 'rack'), exist_ok=True)
    def dump(name, x):
        with open(os.path.join(out, name), 'w') as f: json.dump(x, f, indent=1, ensure_ascii=False); f.write('\n')
    # two projects, because 76 bars of retuned strokes exceed the engine's budget for one. Every drum keeps its own seed and stem
    for k, ids in dict(hands=('tumba', 'conga', 'quinto'), low=('bombo', 'golpe', 'clave')).items(): dump(f'drums-{k}.json', {**drums, 'drums': [x for x in drums['drums'] if x['id'] in ids]})
    for k, v in RACK.items(): dump(f'rack/{k}.json', v)
    dump('voice.json', dict(events=voice, humBass=hum_bass, mouth=mouth))
    dump('gates.json', dict(bpm=BPM, bars=BARS, gates=sorted(gates), hits=sorted(hits)))
    t = lambda c, b: round(at(c['bar'], b) * BEAT, 3)
    dump('calls.json', [dict(**c, seconds=[t(c, b) for b in c['beats']]) for c in sorted(calls, key=lambda c: (c['bar'], c['beats'][0]))])
    print(f"{BARS} bars, {BARS * 4 * BEAT:.1f} s, {len(calls)} calls; notes: " + ', '.join(f'{k} {len(v)}' for k, v in dict(bass=bass, tine=tine, bar=bar, reed=reed).items()))


if __name__ == '__main__':
    main(sys.argv[1])
