#!/usr/bin/env python3
"""Technical QA and frame-accurate sync measurement for a CUMBIA DEL AIRE build.

    python3 production/cumbia-del-aire/qa.py BUILD_DIR EVENT_MAP.json [--repeat OTHER_BUILD_DIR]

Reads the delivered files (not the in-memory renders), measures them with this repository's own BS.1770 meter and,
independently, with FFmpeg's EBU R128 scanner, and measures each picture-sync gesture's onset in its stem.
Writes BUILD_DIR/reports/qa.json and BUILD_DIR/reports/sync.json.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import struct
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import numpy as np  # noqa: E402
from scipy import signal  # noqa: E402

from cumbia import dsp, score  # noqa: E402

FPS = 30
SYNC_STEM = {  # which instrument carries each sync gesture, and what the gesture is
    'summer_exterior': ('organ', 'first hook note A5 with the band downbeat'),
    'legacy_fans_slow': ('organ', 'hook restated as the timbalero joins (rimshot + cowbell)'),
    'window_seal': ('organ', 'quarter-note-triplet G#5 of the cadence (light floods the floor)'),
    'panel_dock': ('organ', 'hook resolves to A5 on the bar line'),
    'head_ready': ('gtr_lead', 'guitar harmonic "ting" E6/A5 (status light)'),
    'fan_start': ('timbales', 'second stroke of the timbal triplet fill; bass climbs E-G-G#'),
    'section_cut': ('timbales', 'A7 ensemble hit (corte): rimshot, bass, organ and guitar'),
    'living_cool': ('organ', 'bridge melody unfurls F5-A5-D6'),
    'bedroom_cool': ('gtr_lead', 'guitar echoes the unfurl, shorter (B4-D5-G5)'),
    'season_change': ('organ', 'warm registration, hook cell low (C5); harmony moves to F'),
    'lamps_on': ('organ', 'hook cell leaps up to F5'),
    'living_heat': ('bass', 'bass roll G-A-B-D rolls along the floor'),
    'bedroom_heat': ('gtr_lead', 'guitar answer C5-E5-A5'),
    'energy_cut': ('bass', 'energy break: heavy thumbed A1 and low organ stabs (the heavy feed draws from F514)'),
    'heat_pump_comparison': ('organ', 'stabs stop; one thin high E6 "thread" enters'),
    'outdoor_heat_gathered': ('gtr_lead', 'guitar arpeggio gathers into the next bar'),
    'reduced_demand_settle': ('gtr_lead', 'soft guitar dyad A4/E5 settles'),
    'hero_cut': ('timbales', 'hook returns, full band downbeat (rimshot, bass, organ A5)'),
    'button': ('organ', 'final Am6/9 hit, rings to the last frame'),
}
STEM_FILE = {'organ': '01-organ-lead', 'organ_comp': '02-organ-chords', 'bass': '03-bass', 'gtr_rhythm': '04-guitar-rhythm',
             'gtr_lead': '05-guitar-requinto', 'guiro': '06-guiro', 'congas': '07-congas', 'timbales': '08-timbales',
             'cowbell': '09-cowbell', 'kick': '10-kick'}
BAND = {'organ': (1500, 7000), 'gtr_lead': (1500, 7000), 'bass': (60, 1200), 'timbales': (1500, 9000)}


def sha(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for c in iter(lambda: f.read(1 << 20), b''):
            h.update(c)
    return h.hexdigest()


def wav_header(path):
    with open(path, 'rb') as f:
        d = f.read(64)
    tag, ch, sr, br, ba, bits = struct.unpack('<HHIIHH', d[20:36])
    size = os.path.getsize(path)
    return {'format_tag': tag, 'channels': ch, 'sample_rate': sr, 'bits': bits, 'data_bytes': size - 44,
            'samples': (size - 44) // (ch * bits // 8)}


def ffmpeg_r128(path):
    r = subprocess.run(['ffmpeg', '-hide_banner', '-nostdin', '-nostats', '-i', path, '-af', 'ebur128=peak=true:framelog=quiet',
                        '-f', 'null', '-'], capture_output=True, text=True)
    s = r.stderr[r.stderr.rfind('Summary:'):]
    g = lambda pat: float(re.search(pat, s).group(1))
    return {'I_lufs': g(r'I:\s+(-?[\d.]+) LUFS'), 'LRA_lu': g(r'LRA:\s+(-?[\d.]+) LU'),
            'true_peak_dbtp': g(r'True peak:\s+Peak:\s+(-?[\d.]+) dBFS')}


def decode(path):
    r = subprocess.run(['ffmpeg', '-hide_banner', '-nostdin', '-v', 'error', '-i', path, '-f', 'f32le', '-ac', '2', '-ar', '48000', '-'],
                       capture_output=True)
    return np.frombuffer(r.stdout, dtype='<f4').reshape(-1, 2).T.astype(np.float64)


def third_octaves(x):
    m = x.mean(axis=0)
    sp = np.abs(np.fft.rfft(m * np.hanning(m.size))) ** 2
    fr = np.fft.rfftfreq(m.size, 1 / dsp.SR)
    cs = np.cumsum(sp)
    fc = 25 * 2 ** (np.arange(0, 29) / 3)
    out = {}
    for c in fc:
        i0, i1 = np.searchsorted(fr, [c * 2 ** (-1 / 6), c * 2 ** (1 / 6)])
        out[f'{c:.0f}'] = 10 * np.log10((cs[i1] - cs[i0]) / max(1, i1 - i0) + 1e-30)
    top = max(out.values())
    return {k: round(v - top, 1) for k, v in out.items()}


def clicks(x, events):
    """Unexpected discontinuities: second-difference spikes far above the local level that are not within a few
    milliseconds of a performed note onset or release (where a pluck, key contact or mute is supposed to be)."""
    m = x.mean(axis=0)
    d2 = np.abs(np.diff(m, 2))
    w = 480
    loc = np.sqrt(np.convolve(d2 ** 2, np.ones(w) / w, mode='same')) + 1e-12
    cand = np.where((d2 > 10 * loc) & (d2 > 1e-4))[0]
    mask = np.zeros(d2.size, bool)
    for t, dur in events:
        for edge, (lo, hi) in ((t, (-0.002, 0.012)), (t + dur, (-0.004, 0.03))):
            a, b = int((edge + lo) * dsp.SR), int((edge + hi) * dsp.SR)
            mask[max(0, a):max(0, b)] = True
    return int(np.sum(~mask[cand]))


def onset(stem, t_nom, part, pitch):
    """Measured onset of one gesture: the 50 % point of the rise of its own band (a narrow band around the written
    pitch for pitched parts, 1.5-9 kHz for timbales), between the level just before and the peak just after.
    Zero-phase filtering, so the estimate is unbiased by the filter's group delay (bias ~ half the attack time)."""
    a = int((t_nom - 0.12) * dsp.SR); b = int((t_nom + 0.12) * dsp.SR)
    seg = stem[:, max(0, a):b].mean(axis=0)
    if part == 'bass':
        lo, hi = 1500.0, 4000.0   # the fingertip on the winding marks a bass onset
    elif pitch and part != 'timbales':
        f0 = 440.0 * 2 ** ((pitch - 69) / 12)
        lo, hi = f0 * 0.955, f0 * 1.045
    else:
        lo, hi = 1500.0, 9000.0
    y = signal.sosfiltfilt(signal.butter(3, [lo, hi], 'bandpass', fs=dsp.SR, output='sos'), seg)
    env = np.abs(signal.hilbert(y))
    c = int(0.12 * dsp.SR) if a >= 0 else int(t_nom * dsp.SR)
    pre = float(np.median(env[max(0, c - int(0.03 * dsp.SR)):max(1, c - int(0.008 * dsp.SR))])) if c > 400 else 0.0
    post = float(np.max(env[c:c + int(0.06 * dsp.SR)]))
    thr = pre + 0.5 * (post - pre)
    i0 = max(0, c - int(0.008 * dsp.SR))
    idx = i0 + int(np.argmax(env[i0:] > thr))
    return (max(0, a) + idx) / dsp.SR


def measure_sync(build, event_map):
    em = json.load(open(event_map))
    evf = {e['id']: e['frame'] for e in em['events']}
    evf['button'] = None
    sc = json.load(open(os.path.join(build, 'score', 'commercial.score.json')))
    nominal = {}
    for part, notes in sc['parts'].items():
        for n in notes:
            if 'sync' in n:
                nominal.setdefault(n['sync'], []).append((part, n['beat'] * score.BEAT_S, n['beat'], n['pitch']))
    stems = {}
    rows = []
    bars = sc['bars']
    def barbeat(beat):
        for i, b in enumerate(bars):
            if b['start_beat'] <= beat + 1e-9 < b['start_beat'] + b['beats']:
                return f"bar {i + 1}{' (2/4)' if b['beats'] == 2 else ''} beat {beat - b['start_beat'] + 1:.3g}"
        return '?'
    for sid, (part, gesture) in SYNC_STEM.items():
        cand = [c for c in nominal.get(sid, []) if c[0] == part] or nominal.get(sid, [])
        if not cand:
            continue
        part_, t_nom, beat, pitch = cand[0]
        if part_ not in stems:
            stems[part_], _ = dsp.read_wav(os.path.join(build, 'delivery', 'commercial', 'stems', STEM_FILE[part_] + '.wav'))
        t_meas = onset(stems[part_], t_nom, part_, pitch)
        fr = evf.get(sid if sid != 'section_cut' else 'section_cut')
        row = {'event': sid, 'picture_frame': fr, 'picture_s': None if fr is None else fr / FPS, 'musical_position': barbeat(beat),
               'instrument': part_, 'gesture': gesture, 'score_s': round(t_nom, 6), 'score_frame': round(t_nom * FPS, 3),
               'measured_onset_s': round(t_meas, 4), 'measured_frame': round(t_meas * FPS, 2)}
        if fr is not None:
            row['offset_ms'] = round((t_meas - fr / FPS) * 1000, 1)
            row['offset_frames'] = round((t_meas - fr / FPS) * FPS, 2)
        rows.append(row)
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('build'); ap.add_argument('event_map'); ap.add_argument('--repeat')
    a = ap.parse_args()
    B = os.path.abspath(a.build)
    rep = os.path.join(B, 'reports'); os.makedirs(rep, exist_ok=True)
    qa = {'versions': {}}
    for name, base in (('commercial', 'CUMBIA-DEL-AIRE_25s'), ('extended', 'CUMBIA-DEL-AIRE_extended')):
        d = os.path.join(B, 'delivery', name)
        wav = os.path.join(d, f'{base}_master_48k24.wav'); mp3 = os.path.join(d, f'{base}_audition_320k.mp3')
        hdr = wav_header(wav)
        x, sr = dsp.read_wav(wav)
        q = {'file': os.path.relpath(wav, B), 'sha256': sha(wav), 'header': hdr, 'seconds': x.shape[1] / sr,
             'frames_at_30fps': x.shape[1] / sr * FPS}
        q['own'] = {'I_lufs': round(dsp.integrated_lufs(x), 2), 'true_peak_dbtp': round(dsp.true_peak_db(x), 2),
                    'LRA_lu': round(dsp.loudness_range(x), 2), 'max_short_term_lufs': round(float(np.max(dsp.short_term_lufs(x))), 2),
                    'max_momentary_lufs': round(float(np.max(dsp.momentary_lufs(x))), 2),
                    'sample_peak_dbfs': round(float(dsp.a2db(np.max(np.abs(x)))), 2)}
        q['own']['PLR_db'] = round(q['own']['true_peak_dbtp'] - q['own']['I_lufs'], 2)
        q['ffmpeg_ebur128'] = ffmpeg_r128(wav)
        q['full_scale_samples'] = int(np.sum(np.abs(x) >= 1.0 - 1e-7))
        q['dc_offset_dbfs'] = [round(float(dsp.a2db(abs(np.mean(c)))), 1) for c in x]
        l, r = x
        q['stereo'] = {'correlation': round(float(np.corrcoef(l, r)[0, 1]), 3),
                       'side_to_mid_db': round(float(dsp.a2db(np.std(l - r) / np.std(l + r))), 1),
                       'mono_fold_lufs': round(dsp.integrated_lufs(np.vstack([(l + r) / 2] * 2)), 2)}
        q['stereo']['mono_fold_loss_lu'] = round(q['own']['I_lufs'] - q['stereo']['mono_fold_lufs'], 2)
        q['start'] = {'first_nonzero_sample': int(np.argmax(np.any(x != 0, axis=0)))}
        tail = x[:, -int(0.005 * sr):]
        q['end'] = {'last_5ms_peak_dbfs': round(float(dsp.a2db(np.max(np.abs(tail)) + 1e-12)), 1)}
        q['third_octave_db_rel'] = third_octaves(x)
        # phone loudspeaker: steep high-pass at 350 Hz and a 1-4 kHz bump (a typical small phone driver)
        ph = lambda s: dsp.filt(s, dsp.highpass(350, 0.7), dsp.highpass(350, 0.7), dsp.peaking(2500, 3, 0.7))
        stems_dir = os.path.join(d, 'stems')
        stem_files = sorted(os.listdir(stems_dir))
        stems = {}
        for f in stem_files:
            p = os.path.join(stems_dir, f)
            stems[f] = dsp.read_wav(p)[0] if f.endswith('.wav') else decode(p)
        bass = [v for k, v in stems.items() if 'bass' in k][0]
        full_bass = dsp.integrated_lufs(bass) - dsp.integrated_lufs(x)
        phone_bass = dsp.integrated_lufs(ph(bass)) - dsp.integrated_lufs(ph(x))
        q['phone_translation'] = {'bass_vs_mix_full_range_lu': round(full_bass, 2), 'bass_vs_mix_phone_lu': round(phone_bass, 2),
                                  'note': 'bass stem loudness relative to the mix, full range and through a simulated phone '
                                          'speaker (4th-order 350 Hz high-pass, presence bump)'}
        bus = np.zeros_like(x)
        n = min(v.shape[1] for v in stems.values())
        for v in stems.values():
            bus[:, :n] += v[:, :n]
        q['stems'] = {'count': len(stems), 'files': stem_files, 'lengths_equal': len({v.shape[1] for v in stems.values()}) == 1,
                      'length_samples': n, 'sha256': {f: sha(os.path.join(stems_dir, f)) for f in stem_files},
                      'lufs': {f: round(dsp.integrated_lufs(v), 1) for f, v in stems.items()},
                      'peak_dbfs': {f: round(float(dsp.a2db(np.max(np.abs(v)))), 1) for f, v in stems.items()},
                      'unexpected_clicks': {}}
        perf = json.load(open(os.path.join(B, 'score', f'{name}.score.json')))['performance']
        for part, f in (('organ', '01'), ('organ_comp', '02'), ('bass', '03'), ('gtr_rhythm', '04'), ('gtr_lead', '05')):
            fn = [k for k in stems if k.startswith(f)][0]
            q['stems']['unexpected_clicks'][fn] = clicks(stems[fn], [(e['t'], e['dur']) for e in perf[part]])
        work_bus = os.path.join(B, 'work', name, 'bus.npy')
        if os.path.exists(work_bus):
            wb = np.load(work_bus)
            q['stems']['sum_vs_premaster_bus_residual_dbfs'] = round(float(dsp.a2db(np.max(np.abs(bus[:, :n] - wb[:, :n])))), 1)
        if os.path.exists(mp3):
            m = decode(mp3)
            q['mp3'] = {'file': os.path.relpath(mp3, B), 'sha256': sha(mp3), 'bytes': os.path.getsize(mp3),
                        'kbps_nominal': 320, 'ffmpeg_ebur128': ffmpeg_r128(mp3),
                        'decoded_seconds': round(m.shape[1] / 48000, 4)}
        qa['versions'][name] = q
    qa['sync'] = measure_sync(B, a.event_map)
    if a.repeat:
        R = os.path.abspath(a.repeat)
        same, diff = [], []
        for root, _, files in os.walk(os.path.join(B, 'delivery')):
            for f in files:
                p = os.path.join(root, f); o = os.path.join(R, os.path.relpath(p, B))
                (same if os.path.exists(o) and sha(o) == sha(p) else diff).append(os.path.relpath(p, B))
        qa['determinism'] = {'repeat_build': 'an independent second build from scratch in a separate directory', 'identical_files': len(same), 'different_files': diff}
    with open(os.path.join(rep, 'qa.json'), 'w') as f:
        json.dump(qa, f, indent=1)
    for name, q in qa['versions'].items():
        print(name, q['seconds'], q['own'], q['ffmpeg_ebur128'], 'mp3', q.get('mp3', {}).get('ffmpeg_ebur128'),
              'phone', q['phone_translation'], 'stereo', q['stereo'], 'clicks', q['stems']['unexpected_clicks'],
              'resid', q['stems'].get('sum_vs_premaster_bus_residual_dbfs'))
    for r in qa['sync']:
        print(f"{r['event']:<24} F{r['picture_frame']!s:>4}  meas {r['measured_onset_s']:7.3f}s F{r['measured_frame']:7.2f}  "
              f"{r.get('offset_ms', '')!s:>6} ms  {r['musical_position']}")
    if 'determinism' in qa:
        print('determinism', qa['determinism']['identical_files'], 'identical;', qa['determinism']['different_files'])


if __name__ == '__main__':
    main()
