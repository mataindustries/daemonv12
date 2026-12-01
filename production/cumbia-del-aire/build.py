#!/usr/bin/env python3
"""CUMBIA DEL AIRE: one command from the score to every deliverable.

    python3 production/cumbia-del-aire/build.py OUT_DIR [--only commercial|extended] [--no-encode]

Writes OUT_DIR/{delivery,score,reports}. Deterministic: same code, same tool versions -> same bytes
(the MP3 encoder runs in bit-exact mode). Never writes outside OUT_DIR.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import numpy as np  # noqa: E402

from cumbia import dsp, midi, mix, render, score  # noqa: E402
from cumbia.score import BEAT_S  # noqa: E402

FPS = 30
COMMERCIAL_SAMPLES = 25 * dsp.SR  # 750 frames at 30 fps = 25.000 s
STEM_ORDER = ['organ', 'organ_comp', 'bass', 'gtr_rhythm', 'gtr_lead', 'guiro', 'congas', 'timbales', 'cowbell', 'kick']
STEM_LABEL = {'organ': 'organ-lead', 'organ_comp': 'organ-chords', 'bass': 'bass', 'gtr_rhythm': 'guitar-rhythm',
              'gtr_lead': 'guitar-requinto', 'guiro': 'guiro', 'congas': 'congas', 'timbales': 'timbales',
              'cowbell': 'cowbell', 'kick': 'kick'}
TITLE = 'CUMBIA DEL AIRE'


def sha(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f'{cmd[0]} failed: {r.stderr[-2000:]}')
    return r


def encode_mp3(wav, mp3):
    run(['ffmpeg', '-hide_banner', '-nostdin', '-v', 'error', '-y', '-i', wav, '-codec:a', 'libmp3lame', '-b:a', '320k',
         '-map_metadata', '-1', '-fflags', '+bitexact', '-flags:a', '+bitexact', mp3])


def encode_flac(wav, flac):
    run(['ffmpeg', '-hide_banner', '-nostdin', '-v', 'error', '-y', '-i', wav, '-c:a', 'flac', '-compression_level', '8',
         '-sample_fmt', 's32', '-bits_per_raw_sample', '24', '-map_metadata', '-1', '-fflags', '+bitexact', flac])


def score_json(arr, perf):
    return {
        'title': TITLE, 'arrangement': arr.name, 'bpm': score.BPM, 'key': 'A minor', 'beat_seconds': BEAT_S,
        'note': 'Written score: beats from the top (quarter notes). pitch is MIDI; percussion pitch is 0 and the drum is '
                'in opts. sync marks a picture accent. performance: what was played (seconds, after humanisation).',
        'bars': [{'bar': i + 1, 'start_beat': b.start, 'beats': b.beats, 'section': b.section,
                  'chords': [{'beat': o, 'chord': c} for o, c in b.chords]} for i, b in enumerate(arr.bars)],
        'sections': arr.sections,
        'automation': {'organ_swell': arr.swell, 'organ_comp_swell': arr.comp_swell},
        'parts': {k: [{'beat': round(n.beat, 6), 'beats': round(n.dur, 6), 'pitch': n.pitch, 'vel': round(n.vel, 4),
                       'art': n.art, 'opts': n.p, **({'sync': n.sync} if n.sync else {})} for n in v]
                  for k, v in arr.parts.items()},
        'performance': {k: [{'t': round(e.t, 6), 'dur': round(e.dur, 6), 'midi': e.midi, 'vel': round(e.vel, 4),
                             'art': e.art, 'opts': e.p} for e in v] for k, v in perf.items()},
    }


def build(name, out, args, log):
    arr = score.commercial() if name == 'commercial' else score.extended()
    end_beats = arr.pos
    if name == 'commercial':
        n = COMMERCIAL_SAMPLES
        fade = 0.1
    else:
        n = int(round((end_beats * BEAT_S + 0.9) * dsp.SR))  # the last chord rings for ~1.9 s after its hit
        fade = 0.6
    work = os.path.join(out, 'work', name)
    os.makedirs(work, exist_ok=True)
    log(f'[{name}] {len(arr.bars)} bars, {end_beats} beats, {n} samples ({n / dsp.SR:.3f} s)')
    t0 = time.time()
    raw, perf, info = render.render_parts(arr, n, work, log=log)
    log(f'[{name}] instruments rendered in {time.time() - t0:.1f} s; mixing')
    tracks, sends = mix.process(raw)
    stems, gains = mix.balance(tracks, sends, n)
    bus = np.zeros((2, n))
    for k in STEM_ORDER:
        bus += stems[k]
    master, mstats = mix.master(bus, target_lufs=-14.0, ceiling_db=-1.5, fade_out_s=fade,
                                  silent_tail_s=0.02 if name == 'commercial' else 0.0, log=log)
    assert master.shape == (2, n)
    # ── delivery ──
    d = os.path.join(out, 'delivery', name)
    sd = os.path.join(d, 'stems')
    os.makedirs(sd, exist_ok=True)
    stem_name = 'CUMBIA-DEL-AIRE_25s' if name == 'commercial' else 'CUMBIA-DEL-AIRE_extended'
    wav = os.path.join(d, f'{stem_name}_master_48k24.wav')
    clipped = dsp.write_wav24(wav, master, dither_seed=arr.seed)
    files = {'master_wav': wav}
    if not args.no_encode:
        mp3 = os.path.join(d, f'{stem_name}_audition_320k.mp3')
        encode_mp3(wav, mp3)
        files['audition_mp3'] = mp3
    stem_files = {}
    # stems are delivered at one common gain (recorded below) chosen so the loudest stem peaks at -1 dBFS or lower;
    # summed at unity they reproduce the pre-master bus times that gain
    peak = max(float(np.max(np.abs(stems[k]))) for k in STEM_ORDER)
    stem_scale = min(1.0, dsp.db2a(-1.0) / peak)
    for i, k in enumerate(STEM_ORDER):
        p = os.path.join(sd if name == 'commercial' else work, f'{i + 1:02d}-{STEM_LABEL[k]}.wav')
        c = dsp.write_wav24(p, stems[k] * stem_scale)
        if c:
            raise RuntimeError(f'stem {k} clips ({c} samples): lower its target')
        if name == 'extended':
            fl = os.path.join(sd, f'{i + 1:02d}-{STEM_LABEL[k]}.flac')
            encode_flac(p, fl)
            p = fl
        stem_files[k] = p
    # ── score ──
    sc = os.path.join(out, 'score')
    os.makedirs(sc, exist_ok=True)
    with open(os.path.join(sc, f'{name}.score.json'), 'w') as f:
        json.dump(score_json(arr, perf), f, indent=1)
    markers = sorted({(n_.beat, n_.sync) for v in arr.parts.values() for n_ in v if n_.sync})
    written = {k: [(n_.beat, n_.dur, n_.pitch, n_.vel, n_.art, n_.p) for n_ in v] for k, v in arr.parts.items()}
    played = {k: [(e.t / BEAT_S, e.dur / BEAT_S, e.midi, e.vel, e.art, e.p) for e in v] for k, v in perf.items()}
    midi.write(os.path.join(sc, f'{name}.score.mid'), TITLE, arr.bars, arr.sections, markers, written, 'score')
    midi.write(os.path.join(sc, f'{name}.performance.mid'), TITLE, arr.bars, arr.sections, markers, played, 'performance')
    rs = info['congas']['score']
    with open(rs) as f:
        rack = json.load(f)
    with open(os.path.join(sc, f'{name}-congas.rack-score.json'), 'w') as f:
        json.dump(rack, f, indent=1)
    # analysis numbers for the reports
    meas = {
        'samples': int(n), 'seconds': n / dsp.SR, 'frames_30fps': n / dsp.SR * FPS, 'sample_rate': dsp.SR, 'bit_depth': 24,
        'clipped_samples': clipped, 'integrated_lufs': dsp.integrated_lufs(master), 'true_peak_dbtp': dsp.true_peak_db(master),
        'sample_peak_dbfs': float(dsp.a2db(np.max(np.abs(master)))), 'lra_lu': dsp.loudness_range(master),
        'max_short_term_lufs': float(np.max(dsp.short_term_lufs(master))), 'master_chain': mstats, 'stem_gain_db': gains,
        'stem_lufs': {k: dsp.integrated_lufs(stems[k]) for k in STEM_ORDER}, 'stem_scale_db': float(dsp.a2db(stem_scale)),
        'master_input_gain_db': mstats['input_gain_db'],
    }
    np.save(os.path.join(work, 'master.npy'), master)
    np.savez(os.path.join(work, 'stems.npz'), **stems)
    np.save(os.path.join(work, 'bus.npy'), bus * stem_scale)
    return {'arrangement': arr, 'perf': perf, 'files': files, 'stems': stem_files, 'measure': meas, 'rack': info['congas'],
            'n': n}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('out')
    ap.add_argument('--only', choices=['commercial', 'extended'])
    ap.add_argument('--no-encode', action='store_true')
    args = ap.parse_args()
    out = os.path.abspath(args.out)
    os.makedirs(out, exist_ok=True)
    log = lambda s: print(s, flush=True)
    results = {}
    for name in ['commercial', 'extended']:
        if args.only and args.only != name:
            continue
        results[name] = build(name, out, args, log)
    summary = {k: {'files': {kk: os.path.relpath(vv, out) for kk, vv in r['files'].items()},
                   'stems': {kk: os.path.relpath(vv, out) for kk, vv in r['stems'].items()},
                   'measure': r['measure'], 'rack': {kk: vv for kk, vv in r['rack'].items() if kk != 'score'}}
               for k, r in results.items()}
    summary['tools'] = {'python': platform.python_version(), 'numpy': np.__version__,
                        'scipy': __import__('scipy').__version__, 'numba': __import__('numba').__version__,
                        'node': run(['node', '--version']).stdout.strip(),
                        'ffmpeg': run(['ffmpeg', '-hide_banner', '-version']).stdout.splitlines()[0]}
    with open(os.path.join(out, 'build-summary.json'), 'w') as f:
        json.dump(summary, f, indent=1, default=float)
    for k, r in results.items():
        m = r['measure']
        log(f"[{k}] {m['seconds']:.3f} s  {m['integrated_lufs']:.2f} LUFS  {m['true_peak_dbtp']:.2f} dBTP  LRA {m['lra_lu']:.1f}")


if __name__ == '__main__':
    main()
