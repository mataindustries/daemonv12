# DAEMONV12 high-frequency audit

## Production decisions

* **EL TAMBOR MANDA V4** — start with the sustained tres buzz. At 72.40–73.40 s, removing the tres from the aligned stem sum drops 6–16 kHz by **4.28 dB** overall and **18.33 dB** in the quietest quarter of frames. Removing the reed drops those levels by 1.55 and 0.08 dB. The whispered shaker is silent there. Keep its consonants and the clave attacks.
* **PULSO CLANDESTINO V4** — separate the exposed whisper at 93.30–94.30 s from the drop. Removing voice stem 08 drops that second by **30.54 dB**. At 122 BPM the whisper starts at bar 48 beat 2. In bars 57–80, check hand-drum tails and kitchen percussion first. V4's rooms have already been darkened.
* Neither decoded lossless master reaches the sample rails. PULSO's isolated hand drum exceeds unity on reconstruction. Leave the approved files alone and allow headroom when auditioning or reusing stems.

## Evidence and method

Measured the connected Drive V4 24-bit FLAC deliveries, 63 files including both six-part masters and all 15 + 10 stems. EL TAMBOR has 7,676,792 stereo frames, PULSO 7,688,581 frames (see duration below), both 44.1 kHz. Parts were decoded in numerical order without resampling. EL TAMBOR stems carry a common −8 dB delivery gain and sum **before** mastering. PULSO stems include bus processing and summed to within −126.43 dBFS maximum absolute error of its master. Mute comparisons hold the rest of the processing fixed.

Nonoverlapping 50 ms Hann spectra, window-power corrected, averaged across channels in power. The last frame is zero padded. HF means 6–16 kHz. The local floor proxy is the tenth percentile of frame levels in a sliding second. It includes played notes, breath and room tone. It cannot identify unwanted sound by itself. Quiet comparisons use the same lowest quartile of HF frames selected from the unmuted sum in the stated interval. Silence reads −180 dBFS. Deltas include phase interactions and do not add linearly.

| V4 master | Duration s | Sample dBFS | 4× peak dBFS | HF RMS dBFS | Median HF | Frames above −50 | Highest local floor / start |
|---|---:|---:|---:|---:|---:|---:|---:|
| EL TAMBOR | 174.08 | −1.21 | −1.13 | −30.98 | −34.78 | 80.0% | −28.67 / 72.40 s |
| PULSO | 174.34 | −1.06 | −0.91 | −30.59 | −41.51 | 69.3% | −35.02 / 93.30 s |

4× Kaiser polyphase interpolation estimates intersample peaks. FFmpeg ebur128 independently reported −1.1 and −0.9 dBTP, and +0.7 dBTP on PULSO hand drum (sample −0.045, 4× +0.77). Meter kernels differ from the PULSO production notes (−1.05 and +0.86 dBTP). No master samples within one 16-bit step of either rail. Earlier nonlinear clipping can survive a final gain reduction.

| Stem | Whole HF RMS | Whole mute Δ | Selected passage mute Δ | Quiet mute Δ |
|---|---:|---:|---:|---:|
| EL clave | −47.06 | −1.48 | 0.00 | 0.00 |
| EL tres | −47.84 | −1.20 | −4.28 | −18.33 |
| EL reed | −49.68 | −0.75 | −1.55 | −0.08 |
| EL whispered shaker | −61.20 | −0.06 | 0.00 | 0.00 |
| PULSO hand | −36.11 | −1.37 | −1.03 | −2.00 |
| PULSO kitchen | −34.83 | −1.98 | −2.82 | −1.65 |
| PULSO can tab | −37.56 | −0.96 | −0.85 | −0.06 |
| PULSO rooms | −57.80 | −0.01 | −0.005 | −0.35 |

Levels are dBFS and changes are dB. EL passage is 72.40–73.40 s, PULSO drop is 110.164–157.377 s. Their quiet baselines were −41.85 and −47.67 dBFS. Whole EL stem sum HF was −41.68 dBFS. Its 10.70 dB difference from the master includes the stem export trim and overall mastering gain. Attributing that entire difference to excitation would overstate it.

## Implementation trace

Source snapshots are [EL 9379d70](https://github.com/mataindustries/daemonv12/tree/9379d70/human-percussion-lab) and [PULSO ca407c1](https://github.com/mataindustries/daemonv12/tree/ca407c1/human-percussion-lab). Paths below are relative to those snapshots. Historical V3 comparisons come from their V4 READMEs.

* EL V4 reuses V3 instrument stems. In mutation-001/tools/mechanical-orchestra.ts, tine modes above 17 kHz are omitted, but bridge contact adds a clipped residual and 3.4 kHz high-passed random noise scaled by contact. Its envelope can outlast the upper modes. studio-001/rack/instruments.ts maps heat into buzz. V3 score.py drives heat up to unity. V3 mix.py adds +4.5 dB above 1.8 kHz, an 11 kHz low-pass, the lower bar course, 2.5:1 compression and +3 dB makeup. The delivered stem includes ambience, so the mute test cannot isolate individual oscillators.
* timbre-lab/reed.ts averages two bore steps, emphasizes the first difference and injects independent pressure-dependent air into each channel afterward. That air bypasses bore oversampling. V3 rolls off at 9.5 kHz and adds 3 dB makeup. Its strongest local HF floor is −44.38 at 168.55 s. Keep the air on exposed phrases.
* EL V3's report in V4 documents voice-to-hiss distance falling from 58 to 38 dB, including 12 dB lost to leveling/doubles and 5 to compression. V4 restore.py profiles silence, voices.py rides gaps, mix.py splits shaker from whisper, de-esses and darkens sends. The shaker exceeds −50 dBFS HF only 2.53% of frames. V3 squeeze still blends 35% of a +14 dB makeup compressor on drums. Its static small-signal lift is 7.62 dB after release, before other gains.
* PULSO V4 clean.py profiles recordings in memory. mix.py gates vocoder noise to consonants and uses shorter HF decay with tile/club/yard cutoffs of 6.5/5/4.2 kHz. The V4 README reports a V3-to-V4 drop in room bed from −40 to −55 dB. V4 still calls V3 dsp.py crush after the hand shelf (+6.5 or +8 dB). With negligible gain reduction and unity high-pass response, adding 0.32 or 0.55 times a +14 dB path lifts a quiet coherent input by **8.31 or 11.50 dB**. These are transfer calculations, not measured recorder floors. Ungated overlapping strokes can carry that lift into gaps.
* EL V3 drive and the master soft knee operate at native rate. The 4× detector follows the knee and cannot undo foldback. V4 voice heat filters the nonlinear branch. PULSO drive and final clipping use 4× processing with polyphase decimation. Its reported worst clipping fell from 9.7 to 3.6 dB before delivery. PULSO repitch uses rate-dependent sinc cutoff, EL formant shifts use polyphase conversion, and core src/render/playback.ts narrows its sinc cutoff when speeding up. No evidence isolates sample-rate conversion as the persistent source.
* In the numeric regression probe, the EL tumba drive equation (+8 dB, 45% wet, 0.8 peak) generated a 3 kHz input's 9 kHz third harmonic at −23.19 dBc with either implementation. For 9 kHz input the third folds to 17.1 kHz at −23.19 dBc native versus −88.88 dBc at 4×. This demonstrates alias risk under stress. It does not establish that level in a production.

## Suggested defaults for new work

1. Leave corrective processing off. Compare at matched loudness. On EL try 1–2 dB less tine shelf or automate buzz down during long holds. Keep reed air and shaker unchanged initially. On PULSO trim the parallel return 2–3 dB during gaps, keep the dry hit and listen for lost ghost strokes. Darken room sends before cutting the master.
2. Start with zero automatic makeup. Match output explicitly, inspect the quiet quartile and first 30 ms of hits, and prefer 4× filtered nonlinear processing in new chains. Recheck latency, phase and tone before adoption. Start delivery at −1.5 dBTP, allow −2 dBTP before lossy encoding and meter the decode. Trim the isolated hand stem by 2 dB on playback if auditioned alone. Keep unity for stem reconstruction in float.
3. Automotive stress proxy adds 3 dB to 3–6 kHz and 6 dB to 6–10 kHz, leaving 10–16 kHz unchanged. Weighted 3–16 kHz RMS reached −23.38 and −22.87 dBFS respectively. A bright tweeter can emphasize the sustained tres and repeated kitchen ticks. Check those passages with car EQ flat, then normal loudness settings, at matched safe levels. No physical cabin test, codec audition or subjective approval was performed.

## Reproduce

Python 3 with NumPy, SciPy, FFmpeg and ffprobe. Tested with NumPy 2.3.5 and SciPy 1.17.0. Supply one recording's ordered parts to hf_audit. Give hf_stems one quoted glob per aligned stem, in delivery order. The commands assume local folders and Bash.

```bash
python -B tools/hf_audit.py EL/*master-24bit.part?of6.flac
python -B tools/hf_audit.py PC/master/*part?of6.flac
python -B tools/hf_stems.py --start 72.4 --duration 1 EL/stems/'*stem-'{01..15}'-*.flac'
python -B tools/hf_stems.py --start 110.163934426 --duration 47.213114754 PC/stems/{01..10}'-*.flac'
python -B tools/hf_audit.py EL/stems/*tres-machine.part?of4.flac --preview tres-review.wav --threshold -24 --cut 3
python -B -m unittest discover -s tools -p test_hf_audit.py
```

Preview exclusively creates a new float WAV. A linked 5 ms peak detector protects rises above 6 dB and peaks above −18 dBFS. A smoothed gain reduces the 129-tap centered 7 kHz high-pass component by up to 3 dB over a 12 dB range below the threshold. No gate or normalization. Check before/after peaks and audition for softened detail. Quiet intentional sounds can also trigger reduction.

On EL tres the conservative −42 dBFS default barely moved the flagged second. At −24 dBFS its HF RMS fell from −41.16 to −42.50 and its tenth percentile from −42.09 to −43.66, with unchanged whole-stem sample peak. On PULSO kitchen the same setting moved drop HF RMS by less than 0.01 dB. Prefer a return adjustment there. The regression test verifies an unchanged attack and about 3 dB attenuation on a low-level numeric tail. No processed production audio is shipped.
