# CUMBIA DEL AIRE · Technical audio QA

All numbers are measured on the delivered files. Loudness and true peak are measured twice: with this production's own ITU-R BS.1770-4 meter (`cumbia/dsp.py`, 4x oversampled true peak) and, independently, with FFmpeg's EBU R128 scanner. **Passing QA is not creative approval: the owner judges the music by listening.**

## Commercial: `CUMBIA-DEL-AIRE_25s_master_48k24.wav`

| Check | Target | Result |
|---|---|---|
| Format | 24-bit PCM WAV | PCM (tag 1), 24-bit, 48000 Hz, 2 ch |
| Duration | exactly 25.000 s / 750 frames | 25.000000 s = 1,200,000 samples = 750.00 frames |
| Integrated loudness | about -14 LUFS | -14.03 LUFS (own) · -14.0 LUFS (FFmpeg) |
| True peak | at most -1 dBTP | -1.50 dBTP (own) · -1.4 dBTP (FFmpeg) |
| Sample peak | | -1.50 dBFS; 0 full-scale samples |
| Loudness range | | 2.0 LU (own) · 2.0 LU (FFmpeg) |
| Max short-term / momentary | | -12.8 / -12.1 LUFS |
| Peak-to-loudness ratio | | 12.5 dB |
| DC offset (L, R) | | -80.6 / -88.1 dBFS |
| First sample / last 5 ms | music from frame 0; clean end | first non-zero sample 0; last 5 ms peak -240.0 dBFS |
| Stereo | natural placement, mono-safe | correlation 0.9; side/mid -12.7 dB; mono fold-down loses 0.28 LU |
| Phone translation (bass vs mix) | bass audible on small speakers | -7.6 LU full range, -17.9 LU through a simulated phone speaker |
| Master chain | controlled transients | bus compression 2.5 dB mean / 4.8 dB max; limiter active 39 % of samples, 0.22 dB mean when active, 2.9 dB max |
| MP3 audition | 320 kbps | 1,002,260 bytes; -14.0 LUFS, -1.3 dBTP (FFmpeg, decoded) |
| Stems | aligned, sum to the mix | 10 stems, equal length 1,200,000 samples; summed at unity they equal the pre-master bus x -0.58 dB within -126.0 dBFS |
| Unexpected clicks | none | 0 in organ, bass and guitar stems (discontinuities away from note onsets and releases) |

Third-octave balance of the master (dB relative to the loudest band):

| 25 Hz | 31 Hz | 40 Hz | 50 Hz | 63 Hz | 79 Hz | 100 Hz | 126 Hz | 159 Hz | 200 Hz | 252 Hz | 317 Hz | 400 Hz | 504 Hz | 635 Hz | 800 Hz | 1008 Hz | 1270 Hz | 1600 Hz | 2016 Hz | 2540 Hz | 3200 Hz | 4032 Hz | 5080 Hz | 6400 Hz | 8063 Hz | 10159 Hz | 12800 Hz | 16127 Hz |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| -32 | -29 | -14 | 0 | -2 | -2 | -3 | -5 | -4 | -2 | -4 | -5 | -7 | -10 | -9 | -9 | -9 | -12 | -15 | -16 | -17 | -21 | -23 | -24 | -27 | -29 | -34 | -40 | -46 |

Stems (integrated loudness as delivered):

| Stem | LUFS | Peak dBFS |
|---|---|---|
| `01-organ-lead.wav` | -18.8 | -10.0 |
| `02-organ-chords.wav` | -27.7 | -13.0 |
| `03-bass.wav` | -21.6 | -4.3 |
| `04-guitar-rhythm.wav` | -28.5 | -3.5 |
| `05-guitar-requinto.wav` | -25.3 | -10.7 |
| `06-guiro.wav` | -26.1 | -6.1 |
| `07-congas.wav` | -25.6 | -1.0 |
| `08-timbales.wav` | -27.1 | -4.6 |
| `09-cowbell.wav` | -31.5 | -10.2 |
| `10-kick.wav` | -30.1 | -11.9 |

## Extended: `CUMBIA-DEL-AIRE_extended_master_48k24.wav`

| Check | Target | Result |
|---|---|---|
| Format | 24-bit PCM WAV | PCM (tag 1), 24-bit, 48000 Hz, 2 ch |
| Duration | 60-90 s | 82.900000 s = 3,979,200 samples = 2487.00 frames |
| Integrated loudness | about -14 LUFS | -14.01 LUFS (own) · -14.0 LUFS (FFmpeg) |
| True peak | at most -1 dBTP | -1.50 dBTP (own) · -1.4 dBTP (FFmpeg) |
| Sample peak | | -1.50 dBFS; 0 full-scale samples |
| Loudness range | | 2.4 LU (own) · 2.4 LU (FFmpeg) |
| Max short-term / momentary | | -12.6 / -11.8 LUFS |
| Peak-to-loudness ratio | | 12.5 dB |
| DC offset (L, R) | | -84.3 / -91.3 dBFS |
| First sample / last 5 ms | music from frame 0; clean end | first non-zero sample 0; last 5 ms peak -124.5 dBFS |
| Stereo | natural placement, mono-safe | correlation 0.896; side/mid -12.5 dB; mono fold-down loses 0.28 LU |
| Phone translation (bass vs mix) | bass audible on small speakers | -8.6 LU full range, -19.4 LU through a simulated phone speaker |
| Master chain | controlled transients | bus compression 2.4 dB mean / 5.3 dB max; limiter active 49 % of samples, 0.27 dB mean when active, 3.2 dB max |
| MP3 audition | 320 kbps | 3,318,740 bytes; -14.0 LUFS, -1.1 dBTP (FFmpeg, decoded) |
| Stems | aligned, sum to the mix | 10 stems, equal length 3,979,200 samples; summed at unity they equal the pre-master bus x -1.55 dB within -126.4 dBFS |
| Unexpected clicks | none | 0 in organ, bass and guitar stems (discontinuities away from note onsets and releases) |

Third-octave balance of the master (dB relative to the loudest band):

| 25 Hz | 31 Hz | 40 Hz | 50 Hz | 63 Hz | 79 Hz | 100 Hz | 126 Hz | 159 Hz | 200 Hz | 252 Hz | 317 Hz | 400 Hz | 504 Hz | 635 Hz | 800 Hz | 1008 Hz | 1270 Hz | 1600 Hz | 2016 Hz | 2540 Hz | 3200 Hz | 4032 Hz | 5080 Hz | 6400 Hz | 8063 Hz | 10159 Hz | 12800 Hz | 16127 Hz |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| -32 | -28 | -12 | 0 | -3 | -2 | -3 | -6 | -4 | -4 | -3 | -6 | -10 | -13 | -11 | -11 | -12 | -13 | -13 | -15 | -15 | -19 | -23 | -24 | -28 | -29 | -34 | -40 | -46 |

Stems (integrated loudness as delivered):

| Stem | LUFS | Peak dBFS |
|---|---|---|
| `01-organ-lead.flac` | -19.7 | -11.3 |
| `02-organ-chords.flac` | -28.6 | -13.3 |
| `03-bass.flac` | -22.6 | -4.8 |
| `04-guitar-rhythm.flac` | -29.5 | -1.0 |
| `05-guitar-requinto.flac` | -26.0 | -11.9 |
| `06-guiro.flac` | -27.0 | -7.5 |
| `07-congas.flac` | -26.6 | -1.8 |
| `08-timbales.flac` | -28.0 | -3.7 |
| `09-cowbell.flac` | -32.5 | -9.9 |
| `10-kick.flac` | -31.1 | -12.7 |

## Determinism

An independent second build from scratch produced **24 byte-identical delivered files** (none differ): masters, MP3s (bit-exact encoder flags), stems and FLACs.

## Method notes

- **Phone speaker:** a 4th-order 350 Hz high-pass with a +3 dB presence bump at 2.5 kHz. Before the refinement pass the bass measured -22.8 LU against the mix through it; moving the plucking hand and pickup toward the bridge and adding a 170 Hz-1.2 kHz harmonic layer brought it to the figure above, without touching the full-range balance.
- **Clicks:** a second-difference detector (10 x the local level) with a mask of a few milliseconds around every performed onset and release, where plucks, key contacts and finger mutes are supposed to be.
- **Not covered by QA:** how it feels to dance to, whether the hook sticks, whether the instruments convince as a 1970s band. Those need ears.
