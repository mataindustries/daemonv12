"""The instruments of PULSO CLANDESTINO V3, cut from the owner's recordings. One-shots are (samples, onset index)."""
import hashlib, json, os
import numpy as np, soundfile as sf
from scipy.signal import find_peaks
from dsp import *
HERE = os.path.dirname(os.path.abspath(__file__)); BANK = os.path.join(HERE, '..', 'meinl-hand-drum-001', 'bank')
V12 = os.path.join(HERE, '..', '..', 'packs', 'v12-signature-v1', 'assets', 'v12-signature')
NOTE = {'C': 0, 'C#': 1, 'D': 2, 'D#': 3, 'E': 4, 'F': 5, 'F#': 6, 'G': 7, 'G#': 8, 'A': 9, 'A#': 10, 'B': 11}
hz = lambda p: 440 * 2 ** ((NOTE[p[:-1]] + 12 * (int(p[-1]) + 1) - 69) / 12)


class Kit:
    def __init__(self, human, drum):
        man = json.load(open(os.path.join(HERE, 'sources.json')))['human']; self.raw = {}
        for f, h in man.items():
            p = os.path.join(human, f)
            if hashlib.sha256(open(p, 'rb').read()).hexdigest() != h: raise SystemExit(f'{f}: not the recording in sources.json')
            self.raw[f[:-4]] = hp(sf.read(p)[0], 25)
        self.drum = {}
        for s in json.load(open(os.path.join(BANK, 'bank.json')))['samples']:
            p = os.path.join(drum, os.path.basename(s['name']) + '.wav'); b = open(p, 'rb').read()
            if hashlib.sha256(b).hexdigest() != s['sha256']: raise SystemExit(f"{s['name']}: not the frozen sample")
            self.drum[s['name']] = (sf.read(p)[0], s['onsetFrame'])
        self.v12 = lambda n: sf.read(os.path.join(V12, n + '.wav'))[0]
        self._cache = {}

    def cut(self, src, t, length, rel=.02, pre=.002, body=False):
        """A slice around the hit nearest to t, with its transient located on the high band. body: a fingernail touches
        the tab some 27 ms before it lets go, so time a pluck on its body and leave the nail out."""
        x = self.raw[src]; c = int(t * SR); a = max(0, c - int(.03 * SR)); w = x[a:c + int(.05 * SR if body else .015 * SR)]; w = np.abs(bp(w, 300, 1500, 1) if body else hp(w, 900)); w = np.convolve(w, np.ones(44 if body else 22) / (44 if body else 22), 'same')
        on = a + int(np.argmax(w > (.4 if body else .22) * w.max())); i = max(0, on - int(pre * SR)); return fade(x[i:on + int(length * SR)], .0008, rel), on - i

    def f0(self, x, near):
        w = x[200:200 + 8192]; w = np.pad(w, (0, 8192 - len(w))) * np.hanning(8192); W = np.abs(np.fft.rfft(w, 1 << 17)); f = np.fft.rfftfreq(1 << 17, 1 / SR); b = (f > near * .94) & (f < near * 1.06); return f[b][W[b].argmax()]

    # ------------------------------------------------------------ pitched metal
    TAB = [33.901, 35.914, 32.829, 33.421, 37.003]; TAB_BRIGHT = [43.403, 42.072, 47.360]; CUP = [29.966, 30.813, 40.831, 38.563]
    def _ring(self, x, freqs, t60, gains):
        """Let the object's own modes keep ringing: resonators tuned to its partials, struck by the recording."""
        x = np.pad(x, (0, int(max(t60) * SR))); y = np.zeros_like(x)
        for f, t, g in zip(freqs, t60, gains):
            r = 10 ** (-3 / (t * SR)); w = 2 * np.pi * f / SR; z = sosfilt(np.array([[1 - r, 0, 0, 1, -2 * r * np.cos(w), r * r]]), x); y += g * z / (np.abs(z).max() + 1e-9)
        return y
    def tab(self, pitch, i=0, ring=.35, bright=.5, tail=.45):
        """The can tab at a pitch: a close pluck, its bright twin from the empty can, and the can's modes left ringing."""
        k = ('tab', pitch, i % 5, ring, bright, tail)
        if k not in self._cache:
            x, o = self.cut('Aluminum-can-tab', self.TAB[i % 5], .22, .06, body=True); f = self.f0(x, 417); r = hz(pitch) / f; y = repitch(x, r); y /= np.abs(y).max(); o = int(o / r)
            b, ob = self.cut('Emptycan-tab', self.TAB_BRIGHT[i % 3], .12, .05); b = hp(repitch(b, min(1.25, r ** .5)), 1800); b /= np.abs(b).max(); ob = int(ob / min(1.25, r ** .5))
            R = self._ring(y, [hz(pitch), hz(pitch) * 1.835, hz(pitch) * 2.69], [ring * 1.6, ring, ring * .7], [1, .55, .3]) if tail else np.zeros(1)
            z = np.zeros(max(len(y), len(b) + o, len(R))); z[:len(y)] += y; q = max(0, ob - o); p = max(0, o - ob); z[p:p + len(b) - q] += bright * b[q:]; z[:len(R)] += tail * fade(R, .004, .05)
            self._cache[k] = (hp(z, 220) / np.abs(z).max(), o)
        return self._cache[k]
    def cup(self, pitch, i=0, ring=.7, tail=.5, length=.6):
        """The steel cup, tuned on its 791 Hz mode; its 2837 Hz mode comes along and keeps it strange."""
        k = ('cup', pitch, i % 4, ring, tail, length)
        if k not in self._cache:
            x, o = self.cut('Tallcup', self.CUP[i % 4], .27 if i % 4 < 2 else length, .1); r = hz(pitch) / self.f0(x, 791); y = repitch(x, r); y /= np.abs(y).max(); o = int(o / r)
            R = self._ring(y, [hz(pitch), hz(pitch) * 2837 / 791, hz(pitch) * 1770 / 791], [ring * 1.5, ring * .8, ring], [1, .5, .35]); z = np.pad(y, (0, max(0, len(R) - len(y)))); z[:len(R)] += tail * fade(R, .003, .05)
            self._cache[k] = (hp(z, 300) / np.abs(z).max(), o)
        return self._cache[k]
    def bell(self, pitch, ring=2.4):
        """The cup's purest strike (1770 Hz alone), played far below its pitch: a church bell out of a coffee cup."""
        x, o = self.cut('Tallcup', 47.460, 1., .3); r = hz(pitch) / self.f0(x, 1770); y = repitch(x, r); R = self._ring(y, [hz(pitch), hz(pitch) * 1.498, hz(pitch) * 2.03], [ring, ring * .6, ring * .5], [1, .25, .3]); z = np.pad(y / np.abs(y).max(), (0, max(0, len(R) - len(y)))); z[:len(R)] += .8 * fade(R, .01, .2); return z / np.abs(z).max(), int(o / r)

    # ------------------------------------------------------------ unpitched kitchen
    def hit(self, src, t, length, rate=1., rel=.03, lo=None, hi=None):
        k = (src, t, length, rate, rel, lo, hi)
        if k not in self._cache:
            x, o = self.cut(src, t, length * rate, rel * rate); y = repitch(x, rate)
            y = hp(y, lo) if lo else y; y = lp(y, hi) if hi else y; self._cache[k] = (y / np.abs(y).max(), int(o / rate))
        return self._cache[k]
    WASHER = [2.536, 7.612, 5.938, 4.223]; SKILLET = [1.696, 3.416, 5.600, 8.668, 2.422, 7.774]; SKILLET_HARD = [9.048, 12.262, 16.454, 18.893]; WALL = [2.585, 4.120, 5.494, 8.689]
    TS = [2.7268, 3.1907, 3.6397, 4.1386, 4.5526, 4.9767, 6.2987, 7.1617]
    def washer(self, i=0, length=.22, rate=1.): return self.hit('Can-hits-washermachine', self.WASHER[i % 4], length, rate, .1, 170)
    def tick(self, i=0, length=.045, lo=3000): return self.hit('Castironskillet', self.SKILLET[i % 6], length, 1., .025, lo)
    def sizzle(self, i=0, length=.2): return self.hit('Castironskillet', self.SKILLET_HARD[i % 4], length, 1.12, .14, 3200)
    def knock(self, i=0, rate=1.): return self.hit('Can-hits-wall', self.WALL[i % 4], .2, rate, .1, 90)
    def ts(self, i=0): x = self.raw['MOUTH-PERCUSSION']; t = self.TS[i % 8]; y = hp(fade(x[int(t * SR):int((t + .15) * SR)], .002, .05), 1500); return y / np.abs(y).max(), int(np.argmax(np.abs(y) > .3 * np.abs(y).max()))
    def washer_ir(self):
        """The washing machine's body as a room: two resonant strikes, one per side."""
        out = np.zeros((int(1.1 * SR), 2))
        for c, t in enumerate((23.238, 26.156)):
            x, o = self.cut('Can-hits-washermachine', t, .62, .25); y = np.pad(x[o:], (0, 60000))[:len(out)]; out[:, c] = hp(y, 260)
        n = np.arange(len(out)) / SR; out = (out.T * np.minimum(1, n / .002)).T; return out / np.sqrt((out ** 2).sum() / 2)

    # ------------------------------------------------------------ low end
    def door_kick(self):
        """The kitchen's kick: the door slam, with a sine under it."""
        x, o = self.cut('Doorclose', 1.703, .26, .14); x = lp(x / np.abs(x).max(), 4200, 1); t = np.arange(int(.28 * SR)) / SR; f = 54 + 60 * np.exp(-t / .02); s = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / .085)
        y = np.zeros(len(t) + o); y[:len(x)] += .75 * x; y[o:] += .75 * s; y = drive(y, 4); return fade(y / np.abs(y).max(), .0005, .05), o
    def club_kick(self):
        """The room's kick: a long tuned drop, the click of a can on a wall."""
        t = np.arange(int(.36 * SR)) / SR; f = 51 + 170 * np.exp(-t / .013) + 46 * np.exp(-t / .055); s = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.minimum(1, np.exp(-(t - .05) / .11)) * np.minimum(1, t / .0008)
        c, o = self.hit('Can-hits-wall', 2.585, .02, 1.3, .012, 1500); y = np.pad(s, (o, 0)); y[:len(c)] += .32 * c; y = drive(y, 7); return fade(y / np.abs(y).max(), .0005, .08), o
    def drum_bass(self, pitch, dur, i=0, sub=.8):
        """The owner's drum an octave and more down: the bass of the kitchen."""
        k = ('db', pitch, dur, i % 3, sub)
        if k not in self._cache:
            x, o = self.drum[['center-3a', 'center-3d', 'center-3b'][i % 3]]; r = hz(pitch) / 123.23; y = lp(repitch(x, r), 1100); y /= np.abs(y).max(); o = int(o / r); n = int(dur * SR) + o; t = np.arange(n) / SR
            y = np.pad(y, (0, max(0, n - len(y))))[:n]; y += sub * np.sin(2 * np.pi * hz(pitch) * np.maximum(0, t - o / SR)) * np.minimum(1, np.maximum(0, t - o / SR) / .006) * np.exp(-t / .35); y = drive(y, 9); self._cache[k] = (fade(y / np.abs(y).max(), .001, .035), o)
        return self._cache[k]
    @staticmethod
    def saw(f, n, detune=(0,), top=5200):
        """Band-limited saws by addition; f may be a number or a per-sample array."""
        f = np.broadcast_to(np.asarray(f, float), n); y = np.zeros(n)
        for j, c in enumerate(detune):
            ph = 2 * np.pi * np.cumsum(f * 2 ** (c / 1200)) / SR
            for h in range(1, int(min(110, top / f.min()))): y += np.sin(h * (ph + j * 1.1)) / h * np.exp(-(h * f.mean() / top) ** 4)
        return y / len(detune) * .6
    def club_bass(self, pitch, dur, vel=1., bite=1., glide=None):
        """The room's bass: a clean sine floor and a growling mid whose filter snaps shut."""
        n = int((dur + .03) * SR); t = np.arange(n) / SR; f = np.full(n, hz(pitch)); f = f if glide is None else f * 2 ** (glide / 12 * np.exp(-t / .045)); amp = np.minimum(1, t / .003) * np.clip((dur + .03 - t) / .03, 0, 1)
        s = np.sin(2 * np.pi * np.cumsum(f) / SR) * amp; m = self.saw(f * 2, n, (-9, 0, 8)); fc = 180 + (1500 * bite) * np.exp(-t / .07) * vel; m = svf(m, fc, 2.6, 0); m = hp(drive(m, 12), 105) * amp * np.exp(-t / .5)
        return s * vel, m * vel

    # ------------------------------------------------------------ voice
    SHOUT = (7.82, 9.25, 8.36); WHISPER = (1.90, 3.45); LOW = (5.16, 6.45, 5.85); SYL = {'MA': (11.215, 11.42), 'TA': (11.445, 11.72), 'RUI': (11.80, 12.09), 'DO': (12.115, 12.36)}
    SYL2 = {'MA': (13.65, 13.90), 'TA': (13.965, 14.2), 'RUI': (14.63, 14.95), 'DO': (15.0, 15.3)}
    def say(self, a, b, a_=.004, r_=.06): return fade(self.raw['MATARUIDO-TAGS'][int(a * SR):int(b * SR)], a_, r_)
    def syl(self, s, take=1):
        a, b = (self.SYL if take == 1 else self.SYL2)[s]; x = hp(self.say(a, b, .003, .04), 110); return x / np.abs(x).max(), 0
    @staticmethod
    def vocode(mod, car, bands=22, lo=130, hi=7200, q=1.):
        """The voice's shape on the bass's sound."""
        e = np.geomspace(lo, hi, bands + 1); y = np.zeros_like(car); r = np.random.default_rng(5).standard_normal(len(car)) * .12
        for a, b in zip(e[:-1], e[1:]):
            m = lp(np.abs(bp(mod, a, b)), 45); c = bp(car + (r if a > 2500 else 0), a, b); y += np.maximum(0, m) * c / (np.sqrt((c ** 2).mean()) + 1e-6)
        return y / (np.abs(y).max() + 1e-9)
