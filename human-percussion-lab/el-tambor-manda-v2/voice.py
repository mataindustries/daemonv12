"""The coro of EL TAMBOR MANDA V2: the owner's own voice, singing the title.

He never recorded the words "el tambor manda". They are assembled here from syllables he did record, in two takes:
MATARUIDO-TAGS.wav ("ma-ta-rui-do": gives ma, ta, do) and Nada-me-para.wav ("na-da-me-pa-ra": gives na, da, me, a
real a->m transition, a real p burst for the b, a real tapped r). The WORLD vocoder separates pitch from the vocal
tract, so the syllables can sing the melody without changing his timbre. No other voice, model or clone is involved.
"""
import hashlib, os
import numpy as np
import pyworld as pw
import soundfile as sf

SR = 44100
FP = 5.0  # ms per WORLD frame
SHA = {
    'MATARUIDO-TAGS.wav': 'd14922e4cb5812fa7d8247c0f300ac25c8be09103d877bf4fe0a12e82e86701e',
    'Nada-me-para.wav': 'eee593ee48194d101523800ce281a77020f1407c8bd306159571b90459a94230',
    'HUM-SCALES.wav': '14a3f7d52941f6c9c2adda339bbbfbd9475c1ee7b2be672bdc51e3b6d968581d',
    'VOCAL-BASS.wav': 'ed17c9b86707ddd0d297cfabd67ded449e0fdc6abdf51dba9061ef7bd0e80301',
    'MOUTH-PERCUSSION.wav': '3f739880c54cb818bc7e3047f39247e6095cfbb6c851ff563d0913b07e3e5175',
    'Uh-adlib.wav': 'b6883b66d65d712d5cc81b08410fd5232aa867406033b1befd42034fc4fbd410',
    'Spanish-vowels.wav': '3e253eb331f45be3974418297f1b1f58c088cdd4503e69d6f5338eb1cbe1ddd2',
}


def source(name):
    """Read one of the owner's recordings, refusing anything but the exact original."""
    path = os.path.join(os.environ.get('MATARUIDO_HUMAN_SOURCES', 'human-sources'), name)
    data = open(path, 'rb').read()
    if hashlib.sha256(data).hexdigest() != SHA[name]:
        raise SystemExit(f'{name}: not the original recording')
    x, sr = sf.read(path)
    assert sr == SR and x.ndim == 1
    return x


_an = {}


def analysis(name, t0, t1):
    """WORLD analysis (log envelope, aperiodicity, voicing) of a stretch of a recording."""
    key = (name, t0, t1)
    if key not in _an:
        x = np.ascontiguousarray(source(name)[int(t0 * SR):int(t1 * SR)])
        f0, t = pw.harvest(x, SR, f0_floor=70, f0_ceil=520, frame_period=FP)
        f0 = pw.stonemask(x, f0, t, SR)
        sp = pw.cheaptrick(x, f0, t, SR)
        ap = pw.d4c(x, f0, t, SR)
        _an[key] = (f0, np.log(sp + 1e-16), ap)
    return _an[key]


T = ('MATARUIDO-TAGS.wav', 11.10, 12.45)   # relaxed tag
S = ('MATARUIDO-TAGS.wav', 7.80, 9.20)     # shouted tag
N = ('Nada-me-para.wav', 7.00, 8.45)       # loud take 1
P = ('Nada-me-para.wav', 10.05, 11.60)     # loud take 2

# Units: (take, from, to, seconds or None = stretch to fill, voiced, gain dB). Times are positions in the recording.
# Each syllable: 'pre' sounds before the beat, 'vowel' starts on it and fills the note, 'post' closes the note.
UNITS = {
    'A': {
        'el':  dict(pre=[], vowel=(N, 7.625, 7.685), post=[(P, 10.635, 10.665, .055, 1, -9)]),
        'tam': dict(pre=[(T, 11.440, 11.468, .028, 0, 10)], vowel=(T, 11.475, 11.560), post=[(P, 10.560, 10.640, .070, 1, 0), (P, 10.650, 10.700, .070, 1, 1)]),
        'bor': dict(pre=[(P, 10.665, 10.690, .030, 1, -16), (N, 7.792, 7.802, .014, 0, -8)], vowel=(T, 12.175, 12.255), post=[(N, 8.070, 8.118, .048, 1, -2)]),
        'man': dict(pre=[(T, 11.222, 11.256, .055, 1, 3)], vowel=(T, 11.275, 11.345), post=[(N, 7.165, 7.125, .100, 1, 1)]),
        'da':  dict(pre=[(N, 7.290, 7.328, .038, 1, -1)], vowel=(N, 7.340, 7.440), post=[]),
    },
    'B': {
        'el':  dict(pre=[], vowel=(P, 10.735, 10.810), post=[(P, 10.635, 10.665, .055, 1, -9)]),
        'tam': dict(pre=[(S, 8.140, 8.158, .022, 0, 10)], vowel=(S, 8.175, 8.270), post=[(P, 10.560, 10.640, .070, 1, 0), (P, 10.650, 10.700, .070, 1, 1)]),
        'bor': dict(pre=[(P, 10.665, 10.690, .030, 1, -16), (P, 10.942, 10.952, .014, 0, -8)], vowel=(S, 8.640, 8.800), post=[(P, 11.235, 11.285, .048, 1, -2)]),
        'man': dict(pre=[(S, 7.908, 7.948, .055, 1, 3)], vowel=(S, 7.965, 8.050), post=[(P, 10.225, 10.185, .100, 1, 1)]),
        'da':  dict(pre=[(P, 10.392, 10.432, .038, 1, -1)], vowel=(P, 10.450, 10.540), post=[]),
    },
}

# The lead sings the shouted tag's "tam-bor" with the relaxed tag's "man-da": of the combinations tried, the one a speech
# recogniser (forced choice, English acoustic model) most often reads back as the title.
UNITS['A'] = {**UNITS['A'], **{k: UNITS['B'][k] for k in ('el', 'tam', 'bor')}}


def midi(name):
    pc = {'C': 0, 'D': 2, 'E': 4, 'F': 5, 'G': 7, 'A': 9, 'B': 11}[name[0]]
    rest = name[1:]
    if rest[0] in '#b':
        pc += 1 if rest[0] == '#' else -1
        rest = rest[1:]
    return pc + 12 * (int(rest) + 1)


def sing(notes, take='A', formant=1.0, cents=0.0, seed=0, vibrato=14.0, bright=0.0, scoop=0.8, fall=False):
    """Sing syllables. notes: [(vowel onset s, end s, syllable, midi, gain dB)]. Returns (audio, seconds before t=0)."""
    rng = np.random.default_rng(seed)
    lead = 0.40
    end = max(n[1] for n in notes) + 0.25
    nf = int((end + lead) * 1000 / FP)
    segs = []  # (t0, t1, take, src0, src1, voiced, gain, syllable index, looped)
    for i, (on, off, syl, m, g) in enumerate(notes):
        u = UNITS[take][syl]
        t = on - sum(x[3] for x in u['pre'])
        for tk, a, b, d, v, gg in u['pre']:
            segs.append((t, t + d, tk, a, b, v, gg + g, i, False)); t += d
        nxt = notes[i + 1][0] - sum(x[3] for x in UNITS[take][notes[i + 1][2]]['pre']) if i + 1 < len(notes) else 1e9
        off = min(off, nxt)
        post = sum(x[3] for x in u['post'])
        k = min(1.0, 0.5 * (off - on) / post) if post else 1.0
        vend = off - post * k
        tk, a, b = u['vowel']
        segs.append((on, vend, tk, a, b, 1, g, i, True)); t = vend
        for tk, a, b, d, v, gg in u['post']:
            segs.append((t, t + d * k, tk, a, b, v, gg + g, i, False)); t += d * k
    bins = pw.get_cheaptrick_fft_size(SR) // 2 + 1
    hz = np.arange(bins) * SR / ((bins - 1) * 2)

    # common loudness for all vowels: relaxed and loud takes meet at the same level
    def vowel_level(tk, a, b):
        sp = analysis(*tk)[1]
        i0, i1 = int((a - tk[1]) * 1000 / FP), int((b - tk[1]) * 1000 / FP)
        return 10 * np.log10(np.mean(np.exp(sp[i0:i1 + 1])[:, (hz > 200) & (hz < 5000)].sum(1)) + 1e-12)
    ref = {i: vowel_level(*UNITS[take][n[2]]['vowel']) for i, n in enumerate(notes)}

    def frame(sg, t):
        t0, t1, tk, a, b, v, g, i, loop = sg
        x = np.clip((t - t0) / max(1e-6, t1 - t0), 0, 1)
        if loop and (t1 - t0) > (b - a) * 1.4:   # hold a vowel by walking back and forth through the real one
            period = 2 * (b - a)
            ph = max(0.0, t - t0) % period
            pos = a + (ph if ph < b - a else period - ph)
        else:
            pos = a + (b - a) * x
        f0, sp, ap = analysis(*tk)
        k = np.clip((pos - tk[1]) * 1000 / FP, 0, len(f0) - 1.001)
        j = int(k); w = k - j
        e, q = (1 - w) * sp[j] + w * sp[j + 1], (1 - w) * ap[j] + w * ap[j + 1]
        if loop:                                # a held vowel settles on its own average colour, so the walk never pulses
            i0, i1 = int((a - tk[1]) * 1000 / FP), int((b - tk[1]) * 1000 / FP) + 1
            h = 0.85 * np.clip((t - t0) / 0.06, 0, 1)
            e, q = (1 - h) * e + h * sp[i0:i1].mean(0), (1 - h) * q + h * ap[i0:i1].mean(0)
        return e + (g - ref[i]) * np.log(10) / 10, q

    lsp = np.full((nf, bins), -30.0); aps = np.ones((nf, bins)); f0s = np.zeros(nf)
    # sung pitch: note targets, a small scoop, a glide between notes, late vibrato and slow drift
    knots = np.arange(0, nf + 40, 40); drift = np.interp(np.arange(nf), knots, rng.normal(0, 5, len(knots)))
    vr = rng.uniform(5.1, 5.9); vp = rng.uniform(0, 6.28)
    XF = 0.014
    for k in range(nf):
        t = k * FP / 1000 - lead
        idx = next((q for q, s in enumerate(segs) if s[0] <= t < s[1]), None)
        if idx is None:
            continue
        s = segs[idx]
        sp, ap = frame(s, t)
        if idx + 1 < len(segs) and segs[idx + 1][0] - s[1] < 1e-6 and s[1] - t < XF and s[5] and segs[idx + 1][5]:
            w = 0.5 * (1 - (s[1] - t) / XF); sp2, ap2 = frame(segs[idx + 1], t); sp = (1 - w) * sp + w * sp2; ap = (1 - w) * ap + w * ap2
        if idx > 0 and s[0] - segs[idx - 1][1] < 1e-6 and t - s[0] < XF and s[5] and segs[idx - 1][5]:
            w = 0.5 * (1 - (t - s[0]) / XF); sp2, ap2 = frame(segs[idx - 1], t); sp = (1 - w) * sp + w * sp2; ap = (1 - w) * ap + w * ap2
        if formant != 1.0:
            sp = np.interp(hz / formant, hz, sp); ap = np.interp(hz / formant, hz, ap)
        lsp[k], aps[k] = sp, ap
        on, off, _, m, _ = notes[s[7]]
        if s[5]:
            since = t - on
            pm = m
            if s[7] > 0 and since < 0.05:
                pm = m + (notes[s[7] - 1][3] - m) * np.clip(0.5 - since / 0.1, 0, 1)
            elif s[7] == 0:
                pm = m - scoop * np.exp(-max(0, since + 0.03) / 0.045)
            vib = vibrato * np.clip((since - 0.28) / 0.25, 0, 1) * np.sin(2 * np.pi * vr * t + vp)
            if fall and s[7] == len(notes) - 1:
                pm -= 5 * np.clip((t - (off - 0.22)) / 0.22, 0, 1) ** 2
            f0s[k] = 440 * 2 ** ((pm - 69) / 12 + (cents + vib + drift[k]) / 1200)
        else:
            aps[k] = 1.0
    if bright:
        lsp += np.log(10) / 10 * bright * np.clip(np.log2(np.maximum(hz, 1) / 900), 0, 2.2)[None]
    y = pw.synthesize(f0s, np.exp(lsp), np.clip(aps, 1e-6, 1 - 1e-6), SR, FP)
    # soft edges for each contiguous stretch of singing
    fade = int(.012 * SR); env = np.ones(len(y)); runs = []
    for s in segs:
        if runs and s[0] - runs[-1][1] < 1e-6: runs[-1][1] = s[1]
        else: runs.append([s[0], s[1]])
    env[:] = 0
    for a, b in runs:
        i0, i1 = int((a + lead) * SR), int((b + lead + .03) * SR); i1 = min(i1, len(y))
        env[i0:i1] = 1; r = int(.05 * SR); env[i1 - r:i1] = np.cos(np.linspace(0, np.pi / 2, r)) ** 2
        env[i0:i0 + 60] = np.linspace(0, 1, 60)
    return y * env, lead


def motif(pitches, beat, el=True, syl=('tam', 'bor', 'man', 'da'), last=0.95):
    """The hook of V1 on its own rhythm: (el on 4-and) TAM on 1, bor on 2, MAN on 2-and, da on 4."""
    on = [0, 1, 1.5, 3]; du = [0.98, 0.48, 1.45, last]
    n = [(o * beat, (o + d) * beat, s, p, g) for o, d, s, p, g in zip(on, du, syl, pitches, [1, 0, 1, 0])]
    return ([(-0.5 * beat, -0.04 * beat, 'el', pitches[0] - (0 if pitches[0] == pitches[1] else 2), -3)] if el else []) + n


# "Nada me para": where each syllable's vowel starts in the two loud takes, and the grid it is moved to (beats)
NADA = {1: (N, [7.155, 7.328, 7.612, 7.800, 8.120, 8.340]), 2: (P, [10.242, 10.432, 10.722, 10.945, 11.285, 11.480])}
NADA_GRID = [0, .25, .75, 1.0, 1.5, 1.95]


def speak(take, beat, semis=0.0, formant=1.0, cents=0.0):
    """His own spoken line, as spoken; only its timing is nudged to the grid and its pitch moved. Returns (audio, lead)."""
    tk, src = NADA[take]
    f0, sp, ap = analysis(*tk)
    dst = np.array(NADA_GRID) * beat
    lead = src[0] - tk[1]
    nf = int((dst[-1] + lead + .12) * 1000 / FP)
    t = np.arange(nf) * FP / 1000 - lead
    pos = np.interp(t, np.concatenate([[-lead], dst, [dst[-1] + .12]]), np.concatenate([[tk[1]], src, [src[-1] + .12]]))
    k = np.clip((pos - tk[1]) * 1000 / FP, 0, len(f0) - 1.001); j = k.astype(int); w = (k - j)[:, None]
    lsp = (1 - w) * sp[j] + w * sp[j + 1]; aps = (1 - w) * ap[j] + w * ap[j + 1]
    f = np.where((f0[j] > 0) & (f0[j + 1] > 0), (1 - w[:, 0]) * f0[j] + w[:, 0] * f0[j + 1], np.where(w[:, 0] < .5, f0[j], f0[j + 1]))
    if formant != 1.0:
        hz = np.arange(lsp.shape[1])
        lsp = np.stack([np.interp(hz / formant, hz, r) for r in lsp]); aps = np.stack([np.interp(hz / formant, hz, r) for r in aps])
    y = pw.synthesize(f * 2 ** ((semis + cents / 100) / 12), np.exp(lsp), np.clip(aps, 1e-6, 1 - 1e-6), SR, FP)
    r = int(.04 * SR); y[-r:] *= np.linspace(1, 0, r)
    return y, lead


MM = ('HUM-SCALES.wav', 9.0, 10.5)       # his closed-mouth hum
OO = ('VOCAL-BASS.wav', 8.0, 9.5)        # his vocal bass


def hold(m, seconds, frm=MM, to=None, turn=.07, vibrato=8.0, cents=0.0, seed=0, attack=.02, release=.07):
    """Hold one of his sung tones at a pitch; `to` opens the mouth from the hum into the vowel ("mmoo")."""
    rng = np.random.default_rng(seed)
    nf = int((seconds + release) * 1000 / FP) + 2; t = np.arange(nf) * FP / 1000
    _, sa, aa = analysis(*frm); walk = (np.abs(((np.arange(nf) + rng.integers(0, 60)) % (2 * len(sa) - 82)) - (len(sa) - 41)) + 20).clip(0, len(sa) - 1)
    lsp, aps = sa[walk].copy(), aa[walk].copy()
    if to:
        _, sb, ab = analysis(*to); wb = walk.clip(0, len(sb) - 1); o = np.clip(t / turn, 0, 1)[:, None]
        lsp = (1 - o) * lsp + o * sb[wb]; aps = (1 - o) * aps + o * ab[wb]
    c = cents + vibrato * np.clip((t - .3) / .3, 0, 1) * np.sin(2 * np.pi * 5.3 * t + rng.uniform(0, 6)) - 60 * np.exp(-t / .03)
    y = pw.synthesize(440 * 2 ** ((m - 69) / 12 + c / 1200), np.exp(lsp), np.clip(aps, 1e-6, 1 - 1e-6), SR, FP)
    n = len(y); e = np.minimum(1, np.arange(n) / (attack * SR)); i = int(seconds * SR); r = int(release * SR)
    e[i:] = 0; e[i:i + r] = np.linspace(1, 0, r)[:max(0, n - i)][:len(e[i:i + r])]
    return y * e


if __name__ == '__main__':
    import sys
    beat = 60 / 104
    out = []
    for take in 'AB':
        for oct_ in (0, 12):
            y, lead = sing(motif([midi(p) + oct_ - 12 for p in ('B3', 'A3', 'G#3', 'F#3')], beat), take, bright=3)
            out += [y, np.zeros(int(.3 * SR))]
    y = np.concatenate(out); sf.write(sys.argv[1], y / np.abs(y).max() * .8, SR)
