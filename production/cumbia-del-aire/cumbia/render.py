"""Render every part of an arrangement with its instrument (raw, pre-mix), at 48 kHz."""
from __future__ import annotations

import os
import time

import numpy as np

from . import dsp
from .instruments import congas, organ, perc, strings
from .perform import automation, perform
from .score import Arrangement


def render_parts(arr: Arrangement, n_total: int, work_dir: str, log=print) -> tuple[dict, dict, dict]:
    perf = perform(arr)
    raw: dict[str, np.ndarray] = {}
    info: dict = {}
    s = arr.seed
    def timed(name, fn):
        t0 = time.time(); r = fn(); log(f'  {name:<12} {len(perf.get(name.split(":")[0], []))} events  {time.time() - t0:5.1f} s'); return r
    raw['organ'] = timed('organ', lambda: organ.organ(perf['organ'], n_total, registration='lead',
                                                     swell=automation(arr.swell, 0.85), drive=1.0, seed=s + 1))
    raw['organ_comp'] = timed('organ_comp', lambda: organ.organ(perf['organ_comp'], n_total, registration='comp',
                                                               swell=automation(arr.comp_swell, 0.8), drive=0.8, vib_cents=9.0,
                                                               vib_heavy=12.0, seed=s + 2))
    raw['bass'] = timed('bass', lambda: strings.bass(perf['bass'], n_total, seed=s + 3))
    raw['gtr_rhythm'] = timed('gtr_rhythm', lambda: strings.guitar(perf['gtr_rhythm'], n_total, seed=s + 4, pickup=0.12))
    raw['gtr_lead'] = timed('gtr_lead', lambda: strings.guitar(perf['gtr_lead'], n_total, seed=s + 5, pickup=0.2))
    raw['guiro'] = timed('guiro', lambda: perc.guiro(perf['guiro'], n_total, seed=s + 6))
    m, h = timed('timbales', lambda: perc.timbales(perf['timbales'], n_total, seed=s + 7))
    raw['timbales:macho'], raw['timbales:hembra'] = m, h
    raw['cowbell'] = timed('cowbell', lambda: perc.cowbell(perf['cowbell'], n_total, seed=s + 8))
    raw['kick'] = timed('kick', lambda: perc.kick(perf['kick'], n_total, seed=s + 9))
    c, t, cinfo = timed('congas', lambda: congas.congas(perf['congas'], n_total, os.path.join(work_dir, 'rack'), seed=s + 10,
                                                        title=f'{arr.name}-congas'))
    raw['congas:conga'], raw['congas:tumba'] = c, t
    info['congas'] = cinfo
    for k, v in raw.items():
        if not np.all(np.isfinite(v)):
            raise RuntimeError(f'non-finite audio in {k}')
    return raw, perf, info
