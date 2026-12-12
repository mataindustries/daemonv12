# MEINL HAND DRUM 001: provenance

Where every sound of the instrument comes from, what was done to it, and how to check it.

## Custody

The sources are eight recordings by the owner, kept in the owner's private storage (owner-only access): seven
articulation takes and one freestyle performance. Where they are stored is recorded only in the owner's private
preservation package, not here.

They are read-only inputs. They are never modified, never committed to this public repository and never uploaded
anywhere public. For this build they were copied into a session scratch directory outside the repository.

[source-manifest.json](source-manifest.json) records each file's size and SHA-256. Every tool (`analyze.ts`,
`build-bank.ts`, `compare.ts`) reads a local copy and refuses to run unless both match.

| id | File | Role | Owner's label | Length | Strokes / secondary onsets | DC (PCM) | Noise floor (dBFS) | SHA-256 |
|---|---|---|---|---|---|---|---|---|
| `center` | DRUM-CENTER.wav | articulation | center strikes | 31.3 s | 21 / 8 | −17.2 | −68.6 | `2459a30b14d430c3…` |
| `edge` | DRUM-EDGE.wav | articulation | edge strikes | 27.4 s | 20 / 6 | −17.3 | −67.3 | `f1dca0b4b8a34009…` |
| `muted` | DRUM-MUTED.wav | articulation | muted hits | 24.6 s | 41 / 5 | −17.2 | −69.5 | `f21e6a3c02f4b216…` |
| `slap` | DRUM-SLAP.wav | articulation | slaps | 26.1 s | 77 / 17 | −16.7 | −62.7 | `49aaec3224c980c4…` |
| `body` | DRUM-BODY.wav | articulation | body percussion | 33.4 s | 92 / 32 | −17.4 | −66.5 | `947e9a529a017c18…` |
| `rolls` | DRUM-ROLLS.wav | phrase | rolls | 20.7 s | 94 / 39 | −16.1 | −67.4 | `20cebb7e806e7abd…` |
| `grooves` | DRUM-GROOVES.wav | phrase | grooves | 50.0 s | 138 / 63 | −16.9 | −67.6 | `add2249fee69c458…` |
| `freestyle` | Small-handdrum.wav | performance | original freestyle hand drum recording | 38.4 s | 73 / 63 | −16.8 | −65.0 | `d6c678d588d27ab3…` |

What the recordings have in common:
- **Format:** all are mono, 44.1 kHz, 16-bit PCM.
- **One chain:** they share the same small DC offset and matching noise spectra.
- **Noise floor:** strokes are measured against the chain floor of −68.6 dBFS, the median of the isolated-stroke takes,
  so a dense take's continuous ring is not mistaken for noise.

What each take supplies:
- **Samples:** the six articulation and roll takes. ROLLS supplies single finger strokes and the one recorded roll
  phrase (`roll-swell`).
- **GROOVES:** measured only. Its strokes overlap in continuous patterns, so none could be cut cleanly.
- **The freestyle:** used only for the comparison ([COMPARISON.md](COMPARISON.md)).

## The pipeline

Each step is a pure function of its inputs. The JSON outputs use fixed precision, are deterministic and are committed.
The audio outputs stay local.

| Step | Reads | Writes |
|---|---|---|
| `analyze.ts SOURCES_DIR` | verified recordings | `analysis/strokes.json`: every onset, with per-stroke measures (see below) |
| `plan.ts` | `analysis/strokes.json` only (no audio) | `bank-plan.json`: articulation, decision and reason for all 345 strokes of the six sample takes; layers; round robin; frame-exact cuts |
| `build-bank.ts SOURCES_DIR` | verified recordings, `bank-plan.json` | `bank/samples/*.wav` (local, git-ignored), `bank/kit.json`, `bank/bank.json` (hash of every WAV, one fingerprint) |
| `build-bank.ts SOURCES_DIR --check` | the same | nothing; fails unless every re-cut WAV matches `bank/bank.json` byte for byte |
| `perform.ts SCORE OUT` | `bank/`, a score | a DaemonV12 project with a verified copy of the bank |
| `compare.ts SOURCES_DIR OUT` | verified recordings, `bank/` | `comparison/*.json` (committed); the private A/B audition in `OUT` |

### Measurements

**Detection.** Onsets are found on the energy above 2 kHz, where the contact click lives, and refined to the first
transient sample. An onset that adds almost nothing to the ring it falls into, and does not excite the head's
80–1000 Hz band, is a secondary event: a finger buzzing, a hand lifting off. It is listed, and the strokes around it
are measured again so each stroke owns its whole ring.

**Per-stroke measures:**
- **Transient shape:** sample peak, attack time, crest factor, and the spectral centroid and share above 2 kHz in the
  first 23 ms.
- **Amplitude:** K-weighted loudness over 150 ms and energy over the whole stroke.
- **Spectral character and resonance:** the fundamental (95–160 Hz) and the 355–385 Hz and 452–482 Hz modes, and the
  body centroid from 30 to 400 ms.
- **Decay:** the times to fall 20 dB and 40 dB, T60, and where the ring meets the noise floor.
- **Noise and contamination:** the residual ring before the onset (masking), the low-band gain across the onset, and
  whether the next stroke cut the ring.

### Selection

Every rule is a threshold on a measured value, set where the recordings show a natural break (`lib/classify.ts`).
Every stroke's decision is recorded with its reasons in `bank-plan.json`.

| Decision | Strokes |
|---|---|
| selected (a sample) | 113, plus the roll phrase |
| reserve (usable, not needed: each layer keeps its 5 best-ranked strokes) | 71 |
| excluded | 154 |
| between measured families (BODY take) | 7 |

The exclusion reasons are below. A stroke can have several.

| Reason | Count |
|---|---|
| masked: the previous stroke's ring under the attack is too loud (the sample would carry it) | 112 |
| open stroke whose ring the next stroke cut while still loud | 50 |
| not the drum: the strongest low peak is outside 108–150 Hz (handling noise) | 28 |
| does not excite the head (low band gain under 10 dB) | 18 |
| short stroke whose decay the next stroke cut | 14 |
| open stroke with no ring | 11 |
| faint: peak under −40 dBFS, less than about 29 dB above the noise floor | 10 |
| next stroke under 60 ms later | 8 |
| a second stroke inside the sample: a contact that adds energy to the ring | 6 |
| clipped at full scale in the recording (3 slaps, 1 pressed mute) | 4 |
| isolated: 18.7 dB softer than every other mute, too far away to share a layer | 1 |

**Layers and round robin** (`lib/layers.ts`):
- **Layers:** an articulation's usable strokes are sorted by loudness and split into contiguous layers by optimal
  natural breaks (Fisher/Jenks). There are 1–4 layers, at least 2 strokes per layer where possible and spans of at
  most 9 dB where possible. A layer exists only where strokes were played.
- **Round robin:** within a layer, the 5 strokes with the cleanest recording are kept. They are ranked by masking,
  tail completeness and contacts inside the tail.

**Tuning:** the ROLLS take was recorded with the head at 115.3 Hz; the other takes are at 123.23 Hz. Its strokes carry
`tuningRatio` 1.068777 (+1.15 semitones), which is applied at playback. The WAVs are not resampled.

## Every transformation applied to the audio

A sample is a frame range of one recording with these operations applied, and no others:

1. **Range.** It starts 88 frames (2.0 ms) before the detected onset, so the first rise of the contact is kept. It
   ends either 50 ms after the ring meets the noise floor (a complete tail) or 5 ms before the next stroke (a cut
   tail). It is at most 4 s long.
2. **DC offset removal.** The recording's exact mean (sum of all samples ÷ frame count) is subtracted.
3. **Fades.**
   - The fade-in is a smoothstep over the first 66 frames (1.5 ms) of the pre-roll, so the onset itself is at unity.
   - On a complete tail, the fade-out is a smoothstep over the last 100 ms (at most 30 % of the sample), where the
     ring is already at the floor.
   - On a cut tail, the fade-out covers the last 40 % of the sample, between 30 and 200 ms.
4. **One rounding to 16-bit PCM**, with a clamp at full scale.

What was not done: no gain, no normalising, no compression, no denoising, no EQ, no resampling, no time-stretching,
no layering and no synthesis. A stroke keeps the level it was played at: sample peaks run from −0.03 dBFS (a hard
center stroke) to −27.5 dBFS (a light body knock), and loudness from −10.3 to −46.8 dB, as played.

At playback, DaemonV12 applies these per stroke:
- a gain, from velocity, to the exact loudness target, at most +6 dB;
- a playbackRate, for tuning and the ROLLS correction;
- a gate with a release, for the hand's damping;
- an optional attack softening;
- an `offsetSeconds` when a stroke on the first tick has to start inside its pre-roll.

All of these are listed per stroke in `report.json`.

## Nothing fabricated

- Every sample is one recorded stroke. `roll-swell` is one recorded phrase, kept whole.
- No velocity layer, articulation or round-robin alternative was synthesized, duplicated or derived from another.
  Where the recordings stop, the instrument says so: soft mutes are attenuated medium mutes, and no rim exists.
- The instrument's descriptions of the strokes are measured values: pitches, mode balances and decay times.

## Verification

- `bank/bank.json` holds every WAV's SHA-256 and byte count. Its fingerprint, a SHA-256 over all names and hashes in
  kit order, is `ebdda3fdb8dc31dffb71c9defdfdcb5a91fd6c0f4370a465ff97912c88d82e6d`.
- `node human-percussion-lab/meinl-hand-drum-001/build-bank.ts SOURCES_DIR --check` re-cuts the bank from the
  recordings and compares the result byte for byte.
- `release.json` freezes version 1.0.0: it records the SHA-256 of every file of the instrument.
  `node human-percussion-lab/meinl-hand-drum-001/package.ts check` verifies a checkout and its WAVs.
  `package.ts verify` checks the importable package.
- `npm test` (`tests/meinl-hand-drum.test.ts`) runs these checks:
  - it requires every frozen file to match `release.json`;
  - it regenerates `bank-plan.json` from `analysis/strokes.json` and requires an identical file;
  - it checks `bank.json` against the plan and `kit.json`, and recomputes the fingerprint;
  - where the WAVs are present, it verifies every hash and renders through DaemonV12 twice, requiring identical bytes.
- Renders are deterministic: the same score, bank and engine give the same bytes.

## Distribution

- **The repository holds no audio from these recordings.** It holds code, measurements, the plan, the articulation
  map and the hashes.
- **The auditions were delivered privately to the owner.** These are the four demos and the freestyle A/B.
- **The v1.0.0 preservation package is private.** At the owner's request it was copied to the owner's private
  storage, with owner-only access. It holds the 114 bank WAVs, the importable package, the demo and A/B masters and
  scores, the documentation, and checksums with rebuild instructions. Its location is recorded only inside it.
- **The owner's word is needed for anything else.** Any other copy, upload or commit of the audio waits for the
  owner's decision.
