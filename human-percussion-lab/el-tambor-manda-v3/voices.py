"""Render every voice part of the score as dry stereo stems. The title is the owner's real performance (take.py); "nada me
para", the hummed bass, "uh" and the mouth percussion come from his other recordings, with V2's voice.py.
usage: MATARUIDO_HUMAN_SOURCES=DIR python3 voices.py OUT_DIR   (reads OUT_DIR/score/voice.json, writes OUT_DIR/voice/*.wav)"""
import json, os, sys
from multiprocessing import Pool
import numpy as np
import soundfile as sf
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '../el-tambor-manda-v2'))
from voice import SR, midi, speak, hold, source, MM, OO
from take import TAKES, S5, phrase, syllable, whisper, bounds

BEAT = 60 / 104
FRAMES = int((76 * 4 * BEAT + 2.0) * SR)
# A crowd of one man: every voice is another take. (take, octave, formant, cents, ms late, pan, dB)
LAYERS = {
    'lead': [(None, 0, 1.0, 0, 0, 0, 0), ('t1', 0, 1.0, 5, 9, -.45, -13), ('t4', 0, 1.0, -5, 13, .45, -13)],
    'men': [('t10', 0, 1.0, 0, 3, -.5, 0), ('t11', 0, 1.04, 6, 11, .5, 0), ('t5', 0, .97, -7, 17, -.2, -3), ('t1', 0, 1.06, 9, 22, .25, -3), ('t4', -12, 1.0, 3, 7, -.75, -4), ('t2', -12, .97, -5, 14, .75, -4)],
    'high': [('t6', 0, 1.02, 4, 6, -.7, 0), ('t11', 0, 1.07, -6, 15, .7, 0)],
    'shout': [('s1', 0, 1.0, 0, 0, -.35, 0), ('s2', 0, 1.04, 7, 6, .35, 0), ('s3', 0, .97, -8, 11, 0, -2)],
    'mock': [('t6', 0, 1.0, 0, 0, 0, 0), ('t10', 0, 1.05, 9, 12, -.6, -2), ('t11', 0, .96, -9, 19, .6, -2)],
}
KEEP = {'lead': .55, 'men': .4, 'high': .35, 'shout': .5, 'mock': .8}
LONG = ('t9', 't8', 'long', 't3')


def place(buf, y, t, pan=0.0, db=0.0):
    i = int(round(t * SR)); a = max(0, -i); n = min(len(y), FRAMES - i)
    if n <= a: return
    g = 10 ** (db / 20); l, r = np.cos((pan + 1) * np.pi / 4) * 1.4142, np.sin((pan + 1) * np.pi / 4) * 1.4142
    buf[i + a:i + n, 0] += y[a:n] * g * l; buf[i + a:i + n, 1] += y[a:n] * g * r


def pick(take, s, dur, i):
    """A take that has this syllable, long enough to fill the note without being pulled like dough."""
    if s == 'da' and dur > .55: return LONG[i % 4]
    if s in TAKES[take]: return take
    return 'i_' + s if i % 3 == 0 else ('t5', 't10', 't11')[i % 3]


def one(job):
    """One voice of one line: (audio, seconds before the line's beat) pieces."""
    i, e, k, lay = job; take, octv, form, cents, late, pan, db = lay; take = take or e['take']; kind = e['layers']
    N = [(a * BEAT, b * BEAT, s, midi(p) + octv) for a, b, s, p in e['notes']]; opt = dict(formant=form, cents=cents, keep=KEEP[kind]); out = []
    N = [n for n in N if not (n[2] == 'el' and 'el' not in TAKES[take] and take[0] == 't')]
    syl = [n[2] for n in N]; j = S5.index(syl[0])
    if len(syl) > 2 and tuple(syl) == S5[j:j + len(syl)] and take[0] == 't':
        _, rel, s1 = bounds(take, syl[-1]); a, b, s, m = N[-1]; N[-1] = (a, min(b, a + 1.6 * (s1 - rel)), s, m)
        if e.get('ask'): opt['bend'] = ([rel - .02, rel + .16], [0, e['ask']])
        out.append(phrase(take, N, **opt))
    else:
        for q, (a, b, s, m) in enumerate(N):
            tk = pick(take, s, b - a, i + k + q); _, rel, s1 = bounds(tk, s); d = min(b - a, 1.7 * (s1 - rel)); o = dict(opt)
            if e.get('ask') and q == len(N) - 1: o['bend'] = ([rel - .02, rel + .13], [0, e['ask']])
            y, l = syllable(tk, s, d, m, **o); out.append((y, l - a))
    return kind, k, [(y, e['beat'] * BEAT - l + late / 1000) for y, l in out], pan, db + e['gain'], take, syl


def main(out):
    v = json.load(open(os.path.join(out, 'score/voice.json'))); d = os.path.join(out, 'voice'); os.makedirs(d, exist_ok=True)
    B = {k: np.zeros((FRAMES, 2)) for k in ('lead', 'coro', 'shout', 'nada', 'uh', 'humbass', 'whisper', 'mouth')}
    jobs = [(i, e, k, l) for i, e in enumerate(v['events']) if e['kind'] == 'coro' for k, l in enumerate(LAYERS[e['layers']])]
    with Pool(4) as pool:
        for kind, k, ys, pan, db, *_ in pool.imap(one, jobs, chunksize=4):
            for y, t in ys: place(B[{'lead': 'lead', 'shout': 'shout'}.get(kind, 'coro')], y, t, pan, db)
    uh = source('Uh-adlib.wav'); UH = {0: (1.4746, 1.8858, .172), 1: (2.3626, 2.7988, .097), 3: (6.2338, 6.5851, .087)}; w = 0
    for i, e in enumerate(v['events']):
        t = e['beat'] * BEAT
        if e['kind'] == 'nada':
            for form, cents, late, pan, db in ((1.0, 0, 0, 0, 0), (.93, -12, 11, -.55, -4), (1.06, 9, 17, .55, -4)):
                y, lead = speak(e['take'], BEAT, e['semis'], form, cents); place(B['nada'], y, t - lead + late / 1000, pan, db + e['gain'])
        elif e['kind'] == 'uh':
            a, b, att = UH[e['take']]; y = uh[int(a * SR):int(b * SR)].copy(); f = int(.02 * SR); y[:200] *= np.linspace(0, 1, 200); y[-f:] *= np.linspace(1, 0, f)
            place(B['uh'], y, t - att, 0, e['gain'])
        elif e['kind'] == 'whisper':
            loop = len(e['notes']) > 5
            for o, s, dur in e['notes']:
                y, l = whisper('tam' if s == 't' else s, dur); w += 1
                place(B['whisper'], y, t + o * BEAT - l, (.45, -.45)[w % 2] if loop else 0, e['gain'] - (4 if s == 't' else 0))
        elif e['kind'] in ('swell', 'chord'):
            for q, p in enumerate(e['pitches']):
                for s, pan in ((0, -.8), (1, .8)):
                    dur = 2.12 if e['kind'] == 'swell' else min(e['beats'] * BEAT, 1.7)
                    y, l = syllable(('long', 't9', 't8')[(q + s) % 3] if e['kind'] == 'chord' else 'long', 'da', dur, midi(p), formant=(1.0, 1.04)[s], cents=(-6, 7)[s], keep=.5)
                    if e['kind'] == 'swell': y = y[::-1] * np.linspace(0, 1, len(y)) ** 2; l = len(y) / SR + .012
                    place(B['coro'], y, t - l + .004 * q, pan * (q + 1) / len(e['pitches']), e['gain'] - 4)
    for i, (b, du, p, vel) in enumerate(v['humBass']):
        m = midi(p); m += 12 if m < 40 else 0
        place(B['humbass'], hold(m, max(.1, du * BEAT * .92), MM, OO, vibrato=4, seed=i, attack=.012), b * BEAT, 0, 24 * np.log10(max(.05, vel)))
    mp = source('MOUTH-PERCUSSION.wav'); HIT = {'ts': [3.210, 3.660, 5.005, 6.325], 'tk': [21.650, 22.440, 24.005, 24.775]}
    for i, (b, kind, vel) in enumerate(v['mouth']):
        a = HIT[kind][(i * 7 + i // 3) % 4]; n = int(.075 * SR); y = mp[int(a * SR):int(a * SR) + n].copy(); y[-600:] *= np.linspace(1, 0, 600); y[:40] *= np.linspace(0, 1, 40)
        place(B['mouth'], y / np.abs(y).max() * .5, b * BEAT + .003, (.3, -.3)[i % 2], 30 * np.log10(vel))
    for k, x in B.items():
        sf.write(os.path.join(d, f'{k}.wav'), x, SR, subtype='FLOAT'); print(k, 'peak %.1f dB' % (20 * np.log10(np.abs(x).max() + 1e-9)))


if __name__ == '__main__':
    main(sys.argv[1])
