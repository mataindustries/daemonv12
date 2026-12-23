"""Render every voice part of the score (coro, shouts, "nada me para", hum, hummed bass, mouth percussion) as dry stereo stems.
usage: MATARUIDO_HUMAN_SOURCES=DIR python3 voices.py OUT_DIR   (reads OUT_DIR/score/voice.json, writes OUT_DIR/voice/*.wav)"""
import json, os, sys
from multiprocessing import Pool
import numpy as np
import soundfile as sf
from voice import SR, midi, sing, speak, hold, source, MM, OO

BEAT = 60 / 104
FRAMES = int((68 * 4 * BEAT + 2.0) * SR)
# One man, several bodies: take, octave, formant scale, cents, ms late, pan, dB
LAYERS = {
    # the first statements are one clear voice, so the words are learned before the crowd arrives
    'lead': [('A', 0, 1.00, 0, 0, 0, 0), ('B', 0, .97, 6, 5, -.6, -12), ('B', -12, 1.0, 3, 3, .4, -10)],
    'men': [('A', 0, 1.00, 0, 0, 0, 0), ('B', 0, .97, 7, 7, -.6, -5), ('A', 0, 1.05, -9, 10, .6, -5), ('B', -12, 1.0, 3, 4, -.3, -4), ('A', -12, .97, -6, 8, .3, -6)],
    'high': [('B', 0, 1.03, 5, 6, -.65, 0), ('A', 0, 1.08, -7, 12, .65, -1)],
    'shout': [('A', 0, 1.00, 0, 0, -.35, 0), ('B', 0, 1.04, 8, 7, .35, 0), ('A', -12, .96, -10, 5, 0, -1)],
    'solo': [('A', 0, 1.00, 0, 0, 0, 0)],
}
BRIGHT = {'lead': 3.0, 'men': 3.0, 'high': 3.0, 'shout': 5.0, 'solo': 0.5}


def place(buf, y, t, pan=0.0, db=0.0):
    i = int(round(t * SR)); a = max(0, -i); n = min(len(y), FRAMES - i)
    if n <= a: return
    g = 10 ** (db / 20); l, r = np.cos((pan + 1) * np.pi / 4) * 1.4142, np.sin((pan + 1) * np.pi / 4) * 1.4142
    buf[i + a:i + n, 0] += y[a:n] * g * l; buf[i + a:i + n, 1] += y[a:n] * g * r


def one(job):
    i, e, lay = job
    take, octv, form, cents, late, pan, db = lay
    notes = [(a * BEAT, b * BEAT, s, midi(p) + octv, {'el': -3, 'bor': 1, 'da': 1}.get(s, 0)) for a, b, s, p in e['notes']]
    kind = e['layers']
    y, lead = sing(notes, take, formant=form, cents=cents, seed=1000 + i * 17 + int(late), bright=BRIGHT[kind], scoop=2.0 if kind == 'shout' else .8, vibrato=6 if kind == 'shout' else 14)
    return kind, y, e['beat'] * BEAT - lead + late / 1000, pan, db + e['gain']


def main(out):
    v = json.load(open(os.path.join(out, 'score/voice.json'))); d = os.path.join(out, 'voice'); os.makedirs(d, exist_ok=True)
    B = {k: np.zeros((FRAMES, 2)) for k in ('coro', 'solo', 'nada', 'uh', 'hum', 'humbass', 'mouth')}
    jobs = [(i, e, l) for i, e in enumerate(v['events']) if e['kind'] == 'coro' for l in LAYERS[e['layers']]]
    with Pool(4) as pool:
        for kind, y, t, pan, db in pool.imap(one, jobs, chunksize=4): place(B['solo' if kind == 'solo' else 'coro'], y, t, pan, db)
    uh = source('Uh-adlib.wav'); UH = {0: (1.4746, 1.8858, .172), 1: (2.3626, 2.7988, .097), 3: (6.2338, 6.5851, .087)}
    for i, e in enumerate(v['events']):
        t = e['beat'] * BEAT
        if e['kind'] == 'nada':
            for form, cents, late, pan, db in ((1.0, 0, 0, 0, 0), (.93, -12, 11, -.55, -4), (1.06, 9, 17, .55, -4)):
                y, lead = speak(e['take'], BEAT, e['semis'], form, cents); place(B['nada'], y, t - lead + late / 1000, pan, db + e['gain'])
        elif e['kind'] == 'uh':
            a, b, att = UH[e['take']]; y = uh[int(a * SR):int(b * SR)].copy(); f = int(.02 * SR); y[:200] *= np.linspace(0, 1, 200); y[-f:] *= np.linspace(1, 0, f)
            place(B['uh'], y, t - att, 0, e['gain'])
        elif e['kind'] == 'hum':
            for k, p in enumerate(e['pitches']):
                for s, pan in ((0, -.5), (1, .5)): place(B['hum'], hold(midi(p), e['beats'] * BEAT, MM, cents=(-5, 6)[s], seed=k * 2 + s, attack=.12, release=.15), t + .012 * k, pan * (k + 1) / 3)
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
