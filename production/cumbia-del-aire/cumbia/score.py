"""CUMBIA DEL AIRE: the score.

This file IS the editable score. Every note is written here in musical time (beats at 120 BPM, a beat is a
quarter note, bar lines in BARS). Two arrangements are built from the same sections:

  commercial (25.000 s, 12 bars + one 2/4 bar)   hook | corte | puente (cool → warm) | energía | final
  extended   (≈ 82 s, 40 bars + two 2/4 bars)    intro | hook | hook | corte | puente | hook | energía |
                                                  solos | corte | puente | hook | final

Key A minor (harmonic-minor colour on the dominant), relative C major in the bridge. Tempo 120 BPM: one beat is
exactly 15 picture frames at 30 fps, one sixteenth is 3.75 frames.

Notes flagged sync=<event id> are the picture accents; performance humanisation never moves them.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

BPM = 120.0
BEAT_S = 60.0 / BPM

_NAMES = {'C': 0, 'D': 2, 'E': 4, 'F': 5, 'G': 7, 'A': 9, 'B': 11}


def P(name: str | int) -> int:
    """Pitch name ('A5', 'G#4', 'Bb1') -> MIDI number (A4 = 69)."""
    if isinstance(name, int):
        return name
    m = re.fullmatch(r'([A-G])([#b]?)(-?\d)', name)
    if not m:
        raise ValueError(name)
    n = _NAMES[m.group(1)] + (1 if m.group(2) == '#' else -1 if m.group(2) == 'b' else 0)
    return 12 * (int(m.group(3)) + 1) + n


@dataclass
class Note:
    beat: float            # absolute beat from the top of the arrangement
    dur: float             # beats
    pitch: int             # MIDI pitch (percussion: 0)
    vel: float = 0.8
    art: str = ''
    p: dict = field(default_factory=dict)
    sync: str | None = None


@dataclass
class Bar:
    start: float
    beats: int
    section: str
    chords: list            # [(beat_in_bar, symbol), ...]


PARTS = ['organ', 'organ_comp', 'bass', 'gtr_rhythm', 'gtr_lead', 'guiro', 'congas', 'timbales', 'cowbell', 'kick']

# chord tones for comping (organ, middle register) and the rhythm guitar's high four-string shapes (strings 2..5)
ORGAN_VOICING = {
    'Am': ['E4', 'A4', 'C5'], 'G': ['D4', 'G4', 'B4'], 'E7': ['D4', 'G#4', 'B4'], 'F': ['C4', 'F4', 'A4'],
    'Dm7': ['C4', 'F4', 'A4'], 'G7': ['B3', 'F4', 'G4'], 'Cmaj7': ['B3', 'E4', 'G4'], 'E7sus4': ['D4', 'A4', 'B4'],
    'A7': ['C#4', 'G4', 'A4'], 'Am6/9': ['C4', 'F#4', 'B4'],
}
GTR_SHAPE = {
    'Am': ['A3', 'C4', 'E4', 'A4'], 'G': ['G3', 'B3', 'D4', 'G4'], 'E7': ['G#3', 'D4', 'E4', 'B4'],
    'F': ['F3', 'A3', 'C4', 'F4'], 'Dm7': ['A3', 'C4', 'F4', 'A4'], 'G7': ['G3', 'B3', 'F4', 'G4'],
    'Cmaj7': ['E3', 'G3', 'B3', 'E4'], 'E7sus4': ['A3', 'D4', 'E4', 'B4'], 'A7': ['A3', 'C#4', 'E4', 'G4'],
    'Am6/9': ['A2', 'F#3', 'C4', 'E4', 'B4'],
}


class Arrangement:
    def __init__(self, name: str, seed: int):
        self.name = name
        self.seed = seed
        self.pos = 0.0
        self.bars: list[Bar] = []
        self.parts: dict[str, list[Note]] = {k: [] for k in PARTS}
        self.sections: list[dict] = []
        self.swell: list[tuple[float, float]] = []      # organ lead pedal (beat, gain)
        self.comp_swell: list[tuple[float, float]] = []
        self.organ_reg: list[tuple[float, str]] = []

    # ── bookkeeping ──
    def add(self, part, beat, dur, pitch, vel=0.8, art='', sync=None, **p):
        self.parts[part].append(Note(self.pos + beat, dur, P(pitch) if isinstance(pitch, str) else pitch, vel, art, p, sync))

    def bar(self, section, chords, beats=4):
        self.bars.append(Bar(self.pos, beats, section, chords))

    def section(self, sid, label, bars):
        self.sections.append({'id': sid, 'label': label, 'start_beat': self.pos, 'beats': bars})

    def end_bar(self, beats=4):
        self.pos += beats

    # ── reusable gestures ──
    def melody(self, part, notes, base=0.0, vel=0.82, reg=None, **kw):
        """notes: [(beat, beats, pitch, {opts})...] relative to base (beats from current bar start)."""
        for item in notes:
            b, d, pitch = item[:3]
            o = dict(item[3]) if len(item) > 3 else {}
            v = o.pop('v', vel)
            art = o.pop('art', '')
            sync = o.pop('sync', None)
            if reg and 'reg' not in o:
                o['reg'] = reg
            o.update(kw)
            self.add(part, base + b, d, pitch, v, art, sync, **o)

    def chord_organ(self, beat, dur, sym, vel=0.7, art='stab', reg='comp', sync=None, top=None):
        tones = list(ORGAN_VOICING[sym]) + ([top] if top else [])
        for k, tone in enumerate(tones):
            self.add('organ_comp', beat, dur, tone, vel, art, sync if k == 0 else None, reg=reg)

    def strum(self, beat, sym, dur=0.22, vel=0.7, art='mute', direction='down', spread_ms=5.0, strings=None,
              sync=None, part='gtr_rhythm'):
        shape = GTR_SHAPE[sym]
        idx = list(range(len(shape)))
        if strings is not None:
            idx = [i for i in idx if i in strings]
        order = idx if direction == 'down' else idx[::-1]
        first = 6 - len(shape)
        for k, i in enumerate(order):
            vv = vel * (1.0 if k == 0 else 0.9 - 0.04 * k)
            self.add(part, beat, dur, shape[i], vv, art, sync if k == 0 else None, string=first + i,
                     strum_ms=k * spread_ms)

    def guiro_beat(self, b, v=0.8, pattern='lss'):
        if pattern == 'lss':          # chaaa-ka-ka: long on the beat, flicks on the "and" and the "a"
            self.add('guiro', b, 0.40, 0, v, 'long')
            self.add('guiro', b + 0.5, 0.11, 0, v * 0.62, 'short')
            self.add('guiro', b + 0.75, 0.11, 0, v * 0.7, 'up')
        elif pattern == 'll':         # cha-cha: two long strokes (phrase ends)
            self.add('guiro', b, 0.38, 0, v, 'long')
            self.add('guiro', b + 0.5, 0.38, 0, v * 0.85, 'long')
        elif pattern == 'l':
            self.add('guiro', b, 0.42, 0, v, 'long')

    def guiro_bar(self, v=0.8, last='lss', beats=4, skip=()):
        for b in range(beats):
            if b in skip:
                continue
            pat = last if b == beats - 1 else 'lss'
            self.guiro_beat(b, v * (1.0 if b % 2 == 0 else 0.92), pat)

    def congas_bar(self, kind='a', v=1.0):
        C, T = 'conga', 'tumba'
        pats = {
            'a': [(0, 'bass', C, .52), (.5, 'tap', C, .30), (1, 'slap', C, .86), (1.5, 'tap', C, .28), (2, 'bass', C, .48),
                  (2.5, 'tap', C, .30), (3, 'open', C, .80), (3.5, 'open', T, .84)],
            'b': [(0, 'bass', C, .52), (.5, 'tap', C, .30), (1, 'slap', C, .88), (1.5, 'tap', C, .28), (2, 'bass', C, .48),
                  (2.5, 'open', T, .62), (3, 'open', C, .80), (3.5, 'open', T, .84), (3.75, 'open', T, .55)],
            'light': [(0, 'bass', C, .45), (1, 'slap', C, .7), (2, 'bass', C, .4), (3, 'open', C, .66), (3.5, 'open', T, .7)],
            'energy': [(0, 'bass', C, .55), (.5, 'tap', C, .3), (1, 'slap', C, .8), (1.5, 'mute', C, .45), (2, 'bass', C, .5),
                       (2.5, 'tap', C, .3), (3, 'open', C, .75), (3.25, 'mute', C, .4), (3.5, 'open', T, .82)],
            'hot': [(0, 'bass', C, .55), (.5, 'tap', C, .32), (1, 'slap', C, .9), (1.5, 'open', C, .5), (2, 'bass', C, .5),
                    (2.5, 'open', T, .65), (3, 'open', C, .84), (3.25, 'slap', C, .5), (3.5, 'open', T, .88), (3.75, 'open', T, .6)],
        }
        for b, art, drum, vel in pats[kind]:
            self.add('congas', b, 0.4 if art != 'mute' else 0.25, 0, vel * v, art, drum=drum)

    def cowbell_bar(self, v=1.0, extra=False):
        for b, art, vel in [(0, 'mouth', .82), (1, 'mouth', .58), (2, 'mouth', .76), (3, 'mouth', .58)]:
            self.add('cowbell', b, 0.2, 0, vel * v, art)
        if extra:
            self.add('cowbell', 3.5, 0.2, 0, 0.42 * v, 'body')

    def cascara_bar(self, which, v=1.0):
        hits = [0, 1, 2, 2.5, 3.5] if which == 0 else [0.5, 1.5, 2, 3]
        acc = {0: [0, 2, 3.5], 1: [0.5, 2]}[which]
        for b in hits:
            self.add('timbales', b, 0.1, 0, (0.72 if b in acc else 0.52) * v, 'cascara')
        self.add('timbales', 3, 0.3, 0, 0.32 * v, 'muffled', drum='hembra')

    def kick_bar(self, v=1.0, beats=(0, 2)):
        for k, b in enumerate(beats):
            self.add('kick', b, 0.3, 0, (0.72 if k == 0 else 0.6) * v)

    def chucks(self, sym_by_beat, v=1.0, ghosts=True, beats=4):
        """Rhythm guitar: muted chord chucks on every off-beat, ghost up-strokes on 2a and 4a."""
        for b in range(beats):
            sym = sym_by_beat(b)
            self.strum(b + 0.5, sym, 0.2, (0.62 if b % 2 == 0 else 0.74) * v, 'mute', 'down', 4.0)
            if ghosts and b % 2 == 1:
                self.strum(b + 0.75, sym, 0.12, 0.34 * v, 'mute', 'up', 3.0, strings=[2, 3])

    # ───────────────────────────── sections ─────────────────────────────

    def hook(self, var: str):
        """4 bars. A minor: Am | G E7 | F E7 | Am. The organ states the hook.
        var: 'open' (commercial top: timbalero joins at bar 3), 'a1', 'a2' (guitar harmony), 'a3', 'last'."""
        self.section(f'hook-{var}', 'Hook (A minor)', 16)
        reg = 'lead_bright' if var in ('a3', 'last') else 'lead'
        chords = [[(0, 'Am')], [(0, 'G'), (2, 'E7')], [(0, 'F'), (2, 'E7')], [(0, 'Am')]]
        sym_at = [lambda b: 'Am', lambda b: 'G' if b < 2 else 'E7', lambda b: 'F' if b < 2 else 'E7', lambda b: 'Am']
        first_sync = 'summer_exterior' if var == 'open' else None
        # ── organ: the hook ──
        hook1 = [(0, .5, 'A5', {'sync': first_sync, 'v': .9}), (.5, .5, 'E5'), (1, .5, 'A5'), (1.5, 1.0, 'C6', {'vib': .7, 'grace': 1}),
                 (2.5, .5, 'B5'), (3, .5, 'A5'), (3.5, .5, 'E5')]
        hook2 = [(0, .5, 'G5'), (.5, .5, 'D5'), (1, .5, 'G5'), (1.5, 1.0, 'B5', {'vib': .7, 'grace': 2}), (2.5, .5, 'A5'),
                 (3, .25, 'G#5'), (3.25, .25, 'A5'), (3.5, .5, 'B5')]
        t3 = 2 / 3
        hook3 = [(0, .5, 'A5', {'sync': 'legacy_fans_slow' if var == 'open' else None}), (.5, .5, 'E5'), (1, .5, 'A5'),
                 (1.5, .5, 'C6'), (2, t3, 'B5'), (2 + t3, t3, 'G#5', {'sync': 'window_seal' if var == 'open' else None}),
                 (2 + 2 * t3, t3, 'E5')]
        hook4 = [(0, 1.6, 'A5', {'vib': 1.0, 'sync': 'panel_dock' if var == 'open' else None})]
        if var in ('a2', 'last'):
            hook4 = [(0, 1.0, 'A5', {'vib': 1.0}), (1.5, .25, 'E5'), (1.75, .25, 'A5'), (2, .5, 'C6'), (2.5, .5, 'B5'),
                     (3, .5, 'A5')]
        for i, mel in enumerate([hook1, hook2, hook3, hook4]):
            self.bar('hook', chords[i])
            self.melody('organ', mel, reg=reg, vel=.82)
            # in a2/last the guitar doubles the hook a sixth below (requinto harmony) in bars 1-3
            if var in ('a2', 'last') and i < 3:
                for b, d, ptc, *o in mel:
                    low = {'A5': 'C5', 'E5': 'G4', 'C6': 'E5', 'B5': 'D5', 'G5': 'B4', 'D5': 'F4', 'G#5': 'B4'}.get(ptc)
                    if low:
                        self.add('gtr_lead', b, min(d, .45), low, .55, '', string=4 if P(low) >= 59 else 3)
            # ── bass ──
            bass = [
                [(0, .8, 'A1', .92), (1.5, .3, 'A2', .5, 'ghost'), (2, .8, 'E2', .84), (3.5, .4, 'F#1', .7)],
                [(0, .8, 'G1', .9), (1.5, .3, 'G2', .5, 'ghost'), (2, .8, 'E1', .86), (3, .4, 'B1', .62), (3.5, .4, 'E1', .7)],
                [(0, .8, 'F1', .9), (1.5, .3, 'F2', .5, 'ghost'), (2, .8, 'E1', .86), (3.5, .4, 'G#1', .72)],
                [(0, .8, 'A1', .92), (1.5, .3, 'A2', .5, 'ghost'), (2, .8, 'E2', .82), (3.5, .4, 'G1', .7)],
            ][i]
            if i == 3 and var == 'open':
                bass = [(0, .8, 'A1', .92), (1.5, .3, 'A2', .5, 'ghost'), (2, .8, 'E2', .82),
                        (3, 1 / 3, 'E2', .8), (3 + 1 / 3, 1 / 3, 'G2', .82, '', 'fan_start'), (3 + 2 / 3, 1 / 3, 'G#2', .85)]
            if i == 3 and var == 'a3':
                bass = [(0, .8, 'A1', .92), (1.5, .3, 'A2', .5, 'ghost'), (2, .5, 'E2', .82), (2.5, .25, 'D2', .6),
                        (3, .25, 'C2', .7), (3.25, .25, 'B1', .65), (3.5, .5, 'E1', .8)]
            for item in bass:
                b, d, ptc, v = item[:4]
                art = item[4] if len(item) > 4 else ''
                self.add('bass', b, d, ptc, v, art, item[5] if len(item) > 5 else None)
            # ── rhythm section ──
            self.chucks(sym_at[i], v=0.85 if (var == 'open' and i < 2) else 1.0)
            last = 'll' if i == 3 else 'lss'
            self.guiro_bar(0.8, last=last)
            self.congas_bar('a' if i % 2 == 0 else 'b')
            self.kick_bar(0.9 if var != 'open' or i >= 2 else 0.75)
            if var != 'open' or i >= 2:
                self.cowbell_bar(extra=i % 2 == 1)
            # timbalero
            if i == 1 and var == 'open':
                for k, b in enumerate([3.0, 3.25, 3.5, 3.75]):  # into the removal: ta-ka-ta-ka (sixteenths on beat 4)
                    self.add('timbales', b, .12, 0, .62 + .08 * k, 'rim' if k % 2 == 0 else 'open', drum='macho' if k < 2 else 'hembra')
            if i == 1 and var != 'open':
                self.add('timbales', 3.5, .3, 0, .7, 'rim', drum='macho')
            if i == 2:
                self.add('timbales', 0, .5, 0, .85 if var == 'open' else .7, 'rim', drum='macho',
                         sync=None)
            if i == 3:
                self.add('timbales', 0, .6, 0, .75, 'open', drum='hembra')
                if var == 'open':
                    # triplet fill on beat 4: the outdoor fan spins up on its second stroke
                    for k, (b, dr) in enumerate([(3, 'macho'), (3 + 1 / 3, 'macho'), (3 + 2 / 3, 'hembra')]):
                        self.add('timbales', b, .2, 0, .78 + .07 * k, 'rim' if k < 2 else 'open', drum=dr,
                                 sync='fan_start' if k == 1 else None)
                elif var in ('a1', 'a2', 'a3', 'last'):
                    for k, b in enumerate([3, 3.25, 3.5, 3.75]):
                        self.add('timbales', b, .15, 0, .6 + .08 * k, 'open' if k % 2 else 'rim', drum='macho' if k < 2 else 'hembra')
            # guitar answers (requinto) in the space after the hook's long notes
            if i == 3:
                if var == 'open':
                    self.add('gtr_lead', .25, .9, 'E6', .7, 'harm', 'head_ready', string=5)
                    self.add('gtr_lead', .25, .9, 'A5', .55, 'harm', None, string=4)
                    lick = [(1.5, .25, 'E5', 'C5'), (1.75, .25, 'D5', 'B4'), (2, .5, 'C5', 'A4'), (2.5, .25, 'B4', 'G#4'),
                            (2.75, .25, 'C5', 'A4')]
                elif var == 'a1':
                    lick = [(1.5, .25, 'A5', 'E5'), (1.75, .25, 'G5', 'D5'), (2, .25, 'F5', 'C5'), (2.25, .25, 'E5', 'B4'),
                            (2.5, .5, 'E5', 'C5'), (3, .5, 'D5', 'B4')]
                else:
                    lick = []
                for b, d, hi, lo in lick:
                    self.add('gtr_lead', b, d, hi, .66, '', None, string=5 if P(hi) >= 64 else 4)
                    self.add('gtr_lead', b, d, lo, .52, '', None, string=4 if P(hi) >= 64 else 3)
            self.end_bar()
        self.swell += [(self.pos - 16, 0.84), (self.pos - 0.1, 0.9)]

    def corte(self, var='c'):
        """2/4 bar: an A7 ensemble hit on the downbeat, the band breathes, the organ runs up into the bridge."""
        self.section('corte', 'Corte (2/4)', 2)
        self.bar('corte', [(0, 'A7')], beats=2)
        sync = 'section_cut' if var == 'c' else None
        self.add('bass', 0, .45, 'A1', .95, '', sync)
        self.add('bass', 0, .45, 'A2', .5, 'ghost')
        self.chord_organ(0, .4, 'A7', .9, 'stab', 'comp', sync, top='C#5')
        self.strum(0, 'A7', .4, .62, '', 'down', 9.0, sync=sync)
        self.add('timbales', 0, .6, 0, .95, 'rim', drum='macho', sync=sync)
        self.add('timbales', 0, .6, 0, .7, 'open', drum='hembra')
        self.add('cowbell', 0, .2, 0, .9, 'mouth')
        self.add('congas', 0, .4, 0, .9, 'slap', drum='conga')
        self.add('congas', 0, .4, 0, .7, 'bass', drum='tumba')
        self.add('kick', 0, .3, 0, .85)
        self.add('guiro', 1.0, .9, 0, .55, 'long')   # one slow scrape: the breath of air
        run = ['C#5', 'E5', 'G5', 'A5', 'C#6', 'D6']
        for k, ptc in enumerate(run[:5]):
            self.add('organ', 1.0 + k * 0.2, 0.18, ptc, .78 + .03 * k, '', None, reg='airy')
        self.end_bar(2)
        self.swell += [(self.pos - 2, 0.95), (self.pos - 1.0, 0.72), (self.pos - 0.05, 0.82)]

    def bridge(self, var='c'):
        """4 bars. Cool half: Dm7 G7 | Cmaj7 E7 (organ unfurls, guitar echoes it). Warm half: F G | E7sus4 E7 (the hook
        cell returns low and round over the season change). var 'c' = commercial (sync flags), 'x' = extended."""
        c = var == 'c'
        self.section('puente', 'Bridge: cool → warm', 16)
        # ── bar 5: Dm7 | G7 ──
        self.bar('puente-cool', [(0, 'Dm7'), (2, 'G7')])
        self.melody('organ', [(0, .25, 'D5', {'v': .6}), (.5, .25, 'F5', {'sync': 'living_cool' if c else None}),
                              (.75, .25, 'A5'), (1, 1.0, 'D6', {'vib': 1.0, 'grace': 2}), (2, .25, 'C6'), (2.25, .25, 'D6')], reg='airy', vel=.78)
        for b, d, ptc, s in [(2.5, .25, 'B4', 'bedroom_cool'), (2.75, .25, 'D5', None), (3, .5, 'G5', None), (3.5, .25, 'F5', None)]:
            self.add('gtr_lead', b, d, ptc, .66, '', s if c else None, string=5 if P(ptc) >= 64 else 4)
        for b, d, ptc, v in [(0, .8, 'D2', .88), (1.5, .3, 'A1', .55), (2, .8, 'G1', .85), (3.5, .4, 'B1', .66)]:
            self.add('bass', b, d, ptc, v)
        self.chord_organ(0, 1.9, 'Dm7', .55, '', 'airy'); self.chord_organ(2, 1.9, 'G7', .55, '', 'airy')
        self.chucks(lambda b: 'Dm7' if b < 2 else 'G7', v=.85)
        self.guiro_bar(.72); self.congas_bar('light'); self.cascara_bar(0); self.kick_bar(.8)
        self.end_bar()
        # ── bar 6: Cmaj7 | E7 ──
        self.bar('puente-cool', [(0, 'Cmaj7'), (2, 'E7')])
        self.melody('organ', [(.5, .25, 'E5'), (.75, .25, 'G5'), (1, 1.0, 'B5', {'vib': 1.0}), (2, .25, 'A5'), (2.25, .25, 'B5')],
                    reg='airy', vel=.78)
        for b, d, ptc in [(2.5, .25, 'G#4'), (2.75, .25, 'B4'), (3, .5, 'E5')]:
            self.add('gtr_lead', b, d, ptc, .64, '', None, string=5 if P(ptc) >= 64 else 4)
        for b, d, ptc, v in [(0, .8, 'C2', .86), (1.5, .3, 'G1', .55), (2, .8, 'E1', .86), (3, .4, 'G#1', .64), (3.5, .4, 'B1', .66)]:
            self.add('bass', b, d, ptc, v)
        self.chord_organ(0, 1.9, 'Cmaj7', .55, '', 'airy'); self.chord_organ(2, 1.4, 'E7', .55, '', 'airy')
        self.chucks(lambda b: 'Cmaj7' if b < 2 else 'E7', v=.85)
        self.guiro_bar(.74, last='ll'); self.congas_bar('light'); self.cascara_bar(1); self.kick_bar(.8)
        # fill into the season change: descending sixteenths, macho to hembra
        for k, (b, dr, art) in enumerate([(3.0, 'macho', 'rim'), (3.25, 'macho', 'open'), (3.5, 'hembra', 'open'), (3.75, 'hembra', 'open')]):
            self.add('timbales', b, .15, 0, .6 + .07 * k, art, drum=dr)
        self.end_bar()
        # ── bar 7: F | G (warm) ──
        self.bar('puente-warm', [(0, 'F'), (2, 'G')])
        self.melody('organ', [(0, .5, 'C5', {'sync': 'season_change' if c else None}), (.5, .5, 'A4'), (1, .5, 'C5'),
                              (1.5, .5, 'F5', {'sync': 'lamps_on' if c else None}), (2, .5, 'D5'), (2.5, .5, 'B4'), (3, .5, 'D5'),
                              (3.5, .5, 'G5')], reg='warm', vel=.84)
        for b, d, ptc, v, s in [(0, .8, 'F1', .9, None), (1.5, .3, 'C2', .55, None), (2, .5, 'G1', .86, None),
                                (3, .25, 'G1', .62, None), (3.25, .25, 'A1', .7, 'living_heat'), (3.5, .25, 'B1', .74, None),
                                (3.75, .25, 'D2', .78, None)]:
            self.add('bass', b, d, ptc, v, '', s if c else None)
        self.chord_organ(0, .2, 'F', .5); self.chord_organ(.5, .2, 'F', .62); self.chord_organ(1.5, .2, 'F', .62)
        self.chord_organ(2.5, .2, 'G', .62); self.chord_organ(3.5, .2, 'G', .62)
        self.chucks(lambda b: 'F' if b < 2 else 'G')
        self.guiro_bar(.82); self.congas_bar('a'); self.cowbell_bar(.85); self.kick_bar()
        self.add('timbales', 0, .6, 0, .8, 'open', drum='hembra')
        self.end_bar()
        # ── bar 8: E7sus4 | E7 ──
        self.bar('puente-warm', [(0, 'E7sus4'), (2, 'E7')])
        self.melody('organ', [(0, .5, 'E5'), (.5, .5, 'A5'), (1, 1.0, 'B5', {'vib': .9}), (2, .5, 'G#5'), (2.5, .5, 'B5'),
                              (3, .5, 'D6'), (3.5, .5, 'C6')], reg='warm', vel=.84)
        for b, d, ptc in [(.5, .25, 'C5'), (.75, .25, 'E5'), (1, .5, 'A5')]:
            self.add('gtr_lead', b, d, ptc, .6, '', 'bedroom_heat' if (c and b == .5) else None, string=5 if P(ptc) >= 64 else 4)
        for b, d, ptc, v in [(0, .8, 'E2', .88), (1.5, .3, 'B1', .55), (2, .8, 'E1', .86), (3, .4, 'G#1', .66), (3.5, .4, 'B1', .7)]:
            self.add('bass', b, d, ptc, v)
        self.chord_organ(.5, .2, 'E7sus4', .62); self.chord_organ(1.5, .2, 'E7sus4', .62)
        self.chord_organ(2.5, .2, 'E7', .66); self.chord_organ(3.5, .2, 'E7', .7)
        self.chucks(lambda b: 'E7sus4' if b < 2 else 'E7')
        self.guiro_bar(.84, last='ll'); self.congas_bar('b'); self.cowbell_bar(.9, extra=True); self.kick_bar()
        self.add('timbales', 3.5, .2, 0, .72, 'rim', drum='macho')
        self.end_bar()
        b0 = self.pos - 16
        self.swell += [(b0, 0.7), (b0 + 3, 0.86), (b0 + 7.9, 0.82), (b0 + 8, 0.88), (b0 + 15.9, 0.95)]
        self.comp_swell += [(b0, 0.55), (b0 + 7.9, 0.6), (b0 + 8, 0.85), (b0 + 15.9, 0.9)]

    def energy(self, var='c'):
        """Breakdown in A minor. Bar 1: the heavy feed (low stabs, cáscara). On 4a the band thins to a thread: one high organ
        note and the güiro. Bar 2: the lean groove returns; the timbalero builds into the final. var 'x' doubles it."""
        c = var == 'c'
        nb = 2 if c else 4
        self.section('energia', 'Energy break', 4 * nb)
        for k in range(nb):
            first = k == 0 or (not c and k == 2)
            build = k == nb - 1
            sym2 = 'E7' if build else 'Am'
            self.bar('energia', [(0, 'Am')] if not build else [(0, 'Am'), (2, 'E7')])
            if first:
                # heavy: low organ stabs and a thumbed bass
                for b in [.5, 1.5, 2.5]:
                    self.chord_organ(b, .22, 'Am', .74, 'stab', 'comp')
                self.chord_organ(2.0, .22, 'Am', .66, 'stab', 'comp')
                for b, d, ptc, v, art in [(0, .5, 'A1', .95, 'thumb'), (.75, .25, 'A1', .6, 'thumb'), (1.5, .4, 'C2', .75, 'thumb'),
                                          (2, .5, 'E1', .9, 'thumb'), (3, .5, 'A1', .78, 'thumb')]:
                    self.add('bass', b, d, ptc, v, art, 'energy_cut' if (c and b == 0) else None)
                self.cascara_bar(0 if k == 0 else 1, .95)
                self.congas_bar('energy')
                self.guiro_bar(.7, last='lss')
                self.kick_bar(.8, beats=(0, 1, 2, 3))
                self.chucks(lambda b: 'Am', v=.7, ghosts=False, beats=3)
                # the thread: a single high note from 4a, pianissimo, until the next bar's second beat
                self.add('organ', 2 + 2 / 3, 2.6, 'E6', .6, '', 'heat_pump_comparison' if c else None, reg='thread', vib=1.0)
                for b, d, ptc in [(3.5, .125, 'E4'), (3.625, .125, 'A4'), (3.75, .125, 'C5'), (3.875, .125, 'E5')]:
                    self.add('gtr_lead', b, d, ptc, .5 + .04 * (b - 3.5) * 8, '',
                             'outdoor_heat_gathered' if (c and b == 3.5) else None, string=4 if P(ptc) < 64 else 5)
            else:
                # lean: bass on 1 and 3 only, light hands, cáscara, guitar chucks
                bass = [(0, .45, 'A1', .85), (2, .45, 'E1' if not build else 'E1', .8)]
                if build:
                    bass += [(2.5, .25, 'G#1', .7), (3, .25, 'B1', .75), (3.5, .25, 'D2', .8), (3.75, .25, 'E2', .85)]
                for b, d, ptc, v in bass:
                    self.add('bass', b, d, ptc, v, '', 'reduced_demand_settle' if (c and b == 0 and not build and False) else None)
                self.cascara_bar(1 if k % 2 else 0, .85)
                self.congas_bar('light', .9)
                self.guiro_bar(.72, last='ll' if build else 'lss')
                self.kick_bar(.7)
                self.chucks(lambda b, s=sym2: 'Am' if b < 2 else s, v=.75, ghosts=True)
                if build:
                    # abanico: a rimshot roll swelling into the final downbeat
                    for j in range(10):
                        b = 2 + j * 0.125
                        self.add('timbales', b, .1, 0, .38 + .045 * j, 'rim' if j % 2 == 0 else 'open',
                                 drum='macho' if j < 6 else 'hembra')
                    for j, b in enumerate([3.25, 3.5, 3.75]):
                        self.add('timbales', b, .15, 0, .8 + .05 * j, 'rim', drum='macho')
                    self.chord_organ(3.5, .22, 'E7', .72, 'stab', 'comp')
                    self.chord_organ(3.75, .22, 'E7', .8, 'stab', 'comp')
                    self.melody('organ', [(2, .25, 'E5'), (2.25, .25, 'G#5'), (2.5, .25, 'B5'), (2.75, .25, 'D6'),
                                          (3, .5, 'E6', {'vib': .5})], reg='lead_bright', vel=.8)
                if c:
                    self.add('gtr_lead', 1, .5, 'A4', .52, '', 'reduced_demand_settle', string=4)
                    self.add('gtr_lead', 1, .5, 'E5', .48, '', None, string=5)
            self.end_bar()
        b0 = self.pos - 4 * nb
        self.swell += [(b0, 0.62), (self.pos - 2.2, 0.62), (self.pos - 0.6, 0.95)]
        self.comp_swell += [(b0, 0.8), (self.pos - 0.1, 0.92)]

    def final(self, var='c'):
        """2 bars: the hook returns (bar 1); the band plays the hook's triplet cadence in unison and lands on Am6/9."""
        c = var == 'c'
        self.section('final', 'Final: hook and ending', 8)
        self.bar('final', [(0, 'Am')])
        self.melody('organ', [(0, .5, 'A5', {'sync': 'hero_cut' if c else None, 'v': .92}), (.5, .5, 'E5'), (1, .5, 'A5'),
                              (1.5, 1.0, 'C6', {'vib': .8, 'grace': 1}), (2.5, .5, 'B5'), (3, .5, 'A5'), (3.5, .5, 'B5')], reg='lead_bright', vel=.86)
        for b, d, ptc in [(0, .5, 'C5'), (.5, .5, 'G4'), (1, .5, 'C5'), (1.5, 1.0, 'E5'), (2.5, .5, 'D5'), (3, .5, 'C5'), (3.5, .5, 'D5')]:
            self.add('gtr_lead', b, d, ptc, .5, '', None, string=4 if P(ptc) < 64 else 5)
        for b, d, ptc, v in [(0, .8, 'A1', .95), (1.5, .3, 'A2', .55), (2, .8, 'E2', .86), (3.5, .4, 'E1', .78)]:
            self.add('bass', b, d, ptc, v, '', 'hero_cut' if (c and b == 0) else None)
        self.chucks(lambda b: 'Am')
        self.guiro_bar(.84); self.congas_bar('hot'); self.cowbell_bar(1.0, extra=True); self.kick_bar(1.0)
        self.add('timbales', 0, .6, 0, .95, 'rim', drum='macho', sync='hero_cut' if c else None)
        self.add('timbales', 0, .6, 0, .7, 'open', drum='hembra')
        self.end_bar()
        # ending bar: E7 triplets in unison, then Am6/9 on beat 3, left to ring
        self.bar('final', [(0, 'E7'), (2, 'Am6/9')])
        t3 = 2 / 3
        for k, ptc in enumerate(['B5', 'G#5', 'E5']):
            self.add('organ', k * t3, t3 * 0.8, ptc, .86, '', None, reg='lead_bright')
            self.chord_organ(k * t3, t3 * 0.5, 'E7', .72 + .05 * k, 'stab', 'comp')
            self.strum(k * t3, 'E7', .25, .55 + .04 * k, '', 'down', 6.0)
            self.add('timbales', k * t3, .2, 0, .8 + .05 * k, 'rim', drum='macho' if k < 2 else 'hembra')
            self.add('congas', k * t3, .3, 0, .78, 'slap' if k < 2 else 'open', drum='conga')
            self.add('bass', k * t3, t3 * 0.7, ['E2', 'G#1', 'B1'][k], .85)
        self.guiro_beat(0, .8, 'l'); self.guiro_beat(1, .7, 'l')
        self.add('organ', 2, 1.75, 'A5', .9, '', 'button' if c else None, reg='lead_bright', vib=1.0)
        self.chord_organ(2, 1.75, 'Am6/9', .78, '', 'comp')
        self.add('organ_comp', 2, 1.75, 'E4', .7, '', None, reg='comp')
        self.strum(2, 'Am6/9', 1.8, .6, '', 'down', 14.0, part='gtr_rhythm')
        self.add('bass', 2, 1.8, 'A1', .95)
        self.add('timbales', 2, .9, 0, .95, 'rim', drum='macho')
        self.add('timbales', 2, .9, 0, .8, 'open', drum='hembra')
        self.add('cowbell', 2, .2, 0, .9, 'mouth')
        self.add('congas', 2, .5, 0, .9, 'open', drum='tumba')
        self.add('congas', 2, .5, 0, .7, 'slap', drum='conga')
        self.add('kick', 2, .4, 0, .9)
        self.add('guiro', 2, .5, 0, .7, 'long')
        self.end_bar()
        b0 = self.pos - 8
        self.swell += [(b0, 0.98), (b0 + 6, 1.0), (b0 + 7.2, 0.9), (b0 + 7.9, 0.75)]
        self.comp_swell += [(b0, 0.9), (b0 + 7.0, 0.85), (b0 + 7.9, 0.7)]

    # ── extended-only sections ──
    def intro(self):
        """2 bars: the percussion starts the record, bass and guitar join, the timbalero calls the band in."""
        self.section('intro', 'Intro', 8)
        for k in range(2):
            self.bar('intro', [(0, 'Am')])
            self.guiro_bar(.78 if k else .7)
            self.congas_bar('a' if k == 0 else 'b', .9)
            if k == 1:
                for b, d, ptc, v in [(0, .8, 'A1', .9), (1.5, .3, 'A2', .5), (2, .8, 'E2', .84), (3, .25, 'E2', .6),
                                     (3.25, .25, 'G2', .66), (3.5, .25, 'G#2', .72)]:
                    self.add('bass', b, d, ptc, v)
                self.chucks(lambda b: 'Am', v=.8)
                self.kick_bar(.8)
                for j, b in enumerate([3, 3.25, 3.5, 3.625, 3.75, 3.875]):
                    self.add('timbales', b, .12, 0, .55 + .06 * j, 'rim' if j % 2 == 0 else 'open', drum='macho' if j < 3 else 'hembra')
                self.melody('organ', [(3, .12, 'A4'), (3.125, .12, 'B4'), (3.25, .12, 'C5'), (3.375, .12, 'D5'), (3.5, .12, 'E5'),
                                      (3.625, .12, 'F5'), (3.75, .12, 'G5'), (3.875, .1, 'G#5')], reg='lead', vel=.7)
            else:
                self.cascara_bar(0, .8)
            self.end_bar()
        self.swell += [(self.pos - 8, 0.7), (self.pos - 0.1, 0.85)]

    def solos(self):
        """8 bars over the hook changes: requinto (guitar, thirds) answers the organ, then the organ takes four hot bars."""
        self.section('solos', 'Solos: requinto, then organ', 32)
        chords = [[(0, 'Am')], [(0, 'G'), (2, 'E7')], [(0, 'F'), (2, 'E7')], [(0, 'Am')]] * 2
        sym_at = [lambda b: 'Am', lambda b: 'G' if b < 2 else 'E7', lambda b: 'F' if b < 2 else 'E7', lambda b: 'Am'] * 2
        bass = [
            [(0, .8, 'A1', .92), (1.5, .3, 'A2', .5, 'ghost'), (2, .8, 'E2', .84), (3.5, .4, 'F#1', .7)],
            [(0, .8, 'G1', .9), (1.5, .3, 'G2', .5, 'ghost'), (2, .8, 'E1', .86), (3, .4, 'B1', .62), (3.5, .4, 'E1', .7)],
            [(0, .8, 'F1', .9), (1.5, .3, 'F2', .5, 'ghost'), (2, .8, 'E1', .86), (3.5, .4, 'G#1', .72)],
            [(0, .8, 'A1', .92), (1, .3, 'C2', .55), (1.5, .3, 'A2', .5, 'ghost'), (2, .8, 'E2', .82), (3, .25, 'D2', .6), (3.5, .4, 'G1', .7)],
        ]
        # requinto in thirds (hi, lo)
        req = [
            [(0, .25, 'E5', 'C5'), (.25, .25, 'E5', 'C5'), (.5, .5, 'A5', 'E5'), (1.5, .25, 'G5', 'E5'), (1.75, .25, 'A5', 'F5'),
             (2, .5, 'G5', 'E5'), (2.5, .5, 'E5', 'C5'), (3, .5, 'D5', 'B4'), (3.5, .5, 'C5', 'A4')],
            [(0, .5, 'B4', 'G4'), (.5, .25, 'D5', 'B4'), (.75, .25, 'G5', 'D5'), (1, .5, 'B5', 'G5'), (1.5, .5, 'A5', 'F5'),
             (2, .25, 'G#5', 'E5'), (2.25, .25, 'B5', 'G#5'), (2.5, .5, 'D6', 'B5'), (3, 1, 'B5', 'G#5')],
            [(0, .25, 'C6', 'A5'), (.25, .25, 'A5', 'F5'), (.5, .25, 'F5', 'C5'), (.75, .25, 'A5', 'F5'), (1, .5, 'C6', 'A5'),
             (1.5, .5, 'A5', 'F5'), (2, 2 / 3, 'B5', 'G#5'), (2 + 2 / 3, 2 / 3, 'G#5', 'E5'), (2 + 4 / 3, 2 / 3, 'E5', 'B4')],
            [(0, 1.5, 'A5', 'E5'), (2, .25, 'C5', 'A4'), (2.25, .25, 'E5', 'C5'), (2.5, .5, 'A5', 'E5')],
        ]
        org = [
            [(0, .25, 'E5'), (.25, .25, 'E5'), (.5, .25, 'A5'), (.75, .25, 'E5'), (1, .25, 'C6'), (1.25, .25, 'A5'), (1.5, .5, 'E6', {'vib': .6}),
             (2, .25, 'D6'), (2.25, .25, 'C6'), (2.5, .25, 'B5'), (2.75, .25, 'A5'), (3, .5, 'C6'), (3.5, .5, 'A5')],
            [(0, .5, 'G5'), (.5, .5, 'D6'), (1, .25, 'B5'), (1.25, .25, 'D6'), (1.5, 1.0, 'G6', {'vib': 1.0, 'grace': 2}),
             (2.5, .25, 'F6'), (2.75, .25, 'E6'), (3, .25, 'D6'), (3.25, .25, 'B5'), (3.5, .5, 'G#5')],
            [(0, .25, 'A5'), (.25, .25, 'C6'), (.5, .25, 'F6'), (.75, .25, 'C6'), (1, .25, 'A5'), (1.25, .25, 'C6'), (1.5, .5, 'F6'),
             (2, 2 / 3, 'E6'), (2 + 2 / 3, 2 / 3, 'D6'), (2 + 4 / 3, 2 / 3, 'B5')],
            [(0, 2.0, 'A6', {'vib': 1.0, 'grace': 2}), (2.5, .25, 'E6'), (2.75, .25, 'C6'), (3, .25, 'A5'), (3.25, .25, 'E5'), (3.5, .5, 'A5')],
        ]
        for i in range(8):
            self.bar('solos', chords[i])
            for item in bass[i % 4]:
                b, d, ptc, v = item[:4]
                self.add('bass', b, d, ptc, v, item[4] if len(item) > 4 else '')
            self.chucks(sym_at[i])
            self.guiro_bar(.84, last='ll' if i % 4 == 3 else 'lss')
            self.congas_bar('hot' if i >= 4 else ('a' if i % 2 == 0 else 'b'))
            self.kick_bar()
            if i < 4:
                self.cascara_bar(i % 2, .9)
                for b, d, hi, lo in req[i]:
                    self.add('gtr_lead', b, d, hi, .7, '', None, string=5)
                    self.add('gtr_lead', b, d, lo, .55, '', None, string=4)
                # the organ comps under the guitar
                for b in [.5, 1.5, 2.5, 3.5]:
                    self.chord_organ(b, .2, sym_at[i](int(b)), .58, 'stab', 'comp')
            else:
                self.cowbell_bar(1.0, extra=True)
                self.melody('organ', org[i - 4], reg='lead_bright', vel=.86)
            if i == 3:
                for k, b in enumerate([3, 3.25, 3.5, 3.75]):
                    self.add('timbales', b, .15, 0, .62 + .07 * k, 'rim' if k % 2 == 0 else 'open', drum='macho' if k < 2 else 'hembra')
            if i == 7:
                self.add('timbales', 3, .2, 0, .8, 'rim', drum='macho'); self.add('timbales', 3.5, .2, 0, .85, 'rim', drum='macho')
            self.end_bar()
        b0 = self.pos - 32
        self.swell += [(b0, 0.8), (b0 + 15.9, 0.8), (b0 + 16, 0.95), (self.pos - 0.1, 1.0)]
        self.comp_swell += [(b0, 0.75), (b0 + 15.9, 0.75)]


def commercial() -> Arrangement:
    a = Arrangement('commercial', seed=2501)
    a.organ_reg.append((0, 'lead'))
    a.hook('open')
    a.corte('c')
    a.bridge('c')
    a.energy('c')
    a.final('c')
    assert abs(a.pos - 50) < 1e-9, a.pos
    return a


def extended() -> Arrangement:
    a = Arrangement('extended', seed=8202)
    a.intro()
    a.hook('a1')
    a.hook('a2')
    a.corte('x')
    a.bridge('x')
    a.hook('a3')
    a.energy('x')
    a.solos()
    a.corte('x')
    a.bridge('x')
    a.hook('last')
    a.final('x')
    return a
