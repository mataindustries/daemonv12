# PULSO CLANDESTINO V4: final mix and master

The same song as V3: same score, same 88 bars, same 122 BPM, same strokes. V3's `song.py`, `kit.py`, `dsp.py` and compiled drum
are imported, not copied, so the composition cannot drift. Only the sound changed, and each fix sits where the fault began.

## What was wrong, and what was done

**1. The clipper at bar 73.** Seven milliseconds after the downbeat V3 stood 10.0 dB over the ceiling. Three things met on one sample:
the hand drum (alone 5 dB over), the edge-ring flam that answers it, and the club kick's click. In the same instant the
scene stepped up 2.3 dB, and the bus compressor had let go during the drum duel (-0.5 dB instead of its usual -3).
Now every player has its own peak ceiling, the drums and kitchen share one before the master, the scene climbs into bar 73
over a beat, and the flam is 1.5 dB lower. What reaches the master there is 4.3 dB over instead of 10.0.

**2. The hook in 61-64.** The drum, its answers and the kitchen now step back at the hook's own frequencies (about 1.15 and 3.6 kHz)
only while the tab or the cup is speaking.

**3. The voice at bar 65.** V3's word was a vocoder: its bands above 2.5 kHz were filled with synthetic noise even on vowels. The
noise now comes in on consonants only, the owner's natural take rides on the same syllables, and the bass and drums make
room at the voice's bands while the word sounds.

**4. Hiss.**

| Heard above 6 kHz | Verdict | Done |
|---|---|---|
| Gravel crunch, skillet ticks, mouth "ts", washer hits, can-tab nail, breath in the whisper, consonants | texture | kept: the hits measure the same before and after, within 0.05 dB |
| V3's room reverbs, fed by every tick: a constant bed, the main hiss of the drop | noise | darker sends and rooms, 10-15 dB lower |
| Gravel recorder's floor, raised 18 dB in the street | noise | removed at the recording |
| Vocoder's noise on vowels | noise | gated to consonants |
| Recorder's floor under the whisper, raised 19 dB | noise | removed at the recording |
| Drum samples' floor, lifted between strokes by compression and a top shelf | noise | removed in memory; the frozen sample bank is untouched |

The recordings themselves were quiet (floor near -78 dB). Most of the hiss was V3's own doing.

**5. Kept.** See the table. The drum is polarity-flipped inside the drop: as recorded it cancelled about 2 dB of the kick's lows in the first
30 ms of each downbeat.

**6. The three cues V3 missed.** The film's detector now finds all 106 of 106.

| Film time | What it is | Why V3 missed it | V4 |
|---|---|---|---|
| 5.850 | a real, locked roll stroke, exactly on time | its rise was 0.94 of the detector's threshold | that stroke +2 dB |
| 8.003 | a layer only V2 had; no locked stroke there | a beat between kick tail and drum ring fired 50 ms early, and the detector then ignores 70 ms | polarity flip; the bass note already there bites harder |
| 15.137 | a layer only V2 had | nothing in V3 spoke in the tab's band | the bass note already there bites harder |

One grace note before bar 61 is 4 dB lower, because it hid the downbeat the film ends on. No stroke moved.

## Measured

| | V3 | V4 |
|---|---|---|
| Whole song / first drop, LUFS | -11.9 / -9.0 | -11.9 / -9.0 |
| Peak over the ceiling at bar 73 | 10.0 dB | 4.3 dB |
| Deepest clipping, whole song | 9.7 dB | 3.6 dB (plus at most 2.2 dB of peak limiting, bar 77) |
| Hook against everything else on a phone, 61-64, median note | +0.2 dB | +4.8 dB |
| The word at 65, 67, 69: STOI in the mix (0 to 1) | 0.39 | 0.59 |
| Same, voice against the rest at 1 / 2 / 4 kHz | +1 / -3 / -9 dB | +10 / +6 / -1 dB |
| Bed of the rooms, 6-16 kHz, in the drop | -40 dB | -55 dB |
| Bed of the street, 6-16 kHz | -55 dB | -69 dB |
| Energy above 2 kHz, whole / drop | 6.3 / 5.9 % | 5.9 / 5.3 % |
| Energy below 60 Hz, whole / drop | 29.6 / 38.3 % | 29.0 / 36.8 % |
| Sides against centre, whole / drop | -13.9 / -12.7 dB | -13.3 / -11.8 dB |
| Lost in mono, whole / drop / duel | 0.3 / 0.4 / 0.9 LU | 0.3 / 0.4 / 1.0 LU |

- **Stems:** the ten 24-bit stems, read back from the files at unity gain, rebuild the master to -126 dB. Kick and bass are mono to the sample.
- **True peak:** master -1.05 dBTP, 320k MP3 -0.26 dBTP. The hand-drum stem alone peaks at +0.86 dBTP between samples; none clips in the file.
- **Bars 53-60:** all 116 locked strokes within 0.05 ms. Silence starts +0.14 and ends -0.02 ms from V2, the shout -0.07 ms. The
  bass return passes -20 dBFS 0.3 ms before V2 and -12 dBFS 1.9 ms after. Through the MP3 the strokes and cues are the same; the silence starts
  0.48 ms late.
- **Repeatable:** a second render from the raw recordings is identical to the byte.

## What the film's detector cannot tell you

- It hears one mono sum in two wide bands, so it cannot say which instrument it found. At 8.003 and 15.137 V4 answers with a bass note, not with V2's lost layer.
- It reads the time of a swell, not of a stroke. It places cues up to 22 ms off (3.954 s) where the stroke is within 0.05 ms. A film frame is 41.7 ms.
- Its threshold follows the loudest rise in the window, and it goes deaf for 70 ms after each find. A louder hit elsewhere can hide a
  quiet stroke: 5.850 passes with only 26 % to spare.
- The window closes at 15.75 s, 13 ms after its last cue (15.737, the downbeat of 61). That one will always be fragile.

## Rebuild

```bash
python mix.py HUMAN_DIR DRUM_SAMPLES_DIR OUT_DIR
```

```bash
python verify.py OUT_DIR REF_DIR
```

```bash
python measure.py levels OUT_V3 OUT_V4
```

```bash
python deliver.py OUT_V3 OUT_V4 DELIVERY_DIR
```

`measure.py` also takes `hiss`, `voice` (needs pystoi and HUMAN_DIR), `mono` and `small`. `noise.py` shows what the cleaning took from each recording;
V3's `phone.py` measures the hook. No audio is committed.

## Producer's calls

- Loudness stays at V3's. The headroom won back went into cleaner hits, not level.
- The release cut is bars 55-64 joined to 77-80, ending on the door of 81: roll, silence, shout, drop, hook, then the voice.
- The chopped voice in the second drop (73-80) is still rhythm, not words: STOI 0.42-0.46, as in V3.
- Nobody has judged this by ear in this repository. The numbers say what was measured and no more.
