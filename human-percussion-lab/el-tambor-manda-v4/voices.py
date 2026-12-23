"""V3's voices, note for note, sung again from the restored recordings: same takes, same times, same pitches, same layers.
Only the source changes, and "nada me para", which V3 sent through a vocoder, is now his own waveform (PSOLA).
usage: MATARUIDO_HUMAN_SOURCES=DIR python3 voices.py V3_OUT OUT   (reads V3_OUT/score/voice.json, writes OUT/voice/*.wav)"""
import json, os, sys
from multiprocessing import Pool
import numpy as np
import soundfile as sf
from scipy.ndimage import maximum_filter1d, uniform_filter1d
import restore                                                       # puts V3 and V2 on the path
import importlib.util
import parselmouth
from parselmouth.praat import call
import pyworld as pw
from scipy.signal import resample_poly
import take
from voice import SR, NADA, NADA_GRID, midi
_s = importlib.util.spec_from_file_location('voices3', os.path.join(restore.HERE, '../el-tambor-manda-v3/voices.py')); V3 = importlib.util.module_from_spec(_s); _s.loader.exec_module(V3)
BEAT, FRAMES, LAYERS, place = V3.BEAT, V3.FRAMES, V3.LAYERS, V3.place
TITLE = 'El-tambor-manda.wav'


def ride(x, depth=10.0):
    """The fader between syllables: where he is silent inside a phrase (the t's closure, the breath before it) the gain goes
    down 10 dB, and is back up 12 ms before he speaks. It never moves while he makes a sound."""
    h = 110; n = len(x) // h; e = 10 * np.log10((x[:n * h].reshape(n, h) ** 2).mean(1) + 1e-14); e = maximum_filter1d(e, 9)
    g = uniform_filter1d(-depth * np.clip((-52 - e) / 8, 0, 1), 5); return x * 10 ** (np.interp(np.arange(len(x)), np.arange(n) * h + h / 2, g) / 20)


# every decision about pitch is still taken on the untouched recording, so V4 cannot drift from V3
_rawpitch = {}
def pitch(a, b):
    if (a, b) not in _rawpitch:
        f, t = pw.harvest(np.ascontiguousarray(restore.raw(TITLE)[int(a * SR):int(b * SR)]), SR, f0_floor=75, f0_ceil=420, frame_period=5)
        _rawpitch[a, b] = t + a, np.where(f > 0, 69 + 12 * np.log2(np.maximum(f, 1) / 440), np.nan)
    return _rawpitch[a, b]
take.pitch = pitch
_psola, _at = take.psola, []
def psola(a, b, *args, **k):
    _at[:] = [a, b]; return _psola(a, b, *args, **k)
def pulses(obj, cmd, *args):
    """Praat, except that glottal pulses are located on the untouched recording and only then is the restored sound put in."""
    if cmd != 'To Manipulation': return call(obj, cmd, *args)
    man = call(parselmouth.Sound(restore.raw(TITLE)[int(_at[0] * SR):int(_at[1] * SR)], SR), cmd, *args); call([man, obj], 'Replace original sound'); return man
take.psola, take.call = psola, pulses


def spoken(n, semis, formant, cents):
    """ "Nada me para" as he said it: his waveform on V3's grid, moved in pitch as a whole."""
    (name, a, b), src = NADA[n]; x = ride(restore.clean(name))[int(a * SR):int((src[-1] + .13) * SR)]; dst = np.array(NADA_GRID) * BEAT; lead = src[0] - a
    f, t = pw.harvest(np.ascontiguousarray(restore.raw(name)[int(a * SR):int((src[-1] + .13) * SR)]), SR, f0_floor=70, f0_ceil=520, frame_period=5)
    snd = parselmouth.Sound(x, SR); man = call(snd, 'To Manipulation', .005, 70, 520); pt = call('Create PitchTier', 'p', 0, snd.duration); dt = call('Create DurationTier', 'd', 0, snd.duration)
    for ti, fi in zip(t, f):
        if fi > 0 and 0 < ti < snd.duration: call(pt, 'Add point', ti, fi * 2 ** ((semis + cents / 100) / 12) / formant)
    s, d = np.array([0, *(np.array(src) - a), src[-1] + .12 - a]), np.array([-lead, *dst, dst[-1] + .12])
    for s0, s1, d0, d1 in zip(s, s[1:], d, d[1:]):
        for q in (s0 + 1e-5, s1 - 1e-5): call(dt, 'Add point', q, (d1 - d0) / (s1 - s0) * formant)
    call([man, pt], 'Replace pitch tier'); call([man, dt], 'Replace duration tier'); y = call(man, 'Get resynthesis (overlap-add)').values[0]
    if formant != 1.0: y = resample_poly(y, 1000, int(round(1000 * formant)))
    y = y[:int((lead + dst[-1] + .12) * SR)]; r = int(.04 * SR); y[-r:] *= np.linspace(1, 0, r); return y, lead


def one(job):
    take._x = ride(restore.clean(TITLE)) if take._x is None else take._x; return V3.one(job)


def main(v3, out):
    v = json.load(open(os.path.join(v3, 'score/voice.json'))); d = os.path.join(out, 'voice'); os.makedirs(d, exist_ok=True)
    B = {k: np.zeros((FRAMES, 2)) for k in ('lead', 'coro', 'corolow', 'shout', 'nada', 'uh', 'whisper', 'shaker', 'mouth')}
    jobs = [(i, e, k, l) for i, e in enumerate(v['events']) if e['kind'] == 'coro' for k, l in enumerate(LAYERS[e['layers']])]
    restore.clean(TITLE)
    with Pool(4) as pool:
        for (i, e, k, lay), (kind, _, ys, pan, db, *_) in zip(jobs, pool.imap(one, jobs, chunksize=4)):
            for y, t in ys: place(B[kind if kind in ('lead', 'shout') else 'corolow' if lay[1] < 0 else 'coro'], y, t, pan, db)
    body, breath = ride(restore.clean(TITLE)), restore.clean(TITLE, 'whisper'); take._x = body
    uh = ride(restore.clean('Uh-adlib.wav')); UH = {0: (1.4746, 1.8858, .172), 1: (2.3626, 2.7988, .097), 3: (6.2338, 6.5851, .087)}; w = 0
    for e in v['events']:
        t = e['beat'] * BEAT
        if e['kind'] == 'nada':
            for form, cents, late, pan, db in ((1.0, 0, 0, 0, 0), (.93, -12, 11, -.55, -4), (1.06, 9, 17, .55, -4)):
                y, lead = spoken(e['take'], e['semis'], form, cents); place(B['nada'], y, t - lead + .0016 + late / 1000, pan, db + e['gain'])     # 1.6 ms: where V3's vocoder put him
        elif e['kind'] == 'uh':
            a, b, att = UH[e['take']]; y = uh[int(a * SR):int(b * SR)].copy(); f = int(.02 * SR); y[:200] *= np.linspace(0, 1, 200); y[-f:] *= np.linspace(1, 0, f)
            place(B['uh'], y, t - att, 0, e['gain'])
        elif e['kind'] == 'whisper':
            loop = len(e['notes']) > 5; take._x = breath
            for o, s, dur in e['notes']:
                y, l = take.whisper('tam' if s == 't' else s, dur); w += 1
                place(B['shaker' if loop else 'whisper'], y, t + o * BEAT - l, (.45, -.45)[w % 2] if loop else 0, e['gain'] - (4 if s == 't' else 0))
            take._x = body
        elif e['kind'] in ('swell', 'chord'):
            for q, p in enumerate(e['pitches']):
                for s, pan in ((0, -.8), (1, .8)):
                    dur = 2.12 if e['kind'] == 'swell' else min(e['beats'] * BEAT, 1.7)
                    y, l = take.syllable(('long', 't9', 't8')[(q + s) % 3] if e['kind'] == 'chord' else 'long', 'da', dur, midi(p), formant=(1.0, 1.04)[s], cents=(-6, 7)[s], keep=.5)
                    if e['kind'] == 'swell': y = y[::-1] * np.linspace(0, 1, len(y)) ** 2; l = len(y) / SR + .012
                    place(B['coro'], y, t - l + .004 * q, pan * (q + 1) / len(e['pitches']), e['gain'] - 4)
    mp = restore.clean('MOUTH-PERCUSSION.wav', 'mouth'); HIT = {'ts': [3.210, 3.660, 5.005, 6.325], 'tk': [21.650, 22.440, 24.005, 24.775]}
    for i, (b, kind, vel) in enumerate(v['mouth']):
        a = HIT[kind][(i * 7 + i // 3) % 4]; n = int(.075 * SR); y = mp[int(a * SR):int(a * SR) + n].copy(); y[-600:] *= np.linspace(1, 0, 600); y[:40] *= np.linspace(0, 1, 40)
        place(B['mouth'], y / np.abs(y).max() * .5, b * BEAT + .003, (.3, -.3)[i % 2], 30 * np.log10(vel))
    for k, x in B.items(): sf.write(os.path.join(d, f'{k}.wav'), x, SR, subtype='FLOAT')
    print('voices:', ', '.join(f'{k} {20 * np.log10(np.abs(x).max() + 1e-9):.1f} dB' for k, x in B.items()))


if __name__ == '__main__':
    main(*sys.argv[1:3])
