"""Mix and master for CUMBIA DEL AIRE.

Balance is set by loudness, not by guesswork: every processed track is measured (BS.1770, gated) and given a
target relative level, the way an engineer rides faders against a reference. Each delivered stem contains its
own share of the reverbs, so the stems sum exactly to the pre-master bus. The master chain is glue compression,
a little tape, a gentle tone shape and an oversampled true-peak limiter; the input gain is solved so the
integrated loudness lands on the target.
"""
from __future__ import annotations

import numpy as np

from . import dsp

# target integrated loudness of each stem inside the pre-master bus (LUFS); the bus is normalised afterwards
TARGETS = {
    'organ': -18.5, 'organ_comp': -27.5, 'bass': -21.0, 'gtr_rhythm': -28.5, 'gtr_lead': -25.5,
    'guiro': -25.5, 'congas': -25.0, 'timbales': -26.5, 'cowbell': -31.0, 'kick': -29.5,
}
STEMS = list(TARGETS)


def _bass_chain(x):
    x = dsp.filt(x, dsp.highpass(36, 0.7))
    y, _ = dsp.compress(x, thr_db=-20, ratio=4.0, attack_ms=14, release_ms=95, knee_db=6, rms_ms=6)
    # phone translation: a parallel path of 2nd/3rd harmonics of the fundamentals (100-700 Hz), so the line is
    # heard on small speakers that cannot reproduce 41-110 Hz
    low = dsp.filt(y, dsp.lowpass(220, 0.7))
    harm = np.tanh(low * 3.0 / (np.max(np.abs(low)) + 1e-9) * 1.6)
    harm = dsp.filt(harm, dsp.highpass(170, 0.7), dsp.highpass(170, 0.7), dsp.lowpass(1200, 0.7), dsp.peaking(650, 2.0, 0.8))
    harm *= dsp.db2a(-7.0) * (np.max(np.abs(y)) + 1e-9)
    y = y + harm
    return dsp.filt(y, dsp.peaking(200, -2.0, 1.0), dsp.peaking(300, -1.0, 1.0), dsp.peaking(800, 2.5, 0.9), dsp.lowpass(5200, 0.7))


def process(raw: dict) -> tuple[dict, dict]:
    """raw instrument outputs -> (dry stereo tracks, send dict). Gains not yet balanced."""
    tr, sends = {}, {}
    o = dsp.filt(raw['organ'], dsp.highpass(125, 0.7), dsp.peaking(360, -1.5, 1.0), dsp.peaking(2800, 1.5, 1.2))
    o, _ = dsp.compress(o, thr_db=-16, ratio=2.5, attack_ms=12, release_ms=160, rms_ms=8)
    tr['organ'] = dsp.pan(o, -0.12)
    sends['organ'] = {'plate': 0.20, 'room': 0.06}
    oc = dsp.filt(raw['organ_comp'], dsp.highpass(190, 0.7), dsp.lowpass(6200, 0.7), dsp.peaking(500, -2.0, 1.0))
    oc, _ = dsp.compress(oc, thr_db=-18, ratio=2.0, attack_ms=8, release_ms=120)
    tr['organ_comp'] = dsp.pan(oc, -0.2)
    sends['organ_comp'] = {'plate': 0.30, 'room': 0.05}
    tr['bass'] = dsp.pan(_bass_chain(raw['bass']), 0.0)
    sends['bass'] = {'room': 0.02}
    g = dsp.filt(raw['gtr_rhythm'], dsp.highpass(175, 0.7), dsp.peaking(3100, 2.0, 1.0))
    g, _ = dsp.compress(g, thr_db=-18, ratio=3.0, attack_ms=3, release_ms=70, rms_ms=2)
    tr['gtr_rhythm'] = dsp.pan(g, -0.6)
    sends['gtr_rhythm'] = {'spring': 0.10, 'room': 0.08}
    gl = dsp.filt(raw['gtr_lead'], dsp.highpass(140, 0.7))
    gl, _ = dsp.compress(gl, thr_db=-16, ratio=2.0, attack_ms=10, release_ms=120)
    tr['gtr_lead'] = dsp.pan(gl, 0.45)
    sends['gtr_lead'] = {'spring': 0.30, 'echo': 0.16, 'room': 0.05}
    gu = dsp.filt(raw['guiro'], dsp.highpass(450, 0.7))
    gu = dsp.tube(gu / (np.max(np.abs(gu)) + 1e-9), drive=1.4, bias=0.0) * (np.max(np.abs(gu)) + 1e-9)
    tr['guiro'] = dsp.pan(gu, 0.62)
    sends['guiro'] = {'room': 0.12}
    cg = []
    for name, p in (('congas:conga', -0.55), ('congas:tumba', -0.3)):
        x = raw[name].mean(axis=0)
        cg.append(dsp.pan(x, p))
    c = cg[0] + cg[1]
    c = dsp.filt(c, dsp.highpass(70, 0.7), dsp.peaking(420, -2.0, 1.0), dsp.peaking(5200, 2.0, 1.0))
    c, _ = dsp.compress(c, thr_db=-14, ratio=3.0, attack_ms=2, release_ms=60, rms_ms=1)
    tr['congas'] = c
    sends['congas'] = {'room': 0.14, 'plate': 0.04}
    tm = dsp.pan(raw['timbales:macho'], 0.5) + dsp.pan(raw['timbales:hembra'], 0.3)
    tm = dsp.filt(tm, dsp.highpass(150, 0.7), dsp.peaking(800, -1.5, 1.0))
    pk = np.max(np.abs(tm)) + 1e-9
    tm = dsp.tube(tm / pk * 1.2, drive=1.2, bias=0.0) / 1.2 * pk
    tm, _ = dsp.compress(tm, thr_db=-12, ratio=2.5, attack_ms=1.5, release_ms=80, rms_ms=1)
    tr['timbales'] = tm
    sends['timbales'] = {'plate': 0.14, 'room': 0.08}
    cb = dsp.filt(raw['cowbell'], dsp.highpass(420, 0.7))
    tr['cowbell'] = dsp.pan(cb, 0.12)
    sends['cowbell'] = {'plate': 0.05, 'room': 0.06}
    k = dsp.filt(raw['kick'], dsp.highpass(36, 0.7), dsp.lowpass(3200, 0.7))
    k, _ = dsp.compress(k, thr_db=-14, ratio=3.0, attack_ms=6, release_ms=90)
    tr['kick'] = dsp.pan(k, 0.0)
    sends['kick'] = {}
    return tr, sends


def returns(track: np.ndarray, sends: dict) -> np.ndarray:
    wet = np.zeros_like(track)
    if sends.get('plate'):
        wet += dsp.plate(track * sends['plate'], predelay=0.014, decay=0.52, damping=0.42, bandwidth=0.7) * 1.0
    if sends.get('spring'):
        wet += dsp.spring(track * sends['spring']) * 1.4
    if sends.get('echo'):
        e = dsp.tape_echo(track * sends['echo'], time_s=0.124, feedback=0.24, lp_hz=2800)
        wet += np.vstack([e * 0.75, e * 1.0])
    if sends.get('room'):
        wet += dsp.room(track * sends['room'], rt60=0.42) * 1.0
    return dsp.filt(wet, dsp.highpass(180, 0.6))


def balance(tracks: dict, sends: dict, n: int) -> tuple[dict, dict]:
    stems, gains = {}, {}
    for name in STEMS:
        dry = dsp.fit(tracks[name], n)
        l = dsp.integrated_lufs(dry)
        g = dsp.db2a(TARGETS[name] - l) if np.isfinite(l) else 1.0
        dry = dry * g
        wet = dsp.fit(returns(dry, sends[name]), n)
        stems[name] = dry + wet
        gains[name] = float(dsp.a2db(g))
    return stems, gains


def master(bus: np.ndarray, target_lufs=-14.0, ceiling_db=-1.2, fade_out_s=0.0, silent_tail_s=0.0, log=print) -> tuple[np.ndarray, dict]:
    x = dsp.filt(bus, dsp.highpass(24, 0.6))
    x, gr = dsp.compress(x, thr_db=-21, ratio=2.0, attack_ms=28, release_ms=260, knee_db=8, rms_ms=25)
    x = dsp.filt(x, dsp.lowshelf(70, 0.5), dsp.peaking(320, -1.0, 0.9), dsp.highshelf(8500, 2.0), dsp.highshelf(15000, 1.5))
    pre = x
    gain_db = target_lufs - dsp.integrated_lufs(pre)
    y = None
    for it in range(8):
        drive = dsp.db2a(gain_db)
        t = dsp.tape(pre * drive, drive=0.32)
        y, lim_g = dsp.tp_limiter(t, ceiling_db=ceiling_db, lookahead_ms=1.5, release_ms=70)
        if fade_out_s > 0:
            nz = int(round(silent_tail_s * dsp.SR))
            nf = int(fade_out_s * dsp.SR)
            end = y.shape[-1] - nz
            y[..., end - nf:end] *= 0.5 + 0.5 * np.cos(np.linspace(0, np.pi, nf))
            y[..., end:] = 0.0
        L = dsp.integrated_lufs(y)
        err = target_lufs - L
        log(f'    master pass {it + 1}: input {gain_db:+.2f} dB -> {L:.2f} LUFS')
        if abs(err) < 0.03:
            break
        gain_db += err
    stats = {'bus_gr_db_max': float(gr.max()), 'bus_gr_db_mean': float(gr.mean()), 'input_gain_db': float(gain_db),
             'limiter_gr_db_max': float(-dsp.a2db(lim_g.min())), 'limiter_gr_db_mean_active':
             float(np.mean(-dsp.a2db(lim_g[lim_g < 0.999]))) if np.any(lim_g < 0.999) else 0.0,
             'limiter_active_pct': float(100 * np.mean(lim_g < 0.999))}
    return y, stats
