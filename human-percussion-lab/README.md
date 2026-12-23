# Human Percussion Lab

Real instruments, played by the owner, made playable in DaemonV12 without losing what makes them human: the player's
dynamics, the differences between strokes, the hand on the skin.

| Instrument | What it is |
|---|---|
| [MEINL HAND DRUM 001](meinl-hand-drum-001/README.md) (v1.0.0, frozen) | the owner's MEINL hand drum: 114 recorded strokes, 11 articulations, velocity layers from the recorded dynamics, round robin, hand damping, rolls, flams, the recorded roll swell, tuning |

| Production | What it is |
|---|---|
| [PULSO CLANDESTINO V3](pulso-clandestino-v3/README.md) | the owner's song, led by the hand drum, with every other sound cut from the owner's kitchen recordings; bars 53-60 locked to a film |

## Principles

- **Originals are untouched.** The recordings stay in the owner's private storage. Tools read byte-identical local
  copies and refuse to run unless the size and SHA-256 match the instrument's source manifest.
- **No audio in git.** This repository is public and the recordings are private. Only code, measurements, plans,
  articulation maps and hashes are committed. Each instrument rebuilds its samples locally and proves them with a
  fingerprint.
- **Measured, not guessed.** Every stroke is detected and measured, and every keep or exclude decision is written
  down with its reason.
- **Nothing fabricated.** No synthesized velocity layers, articulations or alternates. Where the recordings stop,
  the instrument says so.
- **Deterministic.** The same recordings, plan and score give the same bytes. The tests prove it.
- **Separate from the catalogs.** The lab plays through the unchanged DaemonV12 engine (native `drumkit` tracks) and
  edits no shared catalog, kit or rack file. The Timbre Lab's synthesized `organic-percussion/skin` is a separate
  instrument; this lab samples real ones.

## Running

```bash
node human-percussion-lab/meinl-hand-drum-001/perform.ts SCORE.json OUT_DIR --render
```

```bash
node --test tests/meinl-hand-drum.test.ts
```
