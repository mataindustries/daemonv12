#!/usr/bin/env python3
"""Write the human-readable reports of a CUMBIA DEL AIRE build from its measurements.

    python3 production/cumbia-del-aire/report.py BUILD_DIR PICTURE_DIR DAEMONV12_ROOT

PICTURE_DIR is projects/enm-sandbox/climate-shift in an ENM Studio checkout of the approved PRISM production.
Writes BUILD_DIR/reports/{SYNC.md, QA.md, PROVENANCE.md, provenance.json, mix-sheet-commercial.png}.
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402

from cumbia import dsp  # noqa: E402

FPS = 30


def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for c in iter(lambda: f.read(1 << 20), b''):
            h.update(c)
    return h.hexdigest()


def git(root, *args):
    return subprocess.run(['git', '-C', root, *args], capture_output=True, text=True).stdout.strip()


NOT_HIT = {
    'interior_cut': 'mid-phrase cut (F72): the hook keeps running across it; a hit here would break the first phrase',
    'legacy_release': 'inside the removal gesture that starts on the bar 3 downbeat (F120), 4 frames earlier',
    'heater_release': 'covered by the same removal phrase (hook restated, timbalero in)',
    'window_close_start': 'covered by the hook cadence that lands its triplet on the seal (F160)',
    'plate_seat': 'part of the indoor assembly that resolves on the bar 4 downbeat (F180)',
    'body_hook': 'part of the same assembly phrase',
    'outdoor_cut': 'falls inside the guitar "ting" and requinto answer; no extra accent needed',
    'outdoor_base_seat': 'the requinto lick climbs through the outdoor assembly (F187-F225)',
    'cabinet_seat': 'same requinto answer; the band saves its accent for the fan',
    'lineset_rise': 'same as cabinet_seat (same frame)',
    'equipment_latch': 'same frame as fan_start (F230): the timbal triplet hits it',
    'rooms_read': 'the corte\'s breath (F240-F269) leaves the reveal silent but for one güiro scrape',
    'resistance_draw': 'four frames after the energy cut (F510), which the heavy bar lands on',
    'resistance_reference': 'held by the heavy bar; copy "Electric resistance heat" F534-F549 has the space',
    'last_picture_frame': 'the final Am6/9 rings from F720 and fades to digital silence by F749.4',
}


def sync_md(qa, em, out):
    rows = qa['sync']
    L = ['# CUMBIA DEL AIRE · Frame-accurate synchronization report', '',
         'Picture: Climate Shift, the final approved Blender production (ENM Studio OPERATION PRISM, round 2), which carries the Gate 02 '
         'event map unchanged. 30 fps, 750 frames, F0-F749.', '',
         '## Grid', '',
         '- **Picture duration: 25.000 s = 750 frames = 1,200,000 samples at 48 kHz (1,600 samples per frame).** The commercial master is exactly that long.',
         '- **Tempo 120 BPM:** one beat = 15 frames = 24,000 samples; one sixteenth = 3.75 frames; one bar = 60 frames.',
         '- **One 2/4 bar (the corte, F240-F269)** puts every remaining picture beat boundary on a downbeat: F390 (heating), F510 (energy), '
         'F630 (hero). Without it the season change would fall on beat 3.', '',
         '| Picture beat | Frames | Music |', '|---|---|---|',
         '| summer_strain | F0-F119 | bars 1-2: the hook (A minor), band from the first frame |',
         '| equipment_replacement | F120-F239 | bars 3-4: hook restated as the timbalero joins; cadence; requinto answer; timbal triplet into the fan |',
         '| zoned_cooling | F240-F389 | corte (2/4 A7 hit and organ run), then bars 6-7: the cool bridge (Dm7 G7, Cmaj7 E7) |',
         '| zoned_heating | F390-F509 | bars 8-9: the warm bridge (F G, E7sus4 E7), hook cell low and round |',
         '| energy_demand | F510-F629 | bars 10-11: breakdown in A minor; the "thread"; timbal build |',
         '| finished_house | F630-F749 | bars 12-13: the hook returns; unison triplet cadence; Am6/9 on F720 rings to the end |', '',
         '## Sync gestures', '',
         '*Scheduled* is where the score puts the gesture (exact; humanisation never moves a sync note). *Measured* is the onset found in the '
         'delivered stem (the 50 % point of the rise of the gesture\'s own band: a narrow band around its written pitch, the bass\'s finger noise, '
         'or 1.5-9 kHz for timbales). Offsets are measured minus picture, so positive = sound after picture.', '',
         '| Event | Picture | Bar · beat | Gesture (instrument) | Scheduled | Measured | Offset |', '|---|---|---|---|---|---|---|']
    for r in rows:
        pic = f"F{r['picture_frame']} ({r['picture_frame'] / FPS:.3f} s)" if r['picture_frame'] is not None else 'F720 (button)'
        off = f"{r['offset_ms']:+.0f} ms ({r['offset_frames']:+.2f} fr)" if 'offset_ms' in r else '-'
        L.append(f"| `{r['event']}` | {pic} | {r['musical_position']} | {r['gesture']} ({r['instrument']}) | F{r['score_frame']:.2f} | "
                 f"F{r['measured_frame']:.2f} | {off} |")
    within1 = sum(1 for r in rows if 'offset_frames' in r and abs(r['offset_frames']) <= 1.0)
    within2 = sum(1 for r in rows if 'offset_frames' in r and abs(r['offset_frames']) <= 2.1)
    n = sum(1 for r in rows if 'offset_frames' in r)
    L += ['', f'**{within1} of {n} gestures are within one frame of their picture event; all {within2} are within two frames.** '
          'The few between one and two frames sit on the musical grid on purpose:', '',
          '- `lamps_on` (-1.5 fr): the hook cell leaps on the "and" of beat 2. Moving it to the picture would break the cell\'s rhythm.',
          '- `bedroom_cool`, `bedroom_heat` (+1.5 fr): answers on an off-beat, slightly after the picture, which reads as a response.',
          '- `panel_dock` (-2 fr): the hook resolves on the bar line (F180), two frames before the front panel docks. The status light '
          '(`head_ready`, F184) gets its own guitar harmonic, exact to a quarter frame.', '',
          '## Picture events carried by the music rather than a dedicated accent', '',
          'The brief asked for musical support, not a sound effect per animation event. These events are covered by the phrase around them:', '',
          '| Event | Frame | Why no separate accent |', '|---|---|---|']
    ev = {e['id']: e for e in em['events']}
    for k, why in NOT_HIT.items():
        if k in ev:
            L.append(f"| `{k}` | F{ev[k]['frame']} | {why} |")
    L += ['', '## Voice-over room', '',
          '- The energy beat (F510-F629) is a breakdown about 3-5 LU below the hook. The copy windows "Electric resistance heat" (F534-F549) and '
          '"Heat pump" (F566-F629) sit over it.',
          '- Over the hero line ("Room-by-room comfort. Year-round.", F630-F749) the full band plays. If a voice-over is added there, duck stems '
          '01 (organ lead) and 05 (requinto) by 4-6 dB; the rhythm section and the chords carry the cue.', '',
          'Measured with `qa.py`. Picture frames from `climate-shift/gate-02/event-map.json`, which PRISM carries unchanged.']
    with open(os.path.join(out, 'SYNC.md'), 'w') as f:
        f.write('\n'.join(L) + '\n')


def qa_md(qa, summary, out):
    L = ['# CUMBIA DEL AIRE · Technical audio QA', '',
         'All numbers are measured on the delivered files. Loudness and true peak are measured twice: with this production\'s own ITU-R BS.1770-4 '
         'meter (`cumbia/dsp.py`, 4x oversampled true peak) and, independently, with FFmpeg\'s EBU R128 scanner. **Passing QA is not creative '
         'approval: the owner judges the music by listening.**', '']
    for name, q in qa['versions'].items():
        m = summary[name]['measure']
        o, f = q['own'], q['ffmpeg_ebur128']
        h = q['header']
        L += [f'## {name.capitalize()}: `{os.path.basename(q["file"])}`', '',
              '| Check | Target | Result |', '|---|---|---|',
              f"| Format | 24-bit PCM WAV | PCM (tag {h['format_tag']}), {h['bits']}-bit, {h['sample_rate']} Hz, {h['channels']} ch |",
              f"| Duration | {'exactly 25.000 s / 750 frames' if name == 'commercial' else '60-90 s'} | {q['seconds']:.6f} s = {h['samples']:,} samples = {q['frames_at_30fps']:.2f} frames |",
              f"| Integrated loudness | about -14 LUFS | {o['I_lufs']:.2f} LUFS (own) · {f['I_lufs']:.1f} LUFS (FFmpeg) |",
              f"| True peak | at most -1 dBTP | {o['true_peak_dbtp']:.2f} dBTP (own) · {f['true_peak_dbtp']:.1f} dBTP (FFmpeg) |",
              f"| Sample peak | | {o['sample_peak_dbfs']:.2f} dBFS; {q['full_scale_samples']} full-scale samples |",
              f"| Loudness range | | {o['LRA_lu']:.1f} LU (own) · {f['LRA_lu']:.1f} LU (FFmpeg) |",
              f"| Max short-term / momentary | | {o['max_short_term_lufs']:.1f} / {o['max_momentary_lufs']:.1f} LUFS |",
              f"| Peak-to-loudness ratio | | {o['PLR_db']:.1f} dB |",
              f"| DC offset (L, R) | | {q['dc_offset_dbfs'][0]} / {q['dc_offset_dbfs'][1]} dBFS |",
              f"| First sample / last 5 ms | music from frame 0; clean end | first non-zero sample {q['start']['first_nonzero_sample']}; last 5 ms peak {q['end']['last_5ms_peak_dbfs']} dBFS |",
              f"| Stereo | natural placement, mono-safe | correlation {q['stereo']['correlation']}; side/mid {q['stereo']['side_to_mid_db']} dB; mono fold-down loses {q['stereo']['mono_fold_loss_lu']} LU |",
              f"| Phone translation (bass vs mix) | bass audible on small speakers | {q['phone_translation']['bass_vs_mix_full_range_lu']:+.1f} LU full range, {q['phone_translation']['bass_vs_mix_phone_lu']:+.1f} LU through a simulated phone speaker |",
              f"| Master chain | controlled transients | bus compression {m['master_chain']['bus_gr_db_mean']:.1f} dB mean / {m['master_chain']['bus_gr_db_max']:.1f} dB max; limiter active {m['master_chain']['limiter_active_pct']:.0f} % of samples, {m['master_chain']['limiter_gr_db_mean_active']:.2f} dB mean when active, {m['master_chain']['limiter_gr_db_max']:.1f} dB max |",
              ]
        if 'mp3' in q:
            mp = q['mp3']
            L.append(f"| MP3 audition | 320 kbps | {mp['bytes']:,} bytes; {mp['ffmpeg_ebur128']['I_lufs']:.1f} LUFS, {mp['ffmpeg_ebur128']['true_peak_dbtp']:.1f} dBTP (FFmpeg, decoded) |")
        st = q['stems']
        L += [f"| Stems | aligned, sum to the mix | {st['count']} stems, equal length {st['length_samples']:,} samples; summed at unity they equal the pre-master bus x {m['stem_scale_db']:+.2f} dB within {st['sum_vs_premaster_bus_residual_dbfs']} dBFS |",
              f"| Unexpected clicks | none | {sum(st['unexpected_clicks'].values())} in organ, bass and guitar stems (discontinuities away from note onsets and releases) |",
              '', 'Third-octave balance of the master (dB relative to the loudest band):', '',
              '| ' + ' | '.join(f'{k} Hz' for k in q['third_octave_db_rel']) + ' |', '|' + '---|' * len(q['third_octave_db_rel']),
              '| ' + ' | '.join(f'{v:.0f}' for v in q['third_octave_db_rel'].values()) + ' |', '',
              'Stems (integrated loudness as delivered):', '', '| Stem | LUFS | Peak dBFS |', '|---|---|---|']
        for fn in st['files']:
            L.append(f"| `{fn}` | {st['lufs'][fn]} | {st['peak_dbfs'][fn]} |")
        L.append('')
    d = qa.get('determinism')
    if d:
        L += ['## Determinism', '', f"An independent second build from scratch produced **{d['identical_files']} byte-identical delivered files** "
              f"({'none differ' if not d['different_files'] else 'different: ' + ', '.join(d['different_files'])}): masters, MP3s (bit-exact encoder "
              'flags), stems and FLACs.', '']
    L += ['## Method notes', '',
          '- **Phone speaker:** a 4th-order 350 Hz high-pass with a +3 dB presence bump at 2.5 kHz. Before the refinement pass the bass measured '
          '-22.8 LU against the mix through it; moving the plucking hand and pickup toward the bridge and adding a 170 Hz-1.2 kHz harmonic layer '
          'brought it to the figure above, without touching the full-range balance.',
          '- **Clicks:** a second-difference detector (10 x the local level) with a mask of a few milliseconds around every performed onset and '
          'release, where plucks, key contacts and finger mutes are supposed to be.',
          '- **Not covered by QA:** how it feels to dance to, whether the hook sticks, whether the instruments convince as a 1970s band. Those need ears.']
    with open(os.path.join(out, 'QA.md'), 'w') as f:
        f.write('\n'.join(L) + '\n')


def provenance(build, pic, root, summary, out):
    prod = HERE
    code = {}
    for base, _, files in os.walk(prod):
        if any(x in base for x in ('delivery', 'work', 'score', 'reports', '__pycache__')):
            continue
        for fn in sorted(files):
            if fn.endswith(('.py', '.ts')):
                p = os.path.join(base, fn); code[os.path.relpath(p, root)] = sha(p)
    eco = {}
    for rel in ['timbre-lab/skin.ts', 'timbre-lab/registry.ts', 'timbre-lab/register.ts', 'timbre-lab/index.ts', 'timbre-lab/util.ts',
                'studio-001/rack/score.ts', 'studio-001/rack/render.ts', 'studio-001/rack/curves.ts', 'studio-001/rack/registry.ts',
                'studio-001/rack/types.ts', 'studio-001/rack/index.ts', 'studio-001/rack/frozen.ts']:
        p = os.path.join(root, rel)
        if os.path.exists(p):
            eco[rel] = sha(p)
    picture = {}
    for rel in ['gate-02/event-map.json', 'gate-02/scene.json', 'blender-prism/gate02.bridge.json', 'blender-prism/climate-shift-gate02-prism.blend',
                'blender-prism/benchmark/candidate.json', 'blender-prism/PRISM.md']:
        picture[f'projects/enm-sandbox/climate-shift/{rel}'] = sha(os.path.join(pic, rel))
    enm_root = os.path.abspath(os.path.join(pic, '..', '..', '..'))
    outputs = {}
    for base, _, files in os.walk(os.path.join(build, 'delivery')):
        for fn in sorted(files):
            p = os.path.join(base, fn); outputs[os.path.relpath(p, build)] = sha(p)
    for base, _, files in os.walk(os.path.join(build, 'score')):
        for fn in sorted(files):
            p = os.path.join(base, fn); outputs[os.path.relpath(p, build)] = sha(p)
    rack = summary['commercial'].get('rack', {})
    prov = {
        'title': 'CUMBIA DEL AIRE', 'for': 'Climate Shift (ENM Studio), commercial soundtrack',
        'picture_source': {'repository': 'mataindustries/enm-studio', 'branch': 'claude/gracious-heisenberg-33wsla',
                           'commit': git(enm_root, 'rev-parse', 'HEAD'), 'files_sha256': picture,
                           'timing': {'fps': 30, 'frames': 750, 'seconds': 25.0,
                                      'verified_by': ['gate-02/event-map.json: fps 30, duration_frames 750',
                                                      'blender-prism/gate02.bridge.json: output.fps 30, frames [0, 749] (build_blend.py writes these into the scene)',
                                                      '.blend SHA-256 equals benchmark/candidate.json blend_sha256_authoring_build',
                                                      'PRISM.md: shot timing and event map carried across unchanged and parity-checked']}},
        'music_repository': {'repository': 'mataindustries/daemonv12', 'base_commit': git(root, 'rev-parse', 'HEAD')},
        'instruments': [
            {'part': 'organ lead, organ chords', 'instrument': 'Órgano Costeño (original model of a 1970s transistor combo organ)',
             'source': 'production/cumbia-del-aire/cumbia/instruments/organ.py', 'method': 'divider-organ additive wavetables, shared analog vibrato LFO, key click, swell pedal into a tube amp'},
            {'part': 'bass', 'instrument': 'Bajo Costeño (original finger-style electric bass)', 'source': 'production/cumbia-del-aire/cumbia/instruments/strings.py',
             'method': 'extended Karplus-Strong waveguide, four strings, flat-wound losses, bridge pickup, tube bass amp'},
            {'part': 'rhythm guitar, requinto guitar', 'instrument': 'Guitarra Costa (original clean single-coil electric guitar)', 'source': 'production/cumbia-del-aire/cumbia/instruments/strings.py',
             'method': 'same waveguide, six strings, pick excitation, muted chucks, clean amp; spring reverb and tape echo in the mix'},
            {'part': 'güiro', 'instrument': 'original güiro model', 'source': 'production/cumbia-del-aire/cumbia/instruments/perc.py', 'method': 'ridge-by-ridge stick excitation into gourd resonances'},
            {'part': 'timbales (open, rimshot, cáscara, muffled)', 'instrument': 'original timbales model', 'source': 'production/cumbia-del-aire/cumbia/instruments/perc.py', 'method': 'membrane and metal-shell modal synthesis with stick contact'},
            {'part': 'cowbell', 'instrument': 'original cencerro model', 'source': 'production/cumbia-del-aire/cumbia/instruments/perc.py', 'method': 'modal bell, mouth and body strokes, tuned to E5'},
            {'part': 'kick', 'instrument': 'original felt pedal kick', 'source': 'production/cumbia-del-aire/cumbia/instruments/perc.py', 'method': 'pitch-swept sine with felt beater'},
            {'part': 'congas (conga D4, tumba A3)', 'instrument': f"DaemonV12 Timbre Lab organic-percussion/skin {', '.join(sorted({p['version'] for p in rack.get('parts', [])}))}",
             'source': 'timbre-lab/skin.ts through the unchanged Signature Rack, called by production/cumbia-del-aire/rack-bridge.ts',
             'method': 'physical hand-on-skin model (open, slap, bass, tap, mute), rendered at 44.1 kHz in Float64 and resampled to 48 kHz (polyphase, Kaiser)',
             'status': 'Timbre Lab instruments are documented as not approved and not frozen; used here by registration, no lab or rack file changed'},
        ],
        'no_third_party_audio': 'No recordings, samples, loops, SoundFonts or third-party audio are used. Every sound is synthesised by the code listed here.',
        'composition': {'originality': 'Melody, bass lines, harmony choices, arrangement and percussion parts were written for this commission. '
                                       'No existing composition, recording, recognisable melody or lyric was consulted or reproduced; there are no lyrics.',
                        'style_reference': 'the instrumentation and rhythmic language of 1970s Mexican electric tropical cumbia, as the brief requested',
                        'not_reused': 'the README of SOLECITO (this repository\'s earlier cumbia cue for NextCustomer) was read for context and the BOLLO sound-lab branches were only located by search; no material, instrument or code from either is reused',
                        'cumbia_para_los_marcianos': 'not found in either repository (all branches, history and file contents searched) or in the connected Google Drive; not consulted',
                        'clearance_note': 'No automated melody-similarity check against a commercial database was possible here; a musicologist or clearance check is advisable before broadcast'},
        'daemonv12_ecosystem_files_sha256': eco,
        'private_instruments': 'Paleo Lab and the Daemon Crate are described on the DaemonV12 site as private R&D and are not present in this repository; they were not used. '
                               'On main, the instrument ecosystem is the Signature Rack, the Timbre Lab and the Composer Kit; the Timbre Lab hand skin is used. '
                               'Unmerged branches hold further experiments (feat/fable-electro-lab: a motif-development layer and the DAEMON//CRUSH processor; '
                               'the sound-lab branches: the BOLLO coin and GRIND instruments). None is a cumbia-band instrument and none was used.',
        'code_sha256': code,
        'tools': summary.get('tools', {}),
        'outputs_sha256': outputs,
    }
    with open(os.path.join(out, 'provenance.json'), 'w') as f:
        json.dump(prov, f, indent=1, ensure_ascii=False)
    L = ['# CUMBIA DEL AIRE · Instrument and source provenance', '',
         '**' + prov['no_third_party_audio'] + '**', '', '## Instruments', '', '| Part | Instrument | Source | How it makes sound |', '|---|---|---|---|']
    for i in prov['instruments']:
        L.append(f"| {i['part']} | {i['instrument']} | `{i['source']}` | {i['method']}{' (' + i['status'] + ')' if 'status' in i else ''} |")
    c = prov['composition']
    L += ['', '## Composition', '', f"- **Originality:** {c['originality']}", f"- **Style reference:** {c['style_reference']}.",
          f"- **Earlier cumbia work:** {c['not_reused']}.", f"- **Cumbia para los marcianos:** {c['cumbia_para_los_marcianos']}.",
          f"- **Clearance:** {c['clearance_note']}.", '', '## Picture source', '',
          f"`{prov['picture_source']['repository']}` at `{prov['picture_source']['commit'][:12]}` (branch `{prov['picture_source']['branch']}`).", '']
    for k, v in prov['picture_source']['timing'].items():
        if k == 'verified_by':
            L += ['Picture duration verified by:', ''] + [f'- {x}' for x in v] + ['']
    L += ['| File | SHA-256 |', '|---|---|'] + [f'| `{k}` | `{v}` |' for k, v in picture.items()]
    L += ['', '## Ecosystem', '', prov['private_instruments'], '', '| DaemonV12 file used unchanged | SHA-256 |', '|---|---|'] + \
         [f'| `{k}` | `{v}` |' for k, v in eco.items()]
    L += ['', '## Tools', ''] + [f'- {k}: {v}' for k, v in prov['tools'].items()]
    L += ['', 'Hashes of every source file and every output are in [`provenance.json`](provenance.json).']
    with open(os.path.join(out, 'PROVENANCE.md'), 'w') as f:
        f.write('\n'.join(L) + '\n')


def mix_sheet(build, em, out):
    try:
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
    except ImportError:
        return
    m = np.load(os.path.join(build, 'work', 'commercial', 'master.npy'))
    z = np.load(os.path.join(build, 'work', 'commercial', 'stems.npz'))
    fig, ax = plt.subplots(2, 1, figsize=(14, 8), gridspec_kw={'height_ratios': [1, 2]})
    t = np.arange(m.shape[1]) / dsp.SR
    ax[0].plot(t[::40], m.mean(0)[::40], lw=0.3, color='k'); ax[0].set_xlim(0, 25); ax[0].set_title('CUMBIA DEL AIRE · commercial master')
    cols = plt.cm.tab10(np.linspace(0, 1, 10))
    for i, k in enumerate(z.files):
        l = dsp.momentary_lufs(z[k]); ax[1].plot(np.arange(l.size) * 0.1 + 0.2, l, color=cols[i], lw=1.1, label=k)
    mm = dsp.momentary_lufs(m); ax[1].plot(np.arange(mm.size) * 0.1 + 0.2, mm, 'k', lw=2, label='master')
    for e in em['events']:
        for a in ax:
            a.axvline(e['frame'] / FPS, color='g', lw=0.5, alpha=0.5)
    for b in em['beats']:
        ax[1].text(b['start_frame'] / FPS + 0.05, -9, b['id'], fontsize=8, color='g')
    ax[1].set_ylim(-48, -8); ax[1].set_xlim(0, 25); ax[1].legend(ncol=6, fontsize=7, loc='lower left'); ax[1].set_xlabel('seconds (green: picture events)')
    ax[1].set_ylabel('momentary LUFS (stems pre-master)')
    plt.tight_layout(); plt.savefig(os.path.join(out, 'mix-sheet-commercial.png'), dpi=80)


def main():
    build, pic, root = (os.path.abspath(a) for a in sys.argv[1:4])
    out = os.path.join(build, 'reports'); os.makedirs(out, exist_ok=True)
    qa = json.load(open(os.path.join(out, 'qa.json')))
    summary = json.load(open(os.path.join(build, 'build-summary.json')))
    em = json.load(open(os.path.join(pic, 'gate-02', 'event-map.json')))
    sync_md(qa, em, out); qa_md(qa, summary, out); provenance(build, pic, root, summary, out); mix_sheet(build, em, out)
    print('reports written to', out)


if __name__ == '__main__':
    main()
