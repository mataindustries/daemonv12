"""Congas through the DaemonV12 Timbre Lab hand skin (organic-percussion/skin), rendered by the unchanged rack.

The score's conga events are written into a Signature Rack score (beats at 120 BPM, two parts: conga and tumba),
rendered in process by rack-bridge.ts with the Timbre Lab registered, read back as Float64 performances at 44.1 kHz
and resampled to 48 kHz with a polyphase Kaiser filter (160/147).
"""
from __future__ import annotations

import json
import os
import subprocess

import numpy as np
from scipy import signal

from .. import dsp
from . import Ev

HERE = os.path.dirname(os.path.abspath(__file__))
PROD = os.path.abspath(os.path.join(HERE, '..', '..'))
REPO = os.path.abspath(os.path.join(PROD, '..', '..'))
SKIN = 'organic-percussion/skin'
PITCH = {'conga': 'D4', 'tumba': 'A3'}


def rack_score(events: list[Ev], beat_s: float, title: str, seed: int, macro: float = 0.18) -> dict:
    parts = []
    for drum in ('conga', 'tumba'):
        notes = []
        for e in events:
            if e.p.get('drum', 'conga') != drum:
                continue
            notes.append([round(e.t / beat_s, 6), round(max(0.05, e.dur / beat_s), 6), PITCH[drum], round(min(1.0, e.vel), 4),
                          {'articulation': e.art or 'open'}])
        notes.sort(key=lambda n: n[0])
        parts.append({'id': drum, 'instrument': SKIN, 'macro': macro if drum == 'conga' else macro + 0.08,
                      'expression': 0.86, 'setup': {'seed': seed + (0 if drum == 'conga' else 17), 'spread': 0.25},
                      'controls': {'shell': 0.12 if drum == 'conga' else 0.2, 'buzz': 0.0}, 'notes': notes})
    last = max(e.t for e in events) / beat_s
    bars = int(last // 4) + 2
    return {'schema': 'daemonv12.signature-rack.score/1', 'title': title, 'bpm': round(60 / beat_s, 6), 'key': 'A minor',
            'seed': seed, 'tailSeconds': 1.5, 'sections': [{'id': 'all', 'bars': bars}], 'parts': parts}


def congas(events: list[Ev], n_total: int, work_dir: str, beat_s: float = 0.5, seed: int = 808, title='congas'):
    """Render conga and tumba (each stereo, (2, n_total)) through the Timbre Lab skin. Returns (conga, tumba, info)."""
    os.makedirs(work_dir, exist_ok=True)
    score = rack_score(events, beat_s, title, seed)
    sp = os.path.join(work_dir, f'{title}.rack-score.json')
    with open(sp, 'w') as f:
        json.dump(score, f, indent=1)
    od = os.path.join(work_dir, f'{title}.rack-out')
    r = subprocess.run(['node', os.path.join(PROD, 'rack-bridge.ts'), sp, od], cwd=REPO, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f'rack bridge failed: {r.stderr}')
    info = json.loads(r.stdout.strip().splitlines()[-1])
    out = []
    for drum in ('conga', 'tumba'):
        x, sr = dsp.read_wav(os.path.join(od, f'{drum}.f32.wav'))
        assert sr == 44100
        y = signal.resample_poly(x, 160, 147, axis=-1, window=('kaiser', 12.0))
        out.append(dsp.fit(y, n_total))
    info['score'] = sp
    return out[0], out[1], info
