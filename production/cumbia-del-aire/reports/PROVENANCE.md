# CUMBIA DEL AIRE · Instrument and source provenance

**No recordings, samples, loops, SoundFonts or third-party audio are used. Every sound is synthesised by the code listed here.**

## Instruments

| Part | Instrument | Source | How it makes sound |
|---|---|---|---|
| organ lead, organ chords | Órgano Costeño (original model of a 1970s transistor combo organ) | `production/cumbia-del-aire/cumbia/instruments/organ.py` | divider-organ additive wavetables, shared analog vibrato LFO, key click, swell pedal into a tube amp |
| bass | Bajo Costeño (original finger-style electric bass) | `production/cumbia-del-aire/cumbia/instruments/strings.py` | extended Karplus-Strong waveguide, four strings, flat-wound losses, bridge pickup, tube bass amp |
| rhythm guitar, requinto guitar | Guitarra Costa (original clean single-coil electric guitar) | `production/cumbia-del-aire/cumbia/instruments/strings.py` | same waveguide, six strings, pick excitation, muted chucks, clean amp; spring reverb and tape echo in the mix |
| güiro | original güiro model | `production/cumbia-del-aire/cumbia/instruments/perc.py` | ridge-by-ridge stick excitation into gourd resonances |
| timbales (open, rimshot, cáscara, muffled) | original timbales model | `production/cumbia-del-aire/cumbia/instruments/perc.py` | membrane and metal-shell modal synthesis with stick contact |
| cowbell | original cencerro model | `production/cumbia-del-aire/cumbia/instruments/perc.py` | modal bell, mouth and body strokes, tuned to E5 |
| kick | original felt pedal kick | `production/cumbia-del-aire/cumbia/instruments/perc.py` | pitch-swept sine with felt beater |
| congas (conga D4, tumba A3) | DaemonV12 Timbre Lab organic-percussion/skin 0.1.0+timbre-lab | `timbre-lab/skin.ts through the unchanged Signature Rack, called by production/cumbia-del-aire/rack-bridge.ts` | physical hand-on-skin model (open, slap, bass, tap, mute), rendered at 44.1 kHz in Float64 and resampled to 48 kHz (polyphase, Kaiser) (Timbre Lab instruments are documented as not approved and not frozen; used here by registration, no lab or rack file changed) |

## Composition

- **Originality:** Melody, bass lines, harmony choices, arrangement and percussion parts were written for this commission. No existing composition, recording, recognisable melody or lyric was consulted or reproduced; there are no lyrics.
- **Style reference:** the instrumentation and rhythmic language of 1970s Mexican electric tropical cumbia, as the brief requested.
- **Earlier cumbia work:** the README of SOLECITO (this repository's earlier cumbia cue for NextCustomer) was read for context and the BOLLO sound-lab branches were only located by search; no material, instrument or code from either is reused.
- **Cumbia para los marcianos:** not found in either repository (all branches, history and file contents searched) or in the connected Google Drive; not consulted.
- **Clearance:** No automated melody-similarity check against a commercial database was possible here; a musicologist or clearance check is advisable before broadcast.

## Picture source

`mataindustries/enm-studio` at `33e7c390d5b2` (branch `claude/gracious-heisenberg-33wsla`).

Picture duration verified by:

- gate-02/event-map.json: fps 30, duration_frames 750
- blender-prism/gate02.bridge.json: output.fps 30, frames [0, 749] (build_blend.py writes these into the scene)
- .blend SHA-256 equals benchmark/candidate.json blend_sha256_authoring_build
- PRISM.md: shot timing and event map carried across unchanged and parity-checked

| File | SHA-256 |
|---|---|
| `projects/enm-sandbox/climate-shift/gate-02/event-map.json` | `fb872eca1e38ac7f4c01015dfa9295dff1b17035226f7a4df4fd6e12d65716e2` |
| `projects/enm-sandbox/climate-shift/gate-02/scene.json` | `b8f96185e03dfe530cfc40f0acc3d37235ee7b0a11812fd4c252a54b4d41fbd1` |
| `projects/enm-sandbox/climate-shift/blender-prism/gate02.bridge.json` | `0abf75c81518d6fd1ec8e630b3dcd66cddc5b0742408a77f18e02436cc3d730e` |
| `projects/enm-sandbox/climate-shift/blender-prism/climate-shift-gate02-prism.blend` | `e033564357309de6dba0d9cb264efc1d52e741b984d486a211cd9f4296d9a470` |
| `projects/enm-sandbox/climate-shift/blender-prism/benchmark/candidate.json` | `4214df28aaa681f7a2f29cfa95aff807f774e174487c7acd1ed80e624c05b0e6` |
| `projects/enm-sandbox/climate-shift/blender-prism/PRISM.md` | `5a8b1f57ab9dc2ea5c75eadd6a1263003867ce2da88a810a41c77fe2c476329b` |

## Ecosystem

Paleo Lab and the Daemon Crate are described on the DaemonV12 site as private R&D and are not present in this repository; they were not used. On main, the instrument ecosystem is the Signature Rack, the Timbre Lab and the Composer Kit; the Timbre Lab hand skin is used. Unmerged branches hold further experiments (feat/fable-electro-lab: a motif-development layer and the DAEMON//CRUSH processor; the sound-lab branches: the BOLLO coin and GRIND instruments). None is a cumbia-band instrument and none was used.

| DaemonV12 file used unchanged | SHA-256 |
|---|---|
| `timbre-lab/skin.ts` | `553adcd8806f29e6da74bfa840f996523375a3d6d6c3a2235b3e6cd49bdcc5e3` |
| `timbre-lab/registry.ts` | `32247c1a9fe24f41fb173940b8387a4c5349638fd20b633f03cdd3751aff9854` |
| `timbre-lab/register.ts` | `885bc06a3bc312965a6d4d24f0c5a2446b96b7b94770d4b91fb61a2c1b157fa9` |
| `timbre-lab/index.ts` | `ef33226be7b37a64ec393c2b4964672f8c981e67f949e9d3a091c6666a7d67a5` |
| `timbre-lab/util.ts` | `94710a6b368443b0351da26ac039e52f71bc373eb25e10ca52819c6d79bd239c` |
| `studio-001/rack/score.ts` | `be6d52b5a19d60af3fd5b706f54e3d1be549ded7d6b811b890083a53937e1db8` |
| `studio-001/rack/render.ts` | `952a3c54dc08b1e0e9da5b0a6408db5e3b54fc20176b7eb350e241f9471e8d91` |
| `studio-001/rack/curves.ts` | `2ad95943ef9036bc8a03ddb6fcb8ddd39dd2c884ead74406bbb270abd37a10e0` |
| `studio-001/rack/registry.ts` | `c8f773b0c23b59878e2f86769614d088c6128caaa8454e1decfe50facd934c19` |
| `studio-001/rack/types.ts` | `a1b5fb48a6419f17fdcaddded0ee748cb8a929a3be30aa86c54516309e733955` |
| `studio-001/rack/index.ts` | `bd10c8a2ef42716b9cac8ee2f4136b1d8c84cb762e5fbf78823e6bd4e69f63aa` |
| `studio-001/rack/frozen.ts` | `6167ecc9eb3ca4ffdc79b91274353010db41e14c8fe2cb8e14aa889c0bb6cbef` |

## Tools

- python: 3.13.18
- numpy: 2.5.3
- scipy: 1.18.1
- numba: 0.68.1
- node: v22.23.5
- ffmpeg: ffmpeg version 6.1.1-3ubuntu5 Copyright (c) 2000-2023 the FFmpeg developers

Hashes of every source file and every output are in [`provenance.json`](provenance.json).
