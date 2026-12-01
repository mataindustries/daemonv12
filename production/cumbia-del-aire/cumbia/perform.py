"""Performance: turns the written score into what the band plays.

Each player has a feel (where they sit against the grid) and a hand (how much they wander), both seeded, so the
same score always gives the same performance:
- the bass sits a little behind on beats 1 and 3, the güiro's flicks lean (the "a" late, the "and" early),
- the conga taps lag like a swing, the tumba's open tone pushes into the next bar,
- the organist anticipates syncopated melody notes, chord keys land a few milliseconds apart,
- the rhythm guitarist pushes the off-beat chucks and strums across the strings.
Notes carrying a picture sync flag are played exactly on their written time.
"""
from __future__ import annotations

import numpy as np

from .instruments import Ev
from .score import BEAT_S, Arrangement

# part: (jitter ms, velocity spread)
HANDS = {'organ': (4.0, 0.04), 'organ_comp': (2.5, 0.05), 'bass': (4.0, 0.05), 'gtr_rhythm': (3.0, 0.07),
         'gtr_lead': (6.0, 0.06), 'guiro': (3.0, 0.08), 'congas': (4.0, 0.07), 'timbales': (2.5, 0.06),
         'cowbell': (2.0, 0.05), 'kick': (2.0, 0.04)}


def _frac(b):
    return round(b - np.floor(b + 1e-9), 4)


def feel_ms(part: str, n) -> float:
    f = _frac(n.beat)
    if part == 'bass':
        return 7.0 if f == 0.0 else 3.0
    if part == 'guiro':
        return {0.5: -4.0, 0.75: 9.0}.get(f, 0.0)
    if part == 'congas':
        if n.art == 'tap':
            return 6.0
        if n.p.get('drum') == 'tumba' and f == 0.5:
            return -5.0
        return 2.0 if n.art == 'slap' else 0.0
    if part == 'organ':
        return -6.0 if (f in (0.5, 0.75) and n.dur <= 0.5) else (-3.0 if n.dur >= 1.0 else 0.0)
    if part == 'organ_comp':
        return -4.0 if f == 0.5 else 0.0
    if part == 'gtr_rhythm':
        return -3.0 if f == 0.5 else 4.0
    if part == 'cowbell':
        return -2.0
    if part == 'kick':
        return 2.0
    return 0.0


def perform(arr: Arrangement) -> dict[str, list[Ev]]:
    out: dict[str, list[Ev]] = {}
    for k, (part, notes) in enumerate(arr.parts.items()):
        rng = np.random.default_rng(arr.seed * 100 + k)
        jit, vsp = HANDS[part]
        group_off: dict = {}
        evs = []
        for n in sorted(notes, key=lambda x: (x.beat, x.pitch)):
            key = round(n.beat, 6)
            if n.sync:
                off = 0.0
            elif part in ('gtr_rhythm', 'organ_comp') and key in group_off:
                off = group_off[key] + (rng.normal(0, 1.5) if part == 'organ_comp' else 0.0)
            else:
                off = feel_ms(part, n) + rng.normal(0, jit)
                group_off[key] = off
            off += n.p.get('strum_ms', 0.0)
            t = max(0.0, n.beat * BEAT_S + off / 1000.0)
            vel = float(np.clip(n.vel * (1 + vsp * rng.standard_normal()), 0.05, 1.0)) if not n.sync else n.vel
            p = {kk: vv for kk, vv in n.p.items() if kk not in ('strum_ms', 'grace')}
            if n.sync:
                p['sync'] = n.sync
            dur = n.dur * BEAT_S
            if part == 'organ' and n.dur <= 0.5 + 1e-9 and not n.p.get('legato'):
                dur *= 0.8 if n.dur > 0.3 else 0.86   # the organist lifts off short notes: the bounce
            if part == 'organ' and n.p.get('grace') and not n.sync:
                # crushed grace note from below, stolen from the previous note
                evs.append(Ev(max(0.0, t - 0.048), 0.05, float(n.pitch - n.p['grace']), vel * 0.8, '', {'reg': p.get('reg')} if p.get('reg') else {}))
            evs.append(Ev(t, dur, float(n.pitch), vel, n.art, p))
        out[part] = evs
    return out


def automation(points, default):
    """Score automation in beats -> seconds."""
    return [(b * BEAT_S, v) for b, v in points] if points else [(0.0, default)]
