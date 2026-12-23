# EL TAMBOR MANDA V3

104 BPM, B Dorian, son clave 3-2, 76 bars, 2:54. [V2](../el-tambor-manda-v2/README.md) with the title sung by the owner at
last, and rebuilt around that performance. V1 and V2 are unchanged.

## What is new

- **The voice is real.** V2 had to assemble "el tambor manda" from other words. The owner then recorded it: a whisper, eleven
  sung phrases, three shouts, each syllable alone, one long "da". `take.py` moves those performances onto the beat and into the
  key with pitch-synchronous overlap-add (Praat PSOLA: waveform editing, no vocoder, no clone, no voice model). Every voice in
  the crowd is a different take.
- **He leads where he sang it:** E-D-C#-B, a semitone above the recording. The crowd holds V1's own pitch, B-A-G#-F#, a fifth
  above him.
- **The hook is one sentence:** three strokes, a whispered "el tambor...", and everybody shouts "¡MANDA!".
- **The mutiny talks back** with the title as a question, "¿manda?", before "nada me para".
- **After el golpe, only the whisper,** on three knocks of the drum's shell. His long "da", reversed, breathes in under the roll.
- **Bars 61-68 are new:** coro and mambo at once, the loudest stretch of the record. From bar 53 the drum's low octave, until
  then reserved for orders, plays the groove.
- **The last word lands on the drum's last stroke,** and the whisper has the punchline.

The rule still holds: every entrance, stop and change is the answer to a drum call.

## Form

| Bars | |
|---|---|
| 1-4 | Orden: whisper, shout, the title |
| 5-12 | Marcha: bass called in at 7, tres machine at 9, stop at 12 |
| 13-20 | Tema: he sings it alone (13, 15), the crowd joins (17) |
| 21-28 | Cambio |
| 29-36 | El Mando: orders and answers |
| 37-43 | Mambo |
| 44-48 | the band disobeys |
| 49 | **El golpe** (1:50.769), silence, two knocks |
| 51 | the whisper |
| 53-60 | the return |
| 61-68 | Candela |
| 69-76 | last call, clave break, roll, last stroke, last word |

## Rebuild

As V2, plus `pip install praat-parselmouth` and the new recording (its SHA-256 is checked). `voice.py` is shared from V2.

```bash
export MATARUIDO_HUMAN_SOURCES=/path/to/recordings
./render.sh OUT_DIR
python3 voices.py OUT_DIR
python3 mix.py OUT_DIR
python3 check.py OUT_DIR
python3 deliver.py OUT_DIR V2-master.wav
```

Measured: master −12.2 LUFS, −1.1 dBTP. The lead's syllables land within 10 ms of the beat (median 1 ms). Its long notes are
within 17 cents of pitch, most within 5; he glides through "el" and "bor" (within 40). Audio stays out of git: this repository is public and the recordings are private.
