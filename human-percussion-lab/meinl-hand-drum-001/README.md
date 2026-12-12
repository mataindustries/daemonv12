# MEINL HAND DRUM 001

The owner's MEINL hand drum as a playable DaemonV12 instrument. Every sound is a stroke the owner played. The seven
articulation recordings were measured stroke by stroke, and the usable strokes were cut out at the level they were
played. They are played back with the hands' behaviour a one-shot sampler lacks: velocity layers from the recorded
dynamics, round robin, a hand that damps the ring, rolls, flams, the recorded roll swell and tuning.

- **114 samples, 11 articulations, 65.5 s of audio.** The audio was cut from the recordings with unity gain and no
  normalising, denoising or resampling. Bank fingerprint
  `ebdda3fdb8dc31dffb71c9defdfdcb5a91fd6c0f4370a465ff97912c88d82e6d`.
- **The output is plain DaemonV12 JSON.** A score compiles to one native `drumkit` track. It renders on the
  unchanged engine and can be edited and mixed like any other track.
- **This is a lab instrument.** It is not in the Composer Kit, the Signature Rack or any shared catalog, and it
  changes none of them.
- **The audio is private.** The recordings are in the owner's private storage. The bank WAVs and auditions are rebuilt
  locally and never committed, because this repository is public. See [PROVENANCE.md](PROVENANCE.md).
- **Version 1.0.0, frozen.** The owner approved this version on 2026-12-12. `release.json` pins every file, and a
  private, importable package carries the bank WAVs. See
  [Version 1.0.0 and the importable package](#version-100-and-the-importable-package).

Related documents: [PROVENANCE.md](PROVENANCE.md) covers custody, hashes and every transformation.
[COMPARISON.md](COMPARISON.md) measures the instrument against the owner's freestyle performance.

## Quick start

You need Node 22.18 or later and the bank WAVs. If you have the v1.0.0 package, import it
([below](#version-100-and-the-importable-package)) and skip the cutting step.

Otherwise you need a folder holding byte-identical copies of the eight recordings listed in
[source-manifest.json](source-manifest.json). Every tool checks each file's size and SHA-256 and refuses to run if
they differ. Cut the bank once (it writes `bank/samples/*.wav`, which git ignores):

```bash
node human-percussion-lab/meinl-hand-drum-001/build-bank.ts SOURCES_DIR
```

Play a score or an ensemble:

```bash
node human-percussion-lab/meinl-hand-drum-001/perform.ts human-percussion-lab/meinl-hand-drum-001/demos/02-latin-groove.json OUT_DIR --render --format wav,mp3
```

`perform.ts` writes these files:
- `OUT_DIR/project.json`: an ordinary DaemonV12 project.
- `OUT_DIR/report.json`: every stroke with its sample, layer, target loudness, gain, rate and the reason it was damped.
- `OUT_DIR/assets/meinl-hand-drum-001/`: copies of the kit, because the engine refuses assets outside the project.

With `--render` it also runs `bin/daemonv12.js render` into `OUT_DIR/render`. Read the warnings it prints: each one
names a beat and says what to change.

Scores compile without the WAVs, because `bank/bank.json` is committed. Only rendering needs the WAVs.

## Version 1.0.0 and the importable package

The owner approved version 1.0.0 and it was frozen on 2026-12-12.
- **Every file is pinned.** [release.json](release.json) records the SHA-256 of every file of the instrument: code,
  data, docs, demos and its test. `bank/bank.json` records every WAV. `npm test` fails if a frozen file changes.
- **Changes need a new version.** Run `package.ts release VERSION DATE` and note the version here.
- **The package is private.** `meinl-hand-drum-001-v1.0.0.zip` holds the frozen files and the 114 bank WAVs at their
  repository paths. It lives in the owner's private preservation package, not in this repository, because the audio
  is private.

To import it into a DaemonV12 checkout (0.7 or later) without rebuilding the bank, unzip it at the checkout's root:

```bash
unzip -o meinl-hand-drum-001-v1.0.0.zip -d DAEMONV12_CHECKOUT
```

Then, from the checkout, check every frozen file and every WAV:

```bash
node human-percussion-lab/meinl-hand-drum-001/package.ts check
```

After that, `perform.ts` plays scores as above, and the WAV-dependent tests run instead of skipping.

`package.ts` has two more commands:
- `package.ts verify PACKAGE.zip` checks a downloaded package before you unzip it.
- `package.ts zip OUT_DIR` writes the package from a checkout that has the WAVs. The zip stores its files uncompressed
  in a fixed order with fixed timestamps, so the same release always gives the same bytes.

**Without the compiler.** The `bank/` folder (`kit.json` plus `samples/`) is a ready DaemonV12 drumkit asset folder.
Copy it to a project's `assets/meinl-hand-drum-001/` and write drumkit notes whose `pitch` is a sample name, such as
`"center-2c"`. You then choose samples and levels yourself: the velocity law, round robin and the hand's damping come
only from `compile`/`perform.ts`.

## Writing for the drum

### A score

```json
{
  "schema": "daemonv12.meinl-hand-drum-001.score/1",
  "title": "Sketch",
  "bpm": 96,
  "seed": 1,
  "notes": [
    [0, 0, "center", 0.8],
    [1, 0, "mute", 0.45],
    [1.5, 0, "slap", 0.9, { "flam": 20 }],
    [2, 1.5, "roll", 0.3, { "to": 0.9, "rate": 0.125, "rateTo": 0.0625 }],
    [3.5, 0, "center", 1.0],
    [5, 0, "damp", 0, { "release": 0.25 }]
  ]
}
```

Each note is `[beat, beats, articulation, velocity, options?]`:
- `beat` counts quarter notes from 0, the start of the score. Fractions are fine (0.25 is a sixteenth).
- `beats` set to 0 lets the stroke ring until a hand damps it. A positive value makes the hand damp it after that many
  beats. For a roll, `beats` is the length of the roll.
- `velocity` is in (0, 1]. See [Dynamics](#dynamics).
- `parts: [{ "at": 16, "repeat": 4, "every": 4, "notes": [...] }]` repeats a cell. Its note beats are relative to `at`.

| Score field | Default | What it does |
|---|---|---|
| `bpm` (20–300), `beatsPerBar`, `bars` | –, 4, auto | tempo, metre, minimum length |
| `seed` | 1 | round robin, roll timing and humanizing; the same seed gives the same performance |
| `tune` | 0 | semitones for the whole drum (playbackRate); keep within ±3 |
| `level` | −8 | dB relative to the recorded level; at 0 overlapping strokes clip |
| `pan` | 0 | −1 to 1 |
| `damping` | `natural` | `natural`, `tight` or `open`; see [The hands](#the-hands-damping) |
| `ring` | none | cap in seconds on how long any stroke rings |
| `release` | 0.07 | seconds a note with a length takes to be damped |
| `humanize` | none | `{ "timingMs": 5, "velocity": 0.035 }`: seeded triangular scatter |
| `attack` | 0 | seconds of attack softening on every stroke: a pushed contact rather than a strike |
| `dynamicRangeDb` | 40 | dB spanned by velocity 0 to 1 |
| `effects` | none | native DaemonV12 track effects (highpass, lowpass, compressor, saturation, delay, reverb, ...) |

| Note option | What it does |
|---|---|
| `to` | roll: velocity at the end, for a crescendo or decrescendo |
| `rate`, `rateTo` | roll: beats between strokes at the start and at the end (default 0.125); a smaller `rateTo` accelerates |
| `stroke` | roll: articulation of its strokes (default `roll`; try `mute`, `center`, `edge`) |
| `hands` | roll: `false` for machine-even strokes; the default alternates hands, the second 1.5 dB weaker and ±2 ms loose |
| `flam`, `flamStroke` | a grace stroke this many ms before the note, 10 dB softer (15–45 ms sounds natural) |
| `tune` | semitones for this note, added to the score's `tune` |
| `ring` | `true`: later strokes do not damp this note; only `damp` and its own length do |
| `release` | seconds this note takes to be damped; on a `damp` note, the time everything takes |
| `attack` | seconds of attack softening for this note |
| `sample`, `layer` | pin a recorded sample (e.g. `"center-2c"`) or a velocity layer, for showcases |

### Several drums and other instruments: an ensemble

An ensemble compiles to one project with up to 15 tracks: one drumkit track per drum part, plus native tracks.

```json
{
  "schema": "daemonv12.meinl-hand-drum-001.ensemble/1",
  "title": "...", "bpm": 104, "key": "A minor", "seed": 23,
  "master": { "gainDb": 3, "effects": [ { "type": "compressor", "thresholdDb": -14, "ratio": 2 } ] },
  "drums": [
    { "id": "conga", "level": -9, "humanize": { "timingMs": 5, "velocity": 0.035 }, "notes": [ ... ] },
    { "id": "quinto", "tune": 3, "pan": 0.45, "level": -11, "notes": [ ... ] }
  ],
  "tracks": [ { "id": "kick", "instrument": { "type": "drumkit", "kit": "assets/v12-signature/kit.json" }, "...": "..." } ],
  "assets": [ { "from": "packs/v12-signature-v1/assets/v12-signature", "to": "assets/v12-signature" } ]
}
```

- A drum part takes every score field except `title`, `bpm` and `beatsPerBar`, which come from the ensemble.
- Each part gets its own seed, derived from the ensemble seed and the part id, so editing one part never reshuffles
  another.
- Native tracks are copied as written. `assets` copies repository folders into the project.

### From code

```ts
import { compile } from './lib/instrument.ts';
import { installBank } from './perform.ts';
const bank = installBank(projectDir);   // copies kit.json and the WAVs; checks every hash
const { track, notes, warnings, stats } = compile(score, bank, { kitPath: 'assets/meinl-hand-drum-001/kit.json', trackId: 'hands' });
```

`track` is a native drumkit track you can add to any DaemonV12 project. `notes` explains every stroke. `ensembleProject`
and `projectFor` build whole projects.

## Articulations

Loudness is K-weighted over the first 150 ms of the stroke, in dB on a LUFS-like scale, as recorded. The "softest at"
column gives the velocity at which the softest recording is reached. Below it, that recording is played quieter: the
timbre stays the same and no softer stroke is invented.

| Articulation (alias) | The stroke | Layers: loudness range (samples) | Softest at | Sample length |
|---|---|---|---|---|
| `center` (`open`) | open stroke in the middle of the head: the 123 Hz fundamental dominates, dark attack | −42.4…−34.9 (5) · −31.3…−25.2 (5) · −20.8…−12.7 (5) | 0.26 | 0.66–1.55 s |
| `edge` | open stroke near the edge, fundamental ring, a little brighter | −32.4…−29.5 (2) · −25.5…−23.4 (3) · −19.3…−15.1 (5) | 0.57 | 0.98–1.68 s |
| `edge-ring` (`tone`) | edge stroke whose ring is the 452–482 Hz overtone: the singing tone | −34.1…−23.3 (2) · −21.2…−14.3 (4) | 0.51 | 0.80–1.55 s |
| `mute` | the hand stays on the head: a short thud, 125–129 Hz | −27.7…−26.2 (2) · −24.4…−22.5 (5) · −21.8…−19.5 (5) | 0.79 | 0.19–0.36 s |
| `mute-press` (`press`) | muted and pressed: the tension and pitch rise to 133–140 Hz | −25.0…−20.5 (5) | 0.89 | 0.20–0.26 s |
| `slap` | bright crack over the head ring | −32.5…−29.8 (3) · −26.9…−23.0 (5) · −21.1…−17.1 (5) · −13.0…−10.3 (2) | 0.44 | 0.26–1.22 s |
| `body` (`knock`) | dry, bright knock on the shell; falls 20 dB within 80 ms | −46.8…−38.1 (5) · −35.4…−33.3 (5) · −31.5…−28.3 (5) | 0.54 | 0.11–0.29 s |
| `body-open` | bright knock that leaves the head ringing at 123 Hz | −39.5…−33.8 (5) · −29.9…−26.4 (5) | 0.67 | 0.25–0.94 s |
| `body-ring` | dark shell stroke ringing at the 467 Hz mode | −38.5…−29.7 (2) · −28.6…−26.0 (3) | 0.69 | 0.25–0.70 s |
| `roll` | one finger stroke from the recorded roll: light, fundamental-dominant | −42.8…−38.0 (5) · −34.0…−31.4 (5) · −28.6…−27.0 (5) · −24.1…−19.9 (5) | 0.43 | 0.08–0.32 s |
| `roll-swell` (`swell`) | the recorded roll as one phrase: it accelerates to ten strokes a second and crescendos into an accent | one phrase, accent −13.7 | – | 4.45 s |
| `damp` | not a sound: the palm stops everything that rings | – | – | – |

Pitch reference: the open head strokes sit at 123.23 Hz, about B2 (3 cents flat). `tune: -2` puts the drum on A2,
`tune: 1` on C3. The ROLLS session was recorded with the head at 115.3 Hz, so its strokes are retuned +1.15 semitones
at playback and match the rest.

## Dynamics

- **Velocity is loudness.** 1.0 is the hardest recorded stroke of that articulation. Each 0.1 below it is 4 dB softer.
  The stroke comes from the layer recorded at that loudness and is trimmed to the exact target (at most +6 dB).
- **Articulations keep their recorded balance.** A `mute` at 1.0 is −19.5 dB and a `center` at 1.0 is −12.7 dB,
  as the owner played them. Do not raise mutes to match open tones; that is how the drum sounds.
- **Soft-to-hard is real only where it was recorded.** `center` covers 30 dB in three layers, so a ladder from 0.26
  to 1.0 changes timbre as well as level. `mute` covers 8 dB and `mute-press` 4.5 dB, so a soft ghost mute is a
  medium mute played quieter.
- **Repeated strokes rotate.** Strokes of the same articulation near the same loudness rotate among 2–5 recordings
  and never repeat the last one. The rotation is seeded per articulation, so it is deterministic.

## The hands (damping)

| `damping` | A head stroke damps what rings over | Use for |
|---|---|---|
| `natural` (default) | 90 ms (open strokes), 30 ms (`mute`, `mute-press`) | anything played by one player |
| `tight` | 40 ms / 15 ms, and every ring is capped at 0.6 s | dry, articulate grooves under electronics |
| `open` | nothing; only lengths and `damp` end a ring | washes, drones, trance rolls |

- **Shell strokes do not touch the head.** `body` and `body-ring` neither damp the head nor are damped by head
  strokes. `body-open` is a head ring, so head strokes damp it.
- **A length is a damp.** `[0, 1, "center", 0.8]` is damped by the hand after one beat. This is a choke.
- **`damp` is a palm.** `[8, 0, "damp", 0]` kills every ring over 0.05 s. Use `{ "release": 0.25 }` to `0.8` for a slow
  palm, or `0.04` for a hard kill on the last beat.
- **`ring: true` keeps a stroke ringing.** Give it to the stroke that should ring on while ghost strokes play over it,
  as a hand drummer's open tone does. Without it, every later head stroke damps it.

## Rolls, flams, swells

- **Rolls.** `[16, 2, "roll", 0.3, { "to": 0.9, "rate": 0.125, "rateTo": 0.0625 }]` plays a two-beat roll that
  accelerates and crescendos, with alternating hands. **Land every roll on an accent** (a `center` or `slap` on the
  beat after it). Roll strokes were recorded inside a roll, and each recording stops where the next roll stroke began
  (0.07–0.30 s). Played alone, followed by silence, they stop short, and the compiler warns. For single soft strokes
  use `center` (down to −42 dB) or `edge`.
- **Flams.** `{ "flam": 25 }` on any stroke adds a grace stroke 25 ms before it, 10 dB softer.
- **The swell.** `[32, 0, "swell", 1.0]` names the beat where the swell's accent lands. The phrase starts 3.4 s
  earlier, at the reference tuning, so leave it room. If it would start before the score, its beginning is skipped
  and you get a warning. Its length is fixed; velocity scales it.

## Tuning and envelope

- `tune` changes pitch and length together through the sample's playbackRate, like a tape or a sampler. ±3
  semitones keeps the drum's character; the demos use −3 (tumba, hide drum), −2 (A2), +1 and +3 (quinto, bone
  rattle). The compiler warns beyond ±3; the engine allows ±24.
- `attack` (0.005–0.02 s) softens the contact. Note lengths and `release` shape the ring. `level` and the track's
  `effects` set its place in the mix.

## Demonstrations

The four demos are in [demos/](demos). Each is an ensemble file with its own description. The renders below are
the private MP3 auditions; render them yourself with `perform.ts`.

| Demo | What it shows | Length | Loudness | True peak |
|---|---|---|---|---|
| [01 Dry showcase](demos/01-dry-showcase.json) | center ladder soft to hard and back; repeated strokes (round robin); edge and tone; open/mute talk with pressed mutes; slaps soft to hard, damped short and long; body knocks; a crescendo roll into a flam; palm damps; the swell; no effects | 41.6 s | −21.4 LUFS | −1.4 dBTP |
| [02 Latin groove](demos/02-latin-groove.json) | 104 BPM tumbao on one drum played as three (tumba −3, conga, quinto +3): heel-toe mutes, slap on 2, open tones on 4 and 4-and; quinto slaps, flams and rolls; a break, a roll into the last downbeat, a palm | 37.8 s | −20.6 LUFS | −1.2 dBTP |
| [03 PALEO LAB ritual](demos/03-paleo-lab-ritual.json) | 66 BPM cave ritual: hide drum tuned down with pressed mutes that talk upward and the swell into the climax; a hollow trunk of body strokes three against four; bone rattles of knocks and finger rolls tuned up; long reverbs | 48.1 s | −21.9 LUFS | −2.3 dBTP |
| [04 MATARUIDO hybrid](demos/04-mataruido-hybrid.json) | 122 BPM, A minor: the drum on A2 with tight damping, compression and saturation carries the groove; a C3 part through a dotted-eighth delay; V12 SIGNATURE kick, hats, clap and ABYSS sub; a breakdown with the swell; a palm kill | 31.8 s | −18.1 LUFS | −1.7 dBTP |

## Recipes

- **Tumbao.**
  - Mutes heel-toe on the eighths at 0.34–0.45.
  - A slap on 2 at 0.82–0.9.
  - Open `edge` tones on 4 and 4-and at 0.72–0.78.
  - `humanize: { "timingMs": 5, "velocity": 0.035 }`.
- **Three drums from one.** Use `tune` −3, 0 and +3, pan −0.4, 0 and +0.45, and levels −9, −9 and −11. It is still
  one drum retuned, and it sounds like a family of drums.
- **Talking drum.** Put `mute-press` after open strokes: the pitch rises by 10–17 Hz under the hand.
- **Open tone under ghosts.** `[0, 0, "center", 0.8, { "ring": true }]`, then light `mute` or `center` ghosts at
  0.3–0.45, then `damp` where the phrase ends.
- **Ritual.**
  - `tune: -3` and flams of 35–45 ms.
  - Reverb with `roomSize` 0.95, `decaySeconds` 4.5 and `wet` 0.32.
  - The swell into the climax.
  - A last stroke with `ring: true`, then `damp` with `release: 0.8`.
- **Hybrid groove under electronics.**
  - `tune: -2`, `damping: "tight"` and highpass 70 Hz.
  - Compressor at −22 dB threshold, 3:1 ratio, 4 ms attack.
  - Saturation at 6 dB drive and 25 % mix.
  - A second part at +1 through saturation and a dotted-eighth delay.
  - End with `damp` and `release: 0.04`.

## Recommended applications

- **Acoustic hand percussion in Latin, Afro-Caribbean and world grooves.** Articulation, dynamics and the hand's
  damping carry these styles, and they come from the real drum.
- **Ritual and cinematic percussion.** Tune it down, use the swell, long reverbs and slow palm damps.
- **An organic, human layer against machine drums** (MATARUIDO). Use tight damping, saturation and delay: one played
  part against a quantized kit.
- **Rolls, crescendos and transitions** into downbeats.
- **Replaying a real performance.** The freestyle comparison shows the instrument following a played take within
  0.3 dB per stroke and about 1 ms of attack timing.

## Known limitations

- **No rim recording.** None of the seven takes contains rim shots. `edge-ring` is the closest sound; a real rim
  needs a new recording, and none was faked.
- **No very soft strokes for some articulations.** `mute` was recorded over 8 dB and `mute-press` over 4.5 dB. One
  mute stroke 18.7 dB softer than all the others could not form a layer of its own and was left out. `body-ring` has
  only five strokes.
- **Roll strokes are short (0.07–0.30 s).** Use them in rolls and land rolls on accents.
- **The ROLLS session was retuned.** It was recorded 1.15 semitones lower, so its strokes play 6.9 % faster: a little
  shorter and brighter than played.
- **Clipped strokes are excluded.** Three slaps and one pressed mute reached full scale in the recording. Their
  loudness lies inside the playable range, so no dynamic level is lost.
- **Damping is all or nothing.** A hand resting lightly on the head (partial damping) is not modelled: a damp stops
  the ring over 15–90 ms.
- **The library session is brighter than the freestyle session.** It is 5–10 dB brighter above 500 Hz and its attacks
  are sharper (see [COMPARISON.md](COMPARISON.md)). DaemonV12 has no shelving EQ, so the colour of the freestyle
  session cannot be matched exactly.
- **No room tone between strokes.** Each sample carries its own recorded noise floor (about −68.6 dBFS) and fades to
  digital silence after its tail. Under reverb or other instruments this is inaudible; solo and exposed, the gaps are
  cleaner than the room was.
- **Faint ticks inside samples are kept.** A finger settling during a ring is part of the recording.
- **One drum, mono.** The "family of drums" in the demos is one drum retuned; place it with `pan`.
- **Audio is not in the repository.** Without the owner's recordings and `build-bank.ts`, scores compile but do not
  render.

## Files

| File | What it is |
|---|---|
| `source-manifest.json` | the eight recordings: file name, role, size, SHA-256, format |
| `analyze.ts` → `analysis/strokes.json` | every onset of every recording, measured (transient, loudness, spectrum, modes, decay, noise, masking) |
| `plan.ts` → `bank-plan.json` | classification and every keep/exclude decision with its reason, layers, round robin, frame-exact cuts |
| `build-bank.ts` → `bank/bank.json`, `bank/kit.json` | the articulation map and kit (committed); `bank/samples/*.wav` stays local |
| `perform.ts`, `lib/instrument.ts`, `lib/ensemble.ts` | the playable instrument: score → DaemonV12 project |
| `compare.ts`, `lib/transcribe.ts` → `comparison/` | the freestyle transcription and its measurements |
| `demos/` | the four demonstration ensembles |
| `lib/` | WAV I/O, DSP, onset detection, features, classification, layers, bank cutting |
| `release.json`, `package.ts` | the v1.0.0 record (every file's SHA-256) and the packager: check, verify, zip, release |
| `../../tests/meinl-hand-drum.test.ts` | deterministic tests (`npm test`) |

## Tests

`npm test` runs [tests/meinl-hand-drum.test.ts](../../tests/meinl-hand-drum.test.ts), 29 tests covering these areas:
- **Signal processing** on synthetic strokes: onset detection and stroke measurement.
- **Plan and bank:** classification rules, natural-break layers, the seeded generators, extraction (DC, fades, unity
  gain, no normalising), WAV round trip and bank determinism. The committed plan is regenerated byte for byte from
  the committed analysis, and the second-stroke rule is checked.
- **Bank consistency:** articulation map, layers and fingerprint.
- **The instrument:** velocity law, round robin, damping presets, `ring`, `damp`, rolls, flams, swell, tuning, timing
  fractions, humanizing, ensembles and the four demos.
- **The transcription rules** and the committed comparison.
- **The v1.0.0 freeze:** every file against `release.json`.

Three tests need the local bank WAVs and skip without them:
- the WAV hash check;
- the package test, which checks that the zip is deterministic and complete and that a changed or added file is
  refused;
- an end-to-end render through DaemonV12, which checks byte-identical repeats, sample-accurate placement and the exact
  level.
