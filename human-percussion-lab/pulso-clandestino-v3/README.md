# PULSO CLANDESTINO V3

MATARUIDO. 122 BPM, A minor, 88 bars, 2:54. A new production, not a remix of V2: new score, new instruments, new mix.
The only thing kept from V1 and V2 is the timing of bars 53-60, which a film is cut to.

**The idea.** A clandestine party, with a real door. The song starts in the kitchen, the door slams, you walk down the
street with the party behind the wall, you knock the word, somebody answers on the drum, and the drop is the room inside.

| Bars | | |
|---|---|---|
| 1-12 | cocina | dry and close: the can says MA-TA-RUI-DO, the hand drum repeats it, then a half-time groove with a slammed door for a kick |
| 13-24 | la palabra | the hook whole on tab and cup, backbeat on the washing machine; 21 drum and cup alone |
| 25-40 | baile | four on the floor, the drum leads with no hook; 33 the word on a three-beat wheel; 37 the cup chases the tab |
| 41-52 | la calle | outside: the party through the wall, gravel, a hum; 48 the whisper; 49 the word knocked on the wall, 50 the drum answers |
| 53-56 | quiebre | locked: strikes, accelerating roll, palm kill, silence, shout |
| 57-72 | adentro | the other room: club kick, bass, wide kitchen; 65 the bass says the word with the owner's voice; 71 two drums alone |
| 73-80 | dembow | the second drop has another gait, and the owner's voice on the hook |
| 81-88 | salida | the door shuts, the party goes on without you, the can and the drum say the word once more |

## Rebuild

```bash
python song.py && node drum.ts && python render.py HUMAN_DIR DRUM_SAMPLES_DIR OUT_DIR
```

```bash
python verify.py OUT_DIR REF_DIR
```

```bash
python deliver.py OUT_DIR REF_DIR DELIVERY_DIR
```

Python 3 with numpy, scipy, numba, soundfile, pyloudnorm; ffmpeg; Node for the drum. No audio is committed: the
recordings are private and named by SHA-256 in `sources.json`, and every tool refuses anything else.

| File | |
|---|---|
| `song.py` | the score: form, drum, hook, bass, kitchen, street |
| `drum.ts` | compiles the drum part with MEINL HAND DRUM 001 and puts the locked strokes back in bars 53-60 |
| `kit.py`, `dsp.py` | the instruments, cut from the owner's recordings; the processing |
| `render.py` | lanes, mix, rooms, master, stems |
| `lock.py`, `locked-53-60.json`, `video-cues.json` | the film's window: V1's compiled strokes (V2 plays the same ones) and the film's cues |
| `verify.py`, `phone.py`, `deliver.py` | the checks below; the files that leave the studio |

## Measured

| | V2 | V3 |
|---|---|---|
| whole song, LUFS | -16.2 | -11.9 |
| first drop, LUFS | -14.1 | -9.0 |
| energy above 2 kHz | 1.9 % | 6.3 % |
| side against mid | -19.1 dB | -13.9 dB |

Kick and bass are mono to the sample. In every section with the full band the hand drum is the loudest stem (57-60: level with the bass).

**Bars 53-60.** All 116 locked strokes are within 0.05 ms of V1's stems. Silence starts 0.14 ms and ends 0.02 ms from
V2's. The shout is 0.09 ms off. Kick and bass return exactly on the downbeat of 57; measured as low-end level (40 % of peak) V3 arrives
6.3 ms after V2, because it swells differently. The film's detector, run on V3's full mix, finds 103 of 106 cues,
none more than 19 ms off. The three it misses are at 5.850, 8.003 and 15.137 s of film time.

**Phone.** Mono, 500 Hz to 9 kHz: the typical note of the hook stands above everything else together in every section,
from +0.2 dB (61-64) to +11.6 dB (81-88).

## Producer's calls

- 88 bars, not 84. The street and the way out need the time.
- The song renders in Python, not in the DaemonV12 engine: the lock, the shared gain curve and the rooms needed it. The
  hand drum still comes from the instrument's own `compile()`.
- The master is linear tone plus one gain curve shared by every stem, so the stems add up to the master. Alone, some
  stand above 0 dBFS, so they are delivered 3 dB down.
- Louder than streaming services play. The drop is meant to hit; they will turn it down.
- Nobody has judged it by ear in this repository. The numbers above say what was measured and no more.
